from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence
try:
    from .douyu_live import RoomSnapshot, format_status_text as format_douyu_status_text
    from .douyin_live import DouyinSnapshot, format_douyin_status_text, live_url as douyin_live_url
except ImportError:
    from douyu_live import RoomSnapshot, format_status_text as format_douyu_status_text
    from douyin_live import DouyinSnapshot, format_douyin_status_text, live_url as douyin_live_url
PLATFORM_DOUYU = 'douyu'; PLATFORM_DOUYIN = 'douyin'; ALL_PLATFORMS = (PLATFORM_DOUYU, PLATFORM_DOUYIN)
_LABEL = {PLATFORM_DOUYU: '斗鱼', PLATFORM_DOUYIN: '抖音'}
def parse_live_platforms(raw: Any, default: str='douyu,douyin') -> List[str]:
    text = str(raw if raw is not None else default).strip().lower()
    if not text: text = default
    aliases = {'douyu': PLATFORM_DOUYU, '斗鱼': PLATFORM_DOUYU, 'douyin': PLATFORM_DOUYIN, '抖音': PLATFORM_DOUYIN, 'dy': PLATFORM_DOUYIN}; out: List[str] = []
    for part in text.replace(';', ',').replace('，', ',').replace('|', ',').split(','):
        key = aliases.get(part.strip())
        if key and key not in out: out.append(key)
    return out or [PLATFORM_DOUYU, PLATFORM_DOUYIN]
@dataclass
class CombinedSnapshot:
    enabled: List[str]; douyu: Optional[RoomSnapshot] = None; douyin: Optional[DouyinSnapshot] = None; errors: Dict[str, str] = field(default_factory=dict)
    @property
    def usable(self) -> bool:
        if PLATFORM_DOUYU in self.enabled and self.douyu is not None: return True
        if PLATFORM_DOUYIN in self.enabled and self.douyin is not None: return True
        return False
    @property
    def live_platforms(self) -> List[str]:
        names: List[str] = []
        if self.douyu is not None and self.douyu.is_live: names.append(PLATFORM_DOUYU)
        if self.douyin is not None and self.douyin.is_live: names.append(PLATFORM_DOUYIN)
        return names
    @property
    def is_live(self) -> bool:
        return bool(self.live_platforms)
    @property
    def uncertain(self) -> bool:
        return not self.is_live and bool(self.errors) and (not self._all_enabled_ok_offline())
    def _all_enabled_ok_offline(self) -> bool:
        for p in self.enabled:
            if p in self.errors: return False
            if p == PLATFORM_DOUYU and self.douyu is None: return False
            if p == PLATFORM_DOUYIN and self.douyin is None: return False
        return not self.is_live
    def platform_label(self) -> str:
        live = self.live_platforms
        if not live: return '+'.join((_LABEL[p] for p in self.enabled if p in _LABEL)) or '直播'
        return '+'.join((_LABEL[p] for p in live))
    def primary_url(self, *, douyu_short_id: str='6657', douyin_web_rid: str='') -> str:
        urls = self.live_urls(douyu_short_id=douyu_short_id, douyin_web_rid=douyin_web_rid)
        if not urls:
            if PLATFORM_DOUYIN in self.enabled:
                rid = douyin_web_rid or (self.douyin.web_rid if self.douyin else '')
                if rid: return douyin_live_url(rid)
            if PLATFORM_DOUYU in self.enabled: return f'https://www.douyu.com/{douyu_short_id}'
            return ''
        if len(urls) == 1: return urls[0][1]
        return '\n'.join((f'{_LABEL[p]} {u}' for p, u in urls))
    def live_urls(self, *, douyu_short_id: str='6657', douyin_web_rid: str='') -> List[tuple]:
        out = []
        if self.douyu is not None and self.douyu.is_live: out.append((PLATFORM_DOUYU, f'https://www.douyu.com/{douyu_short_id}'))
        if self.douyin is not None and self.douyin.is_live:
            rid = douyin_web_rid or self.douyin.web_rid; out.append((PLATFORM_DOUYIN, douyin_live_url(rid)))
        return out
    def room_name(self) -> str:
        if self.douyin is not None and self.douyin.is_live and self.douyin.room_name: return self.douyin.room_name
        if self.douyu is not None and self.douyu.is_live and self.douyu.room_name: return self.douyu.room_name
        if self.douyin is not None and self.douyin.room_name: return self.douyin.room_name
        if self.douyu is not None and self.douyu.room_name: return self.douyu.room_name
        return ''
    def owner_name(self) -> str:
        if self.douyin is not None and self.douyin.owner_name: return self.douyin.owner_name
        if self.douyu is not None and self.douyu.owner_name: return self.douyu.owner_name
        return ''
    def primary_rid(self) -> str:
        if self.douyin is not None and self.douyin.is_live: return self.douyin.web_rid
        if self.douyu is not None and self.douyu.is_live: return str(self.douyu.rid)
        if self.douyin is not None: return self.douyin.web_rid
        if self.douyu is not None: return str(self.douyu.rid)
        return ''
