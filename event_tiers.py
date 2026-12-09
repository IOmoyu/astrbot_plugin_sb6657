from __future__ import annotations
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
try:
    from .external_score import normalize_team
    from .team_aliases import key_of, resolve_alias
except ImportError:
    from external_score import normalize_team
    from team_aliases import key_of, resolve_alias
DATA_PATH = Path(__file__).resolve().parent / 'selection_data.json'; TIER_RANK = {'S+': 4, 'S': 3, 'A+': 2, 'A': 1, 'below': 0, 'unknown': -1}
FEATURED_MIN_RANK = TIER_RANK['S']; _LEVEL_TO_TIER = {'s+': 'S+', 's': 'S', 'a+': 'A+', 'a': 'A', 'b': 'below', 'b+': 'below', 'c': 'below', 'd': 'below'}
@dataclass(frozen=True)
class EventProfile:
    key: str = ''; label: str = ''; tier: str = 'unknown'; rank: int = TIER_RANK['unknown']; priority: int = 0; source: str = 'none'; alias: str = ''
    edition: str = ''
    @property
    def known(self) -> bool:
        return bool(self.key) and self.rank > TIER_RANK['unknown']
    @property
    def featured(self) -> bool:
        return self.rank >= FEATURED_MIN_RANK
    def to_pin(self) -> Dict[str, Any]: return {'event_key': self.key, 'event_label': self.label, 'event_tier': self.tier, 'event_priority': self.priority, 'event_edition': self.edition}
@dataclass(frozen=True)
class TeamBand:
    team: str; strength: int = 0; popularity: int = 0
    @property
    def known(self) -> bool:
        return bool(self.team) and (self.strength > 0 or self.popularity > 0)
UNKNOWN_EVENT = EventProfile()
def tier_rank(tier: str) -> int: return TIER_RANK.get((tier or '').strip(), TIER_RANK['unknown'])
def normalize_tier(value: Any) -> str: return _LEVEL_TO_TIER.get(str(value or '').strip().lower(), 'unknown')
def _norm(text: Any) -> str:
    s = str(text or '').lower().replace('_', ' ').replace('/', ' ').replace('-', ' '); s = re.sub('[^0-9a-z\\u2e80-\\u9fff+]+', ' ', s)
    return re.sub('\\s+', ' ', s).strip()
def _has_cjk(text: str) -> bool: return any(('⺀' <= ch <= '鿿' for ch in text or ''))
def _alias_present(alias: str, hay: str) -> bool:
    a = _norm(alias)
    if len(a) < 2 or not hay: return False
    if _has_cjk(a): return a in hay
    return re.search('(?<![a-z0-9])' + re.escape(a) + '(?![a-z0-9])', hay) is not None
def _alias_ordered_tokens(alias: str, hay: str) -> bool:
    wanted = [t for t in _norm(alias).split() if t]
    if len(wanted) < 2: return False
    remaining = iter([t for t in _norm(hay).split() if t])
    return all((any((token == want for token in remaining)) for want in wanted))
_SUBORDINATE_MARKERS = ('qualifier', 'qualifiers', 'qualification', 'qualifications', 'closed qualifier', 'open qualifier', 'academy', 'challenger', 'challengers', 'showdown', 'rising', 'contenders', '预选赛', '资格赛', '海选赛', '选拔赛', '学院', '青训', '挑战者', '新星赛', '新星', '崛起')
def is_subordinate_event(text: str) -> bool:
    hay = _norm(text)
    return any((_alias_present(marker, hay) for marker in _SUBORDINATE_MARKERS))
