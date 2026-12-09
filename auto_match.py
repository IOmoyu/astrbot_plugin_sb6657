from __future__ import annotations
import difflib
import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple
try:
    from .event_tiers import EventProfile, UNKNOWN_EVENT, edition_for_text, editions_compatible, is_subordinate_event, lookup_event, profile_from_sb, team_band
    from .external_score import ExternalMatch, normalize_team, parse_teams_from_text, short_team, teams_match
    from .team_aliases import cjk_aliases_for, key_of, resolve_alias
except ImportError:
    from event_tiers import EventProfile, UNKNOWN_EVENT, edition_for_text, editions_compatible, is_subordinate_event, lookup_event, profile_from_sb, team_band
    from external_score import ExternalMatch, normalize_team, parse_teams_from_text, short_team, teams_match
    from team_aliases import cjk_aliases_for, key_of, resolve_alias
_EVENT_CN = {'巅峰赛': 'rivals', '秋季': 'fall', '春季': 'spring', '夏季': 'summer', '冬季': 'winter', '大师赛': 'masters', '香港': 'hong kong', '北京': 'beijing', '上海': 'shanghai', '新加坡': 'singapore', '科隆': 'cologne', '斯德哥尔摩': 'stockholm', '里约': 'rio', '巴黎': 'paris', '奥斯汀': 'austin', '达拉斯': 'dallas', '哥本哈根': 'copenhagen', '布达佩斯': 'budapest', '雅典': 'athens', '阿斯塔纳': 'astana', '精英联赛': 'pro league'}
_STOP = {'the', 'of', 'and', 'group', 'stage', 'playoffs', 'cs2', 'season'}
def vs_text(m: ExternalMatch) -> str: return f'{short_team(m.team1)} vs {short_team(m.team2)}'
def event_tokens(text: str) -> set:
    t = (text or '').lower()
    for cn, en in _EVENT_CN.items(): t = t.replace(cn, f' {en} ')
    t = t.replace('/', ' ').replace('#', ' ').replace('-', ' ')
    return {w for w in re.findall('[a-z0-9]+', t) if w not in _STOP}
def event_overlap(lp_event: str, sb_name: str) -> int:
    a, b = (event_tokens(lp_event), event_tokens(sb_name))
    return len(a & b)
def _parse_ymd(s: Any) -> Optional[date]:
    raw = str(s or '').strip()[:10]
    try:
        y, m, d = map(int, raw.split('-'))
        return date(y, m, d)
    except Exception: return None
def ongoing_tournaments(sb_matches: Sequence[Dict[str, Any]], today: date) -> List[Dict[str, Any]]:
    out = []
    for m in sb_matches or []:
        if not isinstance(m, dict): continue
        start = _parse_ymd(m.get('startTime')); end = _parse_ymd(m.get('endTime')) or start
        if start and end and (start <= today <= end): out.append(m)
    return out
def sb_tournament_for(m: ExternalMatch, sb_matches: Sequence[Dict[str, Any]], today: date) -> Optional[Dict[str, Any]]:
    best: Optional[Dict[str, Any]] = None; best_n = 2; tie = False; match_edition = edition_for_text(m.event or '', m.event_page or '')
    for t in ongoing_tournaments(sb_matches, today):
        cal_edition = edition_for_text(str(t.get('matchesName') or ''))
        if match_edition and cal_edition and (not editions_compatible(match_edition, cal_edition)): continue
        n = event_overlap(m.event_page or m.event, str(t.get('matchesName') or ''))
        if n > best_n: best, best_n, tie = (t, n, False)
        elif n == best_n and best is not None: tie = True
    return None if tie else best
def _in_title(variants: Sequence[str], title: str) -> bool:
    low = title.lower()
    for v in variants:
        v = v.strip().lower()
        if len(v) < 2: continue
        if re.search('[\\u4e00-\\u9fff]', v):
            if v in low: return True
        elif re.search('(?<![a-z0-9])' + re.escape(v) + '(?![a-z0-9])', low): return True
    return False
def title_team_hits(m: ExternalMatch, titles: Sequence[str]) -> int:
    hits = 0
    for team in (m.team1, m.team2):
        variants = {team, short_team(team), normalize_team(team)}; variants.update(cjk_aliases_for(team))
        if any((_in_title(list(variants), t) for t in titles if t)): hits += 1
    return hits
def _named_sides(m: ExternalMatch) -> bool: return (m.team1 or '').strip().upper() not in ('', 'TBD') and (m.team2 or '').strip().upper() not in ('', 'TBD')
@dataclass(frozen=True)
class Candidate:
    match: ExternalMatch; event: EventProfile; score: float; title_hits: int = 0; strength: float = 0.0; popularity: float = 0.0; stage: float = 0.0
    sb_matched: bool = False; signals: Tuple[str, ...] = (); missing: Tuple[str, ...] = ()
    @property
    def text(self) -> str:
        return vs_text(self.match)
    def brief(self) -> str: return f'{self.text}@{self.event.tier}:{self.score:.0f}'
