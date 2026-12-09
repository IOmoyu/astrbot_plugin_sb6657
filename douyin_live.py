from __future__ import annotations
import http.cookiejar
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional
DOUYIN_WEB_RID_DEFAULT = '67876457927'; DOUYIN_SEC_UID_DEFAULT = 'MS4wLjABAAAAKA36rSNJ4BxHeHxre71S1L0Tt8F4v_II7Yk9nBloUQ8'
DOUYIN_UNIQUE_ID_PUBLIC = 'csgo6657'; DOUYIN_NICKNAME = '玩机器CSGO'
_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'; STATUS_LIVE = 2
@dataclass
class DouyinSnapshot:
    web_rid: str; is_live: bool; is_loop: Optional[bool]; is_replay: Optional[bool]; room_name: str; owner_name: str; cate_name: str; source: str; url: str
    room_id_str: str = ''; sec_uid: str = ''; user_id: str = ''; user_count: str = ''; raw_status: Any = None; reason: str = ''; platform: str = 'douyin'
    show_time: Optional[int] = None
    @property
    def rid(self) -> str:
        return self.web_rid
def live_url(web_rid: str) -> str:
    rid = str(web_rid or '').strip()
    return f'https://live.douyin.com/{rid}' if rid else 'https://live.douyin.com/'
def _opener(cookie_jar: Optional[http.cookiejar.CookieJar]=None):
    jar = cookie_jar if cookie_jar is not None else http.cookiejar.CookieJar()
    return (urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)), jar)
def _read_ttwid(jar: http.cookiejar.CookieJar) -> str:
    for c in jar:
        if c.name == 'ttwid' and c.value: return str(c.value)
    return ''
def obtain_ttwid(timeout: float=12.0, *, existing: str='') -> str:
    jar = http.cookiejar.CookieJar()
    if existing:
        dummy = http.cookiejar.Cookie(version=0, name='ttwid', value=existing, port=None, port_specified=False, domain='.douyin.com', domain_specified=True, domain_initial_dot=True, path='/', path_specified=True, secure=True, expires=None, discard=True, comment=None, comment_url=None, rest={})
        jar.set_cookie(dummy)
    opener, jar = _opener(jar)
    req = urllib.request.Request('https://live.douyin.com/', headers={'User-Agent': _UA, 'Accept': 'text/html,application/xhtml+xml;q=0.9,*/*;q=0.8', 'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8', 'Accept-Encoding': 'identity'}, method='GET')
    with opener.open(req, timeout=timeout) as resp:
        resp.read(64)
    return _read_ttwid(jar) or existing
def _enter_url(web_rid: str) -> str:
    params = {'aid': '6383', 'app_name': 'douyin_web', 'live_id': '1', 'device_platform': 'web', 'language': 'zh-CN', 'browser_language': 'zh-CN', 'browser_platform': 'Win32', 'browser_name': 'Chrome', 'browser_version': '122.0.0.0', 'web_rid': web_rid}
    return 'https://live.douyin.com/webcast/room/web/enter/?' + urllib.parse.urlencode(params)
def _http_get_json(url: str, *, timeout: float, referer: str, ttwid: str) -> Any:
    headers = {'User-Agent': _UA, 'Accept': 'application/json,text/plain,*/*', 'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8', 'Accept-Encoding': 'identity', 'Referer': referer}
    if ttwid: headers['Cookie'] = f'ttwid={ttwid}'
    req = urllib.request.Request(url, headers=headers, method='GET')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode('utf-8', errors='replace')
    if not raw: raise OSError('empty body from douyin enter (need ttwid or risk-control)')
    if raw.lstrip().startswith('<!'): raise OSError('non-json response from douyin enter')
    return json.loads(raw)
def _has_pull_stream(stream_url: Any) -> bool:
    if not isinstance(stream_url, dict) or not stream_url: return False
    hls = stream_url.get('hls_pull_url')
    if isinstance(hls, str) and hls.startswith('http'): return True
    for key in ('flv_pull_url', 'hls_pull_url_map'):
        val = stream_url.get(key)
        if isinstance(val, dict):
            for item in val.values():
                if isinstance(item, str) and item.startswith('http'): return True
        elif isinstance(val, str) and val.startswith('http'): return True
    return False
def _is_seekable_replay(room: dict) -> bool:
    auth = room.get('room_auth')
    if not isinstance(auth, dict): return False
    seek = auth.get('Seek')
    return seek in (1, True, '1')
