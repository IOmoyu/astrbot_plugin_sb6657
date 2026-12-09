from __future__ import annotations
import gzip
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple
try:
    from .external_score import teams_equal as teams_match
except ImportError: from external_score import teams_equal as teams_match
BO3_API = 'https://api.bo3.gg/api/v1'; MATCH_WINDOW_SEC = 8 * 3600; MIN_GAP_SEC = 1.0; LIST_TTL_SEC = 60.0
def _norm_map(name: str) -> str:
    s = (name or '').strip().lower(); s = re.sub('^de_', '', s); s = re.sub('[^a-z0-9]', '', s)
    return {'dustii': 'dust2'}.get(s, s)
def _parse_iso(ts: str) -> Optional[float]:
    s = (ts or '').strip(); m = re.match('(\\d{4})-(\\d\\d)-(\\d\\d)T(\\d\\d):(\\d\\d):(\\d\\d)', s)
    if not m: return None
    import calendar
    return float(calendar.timegm(tuple((int(x) for x in m.groups())) + (0, 0, 0)))
def _q(params: Dict[str, str]) -> str: return urllib.parse.urlencode(params, safe=',')
class Bo3Stats:
    def __init__(self, *, user_agent: str, timeout: float=12.0, get_json: Optional[Callable[[str], Any]]=None, sleep: Callable[[float], None]=time.sleep, clock: Callable[[], float]=time.time, min_gap: float=MIN_GAP_SEC) -> None:
        self.user_agent = user_agent; self.timeout = timeout; self._fixture_only = get_json is not None; self._get_json = get_json or self._http_json; self._sleep = sleep; self._clock = clock
        self.min_gap = min_gap; self._last = 0.0; self._lock = threading.Lock(); self._list_cache: Tuple[float, List[Dict[str, Any]]] = (0.0, [])
        self._team_list_cache: Tuple[float, List[Dict[str, Any]]] = (0.0, [])
    def _http_json(self, url: str) -> Any:
        # Legacy offline parser retained; remote player stats are not a free-fixtures capability.
        raise RuntimeError('Player statistics source disabled')
    def _get(self, path: str, params: Optional[Dict[str, str]]=None) -> Any:
        if not self._fixture_only: return {}
        url = f'{BO3_API}/{path}' + (f'?{_q(params)}' if params else '')
        with self._lock:
            gap = self.min_gap - (self._clock() - self._last)
            if gap > 0 and self._last: self._sleep(gap)
            self._last = self._clock()
        return self._get_json(url)
    def _recent_matches(self) -> List[Dict[str, Any]]:
        at, rows = self._list_cache
        if rows and self._clock() - at < LIST_TTL_SEC: return rows
        data = self._get('matches', {'page[offset]': '0', 'page[limit]': '40', 'filter[matches.status][in]': 'current,finished', 'filter[matches.discipline_id][eq]': '1', 'sort': '-start_date', 'with': 'teams'})
        rows = list((data or {}).get('results') or []); self._list_cache = (self._clock(), rows)
        return rows
    def _teams_rows(self) -> List[Dict[str, Any]]:
        at, rows = self._team_list_cache
        if rows and self._clock() - at < LIST_TTL_SEC: return rows
        data = self._get('matches', {'page[offset]': '0', 'page[limit]': '60', 'filter[matches.status][in]': 'current,upcoming', 'filter[matches.discipline_id][eq]': '1', 'sort': 'start_date', 'with': 'teams'})
        rows = list((data or {}).get('results') or []); self._team_list_cache = (self._clock(), rows)
        return rows
    def team_image_url(self, name: str) -> str:
        try:
            for source in (self._teams_rows, self._recent_matches):
                for m in source():
                    for key in ('team1', 'team2'):
                        t = m.get(key) or {}
                        if t.get('name') and teams_match(str(t['name']), name):
                            url = str(t.get('image_url') or '')
                            if url: return url
        except Exception: return ''
        return ''
    def _find_match(self, team1: str, team2: str, start_ts: Optional[float]) -> Optional[Tuple[Dict[str, Any], bool]]:
        for m in self._recent_matches():
            t1 = (m.get('team1') or {}).get('name') or ''; t2 = (m.get('team2') or {}).get('name') or ''
            if not t1 or not t2: continue
            if start_ts is not None:
                ts = _parse_iso(str(m.get('start_date') or ''))
                if ts is not None and abs(ts - float(start_ts)) > MATCH_WINDOW_SEC: continue
            if teams_match(t1, team1) and teams_match(t2, team2): return (m, False)
            if teams_match(t1, team2) and teams_match(t2, team1): return (m, True)
        return None
    def map_players(self, *, team1: str, team2: str, start_ts: Optional[float], map_name: str, map_score: Tuple[Optional[int], Optional[int]], map_no: Optional[int]=None) -> Optional[Dict[str, Any]]:
        try:
            found = self._find_match(team1, team2, start_ts)
            if not found: return None
            m, swapped = found; games = (self._get('games', {'filter[games.match_id][eq]': str(m['id'])}) or {}).get('results') or []
            want = _norm_map(map_name); cands = [g for g in games if _norm_map(str(g.get('map_name') or '')) == want]
            if map_no is not None and len(cands) > 1: cands = [g for g in cands if g.get('number') == map_no] or cands
            if len(cands) != 1: return None
            g = cands[0]
            if str(g.get('status') or '') != 'finished': return None
            r1, r2 = map_score; ws, ls = (g.get('winner_clan_score'), g.get('loser_clan_score'))
            if r1 is None or r2 is None or ws is None or (ls is None): return None
            if sorted((int(r1), int(r2))) != sorted((int(ws), int(ls))): return None
            rows = self._get(f"games/{g['id']}/players_stats")
            if not isinstance(rows, list): return None
            return self.split_rows(rows, m, swapped)
        except Exception: return None
    @staticmethod
    def split_rows(rows: List[Dict[str, Any]], match: Dict[str, Any], swapped: bool) -> Optional[Dict[str, Any]]:
        t1_id, t2_id = (match.get('team1_id'), match.get('team2_id')); sides: Dict[str, List[Dict[str, Any]]] = {'bo3_1': [], 'bo3_2': []}
        for r in rows:
            tid = (r.get('team_clan') or {}).get('team_id')
            line = {'nick': str((r.get('steam_profile') or {}).get('nickname') or '').strip(), 'k': r.get('kills'), 'd': r.get('death'), 'a': r.get('assists'), 'adr': r.get('adr'), 'kast': r.get('kast'), '_rank': r.get('player_rating') or 0}
            if not line['nick'] or line['k'] is None or line['d'] is None: return None
            if tid == t1_id: sides['bo3_1'].append(line)
            elif tid == t2_id: sides['bo3_2'].append(line)
            else: return None
        if len(sides['bo3_1']) != 5 or len(sides['bo3_2']) != 5: return None
        for key in sides:
            sides[key].sort(key=lambda x: (x['_rank'], x['k']), reverse=True)
            for x in sides[key]: x.pop('_rank', None)
        a, b = (sides['bo3_2'], sides['bo3_1']) if swapped else (sides['bo3_1'], sides['bo3_2'])
        return {'team1': a, 'team2': b, 'source': 'bo3.gg'}
