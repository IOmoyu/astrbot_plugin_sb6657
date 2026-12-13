"""Per-group push pacing with concurrency-safe rate-limit reservation."""
from __future__ import annotations
import asyncio, time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Deque, Dict, List, Optional
PRIO_CARD, PRIO_HIGHLIGHT, PRIO_MEME = 0, 1, 2
@dataclass
class PushItem:
    kind: str; prio: int; text: str = ""; chain: Any = None; expire_at: float = 0.0; seq: int = 0
    match_id: str = ""
    @property
    def mergeable(self) -> bool:
        return self.chain is None and self.prio > PRIO_CARD and bool(self.text)
Sender = Callable[[str, PushItem], Awaitable[bool]]
@dataclass
class _Group:
    window: Deque[float] = field(default_factory=deque); queue: List[PushItem] = field(default_factory=list); last_send: float = 0.0; inflight: int = 0
    active_watch: str = ""
    task: Optional["asyncio.Task"] = None
class PushQueue:
    def __init__(
        self, send: Sender, *, max_per_window: int = 2, window_sec: float = 60.0,
        min_gap_sec: float = 15.0, card_extra: int = 1, max_merge: int = 3,
        max_waiting_text: int = 4, text_ttl_sec: float = 300.0, card_ttl_sec: float = 900.0,
        clock: Callable[[], float] = time.time, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._send = send; self.max_per_window = max(1, int(max_per_window)); self.window_sec, self.min_gap_sec = float(window_sec), float(min_gap_sec)
        self.card_extra = max(0, int(card_extra)); self.max_merge = max(1, int(max_merge)); self.max_waiting_text = max(1, int(max_waiting_text))
        self.text_ttl_sec, self.card_ttl_sec = float(text_ttl_sec), float(card_ttl_sec); self._clock, self._sleep = clock, sleep
        self._groups: Dict[str, _Group] = {}; self._seq = 0
    def _g(self, umo: str) -> _Group:
        return self._groups.setdefault(umo, _Group())
    def _prune(self, g: _Group, now: float) -> None:
        # Concurrent sends can finish out of order. Their start timestamps are
        # appended on completion, so an expired entry is not necessarily first.
        g.window = deque(ts for ts in g.window if now - ts < self.window_sec)
    def pending(self, umo: str) -> int:
        return len(self._g(umo).queue)
    def _cap(self, prio: int) -> int:
        return self.max_per_window + (self.card_extra if prio == PRIO_CARD else 0)
    def _wait_for(self, g: _Group, prio: int, now: float) -> float:
        self._prune(g, now); wait, cap = 0.0, self._cap(prio); eff = len(g.window) + g.inflight
        if g.inflight >= cap:
            # A full set of reservations must block even when min_gap_sec=0.
            # The drain loop rechecks at most two seconds later; infinity is a
            # readiness sentinel, never passed directly to the sleep function.
            wait = float("inf")
        elif eff >= cap:
            idx = len(g.window) - (cap - g.inflight)
            wait = g.window[idx] + self.window_sec - now
        if prio > PRIO_CARD and (g.last_send or g.inflight):
            ref = now if g.inflight else g.last_send; wait = max(wait, ref + self.min_gap_sec - now)
        return max(0.0, wait)
    def has_watch(self, umo: str, mid: str) -> bool:
        g = self._groups.get(umo)
        return bool(g and (g.active_watch == mid or any(
            i.kind == "golive" and i.match_id == mid and i.expire_at > self._clock() for i in g.queue)))

    async def submit(self, umo: str, kind: str, *, prio: int, text: str = "", chain: Any = None, match_id: str = "") -> str:
        now = self._clock(); g = self._g(umo); self._seq += 1; ttl = self.card_ttl_sec if prio == PRIO_CARD else self.text_ttl_sec
        item = PushItem(kind=kind, prio=prio, text=text, chain=chain, expire_at=now + ttl, seq=self._seq, match_id=match_id)
        # _deliver reserves before its first await on this event loop.
        if not g.queue and self._wait_for(g, prio, now) <= 0:
            return "sent" if await self._deliver(umo, g, item) else "failed"
        g.queue.append(item); self._trim(g); self._ensure_drain(umo, g)
        return "queued"
    def _trim(self, g: _Group) -> None:
        waiting = [i for i in g.queue if i.mergeable]; extra = len(waiting) - self.max_waiting_text
        if extra > 0:
            drop_seqs = {i.seq for i in sorted(waiting, key=lambda i: (-i.prio, i.seq))[:extra]}; g.queue = [i for i in g.queue if i.seq not in drop_seqs]
    def _ensure_drain(self, umo: str, g: _Group) -> None:
        if g.task is not None and not g.task.done():
            return
        try:
            g.task = asyncio.get_running_loop().create_task(self._drain(umo, g))
        except RuntimeError:
            pass
    async def _drain(self, umo: str, g: _Group) -> None:
        while g.queue:
            now = self._clock(); g.queue = [i for i in g.queue if i.expire_at > now]
            if not g.queue:
                return
            g.queue.sort(key=lambda i: (i.prio, i.seq)); wait = self._wait_for(g, g.queue[0].prio, now)
            if wait > 0:
                await self._sleep(min(wait + 0.05, 2.0))
                continue
            batch = [g.queue.pop(0)]
            if batch[0].mergeable:
                rest = []
                for i in g.queue:
                    (batch if i.mergeable and len(batch) < self.max_merge else rest).append(i)
                g.queue = rest
            item = batch[0]
            if len(batch) > 1:
                batch.sort(key=lambda i: (i.prio, i.seq))
                item = PushItem(
                    kind="merged", prio=min(i.prio for i in batch),
                    text="\n\n".join(i.text for i in batch),
                    expire_at=max(i.expire_at for i in batch), seq=batch[0].seq,
                )
            await self._deliver(umo, g, item)
    async def _deliver(self, umo: str, g: _Group, item: PushItem) -> bool:
        g.inflight += 1; now = self._clock(); ok = False
        try:
            if item.kind == "golive": g.active_watch = item.match_id
            ok = bool(await self._send(umo, item))
        except asyncio.CancelledError:
            raise
        except Exception:
            ok = False
        finally:
            if item.kind == "golive": g.active_watch = ""
            g.inflight -= 1
            if ok:
                g.window.append(now); g.last_send = now
        return ok
    async def aclose(self) -> None:
        for g in self._groups.values():
            if g.task and not g.task.done():
                g.task.cancel()
        for g in self._groups.values():
            if g.task:
                try:
                    await g.task
                except BaseException:
                    pass
