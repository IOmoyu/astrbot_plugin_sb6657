"""Per-group temporary Quiet / Do-Not-Disturb mode (auto-expires cleanly)."""
from __future__ import annotations
import math, re, time
from pathlib import Path
from typing import Dict, Optional, Tuple
try:
    from .storage_utils import atomic_write_json, safe_read_json  # type: ignore
except ImportError:
    from storage_utils import atomic_write_json, safe_read_json  # type: ignore
MIN_QUIET_MIN, MAX_QUIET_MIN, DEFAULT_QUIET_MIN = 5, 720, 60; _HOUR_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(小时|时|h|hr|hours?)")
_NUM_RE = re.compile(r"(\d+)")
class QuietModeStore:
    def __init__(self, path: Optional[Path] = None, *, clock=time.time) -> None:
        self._path = Path(path) if path is not None else None; self._clock = clock; self._until: Dict[str, float] = {}
        raw = safe_read_json(self._path, default={}) if self._path else {}
        if isinstance(raw, dict):
            now = float(self._clock()); self._until = {str(k): float(v) for k, v in raw.items() if isinstance(v, (int, float)) and float(v) > now}
    def _save(self) -> None:
        if self._path is None:
            return
        now = float(self._clock()); self._until = {k: ts for k, ts in self._until.items() if ts > now}; atomic_write_json(self._path, self._until)
    def mute(self, group_id: str, minutes: int = DEFAULT_QUIET_MIN) -> Tuple[int, str]:
        gid = str(group_id or "").strip(); mins = max(MIN_QUIET_MIN, min(MAX_QUIET_MIN, int(minutes)))
        self._until[gid] = float(self._clock()) + mins * 60.0; self._save()
        return mins, f"🔇 本群已开启临时静音 {mins} 分钟（自动推送暂停，手动发 6657 指令仍正常回复；发「6657 解除静音」可随时恢复）。"
    def unmute(self, group_id: str) -> str:
        existed = self._until.pop(str(group_id or "").strip(), None) is not None; self._save()
        return "🔔 本群已解除静音，自动推送恢复正常。" if existed else "本群当前未处于静音状态。"
    def is_quiet(self, group_id: str) -> bool:
        return self.remaining_sec(group_id) > 0
    def remaining_sec(self, group_id: str) -> int:
        gid = str(group_id or "").strip(); ts = self._until.get(gid)
        if not ts:
            return 0
        diff = ts - float(self._clock())
        if diff <= 0.0:
            self._until.pop(gid, None)
            return 0
        return int(math.ceil(diff))
    def active_map(self) -> Dict[str, int]:
        now = float(self._clock())
        return {gid: int(math.ceil(ts - now)) for gid, ts in self._until.items() if ts > now}
def parse_quiet_minutes(raw: str) -> int:
    s = (raw or "").strip().lower()
    if not s:
        return DEFAULT_QUIET_MIN
    m = _HOUR_RE.search(s)
    if m:
        return max(MIN_QUIET_MIN, min(MAX_QUIET_MIN, int(round(float(m.group(1)) * 60))))
    m = _NUM_RE.search(s)
    return max(MIN_QUIET_MIN, min(MAX_QUIET_MIN, int(m.group(1)))) if m else DEFAULT_QUIET_MIN