def match_event_profile(m: ExternalMatch, sb_matches: Sequence[Dict[str, Any]]=(), today: Optional[date]=None, *, sbt: Optional[Dict[str, Any]]=None) -> EventProfile:
    today = today or date.today(); hit = lookup_event(m.event or '', m.event_page or '')
    if hit.known: return hit
    if is_subordinate_event(' '.join((m.event or '', m.event_page or ''))): return UNKNOWN_EVENT
    if sbt is None: sbt = sb_tournament_for(m, sb_matches, today)
    if sbt is not None:
        cal = profile_from_sb(str(sbt.get('matchesName') or ''), sbt.get('level'))
        if cal.known: return cal
    return UNKNOWN_EVENT
def event_profile_for_text(*texts: str) -> EventProfile: return lookup_event(*texts)
def _stage_value(m: ExternalMatch) -> float:
    raw = (stage_suffix(m.event or '') or m.event or '').lower()
    if not raw: return 0.0
    if re.search('grand\\s*final|总决赛', raw): return 4.0
    if re.search('semi[\\s-]*final|半决赛', raw): return 3.0
    if re.search('quarter[\\s-]*final|四分之一决赛|八强', raw): return 2.5
    if re.search('final|决赛', raw): return 3.5
    if re.search('play[\\s-]*off|elimination|淘汰赛|淘汰阶段', raw): return 2.0
    if re.search('group|swiss|opening|round|小组赛|瑞士轮|首轮', raw): return 1.0
    return 0.0
def _band_values(m: ExternalMatch) -> Tuple[float, float, List[str]]:
    strengths: List[int] = []; pops: List[int] = []; missing: List[str] = []
    for team in (m.team1, m.team2):
        band = team_band(team)
        if band is None or not band.known:
            missing.append(f'team_band:{team}'); strengths.append(1); pops.append(1)
        else:
            strengths.append(band.strength); pops.append(band.popularity)
    return (sum(strengths) / 2.0, sum(pops) / 2.0, missing)
def _candidate(m: ExternalMatch, *, titles: Sequence[str], sb_matches: Sequence[Dict[str, Any]], today: date) -> Candidate:
    sbt = sb_tournament_for(m, sb_matches, today); event = match_event_profile(m, sb_matches, today, sbt=sbt); hits = title_team_hits(m, titles)
    strength, popularity, missing = _band_values(m); stage = _stage_value(m)
    if not event.known: missing.append('event_tier')
    if not sbt: missing.append('calendar')
    if stage <= 0: missing.append('stage')
    signals = ['event_tier'] if event.known else []
    if hits: signals.append('title_teams')
    if sbt: signals.append('calendar')
    if stage > 0: signals.append('stage')
    if not missing or len(missing) < 2: signals.append('team_bands')
    score = float(event.rank) * 1000000.0; score += hits * 20000.0; score += stage * 2000.0; score += strength * 300.0; score += popularity * 80.0
    score += event.priority * 0.5
    if sbt: score += 20.0
    if m.maps: score += 5.0
    return Candidate(match=m, event=event, score=score, title_hits=hits, strength=strength, popularity=popularity, stage=stage, sb_matched=bool(sbt), signals=tuple(signals), missing=tuple(dict.fromkeys(missing)))
def evaluate_live(live: Sequence[ExternalMatch], *, titles: Sequence[str]=(), sb_matches: Sequence[Dict[str, Any]]=(), today: Optional[date]=None, skip_ids: Sequence[str]=(), event_key: str='', event_edition: str='', featured_only: bool=False) -> List[Candidate]:
    today = today or date.today(); out: List[Candidate] = []; skip = set(skip_ids)
    for m in live:
        if m.status != 'live' or m.match_id in skip: continue
        if not _named_sides(m): continue
        cand = _candidate(m, titles=titles, sb_matches=sb_matches, today=today)
        if event_key and cand.event.key != event_key: continue
        if event_edition and (not editions_compatible(cand.event.edition, event_edition)): continue
        if featured_only and (not cand.event.featured): continue
        out.append(cand)
    out.sort(key=lambda c: (-c.score, float(c.match.start_ts or 0), str(c.match.match_id or '')))
    return out
def rank_live(live: Sequence[ExternalMatch], *, titles: Sequence[str]=(), sb_matches: Sequence[Dict[str, Any]]=(), today: Optional[date]=None, skip_ids: Sequence[str]=(), event_key: str='', event_edition: str='', featured_only: bool=False) -> List[ExternalMatch]:
    return [c.match for c in evaluate_live(live, titles=titles, sb_matches=sb_matches, today=today, skip_ids=skip_ids, event_key=event_key, event_edition=event_edition, featured_only=featured_only)]
