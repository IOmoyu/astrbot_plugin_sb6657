from __future__ import annotations
import hashlib
import json
import re
import threading
import time
import urllib.parse
from collections import OrderedDict
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from pathlib import Path
try:
    from . import lp_detail
except ImportError: import lp_detail
CITO_BASE = 'https://api.citoapi.com/api/v1'  # legacy URL validator only; no network client
LIVE_STALE_SEC = 10 * 3600
_TEAM_ALIASES = {'navi': 'natus vincere', 'natus vincere': 'natus vincere', "na'vi": 'natus vincere', 'natus-vincere': 'natus vincere', 'g2': 'g2', 'g2 esports': 'g2', 'vitality': 'vitality', 'team vitality': 'vitality', 'spirit': 'spirit', 'team spirit': 'spirit', 'faze': 'faze', 'faze clan': 'faze', 'mouz': 'mouz', 'mousesports': 'mouz', 'mouse': 'mouz', 'falcons': 'falcons', 'team falcons': 'falcons', 'liquid': 'liquid', 'team liquid': 'liquid', 'furia': 'furia', 'heroic': 'heroic', '3dmax': '3dmax', 'the mongolz': 'the mongolz', 'mongolz': 'the mongolz', 'aurora': 'aurora', 'pain': 'pain', 'paiN': 'pain', 'complexity': 'complexity', 'col': 'complexity', 'ence': 'ence', 'ex-ence': 'ence', 'virtus.pro': 'virtus.pro', 'vp': 'virtus.pro', 'astralis': 'astralis', 'big': 'big', 'nip': 'nip', 'ninjas in pyjamas': 'nip', 'fnatic': 'fnatic', 'cloud9': 'cloud9', 'c9': 'cloud9', 'imperial': 'imperial', 'mibr': 'mibr', 'tyloo': 'tyloo', 'lynn vision': 'lynn vision', 'lvg': 'lynn vision', 'rare atom': 'rare atom', 'legacy': 'legacy', 'ecstatic': 'ecstatic', 'betboom': 'betboom', 'betboom team': 'betboom', 'sashi': 'sashi', 'og': 'og', 'saw': 'saw'}
@dataclass
class ExternalMatch:
    source: str; match_id: str; team1: str = ''; team2: str = ''; team1_score: Optional[int] = None; team2_score: Optional[int] = None
    map_score1: Optional[int] = None; map_score2: Optional[int] = None; best_of: Optional[int] = None; status: str = ''; event: str = ''
    current_map: str = ''; current_round: Optional[int] = None; current_half: str = ''; maps: List[Dict[str, Any]] = field(default_factory=list)
    start_ts: Optional[float] = None; event_page: str = ''; detail: bool = False; raw: Dict[str, Any] = field(default_factory=dict)
    winner: str = ''; winner_id: str = ''; stream_url: str = ''
    roster1: Tuple[str,...] = (); roster2: Tuple[str,...] = ()
    capabilities: frozenset[str] = frozenset(); observed_at: Optional[float] = None; stale: bool = False
    def __post_init__(self) -> None:
        self.capabilities = frozenset(self.capabilities)
        self.roster1 = tuple(self.roster1); self.roster2 = tuple(self.roster2)
    def series_label(self) -> str:
        a = '-' if self.team1_score is None else str(self.team1_score); b = '-' if self.team2_score is None else str(self.team2_score)
        return f'{a}:{b}'
    def map_label(self) -> str:
        if self.map_score1 is None and self.map_score2 is None: return ''
        a = '-' if self.map_score1 is None else str(self.map_score1); b = '-' if self.map_score2 is None else str(self.map_score2)
        return f'{a}:{b}'
    def format_brief(self) -> str: return self.short_text()
    def short_text(self) -> str:
        if self.source == 'pandascore' and (self.team1_score is None or self.team2_score is None):
            label = '比分待确认' if self.status == 'completed' else 'VS'
            bits = [f"{short_team(self.team1) or '?'} {label} {short_team(self.team2) or '?'}"]
        else: bits = [f"{short_team(self.team1) or '?'} {self.series_label()} {short_team(self.team2) or '?'}"]
        if self.winner: bits.append(f'胜方：{self.winner}')
        if self.stale: bits.append('缓存（待刷新）')
        ml = self.map_label()
        if ml and self.status == 'live': bits.append(f"{self.current_map or '本图'} {ml}")
        return ' · '.join(bits)
    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self); d.pop('raw', None); d['capabilities'] = sorted(self.capabilities)
        return d
def short_team(name: str) -> str:
    n = (name or '').strip()
    return re.sub('^team\\s+', '', n, flags=re.I) or n
def normalize_team(name: str) -> str:
    s = (name or '').strip().lower(); s = s.replace('（', '(').replace('）', ')'); s = re.sub('\\s+', ' ', s)
    if s in _TEAM_ALIASES: return _TEAM_ALIASES[s]
    for pref in ('team ', 'ex-', 'ex '):
        if s.startswith(pref):
            s2 = s[len(pref):].strip()
            if s2 in _TEAM_ALIASES: return _TEAM_ALIASES[s2]
            s = s2
            break
    return _TEAM_ALIASES.get(s, s)
