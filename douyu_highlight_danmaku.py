from __future__ import annotations
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple
try:
    from .douyu_highlights import HighlightItem
except ImportError: from douyu_highlights import HighlightItem
try:
    from .meme_push import SeenIdRing
except ImportError: from meme_push import SeenIdRing
ENTRY_TYPE = 'ai_live_highlight_entry'; REFRESH_TYPE = 'ai_live_highlight_refresh'; HIGHLIGHT_TYPES: Set[str] = {ENTRY_TYPE, REFRESH_TYPE}
DEFAULT_BASELINE_GRACE_SEC = 12.0; MAX_PUSH_PER_MESSAGE = 3
STATUS_NOTES = '本场看点走官方弹幕 ai_live_highlight_entry / ai_live_highlight_refresh（aiodouyu 客户端，非 HTTP 列表）。仅真实开播且监控开启、开播提醒已 opt-in 时连接；轮播/未开播不连、不推。进房后先对快照建基线，不刷已有看点；中途进房若未收到 refresh 快照，可能错过更早条目。0.9.2 解析与回放夹具已覆盖；真开播尚未在本环境联调。'
def import_aiodouyu():
    try:
        import aiodouyu
        return aiodouyu
    except ImportError:
        vendor = Path(__file__).resolve().parent / 'vendor'; vendor_s = str(vendor)
        if vendor.is_dir() and vendor_s not in sys.path: sys.path.insert(0, vendor_s)
        import aiodouyu
        return aiodouyu
def aiodouyu_available() -> Tuple[bool, str]:
    try:
        mod = import_aiodouyu(); ver = getattr(mod, '__version__', '?'); src = getattr(mod, '__file__', '') or ''
        return (True, f'aiodouyu {ver} ({src})')
    except Exception as exc: return (False, f'aiodouyu 不可用：{exc!r}。请 pip install -r requirements.txt 或使用插件自带 vendor/')
