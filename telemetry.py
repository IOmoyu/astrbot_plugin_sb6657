"""Lightweight runtime telemetry: push audit log & data-source health tracker."""
from __future__ import annotations
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, List, Optional
TZ_SHANGHAI = timezone(timedelta(hours=8)); DEFAULT_SOURCES = ("sb6657", "douyu", "douyin", "pandascore")
@dataclass
class SourceHealth:
    name: str; ok_count: int = 0; err_count: int = 0; consecutive_errors: int = 0; last_ok_ts: float = 0.0; last_err_ts: float = 0.0; last_error: str = ""
    last_latency_ms: int = 0; cooldown_until: float = 0.0
    def status(self, now: Optional[float] = None) -> str:
        t = time.time() if now is None else float(now)
        if self.cooldown_until > t:
            return "cooldown"
        if self.ok_count == 0 and self.err_count == 0:
            return "idle"
        if self.consecutive_errors >= 3:
            return "down"
        return "degraded" if self.consecutive_errors >= 1 else "ok"
    def to_dict(self, now: Optional[float] = None) -> Dict[str, Any]:
        t = time.time() if now is None else float(now)
        return {
            "name": self.name, "status": self.status(t),
            "ok_count": self.ok_count, "err_count": self.err_count,
            "consecutive_errors": self.consecutive_errors,
            "last_ok_ts": self.last_ok_ts, "last_err_ts": self.last_err_ts,
            "last_error": self.last_error[:120], "last_latency_ms": self.last_latency_ms,
            "cooldown_remaining_sec": max(0, int(self.cooldown_until - t)),
        }
@dataclass
class PushAuditEntry:
    ts: float; kind: str; preview: str; group_count: int = 0; status: str = "sent"; detail: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {
            "ts": self.ts, "time": datetime.fromtimestamp(self.ts, TZ_SHANGHAI).strftime("%H:%M:%S"),
            "kind": self.kind, "preview": self.preview[:160],
            "group_count": self.group_count, "status": self.status, "detail": self.detail[:120],
        }
class PluginTelemetry:
    def __init__(self, *, max_entries: int = 120, clock=time.time) -> None:
        self._clock = clock; self.started_at = float(clock()); self._pushes: Deque[PushAuditEntry] = deque(maxlen=max(20, int(max_entries)))
        self._sources = {n: SourceHealth(name=n) for n in DEFAULT_SOURCES}
        self.counters: Dict[str, int] = {
            "pushes_sent": 0, "pushes_dropped": 0, "cards_rendered": 0,
            "commands_handled": 0, "danmaku_observed": 0, "danmaku_bursts": 0, "highlights_pushed": 0,
        }
    def _source(self, name: str) -> SourceHealth:
        k = (name or "unknown").strip().lower()
        return self._sources.setdefault(k, SourceHealth(name=k))
    def record_source_ok(self, name: str, *, latency_ms: int = 0) -> None:
        s = self._source(name); s.ok_count += 1; s.consecutive_errors = 0; s.last_ok_ts = float(self._clock()); s.last_latency_ms = max(0, int(latency_ms))
        s.last_error = ""
    def record_source_error(self, name: str, error: str = "", *, cooldown_sec: float = 0.0) -> None:
        s, now = self._source(name), float(self._clock()); s.err_count += 1; s.consecutive_errors += 1; s.last_err_ts = now
        s.last_error = str(error or "")[:160]
        if cooldown_sec > 0:
            s.cooldown_until = max(s.cooldown_until, now + float(cooldown_sec))
    def record_push(self, kind: str, preview: str, *, group_count: int = 0, status: str = "sent", detail: str = "") -> None:
        e = PushAuditEntry(
            ts=float(self._clock()), kind=(kind or "other").strip(),
            preview=(preview or "").strip().replace("\n", " "),
            group_count=max(0, int(group_count)), status=(status or "sent").strip(), detail=(detail or "").strip(),
        )
        self._pushes.appendleft(e)
        if e.status == "sent":
            self.inc("pushes_sent")
            if e.kind == "highlight":
                self.inc("highlights_pushed")
            elif e.kind == "danmaku":
                self.inc("danmaku_bursts")
        else:
            self.inc("pushes_dropped")
    def inc(self, key: str, delta: int = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + int(delta)
    def recent_pushes(self, *, limit: int = 40, kind: str = "") -> List[Dict[str, Any]]:
        f = (kind or "").strip().lower(); out = [x.to_dict() for x in self._pushes if not f or f == "all" or x.kind.lower() == f]
        return out[:limit]
    def snapshot(self) -> Dict[str, Any]:
        now = float(self._clock())
        return {
            "uptime_sec": max(0, int(now - self.started_at)),
            "counters": dict(self.counters),
            "sources": {k: v.to_dict(now) for k, v in self._sources.items()},
            "recent_pushes": self.recent_pushes(limit=50),
        }
