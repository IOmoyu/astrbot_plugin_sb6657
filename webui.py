from __future__ import annotations
import base64
import inspect
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo
try:
    from .isolation import TEST_GROUP_ID, TEST_UMO, default_umo_for_group, group_id_from_umo, is_allowed_group_id, is_allowed_umo, normalize_group_id, normalize_test_umo
except ImportError: from isolation import default_umo_for_group, group_id_from_umo, is_allowed_group_id, is_allowed_umo, normalize_group_id, normalize_test_umo
TZ_SHANGHAI = ZoneInfo('Asia/Shanghai')
try:
    from .event_names import cn_event_label
except ImportError:
    try:
        from event_names import cn_event_label
    except Exception: cn_event_label = lambda name, **_k: str(name or '')
PLUGIN_NAME = 'astrbot_plugin_sb6657'; PLUGIN_VERSION = '1.1.1'
if __package__:
    from . import delivery
    from .panel_settings import EDITABLE_CONFIG, PANEL, checked_value, normalized_platforms
    from .result_preferences import set_override, resolve_frequency
else:
    import delivery
    from panel_settings import EDITABLE_CONFIG, PANEL, checked_value, normalized_platforms
    from result_preferences import set_override, resolve_frequency

def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool): return value
    if isinstance(value, int) and value in (0, 1): return value == 1
    if isinstance(value, str):
        flag = value.strip().lower()
        if flag in ('1', 'true', 'yes', 'on', '开'): return True
        if flag in ('0', 'false', 'no', 'off', '关'): return False
    raise ValueError('开关值必须明确为开或关')
def _stored_bool(value: Any) -> bool:
    try:
        return _parse_bool(value)
    except ValueError: return False
def _coerce(type_name: str, value: Any, default: Any) -> Any:
    if type_name == 'bool': return _parse_bool(value)
    if type_name == 'int':
        try:
            return int(value)
        except Exception: return int(default)
    if type_name == 'float':
        try:
            return float(value)
        except Exception: return float(default)
    return '' if value is None else str(value)