def parse_enter_payload(data: Any, *, web_rid: str) -> DouyinSnapshot:
    url = live_url(web_rid)
    empty = DouyinSnapshot(web_rid=web_rid, is_live=False, is_loop=False, is_replay=False, room_name='', owner_name='', cate_name='', source='enter', url=url, raw_status=None, reason='empty or invalid payload')
    if not isinstance(data, dict): return empty
    if data.get('status_code') not in (0, '0', None):
        empty.reason = f"status_code={data.get('status_code')}"; empty.raw_status = {'status_code': data.get('status_code')}
        return empty
    body = data.get('data') if isinstance(data.get('data'), dict) else {}; prompts = body.get('prompts')
    user = body.get('user') if isinstance(body.get('user'), dict) else {}; rooms = body.get('data'); owner_name = str(user.get('nickname') or '').strip()
    sec_uid = str(user.get('sec_uid') or '').strip(); user_id = str(user.get('id_str') or user.get('id') or '').strip()
    if isinstance(prompts, str) and '直播已结束' in prompts:
        return DouyinSnapshot(web_rid=web_rid, is_live=False, is_loop=False, is_replay=False, room_name='', owner_name=owner_name, cate_name='', source='enter', url=url, room_id_str='', sec_uid=sec_uid, user_id=user_id, raw_status={'prompts': prompts, 'room_status': body.get('room_status')}, reason='prompts=直播已结束')
    if not isinstance(rooms, list) or not rooms or (not isinstance(rooms[0], dict)):
        return DouyinSnapshot(web_rid=web_rid, is_live=False, is_loop=False, is_replay=False, room_name='', owner_name=owner_name, cate_name='', source='enter', url=url, sec_uid=sec_uid, user_id=user_id, raw_status={'room_status': body.get('room_status'), 'prompts': prompts}, reason='no room data (offline or ended)')
    room = rooms[0]; owner = room.get('owner') if isinstance(room.get('owner'), dict) else {}
    owner_name = str(owner.get('nickname') or owner_name).strip(); sec_uid = str(owner.get('sec_uid') or sec_uid).strip()
    user_id = str(owner.get('id_str') or user_id).strip(); title = str(room.get('title') or '').strip()
    stats = room.get('stats') if isinstance(room.get('stats'), dict) else {}
    user_count = str(room.get('user_count_str') or stats.get('user_count_str') or '').strip()
    try:
        status_i = int(room.get('status'))
    except Exception: status_i = 0
    has_stream = _has_pull_stream(room.get('stream_url')); is_replay = _is_seekable_replay(room)
    is_live = status_i == STATUS_LIVE and has_stream and (not is_replay)
    if status_i != STATUS_LIVE: reason = f'status={status_i}, not live'
    elif not has_stream: reason = 'status=2 but no pull stream (not treated as true live)'
    elif is_replay: reason = 'seekable replay (room_auth.Seek=1), not true live'
    else: reason = 'status=2 with pull stream'
    return DouyinSnapshot(web_rid=web_rid, is_live=is_live, is_loop=is_replay, is_replay=is_replay, room_name=title, owner_name=owner_name, cate_name='', source='enter', url=url, room_id_str=str(room.get('id_str') or '').strip(), sec_uid=sec_uid, user_id=user_id, user_count=user_count, raw_status={'status': room.get('status'), 'status_str': room.get('status_str'), 'parent_room_status': body.get('room_status'), 'has_stream': has_stream, 'seek': (room.get('room_auth') or {}).get('Seek') if isinstance(room.get('room_auth'), dict) else None, 'user_count_str': user_count}, reason=reason)
def fetch_douyin_room_status(web_rid: str, timeout: float=12.0, *, ttwid: str='', ttwid_cache: Optional[dict]=None) -> DouyinSnapshot:
    web_rid = str(web_rid or '').strip()
    if not web_rid: raise OSError('missing douyin web_rid')
    cached = ''
    if ttwid_cache and ttwid_cache.get('ttwid'): cached = str(ttwid_cache.get('ttwid') or '')
    token = ttwid or cached
    if not token:
        token = obtain_ttwid(timeout=timeout)
        if ttwid_cache is not None: ttwid_cache['ttwid'] = token
    if not token: raise OSError('could not obtain anonymous ttwid from live.douyin.com')
    url = _enter_url(web_rid); referer = live_url(web_rid)
    try:
        payload = _http_get_json(url, timeout=timeout, referer=referer, ttwid=token)
    except OSError as exc:
        if 'empty body' in str(exc) or 'need ttwid' in str(exc):
            token = obtain_ttwid(timeout=timeout)
            if ttwid_cache is not None: ttwid_cache['ttwid'] = token
            if not token: raise
            payload = _http_get_json(url, timeout=timeout, referer=referer, ttwid=token)
        else: raise
    else:
        if ttwid_cache is not None: ttwid_cache['ttwid'] = token
    return parse_enter_payload(payload, web_rid=web_rid)
def format_douyin_status_text(snap: DouyinSnapshot) -> str:
    bits = [f'抖音房间 web_rid {snap.web_rid}', f'链接 {snap.url}']
    if snap.owner_name: bits.append(f'主播 {snap.owner_name}')
    if snap.sec_uid: bits.append(f'sec_uid {snap.sec_uid}')
    if snap.room_name: bits.append(f'标题 {snap.room_name}')
    if snap.user_count: bits.append(f'在线 {snap.user_count}')
    if snap.is_live: state = '真实开播中'
    elif snap.is_replay: state = '回放/可拖动录像（不算真实开播）'
    else: state = '未开播'
    bits.append(f'状态 {state}')
    if snap.reason: bits.append(f'判定 {snap.reason}')
    bits.append(f'数据源 {snap.source}')
    return '\n'.join(bits)
