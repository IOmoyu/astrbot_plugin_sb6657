from __future__ import annotations
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
LABELS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'; _CN_ORD = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
def _parse_ymd(s: Any) -> Optional[date]:
    raw = str(s or '').strip()[:10]
    if not raw or raw.count('-') != 2: return None
    try:
        y, m, d = map(int, raw.split('-'))
        return date(y, m, d)
    except Exception: return None
def today_shanghai() -> date: return date.today()
def filter_live_candidates(matches: List[Dict[str, Any]], *, in_progress: Any=None, today: Optional[date]=None, upcoming_days: int=14, limit: int=12) -> List[Dict[str, Any]]:
    today = today or today_shanghai(); by_id: Dict[str, Dict[str, Any]] = {}
    for m in matches or []:
        if not isinstance(m, dict): continue
        mid = m.get('id')
        if mid is None: continue
        by_id[str(mid)] = m
    ordered: List[Dict[str, Any]] = []; seen: set = set()
    def _add(m: Optional[Dict[str, Any]]) -> None:
        if not m or not isinstance(m, dict): return
        mid = str(m.get('id') or '')
        if not mid or mid in seen: return
        seen.add(mid); ordered.append(m)
    if isinstance(in_progress, dict) and in_progress.get('id') is not None:
        mid = str(in_progress.get('id')); _add(by_id.get(mid) or in_progress)
    ongoing: List[Tuple[date, Dict[str, Any]]] = []; upcoming: List[Tuple[date, Dict[str, Any]]] = []
    for m in matches or []:
        if not isinstance(m, dict) or m.get('id') is None: continue
        start = _parse_ymd(m.get('startTime')); end = _parse_ymd(m.get('endTime')) or start
        if start and end and (start <= today <= end): ongoing.append((start, m))
        elif start and 0 <= (start - today).days <= max(0, upcoming_days): upcoming.append((start, m))
    ongoing.sort(key=lambda x: x[0]); upcoming.sort(key=lambda x: x[0])
    for _, m in ongoing: _add(m)
    for _, m in upcoming: _add(m)
    if not ordered:
        for m in matches or []:
            _add(m)
            if len(ordered) >= limit: break
    return ordered[:limit]
def label_for_index(i: int) -> str:
    if 0 <= i < len(LABELS): return LABELS[i]
    return str(i + 1)
def resolve_confirm_token(token: str, n: int) -> Optional[int]:
    t = (token or '').strip()
    if not t or n <= 0: return None
    if t.isdigit():
        k = int(t)
        if 1 <= k <= n: return k - 1
        return None
    if len(t) == 1 and t.upper() in LABELS:
        idx = LABELS.index(t.upper())
        if idx < n: return idx
        return None
    if t in _CN_ORD:
        k = _CN_ORD[t]
        if 1 <= k <= n: return k - 1
    return None
def format_match_brief(m: Dict[str, Any]) -> str:
    mid = m.get('id', '?'); name = str(m.get('matchesName') or m.get('name') or '(未命名)').strip()
    loc = str(m.get('matchesLocation') or m.get('location') or '').strip(); level = str(m.get('level') or '').strip()
    start = str(m.get('startTime') or '').strip(); end = str(m.get('endTime') or '').strip(); bits = [f'{name} (#{mid})']
    if level: bits.append(f'[{level}]')
    if loc: bits.append(loc)
    if start or end: bits.append(f'{start}~{end}'.strip('~'))
    return ' '.join(bits)
def build_list_text(candidates: List[Dict[str, Any]], *, header: str='当前赛事列表', footer_hint: bool=True, api_note: Optional[str]=None) -> str:
    lines = [header]
    if api_note: lines.append(api_note)
    if not candidates:
        lines.append('（暂无可选大赛；可用 6657 在播设 队A vs 队B 自由钉）')
        return '\n'.join(lines)
    for i, m in enumerate(candidates):
        lab = label_for_index(i); lines.append(f'{lab} {format_match_brief(m)}')
    if footer_hint:
        lines.append('确认：6657 确认 A  或  6657 确认 1  或口语「确认 B」「第二场」'); lines.append('换场：再 6657 live 后确认；清钉：6657 取消在播 / 换播')
    return '\n'.join(lines)
_CLEAR_RE = re.compile('^(?:取消在播|换播|清钉|清除在播|取消确认|清在播|在播取消)(?:\\s|$)', re.I); _LIST_RE = re.compile('^(?:直播列表|赛事列表|当前赛事|live|Live|LIVE)(?:\\s|$)', re.I)
_CONFIRM_RE = re.compile('^(?:确认|选择|选|钉)\\s*([A-Za-z]|[0-9]{1,2}|[一二两三四五六七八九十])\\s*$', re.I)
_ORDINAL_RE = re.compile('^第\\s*([0-9]{1,2}|[一二两三四五六七八九十])\\s*(?:场|个|项)?\\s*$'); _SWITCH_RE = re.compile('^(?:换成|改成|改为|换播为|在播设|今晚播)\\s+(.+)$')
_WHATS_ON_RE = re.compile('^(?:当前在播|在播什么|在播|播什么)(?:\\s|$)', re.I)
def parse_onair_nl(text: str) -> Optional[Dict[str, Any]]:
    t = (text or '').strip()
    if not t: return None
    t = re.sub('^[，,。.\\s]+', '', t).strip()
    if not t: return None
    if _CLEAR_RE.match(t): return {'action': 'clear', 'arg': None}
    if _LIST_RE.match(t): return {'action': 'list', 'arg': None}
    if _WHATS_ON_RE.match(t): return {'action': 'whats_on', 'arg': None}
    m = _CONFIRM_RE.match(t)
    if m: return {'action': 'confirm', 'arg': m.group(1)}
    m = _ORDINAL_RE.match(t)
    if m: return {'action': 'confirm', 'arg': m.group(1)}
    m = _SWITCH_RE.match(t)
    if m:
        body = (m.group(1) or '').strip()
        if body in ('清', '取消', '清除', '关', 'off', 'clear', 'reset'): return {'action': 'clear', 'arg': None}
        if body: return {'action': 'switch_text', 'arg': body}
    if re.fullmatch('[A-La-l]', t): return {'action': 'confirm', 'arg': t}
    if re.fullmatch('[1-9]|1[0-2]', t): return {'action': 'confirm', 'arg': t}
    return None
def is_short_onair_utterance(text: str) -> bool:
    t = (text or '').strip()
    if not t or len(t) > 40: return False
    return parse_onair_nl(t) is not None
