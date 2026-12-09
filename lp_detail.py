from __future__ import annotations
import calendar
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
TZ_OFFSET_HOURS = {'UTC': 0, 'GMT': 0, 'WET': 0, 'WEST': 1, 'BST': 1, 'CET': 1, 'CEST': 2, 'EET': 2, 'EEST': 3, 'MSK': 3, 'HKT': 8, 'SGT': 8, 'CST': 8, 'AWST': 8, 'KST': 9, 'JST': 9, 'AEST': 10, 'AEDT': 11, 'EST': -5, 'EDT': -4, 'CDT': -5, 'MST': -7, 'MDT': -6, 'PST': -8, 'PDT': -7, 'BRT': -3, 'ART': -3}
def _iter_templates(text: str, name: str) -> List[str]:
    out: List[str] = []; pat = re.compile('\\{\\{\\s*' + re.escape(name) + '(?=[\\s|}])', re.I); pos = 0
    while True:
        m = pat.search(text, pos)
        if not m: break
        depth = 0; i = m.start(); n = len(text); end = -1
        while i < n - 1:
            two = text[i:i + 2]
            if two == '{{':
                depth += 1
                i += 2
            elif two == '}}':
                depth -= 1; i += 2
                if depth == 0:
                    end = i
                    break
            else: i += 1
        if end < 0: break
        out.append(text[m.end():end - 2]); pos = end
    return out
def _split_top(body: str) -> List[str]:
    parts: List[str] = []; cur: List[str] = []; depth = 0; i = 0; n = len(body)
    while i < n:
        two = body[i:i + 2]
        if two in ('{{', '[['):
            depth += 1
            cur.append(two)
            i += 2
            continue
        if two in ('}}', ']]'):
            depth -= 1; cur.append(two); i += 2
            continue
        ch = body[i]
        if ch == '|' and depth == 0:
            parts.append(''.join(cur)); cur = []
        else: cur.append(ch)
        i += 1
    parts.append(''.join(cur))
    return parts
def parse_params(body: str) -> Tuple[List[str], Dict[str, str]]:
    positional: List[str] = []; named: Dict[str, str] = {}; chunks = _split_top(body)
    for idx, chunk in enumerate(chunks):
        if idx == 0 and '=' not in chunk and (not chunk.strip()): continue
        if '=' in chunk:
            k, v = chunk.split('=', 1); named[k.strip().lower()] = v.strip()
        elif chunk.strip(): positional.append(chunk.strip())
    return (positional, named)
def parse_wiki_date(raw: str) -> Optional[float]:
    s = str(raw or ''); m = re.search('([A-Za-z]+\\s+\\d{1,2},\\s*\\d{4})\\s*-?\\s*(\\d{1,2}:\\d{2})?', s)
    if not m: return None
    try:
        day = datetime.strptime(re.sub('\\s+', ' ', m.group(1)), '%B %d, %Y')
    except ValueError: return None
    hh, mm = (0, 0)
    if m.group(2): hh, mm = [int(x) for x in m.group(2).split(':')]
    tz = re.search('Abbr/([A-Za-z]+)', s); tz_name = tz.group(1).upper() if tz else ''
    if not tz_name:
        tail = s[m.end():]; t2 = re.match('\\s*([A-Z]{2,5})\\b', tail); tz_name = t2.group(1) if t2 else ''
    off = TZ_OFFSET_HOURS.get(tz_name)
    if off is None: return None
    return float(calendar.timegm(day.replace(hour=hh, minute=mm).timetuple()) - off * 3600)
def _int(v: Any) -> Optional[int]:
    try:
        s = str(v).strip()
        return int(s) if s != '' else None
    except Exception: return None
def _map_rounds(named: Dict[str, str]) -> Tuple[Optional[int], Optional[int]]:
    s1 = _int(named.get('score1')); s2 = _int(named.get('score2'))
    if s1 is not None or s2 is not None: return (s1, s2)
    t1 = t2 = 0; seen1 = seen2 = False
    for k, v in named.items():
        iv = _int(v)
        if iv is None: continue
        if re.fullmatch('(?:o\\d+)?t1(?:t|ct)', k):
            t1 += iv; seen1 = True
        elif re.fullmatch('(?:o\\d+)?t2(?:t|ct)', k):
            t2 += iv; seen2 = True
    return (t1 if seen1 else None, t2 if seen2 else None)
