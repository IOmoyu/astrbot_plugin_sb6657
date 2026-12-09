"""Meme push helpers: dedupe ring + rate gate + item normalization."""
from __future__ import annotations
import hashlib, re, time, unicodedata
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Deque, Dict, Iterable, List, Optional, Set, Tuple
try:
    from .storage_utils import atomic_write_json, safe_read_json  # type: ignore
except ImportError:
    from storage_utils import atomic_write_json, safe_read_json  # type: ignore
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None); _NON_WORD_RE = re.compile(r"[^0-9a-z\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
def normalize_text_key(text: Any) -> str:
    s = str(text or "")
    if not s.isascii():
        s = unicodedata.normalize("NFKC", s).translate(_ZERO_WIDTH)
    return _NON_WORD_RE.sub("", s.casefold())
def text_dedupe_key(text: Any) -> str:
    return f"t:{hashlib.sha1(normalize_text_key(text).encode('utf-8')).hexdigest()[:16]}"
@dataclass
class MemeItem:
    meme_id: str; text: str; source: str; event_type: str = ""; match_id: str = ""; raw: Any = None
    def dedupe_key(self) -> str:
        return f"id:{self.meme_id}" if self.meme_id else self.text_key()
    def text_key(self) -> str:
        return text_dedupe_key(self.text)
    def dedupe_keys(self) -> List[str]:
        a, b = self.dedupe_key(), self.text_key()
        return [a] if a == b else [k for k in (a, b) if k]
@dataclass
class PushGate:
    min_interval_sec: float = 120.0; max_per_hour: int = 10; last_send_ts: Optional[float] = None; send_times: Deque[float] = field(default_factory=deque)
    def allow(self, now: Optional[float] = None) -> bool:
        t = time.time() if now is None else float(now)
        if self.last_send_ts is not None and (t - self.last_send_ts) < max(0.0, self.min_interval_sec):
            return False
        while self.send_times and (t - self.send_times[0]) > 3600.0:
            self.send_times.popleft()
        return len(self.send_times) < max(1, int(self.max_per_hour))
    def mark_sent(self, now: Optional[float] = None) -> None:
        t = time.time() if now is None else float(now); self.last_send_ts = t; self.send_times.append(t)
        while self.send_times and (t - self.send_times[0]) > 3600.0:
            self.send_times.popleft()
class SeenIdRing:
    def __init__(self, capacity: int = 500) -> None:
        self.capacity = max(50, int(capacity)); self._order: Deque[str] = deque(); self._set: Set[str] = set(); self.baselined = False
    def __contains__(self, key: str) -> bool:
        return key in self._set
    def add(self, key: str) -> None:
        if not key or key in self._set:
            return
        self._order.append(key); self._set.add(key)
        while len(self._order) > self.capacity:
            self._set.discard(self._order.popleft())
    def mark_many(self, keys: Iterable[str]) -> None:
        for k in keys:
            self.add(k)
    def to_dict(self) -> Dict[str, Any]:
        return {"baselined": self.baselined, "keys": list(self._order), "capacity": self.capacity}
    @classmethod
    def from_dict(cls, obj: Any) -> "SeenIdRing":
        if not isinstance(obj, dict):
            return cls()
        # A syntactically valid JSON file can still contain invalid field types.
        # Recover as an empty ring, as the pre-v3 loader did, instead of aborting
        # the whole plugin while reading its optional deduplication state.
        try:
            raw_capacity = obj.get("capacity", 500)
            if isinstance(raw_capacity, bool) or not isinstance(raw_capacity, (int, str)):
                raise ValueError("capacity must be an integer")
            capacity = int(raw_capacity)
            if capacity <= 0:
                raise ValueError("capacity must be positive")
            keys = obj.get("keys", [])
            baselined = obj.get("baselined", False)
            if not isinstance(keys, (list, tuple)) or not isinstance(baselined, bool):
                raise ValueError("invalid deduplication state")
        except (TypeError, ValueError, OverflowError):
            return cls()
        ring = cls(capacity=capacity)
        ring.baselined = baselined
        ring.mark_many(key for key in keys if isinstance(key, str))
        return ring
    def save(self, path: Path) -> None:
        atomic_write_json(path, self.to_dict(), indent=None)  # type: ignore[arg-type]
    @classmethod
    def load(cls, path: Path) -> "SeenIdRing":
        try:
            return cls.from_dict(safe_read_json(path, default=None))
        except (OSError, TypeError, ValueError, OverflowError):
            return cls()
def normalize_meme_record(rec: Any, *, source: str, match_id: str = "", event_type: str = "") -> Optional[MemeItem]:
    if isinstance(rec, str):
        t = rec.strip()
        return MemeItem("", t, source, event_type, match_id) if t else None
    if not isinstance(rec, dict):
        return None
    mid = rec.get("id") if rec.get("id") is not None else rec.get("barrageId")
    text = next((val.strip() for k in ("barrage", "content", "text", "msg", "message")
                 if isinstance((val := rec.get(k)), str) and val.strip()), "")
    if not text:
        return None
    return MemeItem(str(mid).strip() if mid is not None else "", text, source,
                    event_type or str(rec.get("type") or "").strip(), str(match_id or rec.get("matchId") or ""), rec)
def pick_new_memes(items: List[MemeItem], seen: SeenIdRing, *, prefer_submit: bool = True, max_new: int = 3) -> Tuple[List[MemeItem], bool]:
    if not seen.baselined:
        for it in items:
            seen.mark_many(it.dedupe_keys())
        seen.baselined = True
        return [], True
    fresh: List[MemeItem] = []; cap = max(1, int(max_new))
    for it in items:
        keys = it.dedupe_keys()
        if any(k in seen for k in keys):
            seen.mark_many(keys)
            continue
        if prefer_submit and it.source != "danmaku" and it.event_type and it.event_type not in ("submit", "burst", ""):
            seen.mark_many(keys)
            continue
        fresh.append(it); seen.mark_many(keys)
        if len(fresh) >= cap:
            break
    return fresh, False
def render_meme_push_message(template: str, item: MemeItem, *, mode: str, match_label: str = "") -> str:
    return ((template or "【新烂梗】{text}")
            .replace("{text}", item.text).replace("{id}", item.meme_id or "")
            .replace("{mode}", mode).replace("{match}", match_label or item.match_id or "")
            .replace("{type}", item.event_type or "new").strip())