_SEASON_ALIASES = (('fall', 'fall'), ('autumn', 'fall'), ('spring', 'spring'), ('summer', 'summer'), ('winter', 'winter'), ('秋季', 'fall'), ('春季', 'spring'), ('夏季', 'summer'), ('冬季', 'winter'))
_LOCATION_ALIASES = {'copenhagen': 'copenhagen', '哥本哈根': 'copenhagen', 'dallas': 'dallas', '达拉斯': 'dallas', 'cologne': 'cologne', '科隆': 'cologne', 'katowice': 'katowice', '卡托维兹': 'katowice', 'krakow': 'krakow', 'kraków': 'krakow', '克拉科夫': 'krakow', 'rio': 'rio', '里约': 'rio', 'sydney': 'sydney', '悉尼': 'sydney', 'chengdu': 'chengdu', '成都': 'chengdu', 'shanghai': 'shanghai', '上海': 'shanghai', 'beijing': 'beijing', '北京': 'beijing', 'singapore': 'singapore', '新加坡': 'singapore', 'hong kong': 'hong-kong', '香港': 'hong-kong', 'budapest': 'budapest', '布达佩斯': 'budapest', 'austin': 'austin', '奥斯汀': 'austin', 'paris': 'paris', '巴黎': 'paris', 'stockholm': 'stockholm', '斯德哥尔摩': 'stockholm', 'atlanta': 'atlanta', '亚特兰大': 'atlanta', 'antwerp': 'antwerp', '安特卫普': 'antwerp', 'malta': 'malta', '马耳他': 'malta', 'lisbon': 'lisbon', '里斯本': 'lisbon', 'london': 'london', '伦敦': 'london', 'bucharest': 'bucharest', '布加勒斯特': 'bucharest', 'belgrade': 'belgrade', '贝尔格莱德': 'belgrade', 'warsaw': 'warsaw', '华沙': 'warsaw', 'dubai': 'dubai', '迪拜': 'dubai', 'malmo': 'malmo', 'malmö': 'malmo', '马尔默': 'malmo', 'melbourne': 'melbourne', '墨尔本': 'melbourne', 'toronto': 'toronto', '多伦多': 'toronto', 'riyadh': 'riyadh', '利雅得': 'riyadh', 'astana': 'astana', '阿斯塔纳': 'astana', 'espoo': 'espoo', '埃斯波': 'espoo'}
def _edition_parts(hay: str) -> Dict[str, str]:
    parts: Dict[str, str] = {}; year = re.search('(?<![0-9])(20[0-9]{2})(?![0-9])', hay or '')
    if year: parts['year'] = year.group(1)
    season_no = re.search('(?<![a-z0-9])season\\s*([0-9]{1,3})(?![0-9])', hay or '')
    if not season_no: season_no = re.search('第\\s*([0-9]{1,3})\\s*赛季', hay or '')
    if season_no: parts['season_no'] = str(int(season_no.group(1)))
    for word, canon in _SEASON_ALIASES:
        if _alias_present(word, hay):
            parts['season'] = canon
            break
    for word, canon in _LOCATION_ALIASES.items():
        if _alias_present(word, hay):
            parts['location'] = canon
            break
    return parts
def edition_for_text(*texts: str) -> str:
    hay = ' '.join((_norm(t) for t in texts if str(t or '').strip())); parts = _edition_parts(hay)
    return ';'.join((f'{k}={parts[k]}' for k in sorted(parts)))