def _map_half(named: Dict[str, str], state: str) -> str:
    if state != 'live': return ''
    fs = (named.get('t1firstside') or '').strip().lower()
    if fs not in ('t', 'ct'): return ''
    other = 'ct' if fs == 't' else 't'; first = (_int(named.get(f't1{fs}')) or 0) + (_int(named.get(f't2{other}')) or 0)
    second = (_int(named.get(f't1{other}')) or 0) + (_int(named.get(f't2{fs}')) or 0)
    ot_blocks = [k for k, v in named.items() if re.fullmatch('o\\d+t1firstside', k) and (v or '').strip().lower() in ('t', 'ct')]
    if ot_blocks: return f'加时{len(ot_blocks)}' if len(ot_blocks) > 1 else '加时'
    if first + second >= 24: return '加时'
    return '下半场' if (second > 0 or first >= 12) else '上半场'
def display_map_name(name: str) -> str:
    n = re.sub('\\s+', ' ', (name or '').strip())
    if n.lower() in ('dust ii', 'dust 2', 'dust2'): return 'Dust2'
    return n

def _parse_map_veto(raw: str) -> List[Dict[str, Any]]:
    if not raw:
        return []
    tpl = _iter_templates(raw, 'MapVeto')
    if not tpl:
        return []
    _pp, vp = parse_params(tpl[0])
    types_raw = [t.strip().lower() for t in (vp.get('types') or '').split(',') if t.strip()]
    out: List[Dict[str, Any]] = []
    if types_raw:
        # Liquipedia MapVeto supports paired rounds (types=ban,pick,ban,decider where each
        # non-decider entry is a round for both teams: first then second) as well as
        # already-expanded per-action lists (types=ban,ban,pick,pick,ban,ban,decider).
        first = 2 if str(vp.get('firstpick') or '1').strip() == '2' else 1
        second = 2 if first == 1 else 1
        non_dec = [a for a in types_raw if a in ('ban', 'pick')]
        max_team_idx = 0
        for k, v in vp.items():
            m_idx = re.fullmatch(r't[12]map(\d+)', k)
            if m_idx and (v or '').strip():
                max_team_idx = max(max_team_idx, int(m_idx.group(1)))
        paired = len(non_dec) <= max_team_idx and max_team_idx > 0
        if paired:
            round_idx = 0
            for act in types_raw:
                if act == 'decider':
                    m = display_map_name(vp.get('decider', ''))
                    if m:
                        out.append({'action': 'decider', 'team': 0, 'map': m})
                    continue
                if act not in ('ban', 'pick'):
                    continue
                round_idx += 1
                for team_no in (first, second):
                    m = display_map_name(vp.get(f't{team_no}map{round_idx}', ''))
                    if m:
                        out.append({'action': act, 'team': team_no, 'map': m})
        else:
            t1_idx = t2_idx = 0
            turn = first
            for act in types_raw:
                if act == 'decider':
                    m = display_map_name(vp.get('decider', ''))
                    if m:
                        out.append({'action': 'decider', 'team': 0, 'map': m})
                    continue
                if act not in ('ban', 'pick'):
                    continue
                if turn == 1:
                    t1_idx += 1
                    m = display_map_name(vp.get(f't1map{t1_idx}', ''))
                else:
                    t2_idx += 1
                    m = display_map_name(vp.get(f't2map{t2_idx}', ''))
                if m:
                    out.append({'action': act, 'team': turn, 'map': m})
                turn = 2 if turn == 1 else 1
    else:
        for i in range(1, 8):
            act = (vp.get(f'r{i}') or '').strip().lower()
            if act == 'decider':
                m = display_map_name(vp.get('decider', '') or vp.get(f't1map{i}', ''))
                if m:
                    out.append({'action': 'decider', 'team': 0, 'map': m})
                continue
            if act not in ('ban', 'pick'):
                continue
            for team_no in (1, 2):
                m = display_map_name(vp.get(f't{team_no}map{i}', ''))
                if m:
                    out.append({'action': act, 'team': team_no, 'map': m})
    return out

