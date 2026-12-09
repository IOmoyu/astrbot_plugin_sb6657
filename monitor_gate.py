"""Monitor arm/disarm gate with atomic persistence."""
from __future__ import annotations
import re, time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo
try:
    from .storage_utils import atomic_write_json, safe_read_json  # type: ignore
except ImportError:
    from storage_utils import atomic_write_json, safe_read_json  # type: ignore
TZ_SHANGHAI = ZoneInfo("Asia/Shanghai"); _BO_RE = re.compile(r"\bBO\s*([135])\b|赛制\s*BO?\s*([135])", re.I)
_FIELDS = (
    "active", "armed_at", "armed_reason", "stopped_reason", "stopped_at",
    "match_id", "match_name", "bo", "match_end_ymd", "external_match_id", "external_source",
)
class MonitorGate:
    def __init__(self, path: Path) -> None:
        self.path = Path(path); self.active = False; self.armed_at: Optional[float] = None; self.stopped_at: Optional[float] = None
        self.bo: Optional[int] = None
        for k in ("armed_reason", "stopped_reason", "match_id", "match_name", "match_end_ymd", "external_match_id", "external_source"):
            setattr(self, k, "")
        self.load()
    def to_dict(self) -> Dict[str, Any]:
        return {k: getattr(self, k) for k in _FIELDS}
    def load(self) -> None:
        obj = safe_read_json(self.path, default=None)
        if not isinstance(obj, dict):
            self.active = False
            return
        self.active = bool(obj.get("active")); self.armed_at = obj.get("armed_at"); self.stopped_at = obj.get("stopped_at")
        for k in ("armed_reason", "stopped_reason", "match_id", "match_name", "match_end_ymd", "external_match_id", "external_source"):
            setattr(self, k, str(obj.get(k) or ""))
        try:
            self.bo = int(obj["bo"]) if obj.get("bo") is not None else None
        except Exception:
            self.bo = None
    def save(self) -> None:
        try:
            atomic_write_json(self.path, self.to_dict())
        except Exception:
            pass
    def arm(self, *, reason: str, match_id: Any = None, match_name: str = "", bo: Optional[int] = None,
            match_end_ymd: str = "", external_match_id: Any = None, external_source: str = "") -> None:
        self.active, self.armed_at, self.armed_reason = True, time.time(), reason; self.stopped_reason, self.stopped_at = "", None
        for k, v in (("match_id", match_id), ("match_name", match_name), ("match_end_ymd", match_end_ymd),
                     ("external_match_id", external_match_id), ("external_source", external_source)):
            if v is not None and str(v).strip():
                setattr(self, k, str(v).strip())
        if bo is not None:
            self.bo = bo
        self.save()
    def disarm(self, *, reason: str) -> bool:
        was = self.active; self.active, self.stopped_reason, self.stopped_at = False, reason, time.time(); self.save()
        return was
    def bind_from_pin(self, pin: Optional[Dict[str, Any]]) -> None:
        if not pin:
            return
        for k, src in (("match_id", pin.get("match_id")), ("match_name", pin.get("match_name") or pin.get("text")),
                       ("match_end_ymd", pin.get("match_end_ymd")), ("external_match_id", pin.get("external_match_id")),
                       ("external_source", pin.get("external_source"))):
            if src is not None and str(src).strip():
                setattr(self, k, str(src).strip())
        if pin.get("bo") is not None:
            try:
                self.bo = int(pin["bo"])
            except Exception:
                pass
        self.save()
    def status_text(self) -> str:
        fmt = lambda ts: datetime.fromtimestamp(float(ts), TZ_SHANGHAI).strftime("%Y-%m-%d %H:%M:%S") + " Asia/Shanghai"
        lines = [f"监控：{'开' if self.active else '关'}"]
        if self.active:
            lines.append(f"开启原因：{self.armed_reason or '—'}")
            if self.armed_at:
                lines.append("开启时间：" + fmt(self.armed_at))
        else:
            if self.stopped_reason:
                lines.append(f"停止原因：{self.stopped_reason}")
            if self.stopped_at:
                lines.append("停止时间：" + fmt(self.stopped_at))
        for label, val in (("绑定 matchId", self.match_id), ("赛事", self.match_name),
                           ("赛制", f"BO{self.bo}" if self.bo else ""), ("大赛结束日", self.match_end_ymd),
                           ("外部场次", f"{self.external_source or '?'}:{self.external_match_id}" if self.external_match_id else "")):
            if val:
                lines.append(f"{label}：{val}")
        lines.append("开：确认在播 / 6657 监控开；停：取消在播 / 下播 / BO终局 / 6657 监控停")
        return "\n".join(lines)
def parse_bo_from_text(text: str) -> Optional[int]:
    m = _BO_RE.search(text or "")
    return int(m.group(1) or m.group(2)) if m else None