def parse_teams_from_text(text: str) -> Optional[Tuple[str, str]]:
    t = (text or '').strip()
    if not t: return None
    m = re.search('(.+?)\\s+(?:vs\\.?|VS\\.?|对|对阵)\\s+(.+)', t)
    if not m: return None
    a = m.group(1).strip(); b = m.group(2).strip(); b = re.split('[·\\|｜/]', b, maxsplit=1)[0].strip(); a = re.split('[·\\|｜/]', a, maxsplit=1)[0].strip()
    if not a or not b: return None
    return (a, b)
def teams_equal(a: str, b: str) -> bool:
    na, nb = (normalize_team(a), normalize_team(b))
    if not na or not nb: return False
    return re.sub('[^\\w]+', '', na) == re.sub('[^\\w]+', '', nb)
def teams_match(a: str, b: str) -> bool:
    na, nb = (normalize_team(a), normalize_team(b))
    if not na or not nb: return False
    if na == nb: return True
    if na in nb or nb in na: return True
    ta, tb = (set(na.split()), set(nb.split()))
    if ta and tb and (ta <= tb or tb <= ta): return True
    return False
def pair_match_score(pin_a: str, pin_b: str, m: ExternalMatch) -> int:
    t1, t2 = (m.team1, m.team2); score = 0
    if teams_match(pin_a, t1) and teams_match(pin_b, t2): score = 100
    elif teams_match(pin_a, t2) and teams_match(pin_b, t1): score = 100
    else:
        hits = 0
        if teams_match(pin_a, t1) or teams_match(pin_a, t2): hits += 1
        if teams_match(pin_b, t1) or teams_match(pin_b, t2): hits += 1
        if hits == 2: score = 80
        elif hits == 1: score = 20
    if score and m.status == 'live': score += 5
    return score