def evaluate_upcoming(pool: Sequence[ExternalMatch], *, titles: Sequence[str]=(), sb_matches: Sequence[Dict[str, Any]]=(), today: Optional[date]=None, skip_ids: Sequence[str]=(), today_start_ts: Optional[float]=None, today_end_ts: Optional[float]=None, event_key: str='', event_edition: str='', featured_only: bool=False) -> List[Candidate]:
    today = today or date.today(); out: List[Candidate] = []; skip = set(skip_ids)
    for m in pool:
        if m.status != 'upcoming' or m.match_id in skip: continue
        if not _named_sides(m): continue
        ts = m.start_ts
        if ts is None: continue
        if today_start_ts is not None and ts < today_start_ts: continue
        if today_end_ts is not None and ts > today_end_ts: continue
        cand = _candidate(m, titles=titles, sb_matches=sb_matches, today=today)
        if event_key and cand.event.key != event_key: continue
        if event_edition and (not editions_compatible(cand.event.edition, event_edition)): continue
        if featured_only and (not cand.event.featured): continue
        out.append(cand)
    out.sort(key=lambda c: (-c.score, float(c.match.start_ts or 0), str(c.match.match_id or '')))
    return out
def rank_upcoming(pool: Sequence[ExternalMatch], *, titles: Sequence[str]=(), sb_matches: Sequence[Dict[str, Any]]=(), today: Optional[date]=None, skip_ids: Sequence[str]=(), today_start_ts: Optional[float]=None, today_end_ts: Optional[float]=None, event_key: str='', event_edition: str='', featured_only: bool=False) -> List[ExternalMatch]:
    return [c.match for c in evaluate_upcoming(pool, titles=titles, sb_matches=sb_matches, today=today, skip_ids=skip_ids, today_start_ts=today_start_ts, today_end_ts=today_end_ts, event_key=event_key, event_edition=event_edition, featured_only=featured_only)]
def _canon(name: str) -> str:
    n = (name or '').strip()
    return resolve_alias(n) or n
_ACADEMY = {'nxt', 'junior', 'academy', 'youth', 'fe', 'female', 'ii', '2', 'next'}
def _fit(query: str, team: str) -> int:
    a, b = (normalize_team(query), normalize_team(team))
    if not a or not b: return 0
    if a == b: return 3
    extra = set(a.split()) ^ set(b.split())
    if extra & _ACADEMY: return 0
    if re.search('(?<![a-z0-9])' + re.escape(a) + '(?![a-z0-9])', b) or re.search('(?<![a-z0-9])' + re.escape(b) + '(?![a-z0-9])', a): return 2
    return 1 if teams_match(query, team) else 0
def _near(query: str, team: str) -> bool:
    if (set(normalize_team(query).split()) ^ set(normalize_team(team).split())) & _ACADEMY: return False
    qa, qb = (key_of(normalize_team(query)), key_of(normalize_team(team)))
    if len(qa) < 4 or len(qb) < 4: return False
    return difflib.SequenceMatcher(None, qa, qb).ratio() >= 0.8
def find_by_text(arg: str, pool: Sequence[ExternalMatch]) -> List[ExternalMatch]:
    text = (arg or '').strip()
    if not text: return []
    pair = parse_teams_from_text(text)
    if pair: qa, qb = (_canon(pair[0]), _canon(pair[1]))
    else:
        qa, qb = (_canon(text), '')
        if len(qa) < 2: return []
    def score(fit, m: ExternalMatch) -> int:
        if pair:
            s1 = (fit(qa, m.team1), fit(qb, m.team2)); s2 = (fit(qa, m.team2), fit(qb, m.team1)); best = max((s1, s2), key=lambda t: (min(t), sum(t)))
            return sum(best) if min(best) > 0 else 0
        return max(fit(qa, m.team1), fit(qa, m.team2))
    def pick(fit) -> List[ExternalMatch]:
        scored = [(score(fit, m), m) for m in pool]; top = max((s for s, _ in scored), default=0)
        return [m for s, m in scored if s == top] if top > 0 else []
    hits = pick(_fit)
    if hits: return hits
    near = pick(lambda q, t: 1 if _near(q, t) else 0)
    names = {normalize_team(t) for m in near for t in (m.team1, m.team2) if _near(qa, t) or (pair and _near(qb, t))}
    return near if len(names) == 1 or pair else []
def stage_suffix(lp_event: str) -> str:
    parts = re.split('\\s+-\\s+', lp_event or '', maxsplit=1)
    return parts[1].strip() if len(parts) == 2 else ''
