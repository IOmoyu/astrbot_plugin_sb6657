"""Smart command intent suggestion ('猜你想发'), LRU-cached."""
from __future__ import annotations
import difflib
from functools import lru_cache
from typing import Dict, List, Optional, Tuple
KNOWN_COMMANDS: Dict[str, str] = {
    "赛况": "查看比赛状态与已结束的系列比分（需配置数据源）", "比分": "查看比赛状态与已结束的系列比分（需配置数据源）",
    "赛程": "查看 CS2 重点赛程图卡", "今晚赛程": "查看 CS2 重点赛程图卡",
    "换": "切换在看比赛，如 6657 换 小蜜蜂",
    "开播状态": "查看斗鱼与抖音实时开播状态", "开播提醒": "开启或关闭本群开播提醒，如 6657 开播提醒 开",
    "推梗": "开关本群自动推梗或查看状态，如 6657 推梗 关",
    "梗图": "生成单条烂梗视觉卡片，如 6657 梗图 热门",
    "热度": "查看实时弹幕流速与热词战报卡", "战报": "查看实时弹幕流速与热词战报卡",
    "押": "参与当前比赛胜负竞猜，如 6657 押 小蜜蜂", "毒奶": "参与当前比赛胜负竞猜，如 6657 毒奶 G2",
    "竞猜": "查看当前比赛本群支持率", "毒奶榜": "查看本群预言家与毒奶王排行榜",
    "关注队伍": "订阅主队开赛提醒，如 6657 关注队伍 小蜜蜂", "取消关注": "取消订阅某支队伍",
    "关注列表": "查看本群已关注的主队", "查队": "查询战队中文外号与近期赛程",
    "加外号": "为战队添加自定义中文外号，如 6657 加外号 Vitality 蜜蜂哥",
    "静音": "临时暂停本群自动推送，如 6657 静音 30", "解除静音": "立即恢复本群自动推送",
    "模式": "设置本群模式（跟随全局 / 低频 / 均衡 / 高频）",
    "体检": "诊断插件运行与本群订阅状态", "新手": "查看 10 秒上手小卡",
    "搜烂梗": "按关键词搜索烂梗，如 6657 搜烂梗 ZywOo",
    "热门": "近 24 小时最热烂梗", "热榜": "历史热门烂梗榜", "烂榜": "经典烂梗榜",
    "梗师榜": "站内梗师经验榜", "大赛": "当前重点大赛列表（需配置数据源）", "进行中": "正在进行中的赛事（需配置数据源）",
    "help": "完整指令表与 tag 列表",
}
_CMD_KEYS: Tuple[str, ...] = tuple(KNOWN_COMMANDS.keys())
_DIRECT_TYPO_MAP: Dict[str, str] = {
    "赛矿": "赛况", "赛宽": "赛况", "赛成": "赛程", "赛称": "赛程", "比芬": "比分",
    "开博": "开播状态", "开播": "开播状态", "推更": "推梗", "推耿": "推梗",
    "更图": "梗图", "耿图": "梗图", "静因": "静音", "勿扰": "静音",
    "独奶": "毒奶", "读奶": "毒奶", "竞猜榜": "毒奶榜",
    "怎么用": "新手", "教程": "新手", "指南": "新手", "菜单": "新手",
    "诊断": "体检", "自检": "体检",
}
@lru_cache(maxsize=512)
def _suggest_cached(token: str, limit: int) -> Tuple[Tuple[str, str], ...]:
    if token in _DIRECT_TYPO_MAP:
        hit = _DIRECT_TYPO_MAP[token]
        return ((hit, KNOWN_COMMANDS[hit]),)
    matches = difflib.get_close_matches(token, _CMD_KEYS, n=limit, cutoff=0.45)
    if len(matches) < limit and len(token) >= 2:
        for k in _CMD_KEYS:
            if k not in matches and (token in k or k in token):
                matches.append(k)
                if len(matches) >= limit:
                    break
    return tuple((m, KNOWN_COMMANDS[m]) for m in matches[:limit])
def suggest_commands(raw_cmd: str, *, limit: int = 3) -> List[Tuple[str, str]]:
    s = (raw_cmd or "").strip()
    if not s:
        return []
    return list(_suggest_cached(s.split()[0], limit))
def format_suggestion_reply(raw_cmd: str) -> Optional[str]:
    hits = suggest_commands(raw_cmd, limit=3)
    if not hits:
        return None
    lines = [f"没找到指令「{raw_cmd[:20]}」，你是不是想发："]; lines.extend(f"• 6657 {cmd} — {desc}" for cmd, desc in hits)
    lines.append("（发「6657 新手」看 10 秒上手小卡，发「6657 help」看完整指令表）")
    return "\n".join(lines)