def match_by_event(event_hint: str, matches: Sequence[ExternalMatch]) -> List[ExternalMatch]:
    hint = (event_hint or '').strip().lower()
    if not hint or len(hint) < 3: return []
    out: List[ExternalMatch] = []
    for m in matches:
        ev = (m.event or '').lower()
        if not ev: continue
        if hint in ev or ev in hint:
            out.append(m)
            continue
        ht = set(re.findall('[a-z0-9\\u4e00-\\u9fff]+', hint)); et = set(re.findall('[a-z0-9\\u4e00-\\u9fff]+', ev))
        if ht and et and (len(ht & et) >= max(1, min(2, len(ht) // 2))): out.append(m)
    return out
def find_best_match(pin_text: str, matches: Sequence[ExternalMatch], *, event_hint: str='') -> Tuple[Optional[ExternalMatch], str]:
    teams = parse_teams_from_text(pin_text)
    if teams:
        a, b = teams; ranked = sorted(((pair_match_score(a, b, m), m) for m in matches), key=lambda x: x[0], reverse=True)
        ranked = [(s, m) for s, m in ranked if s >= 80]
        if not ranked: return (None, f'外部 Live 中未找到 {a} vs {b}')
        best_s, best = ranked[0]; ties = [m for s, m in ranked if s == best_s]
        if len(ties) > 1:
            if event_hint:
                ev_hits = match_by_event(event_hint, ties)
                if len(ev_hits) == 1: return (ev_hits[0], '队名+赛事名唯一命中')
            names = ', '.join((f'{m.team1} vs {m.team2} ({m.match_id})' for m in ties[:4]))
            return (None, f'多场同队名：{names}；请 6657 在播设 队A vs 队B 并附赛事关键词，或稍后再试')
        return (best, '队名命中 Live')
    hint = event_hint or pin_text; ev_hits = match_by_event(hint, matches); live_hits = [m for m in ev_hits if m.status == 'live'] or ev_hits
    if len(live_hits) == 1: return (live_hits[0], '赛事名唯一命中 Live')
    if len(live_hits) > 1:
        names = ', '.join((f'{m.team1} vs {m.team2}' for m in live_hits[:5]))
        return (None, f'该赛事下多场 Live（{names}）；请改钉「队A vs 队B」')
    return (None, '钉死文案无「队A vs 队B」，且未能用赛事名唯一匹配外部 Live')
def find_in_pool(match_id: str, matches: Sequence[ExternalMatch], *, team1: str='', team2: str='') -> Optional[ExternalMatch]:
    mid = (match_id or '').strip()
    if mid:
        for m in matches:
            if m.match_id == mid: return m
    if team1 and team2:
        ranked = sorted(((pair_match_score(team1, team2, m), m) for m in matches), key=lambda x: x[0], reverse=True)
        ranked = [(s, m) for s, m in ranked if s >= 80]
        if not ranked: return None
        best_s = ranked[0][0]; ties = [m for s, m in ranked if s == best_s]
        if len(ties) == 1: return ties[0]
    return None
def wins_needed(best_of: Optional[int]) -> Optional[int]:
    if best_of is None: return None
    try:
        bo = int(best_of)
    except Exception: return None
    if bo not in (1, 3, 5, 7): return None
    return bo // 2 + 1
def is_series_finished(*, best_of: Optional[int], team1_score: Optional[int], team2_score: Optional[int], status: str='') -> bool:
    st = (status or '').strip().lower()
    if st in ('completed', 'finished', 'over', 'done', 'ended'): return True
    need = wins_needed(best_of)
    if need is None or team1_score is None or team2_score is None: return False
    return int(team1_score) >= need or int(team2_score) >= need
class ScoreProviderError(Exception):
    def __init__(self, message: str, *, degrade: bool=True, code: Optional[int]=None, retry_after: Optional[float]=None):
        super().__init__(message); self.degrade = degrade; self.code = code; self.retry_after = retry_after
class BaseScoreProvider:
    name = 'disabled'
    capabilities = frozenset()
    def list_live(self) -> List[ExternalMatch]: return []
    def get_match(self, match_id: str) -> Optional[ExternalMatch]: return None
    def list_recent(self, limit: int=20) -> List[ExternalMatch]: return []
    def ready(self) -> Tuple[bool, str]: return (False, '比分源未开启；娱乐功能仍可使用')
def _as_int(v: Any) -> Optional[int]:
    if v is None or v == '': return None
    try:
        return int(v)
    except Exception: return None
def _cito_row_to_match(row: Dict[str, Any], *, fallback_status: str='live') -> ExternalMatch:
    teams = row.get('teams') if isinstance(row.get('teams'), dict) else {}; score = row.get('score') if isinstance(row.get('score'), dict) else {}
    cmap = row.get('currentMapScore') if isinstance(row.get('currentMapScore'), dict) else {}
    team1 = str(row.get('team1Name') or teams.get('team1Name') or row.get('team1') or '')
    team2 = str(row.get('team2Name') or teams.get('team2Name') or row.get('team2') or '')
    if not team1 and isinstance(row.get('team1'), dict): team1 = str(row['team1'].get('name') or '')
    if not team2 and isinstance(row.get('team2'), dict): team2 = str(row['team2'].get('name') or '')
    s1 = _as_int(row.get('team1Score'))
    if s1 is None: s1 = _as_int(score.get('team1'))
    s2 = _as_int(row.get('team2Score'))
    if s2 is None: s2 = _as_int(score.get('team2'))
    ms1 = _as_int(cmap.get('team1')); ms2 = _as_int(cmap.get('team2'))
    if ms1 is None: ms1 = _as_int(row.get('team1MapScore'))
    if ms2 is None: ms2 = _as_int(row.get('team2MapScore'))
    mid = str(row.get('matchId') or row.get('id') or ''); status = str(row.get('status') or fallback_status or 'unknown').lower(); event = ''
    if isinstance(row.get('event'), dict): event = str(row['event'].get('name') or '')
    elif isinstance(row.get('event'), str): event = row.get('event') or ''
    if not event: event = str(row.get('eventName') or '')
    bo = _as_int(row.get('bestOf') or row.get('best_of') or row.get('format'))
    if bo is None:
        fmt = str(row.get('format') or '').lower(); m = re.search('bo\\s*([1357])', fmt)
        if m: bo = int(m.group(1))
    return ExternalMatch(source='cito', match_id=mid, team1=team1, team2=team2, team1_score=s1, team2_score=s2, map_score1=ms1, map_score2=ms2, best_of=bo, status=status, event=event or str(row.get('eventSlug') or ''), current_map=str(row.get('currentMap') or row.get('map') or ''), current_round=_as_int(row.get('currentRound') or row.get('round')), raw=row)
def validate_cito_base(value: str) -> Optional[str]:
    try:
        url = urllib.parse.urlsplit(str(value or CITO_BASE).strip())
        if url.scheme.lower() == 'https' and url.hostname == 'api.citoapi.com' and (url.port in (None, 443)) and (url.username is None) and (url.password is None) and (url.path.rstrip('/') == '/api/v1') and (not url.query) and (not url.fragment):
            return CITO_BASE
    except (TypeError, ValueError): pass
    return None
def _clean_lp_team(name: str) -> str:
    s = (name or '').strip(); s = re.sub('\\s*\\(page does not exist\\)\\s*', '', s, flags=re.I)
    s = re.sub('\\s*\\([^)]*(?:team|page|organization|org|esports)[^)]*\\)\\s*$', '', s, flags=re.I); s = re.sub('\\s+', ' ', s).strip()
    return s
def _first_img_src(block: str) -> str:
    m = re.search('<img[^>]*?\\ssrc="([^"]+)"', block or '')
    return m.group(1) if m else ''
def _opponent_logos(p: str) -> Tuple[str, str]:
    blocks = re.findall('<div class="match-info-header-opponent[^"]*">([\\s\\S]*?)<span class="name"', p or ''); out: List[str] = []
    for b in blocks[:2]:
        dark = re.search('team-template-darkmode[^>]*>([\\s\\S]*?)</span>', b); src = _first_img_src(dark.group(1)) if dark else ''
        if not src: src = _first_img_src(b)
        out.append(src)
    while len(out) < 2: out.append('')
    return (out[0], out[1])
def _event_logo(p: str) -> str:
    m = re.search('league-icon-small-image[^>]*>([\\s\\S]*?)</span>', p or '')
    return _first_img_src(m.group(1)) if m else ''
_NAME_RE = re.compile('<span class="name"[^>]*>\\s*(?:<a[^>]*title="([^"]*)"[^>]*>)?([^<]*)')
def _opponent_names(p: str) -> Tuple[str, str]:
    left_i = p.find('match-info-header-opponent-left'); score_i = p.find('match-info-header-scoreholder', left_i if left_i >= 0 else 0)
    right_m = re.compile('match-info-header-opponent(?!-left)').search(p, score_i if score_i >= 0 else 0)
    end_i = p.find('match-info-tournament', right_m.end() if right_m else 0); segs = []
    if left_i >= 0: segs.append(p[left_i:score_i if score_i > left_i else len(p)])
    else: segs.append('')
    segs.append(p[right_m.start():end_i if end_i > 0 else len(p)] if right_m else ''); out = []
    for seg in segs:
        if not seg:
            out.append('')
            continue
        m = _NAME_RE.search(seg)
        if m: out.append(_clean_lp_team(m.group(1) or m.group(2) or ''))
        elif 'brkts-opponent-block-literal' in seg: out.append('TBD')
        else: out.append('')
    return (out[0], out[1])
_LP_UPPER_RE = re.compile('match-info-header-scoreholder-upper[^>]*>([\\s\\S]*?)</span>\\s*<span class="match-info-header-scoreholder-lower')
_LP_SCORE_RE = re.compile('match-info-header-scoreholder-score[^>]*>(\\d+)'); _LP_LOWER_RE = re.compile('match-info-header-scoreholder-lower[^>]*>([^<]+)')
_LP_BO_RE = re.compile('Bo\\s*([1357])', re.I); _LP_TS_RE = re.compile('data-timestamp="(\\d+)"'); _LP_FIN_RE = re.compile('data-finished="([^"]*)"')
_LP_TOUR_RE = re.compile('match-info-tournament[\\s\\S]*?<a[^>]*title="([^"]+)"')
_LP_TNAME_RE = re.compile('match-info-tournament-name">[\\s\\S]*?<span>([^<]+)</span>')
_LP_HREF1_RE = re.compile('match-info-tournament-name[^>]*>\\s*<a[^>]*href="([^"#]+)')
_LP_HREF2_RE = re.compile('match-info-tournament[\\s\\S]*?<a[^>]*href="([^"#]+)')
_LP_HTML_CACHE_MAX_ITEMS = 8
_LP_HTML_CACHE: "OrderedDict[str, List[ExternalMatch]]" = OrderedDict()
_LP_HTML_CACHE_LOCK = threading.Lock()


def _lp_status_for_time(match: ExternalMatch, now_ts: float) -> str:
    """Classify the static snapshot using this call's clock, not cache age."""
    if match.raw.get('finished'):
        return 'completed'
    if match.start_ts is not None and match.start_ts < now_ts - LIVE_STALE_SEC:
        return 'unknown'
    if match.team1_score is not None or (match.start_ts is not None and match.start_ts <= now_ts + 600):
        return 'live'
    return 'upcoming'


def _parse_liquipedia_matches_html(html: str, *, now: Optional[float]=None) -> List[ExternalMatch]:
    if not html:
        return []
    now_ts = time.time() if now is None else float(now)
    with _LP_HTML_CACHE_LOCK:
        hit = _LP_HTML_CACHE.get(html)
        if hit is not None:
            _LP_HTML_CACHE.move_to_end(html)
    if hit is not None:
        # ExternalMatch, maps and raw are mutable; provider enrichment must
        # never mutate the snapshot later returned to another caller.
        rows = deepcopy(hit)
        for match in rows:
            match.status = _lp_status_for_time(match, now_ts)
        return rows
    parts = html.split('<div class="match-info"'); out: List[ExternalMatch] = []
    for p in parts:
        if 'match-info-header' not in p: continue
        t1, t2 = _opponent_names(p)
        if not t1 and (not t2) or (t1.upper() == 'TBD' and t2.upper() == 'TBD'): continue
        s1 = s2 = None; upper = _LP_UPPER_RE.search(p)
        if upper:
            scores = _LP_SCORE_RE.findall(upper.group(1))
            if len(scores) >= 2: s1, s2 = (int(scores[0]), int(scores[1]))
        lower = _LP_LOWER_RE.search(p); lower_t = lower.group(1).strip() if lower else ''; mbo = _LP_BO_RE.search(lower_t)
        bo = int(mbo.group(1)) if mbo else None; ts_m = _LP_TS_RE.search(p); ts_v = int(ts_m.group(1)) if ts_m else None; fin_m = _LP_FIN_RE.search(p)
        finished = bool(fin_m and fin_m.group(1) == 'finished'); tname = _LP_TNAME_RE.search(p)
        if tname: event = tname.group(1).strip()
        else:
            tour = _LP_TOUR_RE.search(p); event = (tour.group(1) if tour else '').replace('_', ' ')
        href = _LP_HREF1_RE.search(p) or _LP_HREF2_RE.search(p)
        event_page = urllib.parse.unquote(href.group(1)).removeprefix('/counterstrike/').strip('/') if href else ''
        logo1, logo2 = _opponent_logos(p); ev_logo = _event_logo(p)
        mid = hashlib.sha1(f"{t1}|{t2}|{ts_v or ''}|{event}".encode('utf-8', errors='replace')).hexdigest()[:16]
        match = ExternalMatch(source='liquipedia', match_id=mid, team1=t1, team2=t2, team1_score=s1, team2_score=s2, best_of=bo, event=event, start_ts=float(ts_v) if ts_v is not None else None, event_page=event_page, raw={'timestamp': ts_v, 'finished': finished, 'lower': lower_t, 'logo1': logo1, 'logo2': logo2, 'event_logo': ev_logo})
        match.status = _lp_status_for_time(match, now_ts)
        out.append(match)
    snapshot = deepcopy(out)
    with _LP_HTML_CACHE_LOCK:
        _LP_HTML_CACHE[html] = snapshot
        _LP_HTML_CACHE.move_to_end(html)
        while len(_LP_HTML_CACHE) > _LP_HTML_CACHE_MAX_ITEMS:
            _LP_HTML_CACHE.popitem(last=False)
    return out
def apply_wikitext_detail(m: ExternalMatch, wikitext_matches: List[Dict[str, Any]]) -> bool:
    wm = lp_detail.wikitext_matches_for(wikitext_matches, ts=m.start_ts, team_names=(m.team1, m.team2), names_match=lambda key, name: teams_match(key, name))
    if wm is None: return False
    if wm.get('veto') and isinstance(m.raw, dict): m.raw['veto'] = list(wm['veto'])
    summ = lp_detail.summarize_maps(wm['maps'])
    prev1, prev2 = m.team1_score, m.team2_score
    prev_total = (prev1 + prev2) if (prev1 is not None and prev2 is not None) else -1
    o1, o2 = wm.get('opp_score') or (None, None)
    opp_total = (o1 + o2) if (o1 is not None and o2 is not None) else -1
    s1, s2 = summ['s1'], summ['s2']
    map_total = s1 + s2
    wm_fin = bool(wm.get('finished'))
    already_final = (m.status == 'completed') or is_series_finished(best_of=m.best_of, team1_score=prev1, team2_score=prev2, status=m.status)
    # Never let an older/unfinished wikitext snapshot downgrade an already-completed series.
    if already_final and (not wm_fin) and (max(opp_total, map_total) < prev_total or prev_total > 0 and map_total < prev_total):
        m.status = 'completed'
        return True
    if opp_total >= 0 and (wm_fin or map_total < opp_total) and opp_total >= prev_total:
        m.team1_score, m.team2_score = (o1, o2)
    elif map_total > 0 and map_total >= prev_total:
        m.team1_score, m.team2_score = (s1, s2)
    elif prev_total < 0 and opp_total >= 0:
        m.team1_score, m.team2_score = (o1, o2)
    m.maps = [dict(x) for x in summ['maps']]; cur = summ['current']
    if cur and not already_final:
        m.current_map = cur['name']; m.map_score1, m.map_score2 = (cur['s1'], cur['s2']); m.current_half = str(cur.get('half') or '')
    else:
        m.current_map = ''; m.current_half = ''; m.map_score1 = m.map_score2 = None
    if not m.best_of and len(wm['maps']) in (1, 3, 5, 7): m.best_of = len(wm['maps'])
    m.detail = True
    if wm_fin or is_series_finished(best_of=m.best_of, team1_score=m.team1_score, team2_score=m.team2_score): m.status = 'completed'
    return True
def next_in_schedule(rows: Sequence[ExternalMatch], m: ExternalMatch) -> Optional[ExternalMatch]:
    if m.start_ts is None: return None
    page = (m.event_page or '').strip(); best: Optional[ExternalMatch] = None
    for r in rows:
        if r.match_id == m.match_id or r.start_ts is None or r.start_ts <= m.start_ts: continue
        if r.status not in ('upcoming', 'live'): continue
        if page:
            if (r.event_page or '').strip() != page: continue
        elif (r.event or '').split(' - ')[0] != (m.event or '').split(' - ')[0]: continue
        if (r.team1 or '').upper() == 'TBD' and (r.team2 or '').upper() == 'TBD': continue
        if not (r.team1 and r.team2): continue
        if best is None or r.start_ts < best.start_ts: best = r
    return best
_FIVEE_MAP_ALIASES = {'dust2': 'Dust2', 'dustii': 'Dust2', 'dust_2': 'Dust2', 'mirage': 'Mirage', 'inferno': 'Inferno', 'nuke': 'Nuke', 'ancient': 'Ancient', 'anubis': 'Anubis', 'vertigo': 'Vertigo', 'overpass': 'Overpass', 'train': 'Train', 'cache': 'Cache', 'cobblestone': 'Cobblestone', 'tuscan': 'Tuscan'}
def _fivee_map_name(name: str) -> str:
    s = (name or '').strip()
    if s.lower().startswith('de_'): s = s[3:]
    key = s.lower().replace(' ', '').replace('-', '').replace('_', '')
    if key in _FIVEE_MAP_ALIASES: return _FIVEE_MAP_ALIASES[key]
    return s
def _fivee_status(raw: Any) -> str:
    try:
        code = int(raw)
    except Exception:
        text = str(raw or '').strip().lower()
        if text in ('live', 'ongoing', '1'): return 'live'
        if text in ('completed', 'finished', '2'): return 'completed'
        return 'upcoming'
    if code == 1: return 'live'
    if code == 2: return 'completed'
    return 'upcoming'
def _fivee_map_state(raw: Any) -> str:
    try:
        code = int(raw)
    except Exception: return 'pending'
    if code == 1: return 'live'
    if code == 2: return 'done'
    return 'pending'
def _fivee_team_name(info: Any) -> str:
    if isinstance(info, dict): return str(info.get('disp_name') or info.get('name') or '').strip()
    return str(info or '').strip()
def _fivee_score(*vals: Any) -> Optional[int]:
    for v in vals:
        n = _as_int(v)
        if n is not None: return n
    return None
def parse_fiveeplay_session_list(payload: Any) -> List[ExternalMatch]:
    if not isinstance(payload, dict): return []
    err = payload.get('errcode')
    if payload.get('success') is False or (err is not None and _as_int(err) not in (None, 0)): return []
    data = payload.get('data') if isinstance(payload.get('data'), dict) else {}; rows = data.get('matches') if isinstance(data, dict) else None
    if not isinstance(rows, list):
        if isinstance(payload.get('matches'), list): rows = payload['matches']
        else: return []
    out: List[ExternalMatch] = []
    for row in rows:
        m = _fivee_row_to_match(row)
        if m is not None: out.append(m)
    return out
def _fivee_row_to_match(row: Any) -> Optional[ExternalMatch]:
    if not isinstance(row, dict): return None
    info = row.get('mc_info') if isinstance(row.get('mc_info'), dict) else {}; state = row.get('state') if isinstance(row.get('state'), dict) else {}
    tour = row.get('tt_info') if isinstance(row.get('tt_info'), dict) else {}; mid = str(info.get('id') or row.get('id') or '').strip()
    if not mid: return None
    t1info = info.get('t1_info') if isinstance(info.get('t1_info'), dict) else {}
    t2info = info.get('t2_info') if isinstance(info.get('t2_info'), dict) else {}; t1 = _fivee_team_name(t1info); t2 = _fivee_team_name(t2info)
    if t1.upper() == 'TBD' and t2.upper() == 'TBD': return None
    if not t1 and (not t2): return None
    status = _fivee_status(state.get('status')); maps: List[Dict[str, Any]] = []; bout_results: List[str] = []; current_map = ''; ms1 = ms2 = None
    bouts = state.get('bout_states') if isinstance(state.get('bout_states'), list) else []
    for bout in bouts:
        if not isinstance(bout, dict): continue
        st = _fivee_map_state(bout.get('status')); name = _fivee_map_name(str(bout.get('map_name') or ''))
        s1 = _fivee_score(bout.get('t1_score'), bout.get('t1_quick_score')); s2 = _fivee_score(bout.get('t2_score'), bout.get('t2_quick_score'))
        maps.append({'name': name, 's1': s1, 's2': s2, 'state': st, 'winner': None}); bout_results.append(str(bout.get('result') or '').strip().lower())
        if st == 'live':
            current_map = name; ms1, ms2 = (s1, s2)
    s1 = _fivee_score(state.get('t1_score')); s2 = _fivee_score(state.get('t2_score'))
    bo = _as_int(info.get('format') or info.get('best_of') or row.get('format'))
    if bo == 1:
        if not maps and status != 'upcoming' and (s1 is not None) and (s2 is not None) and (s1 or s2):
            map_state = 'done' if status == 'completed' else 'live'
            maps.append({'name': current_map, 's1': s1, 's2': s2, 'state': map_state, 'winner': None})
            if map_state == 'live': ms1, ms2 = (s1, s2)
        w1 = w2 = 0
        for idx, mp in enumerate(maps):
            if mp.get('state') != 'done': continue
            result = bout_results[idx] if idx < len(bout_results) else ''; a, b = (mp.get('s1'), mp.get('s2'))
            if result in ('t1', '1'): w1 += 1
            elif result in ('t2', '2'): w2 += 1
            elif a is not None and b is not None:
                if a > b: w1 += 1
                elif b > a: w2 += 1
        if status == 'upcoming' and (not maps) and (s1 == 0) and (s2 == 0): s1 = s2 = None
        else: s1, s2 = (w1, w2)
    elif status == 'upcoming' and (not maps):
        if s1 == 0 and s2 == 0: s1 = s2 = None
    start_ts = None; ts = _as_int(info.get('plan_ts') or row.get('plan_ts'))
    if ts is not None and ts > 0:
        start_ts = float(ts)
        if start_ts > 1000000000000.0: start_ts = start_ts / 1000.0
    event = str(tour.get('disp_name') or tour.get('name') or info.get('tt_stage_desc') or '').strip(); logo1 = str(t1info.get('logo') or '')
    logo2 = str(t2info.get('logo') or ''); ev_logo = str(tour.get('logo') or ''); has_maps = any((x.get('state') in ('live', 'done') for x in maps))
    return ExternalMatch(source='fiveeplay', match_id=mid, team1=t1, team2=t2, team1_score=s1, team2_score=s2, map_score1=ms1, map_score2=ms2, best_of=bo, status=status, event=event, current_map=current_map, maps=maps, start_ts=start_ts, detail=has_maps, raw={'logo1': logo1, 'logo2': logo2, 'event_logo': ev_logo, 'plan_ts': ts})
class FixtureProvider(BaseScoreProvider):
    name = 'fixture'
    capabilities = frozenset({'fixtures', 'final_series', 'winner', 'streams', 'roster', 'map_scores', 'live_rounds', 'player_stats'})
    def __init__(self, matches: Optional[List[ExternalMatch]]=None) -> None: self._matches = list(matches or [])
    def ready(self) -> Tuple[bool, str]: return (True, 'fixture')
    def list_live(self) -> List[ExternalMatch]: return [m for m in self._matches if m.status == 'live']
    def get_match(self, match_id: str) -> Optional[ExternalMatch]:
        for m in self._matches:
            if m.match_id == match_id: return m
        return None
    def list_recent(self, limit: int=20) -> List[ExternalMatch]: return [m for m in self._matches if m.status == 'completed'][:limit]
    def list_schedule(self) -> List[ExternalMatch]: return list(self._matches)
    def list_upcoming(self, within_sec: float=3 * 3600) -> List[ExternalMatch]:
        now = time.time(); out: List[ExternalMatch] = []
        for m in self._matches:
            if m.status != 'upcoming': continue
            if (m.team1 or '').upper() == 'TBD' or (m.team2 or '').upper() == 'TBD': continue
            if m.start_ts is not None and m.start_ts <= now + within_sec: out.append(m)
        return out
    def upsert(self, m: ExternalMatch) -> None: self._matches = [x for x in self._matches if x.match_id != m.match_id] + [m]

class ScoreService:
    """Installation-scoped provider facade. A shallow copy shares provider/cache."""
    def __init__(self, provider: Optional[BaseScoreProvider]=None, *, quota_path: Path | None = None) -> None:
        self.provider = provider or BaseScoreProvider()
        self._quota_path = Path(quota_path) if quota_path is not None else None
        self._quota = getattr(provider, '_quota', None)
        self.backup: Optional[BaseScoreProvider] = None   # legacy API: always None
        self.on_rows: Optional[Callable[[List[ExternalMatch]], None]] = None
        self.last_error = ''; self.last_bind_note = ''
        self.last_poll_ts = 0.0; self.bound: Optional[ExternalMatch] = None
        self.cache_live: List[ExternalMatch] = []; self.cache_live_ts = 0.0
        self.updated_ts = 0.0; self._using_backup = False; self._rows: List[ExternalMatch] = []
        self._sig = None
        self._configure_lock = threading.RLock()

    @property
    def last_matches(self) -> List[ExternalMatch]:
        peek = getattr(self.provider, 'cached_matches', None)
        return peek() if callable(peek) else deepcopy(self._rows)

    @last_matches.setter
    def last_matches(self, value: List[ExternalMatch]) -> None:
        self._rows = deepcopy(list(value or []))

    @property
    def capabilities(self) -> frozenset[str]:
        return frozenset(getattr(self.provider, 'capabilities', ()))

    def _switch(self, sig: Tuple[Any, ...], build: Callable[[], BaseScoreProvider]) -> None:
        with self._configure_lock:
            if self._sig == sig: return
            self.provider = build()
            self._sig = sig
            self.backup = None; self._using_backup = False
            self.bound = None; self._rows = []; self.cache_live = []
            self.updated_ts = 0.0; self.cache_live_ts = 0.0; self.last_poll_ts = 0.0
            self.last_error = ''; self.last_bind_note = ''

    def configure_disabled(self) -> None:
        self._switch(('disabled',), BaseScoreProvider)

    def configure_cito(self, api_key: str='', **_legacy: Any) -> None:
        self.configure_disabled()

    def configure_liquipedia(self, *, timeout: float=15.0, poll_sec: float=60.0, **_legacy: Any) -> None:
        try:
            from .score_provider_liquipedia import LiquipediaProvider
        except ImportError:
            from score_provider_liquipedia import LiquipediaProvider
        sig = ('liquipedia', max(35.0, float(poll_sec)))
        self._switch(sig, lambda: LiquipediaProvider(timeout=timeout, poll_sec=poll_sec))

    def configure_auto(self, *, pandascore_api_key: str='', timeout: float=12.0, poll_sec: float=60.0, **_legacy: Any) -> None:
        if (pandascore_api_key or '').strip():
            self.configure_pandascore(pandascore_api_key, timeout=timeout)
        else:
            self.configure_liquipedia(timeout=max(15.0, float(timeout)), poll_sec=poll_sec)

    def configure_pandascore(self, api_key: str='', *, timeout: float=12.0) -> None:
        key = (api_key or '').strip()
        if not key:
            self.configure_disabled()
            return
        try:
            from .score_provider_panda import PandaScoreProvider, InstallationQuota
        except ImportError:
            from score_provider_panda import PandaScoreProvider, InstallationQuota
        sig = ('pandascore', hashlib.sha256(key.encode('utf-8')).hexdigest())
        with self._configure_lock:
            if self._quota is None: self._quota = InstallationQuota(self._quota_path)
            self._switch(sig, lambda: PandaScoreProvider(key, timeout=timeout, quota=self._quota))

    def configure_provider(self, name: str, *, pandascore_api_key: str='', timeout: float=12.0, poll_sec: float=60.0, **_legacy: Any) -> None:
        n = (name or 'auto').strip().lower()
        if n == 'auto':
            self.configure_auto(pandascore_api_key=pandascore_api_key, timeout=timeout, poll_sec=poll_sec)
        elif n == 'liquipedia':
            self.configure_liquipedia(timeout=max(15.0, float(timeout)), poll_sec=poll_sec)
        elif n == 'pandascore':
            self.configure_pandascore(pandascore_api_key, timeout=timeout)
        elif n == 'fixture' and isinstance(self.provider, FixtureProvider):
            return
        else:
            self.configure_disabled()

    def configure_fixture(self, matches: List[ExternalMatch]) -> None:
        self._switch(('fixture', id(matches)), lambda: FixtureProvider(matches))
        self._rows = deepcopy(matches)

    def status_text(self) -> str:
        ok, reason = self.provider.ready()
        lines = [f"比分源：{self.provider.name}（{('已配置' if ok else '未配置')}）", reason]
        if self.bound: lines.append(f'当前：{self.bound.short_text()}')
        if self.last_error: lines.append(f'最近错误：{self.last_error}')
        return '\n'.join(line for line in lines if line)

    def _remember(self, rows: List[ExternalMatch]) -> List[ExternalMatch]:
        self._rows = deepcopy(rows)
        self.updated_ts = float(getattr(self.provider, 'updated_ts', 0.0) or 0.0)
        if isinstance(self.provider, FixtureProvider):
            self.updated_ts = time.time()
        self.cache_live = [m for m in self._rows if m.status == 'live' and not m.stale]
        self.cache_live_ts = self.updated_ts
        if self.on_rows is not None:
            try:
                self.on_rows(deepcopy(rows))
            except Exception:
                pass
        return deepcopy(rows)

    def list_schedule(self) -> List[ExternalMatch]:
        fn = getattr(self.provider, 'list_schedule', None)
        try:
            rows = list(fn() if callable(fn) else self.provider.list_live())
        except ScoreProviderError as exc:
            self.last_error = str(exc)
            if self._rows:
                stale = deepcopy(self._rows)
                for m in stale:
                    m.stale = True
                return self._remember(stale)
            raise
        self.last_error = str(getattr(self.provider, 'last_error', '') or '')
        return self._remember(rows)

    async def list_matches(self) -> List[ExternalMatch]:
        import asyncio
        return await asyncio.to_thread(self.list_schedule)

    def list_upcoming(self, within_sec: float=3 * 3600) -> List[ExternalMatch]:
        try:
            rows = self.list_schedule()
        except ScoreProviderError:
            return []
        now = time.time()
        return [m for m in rows if m.status == 'upcoming' and not m.stale and m.start_ts is not None
                and now <= m.start_ts <= now + within_sec and
                all((team or '').upper() not in ('', 'TBD') for team in (m.team1, m.team2))]

    def refresh_live(self, *, ttl: Optional[float]=None) -> List[ExternalMatch]:
        # Provider itself owns TTL and single-flight lock; force_refresh never bypasses budget.
        return [m for m in self.list_schedule() if m.status == 'live' and not m.stale]

    def get_match(self, match_id: str) -> Optional[ExternalMatch]:
        mid = (match_id or '').strip()
        if not mid: return None
        try:
            rows = self.list_schedule()
        except ScoreProviderError:
            return None
        # Never substitute another same-team fixture when a tracked match is absent.
        return next((m for m in rows if m.match_id == mid), None)

    def ensure_detail(self, match_id: str) -> Optional[ExternalMatch]:
        match = self.get_match(match_id)
        if match is None:
            return None
        enrich = getattr(self.provider, 'enrich_match', None)
        if callable(enrich) and not getattr(match, 'detail', False):
            try:
                match = enrich(match) or match
            except Exception:
                pass
            if self.bound and self.bound.match_id == match.match_id:
                self.bound = match
        return match

    def bind_from_pin(self, pin_text: str, *, event_hint: str='', force_refresh: bool=False) -> Tuple[Optional[ExternalMatch], str]:
        try:
            rows = [m for m in self.list_schedule() if not m.stale]
        except ScoreProviderError as exc:
            self.last_bind_note = str(exc)
            return None, self.last_bind_note
        # Binding a new pin prefers actual running fixtures. Never infer a completed match
        # from a same-team result; exact historical retrieval remains available separately.
        for state in ('live', 'upcoming'):
            group = [m for m in rows if m.status == state]
            match, note = find_best_match(pin_text, group, event_hint=event_hint)
            if match is not None:
                self.last_bind_note = f'{note}（{("进行中" if state=="live" else "未开赛")}）'
                self.bound = match
                return match, self.last_bind_note
            if '多场' in note:
                self.last_bind_note = note
                return None, note
        self.last_bind_note = '未找到唯一的新赛程；可稍后重试或手动选择'
        return None, self.last_bind_note

    def poll_bound(self, match_id: str) -> Optional[ExternalMatch]:
        self.last_poll_ts = time.time()
        match = self.get_match(match_id)
        # Evicted / missing / stale records must not falsely settle an active prediction.
        if match is None or match.stale:
            return None
        self.bound = match
        return match

    def clear_bound(self) -> None:
        self.bound = None; self.last_bind_note = ''