def _stt_unescape(text: str) -> str: return text.replace('@S', '/').replace('@A', '@')
def _stt_loads(text: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for segment in (text or '').split('/'):
        if not segment or '@=' not in segment: continue
        key, _, value = segment.partition('@='); result[_stt_unescape(key)] = _stt_unescape(value)
    return result
def _stt_dumps(fields: Dict[str, Any]) -> str:
    def esc(s: str) -> str: return s.replace('@', '@A').replace('/', '@S')
    return ''.join((f'{esc(str(k))}@={esc(str(v))}/' for k, v in fields.items()))
def _as_int(val: Any) -> Optional[int]:
    if val is None or val is False: return None
    if isinstance(val, bool): return None
    if isinstance(val, int): return val
    s = str(val).strip()
    if s.isdigit() or (s.startswith('-') and s[1:].isdigit()):
        try:
            return int(s)
        except ValueError: return None
    return None
def format_highlight_time_label(start_time: int, *, show_start_ts: Optional[int]=None) -> str:
    if start_time <= 0: return ''
    if start_time >= 1000000000:
        clock = time.strftime('%H:%M:%S', time.localtime(start_time))
        if show_start_ts and show_start_ts >= 1000000000 and (start_time >= show_start_ts): return f'{_hms(start_time - show_start_ts)}（{clock} Asia/Shanghai）'
        return f'{clock} Asia/Shanghai'
    return _hms(start_time)
def _hms(sec: int) -> str:
    sec = max(0, int(sec)); h, rem = divmod(sec, 3600); m, s = divmod(rem, 60)
    if h: return f'{h}:{m:02d}:{s:02d}'
    return f'{m:02d}:{s:02d}'
def _heat_label(level: Optional[int]) -> str:
    if level == 3: return '重点'
    if level == 2: return '高亮'
    return ''
def normalize_highlight_item(rec: Any, *, show_start_ts: Optional[int]=None) -> Optional[HighlightItem]:
    if not isinstance(rec, dict): return None
    hid = str(rec.get('globalHighlightId') or '').strip(); title = str(rec.get('highlightTitle') or '').strip(); start = _as_int(rec.get('startTime'))
    if not hid or not title or start is None or (start <= 0): return None
    level = _as_int(rec.get('distributionLevel'))
    if level is not None and (not 0 <= level <= 3): level = None
    if level == 0: level = 1
    return HighlightItem(hid=hid, title=title, summary='', time_label=format_highlight_time_label(start, show_start_ts=show_start_ts), heat=_heat_label(level), raw=rec)
def _decode_highlight_list(raw: Any) -> List[Dict[str, Any]]:
    if raw is None or raw == '': return []
    data: Any = raw
    if isinstance(data, str):
        text = data.strip()
        if not text: return []
        parsed: Any = None
        if text[0] in '[{':
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError: parsed = None
        if parsed is None:
            if '@=' in text and '@A=' not in text and ('@S' not in text):
                one = _stt_loads(text)
                parsed = [one] if one else []
            else:
                items = []
                for part in text.split('/'):
                    if not part: continue
                    obj = _stt_loads(_stt_unescape(part))
                    if obj: items.append(obj)
                parsed = items
        data = parsed
    if not isinstance(data, list): return []
    out: List[Dict[str, Any]] = []
    for el in data:
        if isinstance(el, str):
            try:
                el = json.loads(el)
            except json.JSONDecodeError: el = _stt_loads(_stt_unescape(el)) or _stt_loads(el)
        if isinstance(el, dict): out.append(el)
    return out
@dataclass
class ParsedHighlightMessage:
    msg_type: str
    rid: str
    notify_time: int
    total_count: Optional[int]
    latest_title: str
    items: List[HighlightItem] = field(default_factory=list)
    is_snapshot: bool = False
    raw: Any = None
def parse_highlight_message(msg: Any, *, expect_rid: str='', show_start_ts: Optional[int]=None) -> Optional[ParsedHighlightMessage]:
    if not isinstance(msg, dict): return None
    data = msg.get('data') if isinstance(msg.get('data'), dict) else msg
    if not isinstance(data, dict): return None
    mtype = str(data.get('type') or msg.get('type') or '').strip()
    if mtype not in HIGHLIGHT_TYPES: return None
    rid = str(data.get('rid') or '').strip()
    if expect_rid and rid and (str(expect_rid).strip() != rid): return None
    has_list_field = 'highlightList' in data and data.get('highlightList') not in (None, '')
    records = _decode_highlight_list(data.get('highlightList')) if has_list_field else []
    items = [it for rec in records if (it := normalize_highlight_item(rec, show_start_ts=show_start_ts))]
    if not items:
        single = normalize_highlight_item(data, show_start_ts=show_start_ts)
        if single: items = [single]
    if not items and (not has_list_field): return None
    is_snapshot = mtype == REFRESH_TYPE or has_list_field
    return ParsedHighlightMessage(msg_type=mtype, rid=rid, notify_time=_as_int(data.get('notifyTime')) or 0, total_count=_as_int(data.get('totalCount')), latest_title=str(data.get('latestHighlightTitle') or '').strip(), items=items, is_snapshot=is_snapshot, raw=data)
def rss_not_true_live(msg: Any) -> Optional[bool]:
    if not isinstance(msg, dict): return None
    if str(msg.get('type') or '') != 'rss': return None
    ss = str(msg.get('ss') or '').strip()
    ivl = str(msg.get('ivl') or '').strip()
    return not (ss == '1' and ivl != '1')
@dataclass
class IngestResult:
    to_push: List[HighlightItem] = field(default_factory=list)
    baselined_now: bool = False
    collected: int = 0
    skipped: int = 0
    note: str = ''
class HighlightIngest:
    def __init__(self, seen: SeenIdRing, *, grace_sec: float=DEFAULT_BASELINE_GRACE_SEC) -> None:
        self.seen = seen
        self.grace_sec = max(0.0, float(grace_sec))
        self._grace_until: Optional[float] = None
        self.last_notify_time: int = 0
        self.last_rid: str = ''
    def on_session_start(self, now: Optional[float]=None) -> None:
        now = time.time() if now is None else float(now)
        self.last_notify_time = 0
        self.last_rid = ''
        if not self.seen.baselined: self._grace_until = now + self.grace_sec
    def close_grace_if_due(self, now: Optional[float]=None) -> bool:
        now = time.time() if now is None else float(now)
        if self.seen.baselined: return False
        if self._grace_until is not None and now >= self._grace_until:
            self.seen.baselined = True
            self._grace_until = None
            return True
        return False
    def ingest(self, msg: Any, *, now: Optional[float]=None, expect_rid: str='', show_start_ts: Optional[int]=None) -> IngestResult:
        now = time.time() if now is None else float(now)
        parsed = parse_highlight_message(msg, expect_rid=expect_rid, show_start_ts=show_start_ts)
        if parsed is None: return IngestResult(note='ignored')
        if parsed.rid and parsed.notify_time:
            if parsed.rid == self.last_rid and parsed.notify_time < self.last_notify_time: return IngestResult(skipped=len(parsed.items), note='stale-notifyTime')
            self.last_rid = parsed.rid
            self.last_notify_time = parsed.notify_time
        in_grace = not self.seen.baselined and self._grace_until is not None and (now < self._grace_until)
        if not self.seen.baselined:
            if parsed.is_snapshot or in_grace:
                self.seen.mark_many((it.dedupe_key() for it in parsed.items))
                if parsed.is_snapshot:
                    self.seen.baselined = True
                    self._grace_until = None
                    return IngestResult(baselined_now=True, collected=len(parsed.items), note=f'baseline-snapshot n={len(parsed.items)} type={parsed.msg_type}')
                return IngestResult(collected=len(parsed.items), note=f'grace-collect n={len(parsed.items)}')
            self.seen.baselined = True
            self._grace_until = None
            if parsed.is_snapshot:
                self.seen.mark_many((it.dedupe_key() for it in parsed.items))
                return IngestResult(baselined_now=True, collected=len(parsed.items), note=f'baseline-late-snapshot n={len(parsed.items)}')
        fresh: List[HighlightItem] = []
        skipped = 0
        for it in parsed.items:
            key = it.dedupe_key()
            if key in self.seen:
                skipped += 1
                continue
            self.seen.add(key)
            fresh.append(it)
        pushed = fresh[:MAX_PUSH_PER_MESSAGE]
        dropped = len(fresh) - len(pushed)
        note = f'new n={len(fresh)} pushed={len(pushed)} skipped={skipped}'
        if dropped: note += f' capped={dropped}'
        return IngestResult(to_push=pushed, collected=len(parsed.items), skipped=skipped, note=note)
