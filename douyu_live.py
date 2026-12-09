from __future__ import annotations
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional
@dataclass
class RoomSnapshot:
    rid: str; is_live: bool; is_loop: Optional[bool]; room_name: str; owner_name: str; cate_name: str; source: str; raw_status: Any = None
    show_time: Optional[int] = None
class LiveEdgeDetector:
    def __init__(self) -> None:
        self.was_live: Optional[bool] = None; self.session_notified: bool = False; self.last_notify_ts: Optional[float] = None
        self.last_offline_notify_ts: Optional[float] = None; self.session_offline_notified: bool = False
    def update(self, is_live: bool, now: float, cooldown_sec: float) -> Optional[str]:
        edge: Optional[str] = None
        if self.was_live is None:
            self.was_live = bool(is_live)
            if self.was_live: self.session_notified = True
            else: self.session_offline_notified = True
            return None
        cooldown = max(0.0, float(cooldown_sec)); online_cooled = self.last_notify_ts is None or now - self.last_notify_ts >= cooldown
        offline_cooled = self.last_offline_notify_ts is None or now - self.last_offline_notify_ts >= cooldown
        if is_live:
            if not self.session_notified and online_cooled and offline_cooled:
                edge = 'online'; self.last_notify_ts = now; self.session_notified = True; self.session_offline_notified = False
        elif self.was_live:
            opened_since_offline = self.last_notify_ts is not None and (self.last_offline_notify_ts is None or self.last_notify_ts > self.last_offline_notify_ts)
            if opened_since_offline or (not self.session_offline_notified and offline_cooled):
                edge = 'offline'; self.last_offline_notify_ts = now
            self.session_offline_notified = True; self.session_notified = False
        self.was_live = bool(is_live)
        return edge
    def update_online_only(self, is_live: bool, now: float, cooldown_sec: float) -> bool: return self.update(is_live, now, cooldown_sec) == 'online'
    def reset(self) -> None:
        self.was_live = None; self.session_notified = False; self.last_notify_ts = None; self.last_offline_notify_ts = None
        self.session_offline_notified = False
def _http_get_json(url: str, timeout: float=12.0) -> Any:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; astrbot-sb6657/0.5)', 'Accept': 'application/json,text/plain,*/*'}, method='GET')
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode('utf-8', errors='replace')
    if not raw or raw.lstrip().startswith('<!'): raise OSError(f'non-json response from {url}')
    return json.loads(raw)
def _coerce_show_time(val: Any) -> Optional[int]:
    try:
        n = int(val)
    except Exception: return None
    return n if n > 0 else None
def fetch_room_betard(rid: str, timeout: float=12.0) -> RoomSnapshot:
    rid = str(rid).strip(); data = _http_get_json(f'https://www.douyu.com/betard/{rid}', timeout=timeout)
    room = data.get('room') if isinstance(data, dict) else None
    if not isinstance(room, dict): raise OSError('betard: missing room object')
    show_status = room.get('show_status')
    try:
        show_i = int(show_status)
    except Exception: show_i = 0
    video_loop = room.get('videoLoop')
    try:
        loop_i = int(video_loop) if video_loop is not None else 0
    except Exception: loop_i = 0
    is_loop = loop_i == 1; is_live = show_i == 1 and (not is_loop)
    return RoomSnapshot(rid=str(room.get('room_id') or rid), is_live=is_live, is_loop=is_loop, room_name=str(room.get('room_name') or '').strip(), owner_name=str(room.get('nickname') or room.get('owner_name') or '').strip(), cate_name=str(room.get('second_lvl_name') or room.get('cate_name') or '').strip(), source='betard', raw_status={'show_status': show_status, 'videoLoop': video_loop}, show_time=_coerce_show_time(room.get('show_time')))
def fetch_room_open_api(rid: str, timeout: float=12.0) -> RoomSnapshot:
    rid = str(rid).strip(); data = _http_get_json(f'https://open.douyucdn.cn/api/RoomApi/room/{rid}', timeout=timeout)
    if not isinstance(data, dict) or data.get('error') not in (0, '0', None): raise OSError(f'open api error: {data!r}'[:200])
    room = data.get('data')
    if not isinstance(room, dict): raise OSError('open api: missing data')
    status = room.get('room_status'); is_live = str(status) == '1'
    return RoomSnapshot(rid=str(room.get('room_id') or rid), is_live=is_live, is_loop=None, room_name=str(room.get('room_name') or '').strip(), owner_name=str(room.get('owner_name') or '').strip(), cate_name=str(room.get('cate_name') or '').strip(), source='open', raw_status={'room_status': status, 'online': room.get('online')})
def fetch_room_status(rid: str, timeout: float=12.0) -> RoomSnapshot:
    try:
        return fetch_room_betard(rid, timeout=timeout)
    except Exception: return fetch_room_open_api(rid, timeout=timeout)
def format_status_text(snap: RoomSnapshot, short_id: str) -> str:
    url = f'https://www.douyu.com/{short_id}'; bits = [f'房间 {short_id} (rid {snap.rid})', f'链接 {url}']
    if snap.owner_name: bits.append(f'主播 {snap.owner_name}')
    if snap.room_name: bits.append(f'标题 {snap.room_name}')
    if snap.cate_name: bits.append(f'分区 {snap.cate_name}')
    if snap.is_live: state = '真实开播中'
    elif snap.is_loop: state = '视频轮播中（不算真实开播）'
    else: state = '未开播'
    bits.append(f'状态 {state}'); bits.append(f'数据源 {snap.source}')
    return '\n'.join(bits)
def _normalize_match_text(s: str) -> str:
    s = (s or '').lower()
    for ch in (' ', '\t', '\n', '-', '_', '·', '—', '–', ':', '：', '/', '|', '【', '】', '[', ']'): s = s.replace(ch, '')
    return s.strip()