def _edition_dict(token: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for part in str(token or '').split(';'):
        key, sep, value = part.partition('=')
        if sep and key and value: out[key.strip()] = value.strip()
    return out
def editions_compatible(a: str, b: str) -> bool:
    pa, pb = (_edition_dict(a), _edition_dict(b)); shared = set(pa) & set(pb)
    if not shared: return False
    return all((pa[key] == pb[key] for key in shared))
@lru_cache(maxsize=4)
def _load_cached(path: str, _mtime_ns: int) -> Dict[str, Any]:
    try:
        obj = json.loads(Path(path).read_text(encoding='utf-8'))
        return obj if isinstance(obj, dict) else {}
    except Exception: return {}
def _load() -> Dict[str, Any]:
    try:
        stamp = DATA_PATH.stat().st_mtime_ns
    except Exception: stamp = 0
    return _load_cached(str(DATA_PATH), stamp)
def _rules() -> List[Dict[str, Any]]:
    out = []
    for raw in _load().get('event_tiers') or []:
        if not isinstance(raw, dict): continue
        tier = str(raw.get('tier') or 'unknown').strip()
        if tier not in TIER_RANK: tier = 'unknown'
        aliases = [str(a) for a in raw.get('aliases') or [] if str(a).strip()]
        if not aliases: continue
        out.append({'id': str(raw.get('id') or '').strip(), 'tier': tier, 'rank': TIER_RANK[tier], 'priority': int(raw.get('priority') or 0), 'aliases': aliases})
    return out
def lookup_event(*texts: str) -> EventProfile:
    hay = ' '.join((_norm(t) for t in texts if str(t or '').strip()))
    if not hay: return UNKNOWN_EVENT
    subordinate = is_subordinate_event(hay); best: Optional[Tuple[Tuple[int, int, int], Dict[str, Any], str]] = None
    for rule in _rules():
        for alias in rule['aliases']:
            if not _alias_present(alias, hay):
                if not (subordinate and is_subordinate_event(alias) and _alias_ordered_tokens(alias, hay)): continue
            if subordinate and (not is_subordinate_event(alias)): continue
            key = (rule['rank'], len(_norm(alias)), rule['priority']); cand = (key, rule, alias)
            if best is None or cand[0] > best[0]: best = cand
    if best is None: return UNKNOWN_EVENT
    _key, rule, alias = best
    return EventProfile(key=rule['id'], label=rule['id'], tier=rule['tier'], rank=rule['rank'], priority=rule['priority'], source='selection_data', alias=alias, edition=edition_for_text(hay))
def profile_from_sb(name: str, level: Any='') -> EventProfile:
    hit = lookup_event(name)
    if hit.known: return hit
    if is_subordinate_event(str(name or '')): return UNKNOWN_EVENT
    tier = normalize_tier(level)
    if tier == 'unknown' or not str(name or '').strip(): return UNKNOWN_EVENT
    key = 'sbname:' + re.sub('\\s+', ' ', _norm(name))
    return EventProfile(key=key, label=str(name).strip(), tier=tier, rank=TIER_RANK[tier], priority=40 if tier_rank(tier) >= FEATURED_MIN_RANK else 10, source='sb6657_calendar', alias=str(name).strip(), edition=edition_for_text(str(name)))
def _team_keys(name: str) -> Iterable[str]:
    raw = str(name or '').strip(); seen = set()
    for value in (raw, normalize_team(raw), resolve_alias(raw) or ''):
        value = str(value or '').strip()
        if not value: continue
        for key in (normalize_team(value), key_of(value)):
            if key and key not in seen:
                seen.add(key)
                yield key
@lru_cache(maxsize=2)
def _team_index_cached(_stamp: Tuple[int, str]) -> Dict[str, TeamBand]:
    index: Dict[str, TeamBand] = {}
    for raw in _load().get('team_bands') or []:
        if not isinstance(raw, dict): continue
        team = str(raw.get('team') or '').strip()
        if not team: continue
        try:
            strength = max(0, min(5, int(raw.get('strength') or 0))); popularity = max(0, min(5, int(raw.get('popularity') or 0)))
        except Exception: continue
        band = TeamBand(team=team, strength=strength, popularity=popularity)
        for name in [team, *(raw.get('aliases') or [])]:
            for key in _team_keys(str(name)): index.setdefault(key, band)
    return index
def _team_index() -> Dict[str, TeamBand]:
    try:
        stamp = DATA_PATH.stat().st_mtime_ns
    except Exception: stamp = 0
    return _team_index_cached((stamp, str(DATA_PATH)))
def team_band(name: str) -> Optional[TeamBand]:
    for key in _team_keys(name):
        hit = _team_index().get(key)
        if hit is not None: return hit
    return None