def format_combined_status_text(snap: CombinedSnapshot, *, douyu_short_id: str='6657', douyin_web_rid: str='') -> str:
    lines = [f"综合状态：{('真实开播中（' + snap.platform_label() + '）' if snap.is_live else '未开播')}", f"检测平台：{', '.join((_LABEL.get(p, p) for p in snap.enabled))}（任一真实开播即算开播）"]
    if PLATFORM_DOUYU in snap.enabled:
        if snap.douyu is not None:
            lines.append('—— 斗鱼 ——'); lines.append(format_douyu_status_text(snap.douyu, douyu_short_id))
        elif PLATFORM_DOUYU in snap.errors: lines.append(f'—— 斗鱼 ——\n查询失败：{snap.errors[PLATFORM_DOUYU]}')
    if PLATFORM_DOUYIN in snap.enabled:
        if snap.douyin is not None:
            lines.append('—— 抖音 ——'); lines.append(format_douyin_status_text(snap.douyin))
        elif PLATFORM_DOUYIN in snap.errors: lines.append(f'—— 抖音 ——\n查询失败：{snap.errors[PLATFORM_DOUYIN]}')
    if snap.uncertain: lines.append('说明：有平台查询失败且没有确认开播，本轮不作为下播。')
    return '\n'.join(lines)
def render_combined_message(template: str, *, snap: CombinedSnapshot, douyu_short_id: str='6657', douyin_web_rid: str='', default: str='') -> str:
    text = template or default or '玩机器开播了：{url}'; url = snap.primary_url(douyu_short_id=douyu_short_id, douyin_web_rid=douyin_web_rid)
    douyu_url = f'https://www.douyu.com/{douyu_short_id}'; dy_rid = douyin_web_rid or (snap.douyin.web_rid if snap.douyin else '')
    douyin_url = douyin_live_url(dy_rid) if dy_rid else ''; rid = snap.primary_rid()
    return text.replace('{url}', url).replace('{room_name}', snap.room_name() or '').replace('{owner}', snap.owner_name() or '').replace('{short_id}', str(douyu_short_id)).replace('{rid}', str(rid)).replace('{platform}', snap.platform_label()).replace('{douyu_url}', douyu_url).replace('{douyin_url}', douyin_url).strip()
def format_short_status(snap: CombinedSnapshot, *, douyu_short_id: str='6657', douyin_web_rid: str='', watching: str='') -> str:
    if snap.is_live:
        urls = snap.live_urls(douyu_short_id=douyu_short_id, douyin_web_rid=douyin_web_rid); where = '、'.join((_LABEL[p] for p, _ in urls))
        title = snap.room_name(); lines = [f'玩机器正在{where}直播' + (f'：{title}' if title else '')]
        if len(urls) == 1: lines.append(urls[0][1])
        else: lines.extend((f'{_LABEL[p]} {u}' for p, u in urls))
        if watching: lines.append(f'在看：{watching}')
        return '\n'.join(lines)
    if snap.uncertain: return '直播状态暂时查不到，稍后再试。'
    return '玩机器现在没有直播。'