def _group_rows(groups: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for gid, meta in (groups or {}).items():
        if not is_allowed_group_id(gid) or not isinstance(meta, dict) or (not is_allowed_umo(meta.get('umo'))): continue
        rows.append({'group_id': str(gid), 'umo': str(meta.get('umo') or ''), 'enabled': _stored_bool(meta.get('enabled')), 'match_id': str(meta.get('match_id') or '')})
    rows.sort(key=lambda r: r['group_id'])
    return rows
def normalize_daily_top_time(value: Any) -> str:
    raw = '' if value is None else str(value).strip(); m = re.fullmatch('(\\d{1,2}):(\\d{2})', raw)
    if not m: return '20:00'
    hour, minute = (int(m.group(1)), int(m.group(2)))
    if 0 <= hour <= 23 and 0 <= minute <= 59: return f'{hour:02d}:{minute:02d}'
    return '20:00'
def parse_group_input(raw: Any) -> Tuple[str, str]:
    if is_allowed_group_id(raw): return (normalize_group_id(raw), '')
    if is_allowed_umo(raw):
        text = str(raw).strip()
        return (group_id_from_umo(text), text)
    raise ValueError('请输入有效的 QQ 群号（5-16位数字）或 GroupMessage UMO')
def _target(plugin: Any, row: Dict[str, Any]) -> Tuple[str, str]:
    values = [row[k] for k in ('group_id', 'gid') if k in row and row[k] not in ('', None)]; explicit = str(row.get('umo') or '').strip()
    if explicit and (not is_allowed_umo(explicit)): raise ValueError('目标 UMO 格式无效')
    if not values and (not explicit): raise ValueError('请先选择或输入目标 QQ 群')
    gid = ''
    pasted_umo = explicit
    for value in values:
        g, u = parse_group_input(value)
        gid = gid or g
        if u and not pasted_umo: pasted_umo = u
    if not gid and pasted_umo:
        gid = group_id_from_umo(pasted_umo)
    if not is_allowed_group_id(gid): raise ValueError('无法确认目标 QQ 群号')
    resolve = getattr(plugin, '_resolve_umo_for_gid', None)
    umo = resolve(gid, pasted_umo) if callable(resolve) else normalize_test_umo(pasted_umo or default_umo_for_group(gid, getattr(plugin, 'context', None)), getattr(plugin, 'context', None))
    if not is_allowed_umo(umo): umo = default_umo_for_group(gid, getattr(plugin, 'context', None))
    if not is_allowed_umo(umo): raise ValueError('无法确认目标群发送通道')
    return (gid, umo)
def build_known_groups(plugin: Any) -> List[Dict[str, Any]]:
    migrator = getattr(plugin, '_migrate_optin_stores_if_needed', None)
    if callable(migrator):
        try:
            migrator()
        except Exception: pass
    ctx = getattr(plugin, 'context', None)
    sources = (('live_notify', getattr(plugin, '_optin_groups', {}) or {}), ('meme_push', getattr(plugin, '_meme_optin_groups', {}) or {}), ('daily_top', getattr(plugin, '_daily_top_groups', {}) or {}))
    by_gid: Dict[str, Dict[str, Any]] = {}
    for kind, store in sources:
        if not isinstance(store, dict): continue
        for gid, meta in store.items():
            key = str(gid).strip()
            if not is_allowed_group_id(key) or not isinstance(meta, dict) or (not is_allowed_umo(meta.get('umo'))): continue
            row = by_gid.setdefault(key, {'group_id': key, 'umo': '', 'live_notify': False, 'meme_push': False, 'daily_top': False})
            umo = normalize_test_umo(meta.get('umo'), ctx) or str(meta.get('umo') or '').strip()
            if kind == 'daily_top':
                row['daily_top'] = _stored_bool(meta.get('enabled'))
                if umo: row['umo'] = umo
            else:
                if umo and (not row['umo']): row['umo'] = umo
                if kind == 'live_notify': row['live_notify'] = _stored_bool(meta.get('enabled'))
                elif kind == 'meme_push': row['meme_push'] = _stored_bool(meta.get('enabled'))
    meme_store = getattr(plugin, '_meme_optin_groups', {}) or {}
    for gid, row in by_gid.items():
        if row['live_notify'] and gid not in meme_store: row['meme_push'] = True
    return sorted(by_gid.values(), key=lambda r: r['group_id'])
def build_group_table(plugin: Any) -> List[Dict[str, Any]]:
    meme_store = getattr(plugin, '_meme_optin_groups', {}) or {}; card_off = getattr(plugin, '_card_optout', {}) or {}; rows: List[Dict[str, Any]] = []
    for row in build_known_groups(plugin):
        gid = row['group_id']; rec = meme_store.get(gid) if isinstance(meme_store, dict) else None
        opted_out = isinstance(rec, dict) and (not _stored_bool(rec.get('enabled'))); monitored = bool(row['live_notify'] or row['meme_push'])
        rows.append({'group_id': gid, 'umo': row['umo'], 'live_notify': bool(row['live_notify']), 'meme_push': bool(row['meme_push']), 'meme_opted_out': bool(opted_out), 'meme_default': bool(row['meme_push'] and (not isinstance(rec, dict))), 'daily_top': bool(row['daily_top']), 'cards': gid not in card_off, 'cards_active': monitored,
                     'result_frequency': getattr(plugin, '_result_overrides', {}).get(gid, 'inherit'),
                     'result_effective': resolve_frequency(plugin, gid) if monitored and hasattr(plugin, '_map_end_push_enabled') else 'off'})
        rows[-1].update(delivery.describe_group(plugin, rows[-1]))
    return rows
_GROUP_FIELDS = {'live_notify': ('_optin_groups', '_save_optin_groups', '_maybe_start_live_poller'), 'meme_push': ('_meme_optin_groups', '_save_meme_optin_groups', '_maybe_start_meme_poller'), 'daily_top': ('_daily_top_groups', '_save_daily_top_groups', '_maybe_start_daily_top_task'), 'cards': ('', '', '')}
def apply_group_update(plugin: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict): raise ValueError('body must be object')
    field = str(payload.get('field') or '').strip()
    if field == 'result_frequency':
        gid, _ = _target(plugin, payload)
        if gid not in {row['group_id'] for row in build_known_groups(plugin)}:
            raise ValueError('请先添加群')
        set_override(plugin, gid, payload.get('value'))
        return {'saved': True, 'field': field, 'group_id': gid, 'groups': build_group_table(plugin)}
    if field not in _GROUP_FIELDS:
        raise ValueError('未知的群设置')
    gid, umo = _target(plugin, payload); enabled = _parse_bool(payload.get('enabled'))
    if field == 'cards':
        setter = getattr(plugin, '_set_group_cards', None)
        if not callable(setter): raise RuntimeError('当前版本不支持单独开关图终卡')
        setter(gid, umo, enabled)
    else:
        store_attr, save_attr, start_attr = _GROUP_FIELDS[field]
        store = {k: v for k, v in (getattr(plugin, store_attr, {}) or {}).items() if is_allowed_group_id(k) and isinstance(v, dict) and is_allowed_umo(v.get('umo'))}
        prev = store.get(gid) or {}; rec: Dict[str, Any] = {'umo': umo or str(prev.get('umo') or ''), 'enabled': enabled}
        if field == 'meme_push': rec['match_id'] = str(prev.get('match_id') or '').strip()
        store[gid] = rec; setattr(plugin, store_attr, store); saver = getattr(plugin, save_attr, None)
        if callable(saver): saver()
        if enabled:
            try:
                starter = getattr(plugin, start_attr, None)
                if callable(starter): starter()
            except Exception: pass
    return {'saved': True, 'field': field, 'group_id': gid, 'groups': build_group_table(plugin)}
_KIND_META = {'live_notify': {'store_attr': '_optin_groups', 'save_attr': '_save_optin_groups', 'start_attr': '_maybe_start_live_poller', 'result_key': 'live_notify_groups', 'extra_keys': ()}, 'meme_push': {'store_attr': '_meme_optin_groups', 'save_attr': '_save_meme_optin_groups', 'start_attr': '_maybe_start_meme_poller', 'result_key': 'meme_push_groups', 'extra_keys': ('match_id',)}, 'daily_top': {'store_attr': '_daily_top_groups', 'save_attr': '_save_daily_top_groups', 'start_attr': '_maybe_start_daily_top_task', 'result_key': 'daily_top_groups', 'extra_keys': ()}}
def apply_optin_groups(plugin: Any, kind: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    kind = (kind or '').strip(); meta = _KIND_META.get(kind)
    if not meta: raise ValueError('kind must be live_notify|meme_push|daily_top')
    if not isinstance(payload, dict): raise ValueError('body must be object')
    incoming = payload.get('groups')
    if not isinstance(incoming, list): raise ValueError('groups must be a list')
    existing = dict(getattr(plugin, meta['store_attr'], {}) or {}); updated: Dict[str, Dict[str, Any]] = {}
    for row in incoming:
        if not isinstance(row, dict): raise ValueError('each group must be an object')
        gid, umo = _target(plugin, row); enabled = _parse_bool(row.get('enabled'))
        if enabled or gid in existing:
            rec: Dict[str, Any] = {'umo': umo or str((existing.get(gid) or {}).get('umo') or ''), 'enabled': bool(enabled)}
            for key in meta['extra_keys']:
                if key in row and row[key] is not None: rec[key] = str(row[key] or '').strip()
                else: rec[key] = str((existing.get(gid) or {}).get(key) or '').strip()
            updated[gid] = rec
    setattr(plugin, meta['store_attr'], updated); saver = getattr(plugin, meta['save_attr'], None)
    if callable(saver): saver()
    try:
        starter = getattr(plugin, meta['start_attr'], None)
        if callable(starter): starter()
    except Exception: pass
    return {'saved': True, 'kind': kind, meta['result_key']: _group_rows(getattr(plugin, meta['store_attr'], {})), 'known_groups': build_known_groups(plugin), 'groups': build_group_table(plugin)}
def apply_daily_top_groups(plugin: Any, payload: Dict[str, Any]) -> Dict[str, Any]: return apply_optin_groups(plugin, 'daily_top', payload)
def _aiodouyu_status() -> Tuple[Optional[bool], str]:
    try:
        from .douyu_highlight_danmaku import aiodouyu_available
    except Exception:
        try:
            from douyu_highlight_danmaku import aiodouyu_available
        except Exception as exc: return (None, f'无法检测看点库：{exc!r}')
    try:
        ok, note = aiodouyu_available()
        return (bool(ok), str(note or ''))
    except Exception as exc: return (False, str(exc))
def _douyu_not_live_state(plugin: Any) -> str:
    combined = getattr(plugin, '_last_combined', None); snap = getattr(combined, 'douyu', None) if combined is not None else None
    if snap is None: return ''
    try:
        if bool(getattr(snap, 'is_live', False)): return ''
        return '视频轮播中' if bool(getattr(snap, 'is_loop', False)) else '未开播'
    except Exception: return ''
def _highlight_payload(plugin: Any, task_running: bool) -> Dict[str, Any]:
    enabled = True
    try:
        if hasattr(plugin, '_highlight_enabled'): enabled = bool(plugin._highlight_enabled())
        else:
            cfg = getattr(plugin, 'config', {}) or {}; raw = cfg.get('highlight_push_enabled', True) if hasattr(cfg, 'get') else True; enabled = bool(raw)
    except Exception: enabled = True
    socket_up = bool(getattr(plugin, '_highlight_client_up', False)); want_hl = True
    try:
        if hasattr(plugin, '_highlight_want_listen'): want_hl = bool(plugin._highlight_want_listen())
    except Exception: want_hl = True
    without_monitor = False
    try:
        if hasattr(plugin, '_highlight_listen_without_monitor'): without_monitor = bool(plugin._highlight_listen_without_monitor())
        else:
            cfg = getattr(plugin, 'config', {}) or {}; raw = cfg.get('highlight_listen_without_monitor', False) if hasattr(cfg, 'get') else False
            without_monitor = bool(raw)
    except Exception: without_monitor = False
    not_live = _douyu_not_live_state(plugin); connected = bool(socket_up and enabled and want_hl and (not not_live))
    note = str(getattr(plugin, '_highlight_last_note', '') or ''); lib_ok, _lib_note = _aiodouyu_status(); hint = ''
    if not enabled:
        state, text = ('off', '已关闭'); hint = '开关在「常用设置」里。'
    elif lib_ok is False:
        state, text = ('off', '暂不可用'); hint = '看点功能暂时用不了，其他推送不受影响。'
    elif connected:
        state, text = ('connected', '看点推送中'); hint = '斗鱼直播间有精彩时刻会推到群里。'
    elif not task_running:
        state, text = ('off', '未启动'); hint = '开播后自动启动。'
    else:
        state, text = ('standby', '待命')
        if '轮播' in note: hint = '现在是轮播，真开播后自动连上。'
        elif '未开播' in note: hint = '还没开播，开播后自动连上。'
        elif without_monitor: hint = '斗鱼真开播就会连上，不必开赛事监控；抖音没有看点。'
        else: hint = '斗鱼开播并预测到比赛后自动连上；抖音没有看点。'
    return {'enabled': enabled, 'connected': connected, 'state': state, 'state_text': text, 'hint': hint}
def _danmaku_payload(plugin: Any, task_running: bool) -> Dict[str, Any]:
    enabled = True
    try:
        if hasattr(plugin, '_danmaku_meme_enabled'): enabled = bool(plugin._danmaku_meme_enabled())
        else:
            cfg = getattr(plugin, 'config', {}) or {}; raw = cfg.get('danmaku_meme_push_enabled', True) if hasattr(cfg, 'get') else True
            enabled = bool(raw)
    except Exception: enabled = True
    global_on = True
    try:
        if hasattr(plugin, '_meme_push_enabled_global'): global_on = bool(plugin._meme_push_enabled_global())
        else:
            cfg = getattr(plugin, 'config', {}) or {}; global_on = bool(cfg.get('meme_push_enabled_global', True)) if hasattr(cfg, 'get') else True
    except Exception: global_on = True
    has_optins = False
    try:
        if hasattr(plugin, '_meme_targets'): has_optins = bool(plugin._meme_targets())
        elif hasattr(plugin, '_enabled_meme_optins'): has_optins = bool(plugin._enabled_meme_optins())
        else:
            groups = getattr(plugin, '_meme_optin_groups', {}) or {}
            has_optins = any((isinstance(meta, dict) and meta.get('enabled') and str(meta.get('umo') or '').strip() for meta in groups.values()))
    except Exception: has_optins = False
    socket_up = bool(getattr(plugin, '_danmaku_client_up', False)); not_live = _douyu_not_live_state(plugin)
    connected = bool(socket_up and enabled and global_on and has_optins and (not not_live)); note = str(getattr(plugin, '_danmaku_last_note', '') or '')
    if not_live and enabled and global_on and has_optins:
        state, text, hint = ('standby', '待机不连', f'待机不连：当前{not_live}（不算真实开播）')
        if note: hint = note
        return {'enabled': enabled, 'connected': False, 'state': state, 'state_text': text, 'hint': hint, 'global': global_on, 'has_optins': has_optins}
    if not enabled: state, text, hint = ('off', '关', '高频弹幕推送已关，热度统计可在弹幕设置中独立开启。')
    elif not global_on: state, text, hint = ('off', '关', '推梗总开关已关，不影响独立热度统计。')
    elif connected: state, text, hint = ('connected', '已连弹幕', '重复出现、多人刷的短句会以「高频弹幕」推一条。')
    elif not task_running: state, text, hint = ('standby', '待机不连', '开播后自动启动；轮播和未开播不连。')
    else: state, text, hint = ('standby', '待机不连', '只在斗鱼真实开播时连；轮播和未开播不连。')
    if note and state != 'off': hint = note
    if enabled and global_on and not has_optins:
        hint = "没有已订阅推梗的均衡或高频群，热度统计独立运行。"
    return {'enabled': enabled, 'connected': connected, 'state': state, 'state_text': text, 'hint': hint, 'global': global_on, 'has_optins': has_optins}
_PLATFORM_LABEL = {'douyu': '斗鱼', 'douyin': '抖音'}
def _platform_state(snap: Any) -> Dict[str, Any]:
    if snap is None: return {'live': None, 'text': '还没查到', 'title': ''}
    live = bool(getattr(snap, 'is_live', False)); loop = bool(getattr(snap, 'is_loop', False)); title = str(getattr(snap, 'room_name', '') or '')
    if live: return {'live': True, 'text': '直播中', 'title': title}
    return {'live': False, 'text': '轮播中' if loop else '未开播', 'title': ''}
def _room_payload(plugin: Any) -> Dict[str, Any]:
    combined = getattr(plugin, '_last_combined', None); enabled = list(getattr(combined, 'enabled', None) or ['douyu', 'douyin']); platforms = []
    for pid in ('douyu', 'douyin'):
        if pid not in enabled: continue
        snap = getattr(combined, pid, None) if combined is not None else None; row = {'id': pid, 'name': _PLATFORM_LABEL[pid]}
        row.update(_platform_state(snap)); platforms.append(row)
    any_live = any((p['live'] is True for p in platforms)); unknown = all((p['live'] is None for p in platforms))
    return {'is_live': any_live, 'unknown': unknown, 'platforms': platforms, 'state': 'unknown' if unknown else 'live' if any_live else 'not_live'}
def _short_team(name: Any) -> str:
    n = str(name or '').strip()
    return re.sub('^team\\s+', '', n, flags=re.I) or n
def _dashboard_badge(plugin, name):
    """Only read locally cached or bundled badges. Never fetch on status polls."""
    try:
        if __package__:
            from .team_logos import builtin_team_badge, team_key
        else:
            from team_logos import builtin_team_badge, team_key
        cache = getattr(plugin, '_logos', None)
        path = cache._team_path(team_key(name)) if cache else None
        if not path or not path.is_file():
            path = builtin_team_badge(name)
        if path and path.stat().st_size <= 100_000:
            data = path.read_bytes()
            if data.startswith(b'\x89PNG\r\n\x1a\n'):
                return base64.b64encode(data).decode('ascii')
    except (OSError, AttributeError, ValueError):
        pass
    return ''

def _dashboard_match(plugin, bound):
    raw = getattr(bound, 'raw', None) or {}
    current = str(getattr(bound, 'current_map', '') or '')
    items = []
    for mp in (getattr(bound, 'maps', None) or [])[:5]:
        if isinstance(mp, dict) and mp.get('name'):
            items.append({k:mp.get(k) for k in ('name','state','s1','s2')})
    data = dict(badges=[_dashboard_badge(plugin, t) for t in (bound.team1, bound.team2)],
                map_rows=items, current=current)
    if getattr(bound, 'source', '') != 'dual' or not getattr(plugin, '_player_stats_enabled', lambda:False)():
        return data
    if bound.status == 'completed':
        table = raw.get('totals')
    elif bound.status == 'live':
        table = (raw.get('players') or {}).get(current.lower())
    else:
        table = None
    if table and all(len(table.get(team, [])) == 5 for team in ('team1','team2')):
        data['players'] = [[{k:row.get(k) for k in ('nick','k','a','d','adr','rating')}
                            for row in table[team]] for team in ('team1','team2')]
    return data

def _watching_payload(plugin: Any) -> Dict[str, Any]:
    try:
        pin = plugin._get_active_override()
    except Exception: pin = getattr(plugin, '_tonight_override', None)
    score = getattr(plugin, '_score', None); bound = getattr(score, 'bound', None); monitor = getattr(plugin, '_monitor', None)
    ext_id = str(getattr(monitor, 'external_match_id', '') or (pin or {}).get('external_match_id') or '')
    if bound is not None and callable(getattr(plugin, '_score_output_allowed', None)) and not plugin._score_output_allowed(bound): bound = None
    if bound is not None and ext_id and (str(getattr(bound, 'match_id', '')) != ext_id): bound = None
    if pin and str(pin.get('kind') or '') == 'no_match':
        return {'active': False, 'no_match': True, 'mode': 'no_match', 'match_id': 'no_match', 'title': '今日没在看比赛'}
    if not (pin and pin.get('text')) and bound is None:
        return {'active': False, 'no_match': False, 'mode': 'auto', 'match_id': 'auto'}
    out: Dict[str, Any] = {'active': True, 'no_match': False, 'mode': 'auto' if (pin and pin.get('auto')) else 'manual', 'match_id': ext_id or (str(getattr(bound, 'match_id', '')) if bound is not None else ''), 'title': str((pin or {}).get('text') or '')}; pin_status = str((pin or {}).get('pin_status') or '')
    if bound is None and pin_status == 'upcoming':
        out['status'] = 'upcoming'; out['status_text'] = '未开赛'; out['score'] = ''; out['start_text'] = '还没开打'
    if bound is not None:
        t1, t2 = (_short_team(bound.team1), _short_team(bound.team2))
        if t1 and t2:
            out['title'] = f'{t1} vs {t2}'
            out['teams'] = [t1, t2]
            out.update(_dashboard_match(plugin, bound))
        status = str(bound.status or ''); out['status'] = status
        out['status_text'] = {'live': '进行中', 'completed': '已结束', 'upcoming': '未开赛'}.get(status, '')
        scored = bound.team1_score is not None and bound.team2_score is not None
        if status == 'upcoming':
            out['score'] = ''; start_fn = getattr(plugin, '_start_label', None); out['start_text'] = start_fn(bound) if callable(start_fn) else ''
            if not out['start_text']: out['start_text'] = '还没开打'
        else: out['score'] = f'{bound.team1_score} : {bound.team2_score}' if scored else ''
        if status == 'live' and bound.current_map and bound.map_label():
            half = f'・{bound.current_half}' if getattr(bound, 'current_half', '') else ''
            out['map_text'] = f'{bound.current_map} {bound.map_label()}{half}'
        if getattr(bound,'source','') == 'dual': out['source_attribution'] = bound.raw.get('origin','5EPlay + 完美电竞')
        if bound.best_of: out['bo'] = f'BO{bound.best_of}'
        try:
            out['event'] = cn_event_label(bound.event or '') or str(bound.event or '')
        except Exception: out['event'] = str(bound.event or '')
    return out
def _push_payload(plugin: Any, monitor_active: bool, stopped_reason: str, groups: List[Dict[str, Any]]) -> Dict[str, Any]:
    meme_on = True
    try:
        meme_on = bool(plugin._meme_push_enabled_global())
    except Exception: meme_on = True
    n_meme = sum((1 for g in groups if g['meme_push'])); n_cards = sum((1 for g in groups if g.get('result_effective', 'off') != 'off'))
    if monitor_active:
        text, state = ('推送中', 'running'); bits = []; bits.append(f'{n_meme} 个群收推梗' if meme_on else '推梗总开关已关'); bits.append(f'{n_cards} 个群订阅战报')
        hint = '，'.join(bits)
    else:
        text, state = ('待命', 'idle')
        hint = {'offline': '下播后已停，下次开播自动恢复', 'bo_end': '这场打完了，下一场开始后自动恢复', 'match_end': '这场打完了，下一场开始后自动恢复', 'manual': '已手动停止，换场后恢复', 'clear': '已手动停止，换场后恢复'}.get(stopped_reason, '开播并预测到比赛后自动开始')
    diag = delivery.score_state(plugin)
    if diag["state"] != "ready":
        text, state, hint = ("待命", "idle", diag["text"])
    return {'state': state, 'text': text, 'hint': hint, 'meme_global': meme_on}
def _detect_preset(plugin: Any) -> str:
    try:
        try:
            from .presets import detect_active_preset
        except ImportError: from presets import detect_active_preset
        cfg = getattr(plugin, 'config', {}) or {}
        return detect_active_preset(cfg if isinstance(cfg, dict) else {})
    except Exception: return 'balanced'
def build_status_payload(plugin: Any) -> Dict[str, Any]:
    monitor = getattr(plugin, '_monitor', None); active = bool(getattr(monitor, 'active', False))
    stopped_reason = str(getattr(monitor, 'stopped_reason', '') or ''); live_task = getattr(plugin, '_live_task', None)
    meme_task = getattr(plugin, '_meme_task', None); hl_task = getattr(plugin, '_highlight_task', None); score_task = getattr(plugin, '_score_task', None)
    daily_top_task = getattr(plugin, '_daily_top_task', None); hl_running = bool(hl_task and (not hl_task.done())); groups = build_group_table(plugin)
    return {'score_delivery': delivery.score_state(plugin), 'version': PLUGIN_VERSION, 'plugin': PLUGIN_NAME, 'sendable_actions': [{'action': k, 'label': v} for k, v in SENDABLE_ACTIONS], 'monitor_active': active, 'room': _room_payload(plugin), 'watching': _watching_payload(plugin), 'push': _push_payload(plugin, active, stopped_reason, groups), 'highlight': _highlight_payload(plugin, hl_running), 'danmaku': _danmaku_payload(plugin, hl_running), 'groups': groups, 'pollers': {'live': bool(live_task and (not live_task.done())), 'meme': bool(meme_task and (not meme_task.done())), 'highlight': hl_running, 'danmaku': hl_running, 'score': bool(score_task and (not score_task.done())), 'daily_top': bool(daily_top_task and (not daily_top_task.done()))}, 'telemetry': plugin._telemetry.snapshot() if hasattr(plugin, '_telemetry') else {}, 'danmaku_radar': plugin._danmaku_velocity_snapshot() if hasattr(plugin, '_danmaku_velocity_snapshot') else {}, 'predictions': plugin._predictions.overview_snapshot() if hasattr(plugin, '_predictions') else {}, 'team_watch': plugin._team_watch.all_groups() if hasattr(plugin, '_team_watch') else {}, 'active_preset': _detect_preset(plugin), 'quiet_groups': plugin._quiet_mode.active_map() if hasattr(plugin, '_quiet_mode') else {}, 'group_modes': dict(getattr(plugin, '_group_modes', {}) or {}), 'quick_lock_options': plugin._quick_lock_options() if hasattr(plugin, '_quick_lock_options') else [], 'card_cache': plugin._card_cache.stats() if hasattr(plugin, '_card_cache') else {}}
def build_config_payload(plugin: Any) -> Dict[str, Any]:
    cfg = getattr(plugin, 'config', {}) or {}; out: Dict[str, Any] = {}
    for key, (type_name, default) in EDITABLE_CONFIG.items():
        raw = cfg.get(key, default) if hasattr(cfg, 'get') else default
        if key == 'global_push_mode': raw = _detect_preset(plugin)
        try:
            if key == 'live_platforms':
                raw = normalized_platforms(raw)
            if key == 'daily_top_time':
                raw = normalize_daily_top_time(raw)
            if key == 'external_score_provider' and raw not in ('auto', 'none'):
                raw = 'auto'
            out[key] = _coerce(type_name, raw, default)
        except ValueError: out[key] = default
    provider = getattr(getattr(plugin, '_score', None), 'provider', None)
    return {'config': out, 'panel': PANEL, 'editable_keys': list(EDITABLE_CONFIG.keys()),
            'score_capabilities': sorted(getattr(provider, 'capabilities', ())),
            'score_available': bool(provider and callable(getattr(provider, 'ready', None)) and provider.ready()[0])}
def apply_config_payload(plugin: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict): raise ValueError('body must be object')
    incoming = payload.get('config') if isinstance(payload.get('config'), dict) else payload
    if not isinstance(incoming, dict): raise ValueError('config must be object')
    cfg = getattr(plugin, 'config', None)
    if cfg is None: raise RuntimeError('plugin config unavailable')
    pending = {}
    for key, (type_name, default) in EDITABLE_CONFIG.items():
        if key not in incoming: continue
        new_val = checked_value(key, incoming[key], _parse_bool)
        old = cfg.get(key, default) if hasattr(cfg, 'get') else default
        try:
            same = _coerce(type_name, old, default) == new_val
        except ValueError: same = False
        if not same: pending[key] = new_val
    changed = list(pending)
    missing = object()
    previous = {k: cfg.get(k, missing) for k in changed}
    try:
        for key, new_val in pending.items():
            try:
                cfg[key] = new_val
            except (TypeError, AttributeError): setattr(cfg, key, new_val)
        if changed and hasattr(cfg, 'save_config'): cfg.save_config()
    except Exception:
        for k, value in previous.items():
            if value is missing:
                cfg.pop(k, None)
            else:
                cfg[k] = value
        raise RuntimeError('配置保存失败，本次修改未应用') from None
    if 'prediction_enabled' in changed and not pending['prediction_enabled'] and hasattr(plugin, '_stop_predictions'):
        plugin._stop_predictions()
    try:
        if hasattr(plugin, '_sync_meme_gate_from_config'): plugin._sync_meme_gate_from_config()
    except Exception: pass
    try:
        if hasattr(plugin, '_maybe_start_live_poller'): plugin._maybe_start_live_poller()
        if hasattr(plugin, '_maybe_start_meme_poller'): plugin._maybe_start_meme_poller()
        if hasattr(plugin, '_maybe_start_highlight_poller'): plugin._maybe_start_highlight_poller()
        if hasattr(plugin, '_configure_score_provider'): plugin._configure_score_provider()
        if hasattr(plugin, '_maybe_start_score_poller'): plugin._maybe_start_score_poller()
        if hasattr(plugin, '_maybe_start_daily_top_task'): plugin._maybe_start_daily_top_task()
    except Exception: pass
    return {'saved': True, 'changed': changed, 'config': build_config_payload(plugin)['config']}
def apply_monitor_action(plugin: Any, action: str) -> Dict[str, Any]:
    act = (action or '').strip().lower()
    if act in ('stop', 'off', 'disarm', '停', '关'):
        msg = plugin._cmd_monitor_off()
        return {'ok': True, 'action': 'stop', 'message': msg, 'monitor': plugin._monitor.to_dict()}
    if act in ('start', 'on', 'arm', '开'):
        msg = plugin._cmd_monitor_on()
        return {'ok': True, 'action': 'start', 'message': msg, 'monitor': plugin._monitor.to_dict()}
    raise ValueError('action must be start|stop')
class GroupEventShim:
    def __init__(self, gid: str='', umo: str='') -> None:
        self.group_id = str(gid or ''); self.unified_msg_origin = str(umo or ''); self.session_id = self.unified_msg_origin
    def get_group_id(self) -> str: return self.group_id
    def get_session_id(self) -> str: return self.unified_msg_origin
DASHBOARD_ACTIONS = frozenset({'random_1', 'random_2', 'random_3', 'random_4', 'random_5', 'meme_new', 'meme_tag', 'meme_search', 'match_list', 'in_progress', 'match_memes', 'hot_24h', 'stale_hot', 'stale_rank', 'growth_rank', 'live_status', 'live_list', 'confirm', 'whats_on', 'clear_pin', 'tonight_set', 'live_notify_on', 'live_notify_off', 'monitor_on', 'monitor_off', 'monitor_status', 'meme_on', 'meme_off', 'meme_status', 'meme_bind_match', 'match_card', 'schedule_card', 'recap_card', 'meme_card', 'prediction_card', 'welcome_card', 'score', 'help', 'daily_top', 'switch', 'quick_lock', 'meme_push_preview'})
SENDABLE_ACTIONS = (('match_card', '赛况卡'), ('schedule_card', '赛程卡'), ('recap_card', '热度战报卡'), ('meme_card', '单条梗卡'), ('prediction_card', '竞猜支持率卡'), ('welcome_card', '10秒上手卡'), ('live_status', '开播状态'), ('help', '帮助小卡'), ('daily_top', '今日高位'), ('meme_push_preview', '一条梗'), ('random_1', '随机 1 条梗'), ('random_2', '随机 2 条梗'), ('random_3', '随机 3 条梗'), ('random_4', '随机 4 条梗'), ('random_5', '随机 5 条梗'), ('meme_new', '最新一条梗'), ('hot_24h', '热门'), ('stale_hot', '热榜'), ('stale_rank', '烂榜'), ('growth_rank', '梗师榜'), ('match_list', '大赛列表'), ('in_progress', '进行中赛事'))
_IMAGE_ACTIONS = frozenset({'match_card', 'schedule_card', 'recap_card', 'meme_card', 'prediction_card', 'welcome_card', 'score', 'help', 'daily_top'})
_GROUP_REQUIRED_ACTIONS = frozenset({'live_notify_on', 'live_notify_off', 'meme_on', 'meme_off', 'meme_status', 'meme_bind_match'})
_STATE_ACTIONS = frozenset({'confirm', 'clear_pin', 'tonight_set', 'live_notify_on', 'live_notify_off', 'meme_on', 'meme_off', 'meme_bind_match', 'monitor_on', 'monitor_off', 'switch', 'quick_lock'})
async def _maybe_await(value: Any) -> Any:
    if inspect.isawaitable(value): return await value
    return value
def _tags_map(plugin: Any) -> Dict[str, str]:
    try:
        tags = plugin._load_tags_map()
        return tags if isinstance(tags, dict) else {}
    except Exception: return {}
def resolve_action_target(plugin: Any, payload: Dict[str, Any]) -> Tuple[str, str]: return _target(plugin, payload)
def encode_image_file(path: Any) -> Optional[Tuple[str, str]]:
    p = Path(str(path))
    if not p.is_file(): return None
    data = p.read_bytes(); suffix = p.suffix.lower(); mime = 'image/jpeg' if suffix in ('.jpg', '.jpeg') else 'image/png'
    return (base64.b64encode(data).decode('ascii'), mime)
async def send_dashboard_message(plugin: Any, umo: str, text: str, image_path: Optional[str]=None) -> None:
    raw_umo = str(umo or '').strip()
    if not raw_umo: raise ValueError('找不到这个群，没有发送。')
    if not is_allowed_umo(raw_umo): raise ValueError('目标群 UMO 格式无效，无法发送。')
    context = getattr(plugin, 'context', None); umo = normalize_test_umo(raw_umo, context) or raw_umo
    if context is None or not hasattr(context, 'send_message'): raise RuntimeError('当前环境暂时无法向群发送。')
    chain = None
    if image_path:
        builder = getattr(plugin, '_build_daily_top_image_chain', None)
        if callable(builder):
            try:
                chain = builder(Path(image_path))
            except Exception: chain = None
    if chain is None:
        try:
            from astrbot.api.event import MessageChain
        except Exception as exc: raise RuntimeError(f'构造消息失败：{exc}') from exc
        if image_path:
            abs_path = str(Path(image_path).resolve())
            if hasattr(MessageChain, 'file_image'):
                try:
                    chain = MessageChain().file_image(abs_path)
                except Exception: chain = None
            if chain is None:
                try:
                    from astrbot.api.message_components import Image
                    chain = MessageChain([Image.fromFileSystem(abs_path)])
                except Exception as exc: raise RuntimeError(f'构造图片消息失败：{exc}') from exc
        else: chain = MessageChain().message(text or '')
    await context.send_message(umo, chain)
async def _dispatch_cmd(plugin: Any, event: Any, cmd: str) -> str:
    fn = getattr(plugin, '_dispatch', None)
    if not callable(fn): raise RuntimeError('plugin missing _dispatch')
    return str(await _maybe_await(fn(event, cmd, _tags_map(plugin))) or '')
async def invoke_dashboard_action(plugin: Any, action: str, event: Any, arg: str) -> Tuple[str, Optional[str]]:
    arg = str(arg or ''); text = ''
    if action.startswith('random_') and action[7:].isdigit(): text = await _dispatch_cmd(plugin, event, action.split('_', 1)[1])
    elif action == 'meme_new': text = await _dispatch_cmd(plugin, event, 'new')
    elif action == 'meme_tag':
        if not arg.strip(): text = '用法：6657 tag <name> (<name>...)'
        else: text = await _dispatch_cmd(plugin, event, f'tag {arg.strip()}')
    elif action == 'meme_search':
        if not arg.strip(): text = '用法：6657 搜烂梗 <关键词>'
        else: text = await _dispatch_cmd(plugin, event, f'搜烂梗 {arg.strip()}')
    elif action == 'match_list': text = str(await _maybe_await(plugin._cmd_match_list()) or '')
    elif action == 'in_progress': text = str(await _maybe_await(plugin._cmd_in_progress()) or '')
    elif action == 'match_memes': text = str(await _maybe_await(plugin._cmd_match_memes(arg)) or '')
    elif action == 'hot_24h': text = str(await _maybe_await(plugin._cmd_hot_24h()) or '')
    elif action == 'stale_hot': text = str(await _maybe_await(plugin._cmd_stale_hot()) or '')
    elif action == 'stale_rank': text = str(await _maybe_await(plugin._cmd_stale_rank()) or '')
    elif action == 'growth_rank': text = str(await _maybe_await(plugin._cmd_growth_rank()) or '')
    elif action == 'live_status': text = str(await _maybe_await(plugin._cmd_live_status()) or '')
    elif action == 'live_list': text = str(await _maybe_await(plugin._cmd_live_list()) or '')
    elif action == 'confirm':
        if hasattr(plugin, '_cmd_confirm'): text = str(await _maybe_await(plugin._cmd_confirm(event, arg)) or '')
        else: text = str(await _maybe_await(plugin._cmd_confirm_from_cache(event, arg)) or '')
    elif action == 'quick_lock':
        fn = getattr(plugin, '_cmd_quick_lock', None)
        text = str(await _maybe_await(fn(event, arg)) or '') if callable(fn) else '当前版本不支持快速锁定。'
    elif action == 'switch':
        if hasattr(plugin, '_cmd_switch'): text = str(await _maybe_await(plugin._cmd_switch(event, arg)) or '')
        else: text = str(await _maybe_await(plugin._cmd_confirm(event, arg)) or '')
    elif action == 'meme_push_preview':
        fn = getattr(plugin, '_cmd_meme_push_preview', None); text = str(await _maybe_await(fn()) or '') if callable(fn) else '暂时看不了推梗预览。'
    elif action == 'whats_on': text = str(await _maybe_await(plugin._cmd_whats_on()) or '')
    elif action == 'clear_pin': text = str(await _maybe_await(plugin._cmd_tonight_clear()) or '')
    elif action == 'tonight_set': text = str(await _maybe_await(plugin._cmd_tonight_set(event, arg)) or '')
    elif action == 'live_notify_on': text = str(await _maybe_await(plugin._cmd_live_notify_toggle(event, True)) or '')
    elif action == 'live_notify_off': text = str(await _maybe_await(plugin._cmd_live_notify_toggle(event, False)) or '')
    elif action == 'monitor_on': text = str(await _maybe_await(plugin._cmd_monitor_on()) or '')
    elif action == 'monitor_off': text = str(await _maybe_await(plugin._cmd_monitor_off()) or '')
    elif action == 'monitor_status': text = str(await _maybe_await(plugin._cmd_monitor_status()) or '')
    elif action == 'meme_on': text = str(await _maybe_await(plugin._cmd_meme_toggle(event, True)) or '')
    elif action == 'meme_off': text = str(await _maybe_await(plugin._cmd_meme_toggle(event, False)) or '')
    elif action == 'meme_status': text = str(await _maybe_await(plugin._cmd_meme_status(event)) or '')
    elif action == 'meme_bind_match': text = str(await _maybe_await(plugin._cmd_meme_bind_match(event, arg)) or '')
    elif action in ('schedule_card', 'recap_card', 'meme_card', 'prediction_card', 'welcome_card'):
        if action == 'schedule_card': rep = await _maybe_await(plugin._cmd_schedule_card())
        elif action == 'recap_card': rep = await _maybe_await(plugin._cmd_recap_card())
        elif action == 'meme_card': rep = await _maybe_await(plugin._cmd_meme_card(arg))
        elif action == 'prediction_card': rep = await _maybe_await(plugin._cmd_predict(event, ''))
        else: rep = await _maybe_await(plugin._cmd_welcome_card(event))
        if hasattr(rep, 'path'):
            p = getattr(rep, 'path', None)
            return (str(getattr(rep, 'text', '') or ''), str(p) if p else None)
        return (str(rep or ''), None)
    elif action in ('match_card', 'score'):
        render = getattr(plugin, '_match_card_reply', None)
        if callable(render):
            reply = await _maybe_await(render(arg)); path = getattr(reply, 'path', None)
            return (str(getattr(reply, 'text', '') or ''), str(path) if path else None)
        text = str(await _maybe_await(plugin._cmd_match_card(arg)) or '')
    elif action == 'help':
        fn = getattr(plugin, '_help_card_reply', None)
        if callable(fn):
            rep = await _maybe_await(fn()); text = str(getattr(rep, 'text', '') or ''); path = getattr(rep, 'path', None)
            if path: return (text, str(path))
        text = str(plugin._build_help_text(_tags_map(plugin)) or '')
    elif action == 'daily_top':
        fn = getattr(plugin, '_daily_top_card_reply', None)
        if callable(fn):
            rep = await _maybe_await(fn()); text = str(getattr(rep, 'text', '') or ''); path = getattr(rep, 'path', None)
            return (text, str(path) if path else None)
        text = '近 24 小时暂无热门烂梗。'
    else: raise ValueError(f'未知操作：{action}')
    return (str(text or ''), None)
async def run_dashboard_action(plugin: Any, payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict): raise ValueError('body must be object')
    action = str(payload.get('action') or '').strip()
    if action not in DASHBOARD_ACTIONS: raise ValueError(f"未知操作：{action or '(空)'}")
    arg = str(payload.get('arg') or ''); send = _parse_bool(payload.get('send', False)); gid, umo = ('', '')
    if any((payload.get(k) not in ('', None) for k in ('group_id', 'gid', 'umo'))): gid, umo = resolve_action_target(plugin, payload)
    if action in _GROUP_REQUIRED_ACTIONS and (not gid): raise ValueError('请先选择目标群')
    if send and (not umo): raise ValueError('找不到这个群，没有发送。')
    event = GroupEventShim(gid, umo); text, image_path = await invoke_dashboard_action(plugin, action, event, arg)
    result: Dict[str, Any] = {'ok': True, 'action': action, 'text': text, 'sent': False, 'group_id': gid, 'umo': umo if send else ''}
    if image_path:
        encoded = encode_image_file(image_path)
        if encoded:
            result['image_base64'], result['mime'] = encoded; result['image_name'] = Path(image_path).name
    if send:
        try:
            await send_dashboard_message(plugin, umo, text, image_path); result['sent'] = True
        except Exception as exc:
            result['send_error'] = str(exc); result['text'] = f'{text.rstrip()}\n（未发到群：{exc}）'
    if action in _STATE_ACTIONS:
        try:
            result['status'] = build_status_payload(plugin)
        except Exception: pass
    return result
def register_dashboard(plugin: Any) -> bool:
    context = getattr(plugin, 'context', None)
    if context is None or not hasattr(context, 'register_web_api'): return False
    try:
        from astrbot.api.web import error_response, json_response, request
    except Exception: return False
    async def dashboard_status():
        return json_response(build_status_payload(plugin))
    async def dashboard_config_get():
        return json_response(build_config_payload(plugin))
    async def dashboard_config_save():
        payload = await request.json(default={})
        try:
            result = apply_config_payload(plugin, payload if isinstance(payload, dict) else {})
            return json_response(result)
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception: return error_response('配置保存失败', status_code=500)
    async def dashboard_monitor():
        payload = await request.json(default={}); action = ''
        if isinstance(payload, dict): action = str(payload.get('action') or '')
        try:
            return json_response(apply_monitor_action(plugin, action))
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'monitor action failed: {exc}', status_code=500)
    async def dashboard_help():
        tags = {}
        try:
            tags = plugin._load_tags_map()
        except Exception: tags = {}
        text = plugin._build_help_text(tags)
        return json_response({'help': text})
    async def dashboard_daily_top_groups_save():
        payload = await request.json(default={})
        try:
            result = apply_daily_top_groups(plugin, payload if isinstance(payload, dict) else {})
            return json_response(result)
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'save daily top groups failed: {exc}', status_code=500)
    async def dashboard_daily_top_preview():
        try:
            result = await plugin._daily_top_preview_payload()
            return json_response(result)
        except Exception as exc: return error_response(f'preview failed: {exc}', status_code=500)
    async def dashboard_group_update():
        payload = await request.json(default={})
        try:
            return json_response(apply_group_update(plugin, payload if isinstance(payload, dict) else {}))
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'save group failed: {exc}', status_code=500)
    async def dashboard_card_preview():
        payload = await request.json(default={}); kind = str(payload.get('kind') or '') if isinstance(payload, dict) else ''
        theme = str(payload.get('theme') or '') if isinstance(payload, dict) else ''
        try:
            return json_response(await plugin._card_preview_payload(kind, theme=theme))
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(str(exc) or '这张卡暂时画不出来', status_code=500)
    async def dashboard_groups_save():
        payload = await request.json(default={})
        if not isinstance(payload, dict): payload = {}
        kind = str(payload.get('kind') or '').strip()
        try:
            result = apply_optin_groups(plugin, kind, payload)
            return json_response(result)
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'save groups failed: {exc}', status_code=500)
    async def dashboard_action():
        payload = await request.json(default={})
        try:
            result = await run_dashboard_action(plugin, payload if isinstance(payload, dict) else {})
            return json_response(result)
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'action failed: {exc}', status_code=500)
    async def dashboard_telemetry():
        return json_response({'telemetry': plugin._telemetry.snapshot() if hasattr(plugin, '_telemetry') else {}, 'danmaku_radar': plugin._danmaku_velocity_snapshot() if hasattr(plugin, '_danmaku_velocity_snapshot') else {}, 'predictions': plugin._predictions.overview_snapshot() if hasattr(plugin, '_predictions') else {}, 'team_watch': plugin._team_watch.all_groups() if hasattr(plugin, '_team_watch') else {}})
    async def dashboard_groups_batch():
        payload = await request.json(default={})
        if not isinstance(payload, dict): return error_response('body must be object', status_code=400)
        field = str(payload.get('field') or '').strip()
        if field not in ('live_notify', 'meme_push', 'daily_top', 'cards'): return error_response('invalid field', status_code=400)
        try:
            enabled = _parse_bool(payload.get('enabled')); groups = build_group_table(plugin)
            for row in groups:
                gid = str(row.get('group_id') or '')
                if gid: apply_group_update(plugin, {'group_id': gid, 'field': field, 'enabled': enabled})
            return json_response({'ok': True, 'groups': build_group_table(plugin), 'status': build_status_payload(plugin)})
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'batch update failed: {exc}', status_code=500)
    async def dashboard_doctor():
        try:
            try:
                from .doctor import run_doctor
            except ImportError: from doctor import run_doctor
            return json_response(run_doctor(plugin))
        except Exception as exc: return error_response(f'doctor failed: {exc}', status_code=500)
    async def dashboard_preset():
        payload = await request.json(default={}); pid = str(payload.get('preset') or '') if isinstance(payload, dict) else ''
        try:
            try:
                from .presets import preset_config_patch
            except ImportError: from presets import preset_config_patch
            patch, spec = preset_config_patch(pid); res = apply_config_payload(plugin, {'config': patch})
            return json_response({'ok': True, 'preset': spec['id'], 'name': spec['name'], 'tagline': spec['tagline'], 'changed': res.get('changed', []), 'config': res.get('config', {}), 'status': build_status_payload(plugin)})
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'preset failed: {exc}', status_code=500)
    async def dashboard_aliases_get():
        try:
            try:
                from . import team_aliases
            except ImportError: import team_aliases
            return json_response({'user_aliases': team_aliases.load_user_aliases(), 'builtin_count': len(team_aliases.default_index().teams)})
        except Exception as exc: return error_response(f'aliases load failed: {exc}', status_code=500)
    async def dashboard_aliases_post():
        payload = await request.json(default={})
        if not isinstance(payload, dict): return error_response('body must be object', status_code=400)
        action = str(payload.get('action') or 'add').strip().lower(); team = str(payload.get('team') or '').strip()
        alias = str(payload.get('alias') or '').strip()
        try:
            try:
                from . import team_aliases
            except ImportError: import team_aliases
            if action == 'remove':
                removed = team_aliases.remove_user_alias(team, alias)
                return json_response({'ok': True, 'removed': removed, 'user_aliases': team_aliases.load_user_aliases()})
            canon, added = team_aliases.add_user_alias(team, alias)
            return json_response({'ok': True, 'team': canon, 'alias': added, 'user_aliases': team_aliases.load_user_aliases()})
        except ValueError as exc: return error_response(str(exc), status_code=400)
        except Exception as exc: return error_response(f'aliases update failed: {exc}', status_code=500)
    async def dashboard_group_quiet():
        payload = await request.json(default={})
        if not isinstance(payload, dict): return error_response('body must be object', status_code=400)
        try:
            gid, _ = _target(plugin, payload); mins = int(payload.get('minutes') or 0)
        except (TypeError, ValueError): return error_response('请选择有效 QQ 群并填写分钟数', status_code=400)
        qm = getattr(plugin, '_quiet_mode', None)
        if qm is None or not gid: return error_response('invalid quiet request', status_code=400)
        if mins <= 0: msg = qm.unmute(gid)
        else: _, msg = qm.mute(gid, mins)
        return json_response({'ok': True, 'message': msg, 'quiet_groups': qm.active_map(), 'status': build_status_payload(plugin)})
    async def dashboard_group_mode():
        payload = await request.json(default={})
        if not isinstance(payload, dict): return error_response('body must be object', status_code=400)
        gid = str(payload.get('group_id') or '').strip(); mode = str(payload.get('mode') or '').strip()
        if not is_allowed_group_id(gid): return error_response('请输入有效的 QQ 群号', status_code=400)
        if gid not in {g["group_id"] for g in build_group_table(plugin)}:
            return error_response("请先添加订阅群", status_code=400)
        if mode not in ("inherit", "low", "balanced", "high"):
            return error_response("无效的推送模式", status_code=400)
        try:
            msg = plugin._set_group_mode(gid, mode)
            return json_response({'ok': True, 'message': msg, 'status': build_status_payload(plugin)})
        except Exception as exc: return error_response(f'group mode update failed: {exc}', status_code=500)
    routes = [(f'/{PLUGIN_NAME}/dashboard/status', dashboard_status, ['GET'], 'sb6657 dashboard status'), (f'/{PLUGIN_NAME}/dashboard/telemetry', dashboard_telemetry, ['GET'], 'sb6657 dashboard telemetry & radar'), (f'/{PLUGIN_NAME}/dashboard/groups/batch', dashboard_groups_batch, ['POST'], 'sb6657 batch update group switches'), (f'/{PLUGIN_NAME}/dashboard/doctor', dashboard_doctor, ['GET'], 'sb6657 self-diagnostic doctor'), (f'/{PLUGIN_NAME}/dashboard/preset', dashboard_preset, ['POST'], 'sb6657 apply scene preset'), (f'/{PLUGIN_NAME}/dashboard/aliases', dashboard_aliases_get, ['GET'], 'sb6657 get custom team aliases'), (f'/{PLUGIN_NAME}/dashboard/aliases', dashboard_aliases_post, ['POST'], 'sb6657 update custom team aliases'), (f'/{PLUGIN_NAME}/dashboard/groups/quiet', dashboard_group_quiet, ['POST'], 'sb6657 group quiet mode toggle'), (f'/{PLUGIN_NAME}/dashboard/groups/mode', dashboard_group_mode, ['POST'], 'sb6657 per-group frequency mode'), (f'/{PLUGIN_NAME}/dashboard/config', dashboard_config_get, ['GET'], 'sb6657 dashboard config get'), (f'/{PLUGIN_NAME}/dashboard/config/save', dashboard_config_save, ['POST'], 'sb6657 dashboard config save'), (f'/{PLUGIN_NAME}/dashboard/monitor', dashboard_monitor, ['POST'], 'sb6657 dashboard monitor'), (f'/{PLUGIN_NAME}/dashboard/help', dashboard_help, ['GET'], 'sb6657 dashboard help'), (f'/{PLUGIN_NAME}/dashboard/daily_top/groups', dashboard_daily_top_groups_save, ['POST'], 'sb6657 daily top groups save'), (f'/{PLUGIN_NAME}/dashboard/daily_top/preview', dashboard_daily_top_preview, ['GET'], 'sb6657 daily top preview image'), (f'/{PLUGIN_NAME}/dashboard/groups', dashboard_groups_save, ['POST'], 'sb6657 opt-in groups save'), (f'/{PLUGIN_NAME}/dashboard/groups/update', dashboard_group_update, ['POST'], 'sb6657 group table single switch'), (f'/{PLUGIN_NAME}/dashboard/cards/preview', dashboard_card_preview, ['POST'], 'sb6657 card preview (panel only)'), (f'/{PLUGIN_NAME}/dashboard/action', dashboard_action, ['POST'], 'sb6657 dashboard debug action')]
    for route, handler, methods, desc in routes: context.register_web_api(route, handler, methods, desc)
    return True