def parse_wikitext_matches(wikitext: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for body in _iter_templates(wikitext or '', 'Match'):
        _pos, p = parse_params(body); o1 = p.get('opponent1', ''); o2 = p.get('opponent2', ''); k1 = _opp_key(o1); k2 = _opp_key(o2)
        maps: List[Dict[str, Any]] = []
        for idx in range(1, 10):
            raw = p.get(f'map{idx}')
            if not raw: continue
            tpl = _iter_templates(raw, 'Map')
            if not tpl: continue
            _pp, mp = parse_params(tpl[0]); fin = (mp.get('finished') or '').strip().lower(); r1, r2 = _map_rounds(mp)
            name = display_map_name(mp.get('map', ''))
            if fin == 'skip': state = 'skip'
            elif fin in ('true', '1', 'yes'): state = 'done'
            elif (r1 or 0) + (r2 or 0) > 0: state = 'live'
            else: state = 'pending'
            winner = _int(mp.get('winner')); half = _map_half(mp, state)
            entry: Dict[str, Any] = {'name': name, 's1': r1, 's2': r2, 'state': state, 'winner': winner}
            if half: entry['half'] = half
            h_t1ct, h_t1t, h_t2ct, h_t2t = _int(mp.get('t1ct')), _int(mp.get('t1t')), _int(mp.get('t2ct')), _int(mp.get('t2t'))
            if any(v is not None for v in (h_t1ct, h_t1t, h_t2ct, h_t2t)):
                entry['halves'] = {'t1_ct': h_t1ct, 't1_t': h_t1t, 't2_ct': h_t2ct, 't2_t': h_t2t}
            maps.append(entry)
        out.append({'k1': k1, 'k2': k2, 'ts': parse_wiki_date(p.get('date', '')), 'finished': (p.get('finished') or '').strip().lower() in ('true', '1', 'yes'), 'maps': maps, 'opp_score': (_int(_opp_param(o1, 'score')), _int(_opp_param(o2, 'score'))), 'hltv': p.get('hltv', ''), 'veto': _parse_map_veto(p.get('mapveto', ''))})
    return out
def _opp_key(raw: str) -> str:
    m = re.search('\\{\\{\\s*(?:TeamOpponent|Opponent)\\s*\\|\\s*([^|}]+)', raw or '', re.I)
    return m.group(1).strip().lower() if m else ''
def _opp_param(raw: str, key: str) -> Optional[str]:
    m = re.search('\\|\\s*' + re.escape(key) + '\\s*=\\s*([^|}]*)', raw or '', re.I)
    return m.group(1).strip() if m else None
def summarize_maps(maps: List[Dict[str, Any]]) -> Dict[str, Any]:
    played = [m for m in maps if m['state'] != 'skip']; w1 = w2 = 0
    for m in played:
        if m['state'] != 'done': continue
        win = m.get('winner')
        if win == 1: w1 += 1
        elif win == 2: w2 += 1
        elif m['s1'] is not None and m['s2'] is not None:
            if m['s1'] > m['s2']: w1 += 1
            elif m['s2'] > m['s1']: w2 += 1
    cur = next((m for m in played if m['state'] == 'live'), None)
    return {'s1': w1, 's2': w2, 'current': cur, 'maps': played}
def _swap_wikitext_match(wm: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(wm)
    out['k1'], out['k2'] = wm.get('k2', ''), wm.get('k1', '')
    o1, o2 = wm.get('opp_score') or (None, None)
    out['opp_score'] = (o2, o1)
    swapped_maps: List[Dict[str, Any]] = []
    for mp in wm.get('maps') or []:
        m = dict(mp)
        m['s1'], m['s2'] = mp.get('s2'), mp.get('s1')
        w = mp.get('winner')
        if w == 1: m['winner'] = 2
        elif w == 2: m['winner'] = 1
        h = mp.get('halves')
        if isinstance(h, dict):
            m['halves'] = {
                't1_ct': h.get('t2_ct'), 't1_t': h.get('t2_t'),
                't2_ct': h.get('t1_ct'), 't2_t': h.get('t1_t'),
            }
        swapped_maps.append(m)
    out['maps'] = swapped_maps
    swapped_veto: List[Dict[str, Any]] = []
    for v in wm.get('veto') or []:
        nv = dict(v)
        t = v.get('team')
        if t == 1: nv['team'] = 2
        elif t == 2: nv['team'] = 1
        swapped_veto.append(nv)
    out['veto'] = swapped_veto
    return out


def wikitext_matches_for(wikitext_matches: List[Dict[str, Any]], *, ts: Optional[float], team_names: Tuple[str, str], names_match, max_skew: float=3 * 3600) -> Optional[Dict[str, Any]]:
    t1_name, t2_name = team_names
    cands: List[Tuple[float, int, Dict[str, Any]]] = []
    for wm in wikitext_matches:
        k1, k2 = (wm.get('k1') or '', wm.get('k2') or '')
        if not (k1 and k2): continue
        direct_both = bool(names_match(k1, t1_name)) and bool(names_match(k2, t2_name))
        rev_both = (not direct_both) and bool(names_match(k1, t2_name)) and bool(names_match(k2, t1_name))
        if not (direct_both or rev_both):
            continue
        has_ts = ts is not None and wm.get('ts') is not None
        skew = abs(float(wm['ts']) - float(ts)) if has_ts else max_skew
        if has_ts and skew > max_skew: continue
        cands.append((skew, 0 if direct_both else 1, wm if direct_both else _swap_wikitext_match(wm)))
    if not cands: return None
    cands.sort(key=lambda c: (c[0], c[1]))
    if len(cands) > 1 and cands[0][0] == cands[1][0]: return None
    return cands[0][2]
