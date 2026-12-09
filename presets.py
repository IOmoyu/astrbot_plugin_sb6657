"""Frequency-based Scene Modes (低频 / 均衡 / 高频)."""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
_BASE_CFG = {
    "live_notify_enabled_global": True, "map_end_push_enabled": True,
    "watch_card_push_enabled": False, "daily_top_enabled": True, "team_watch_enabled": True,
}
PRESETS: Dict[str, Dict[str, Any]] = {
    "low": {
        "id": "low", "name": "低频",
        "tagline": "开播提醒 + 系列终局卡，零弹幕刷屏",
        "aliases": ("低频", "低频模式", "安静", "安静观赛", "静音观赛", "极简", "省心", "low", "quiet"),
        "config": {**_BASE_CFG, "meme_push_enabled_global": False, "danmaku_meme_push_enabled": False,
                   "highlight_push_enabled": False, "prediction_enabled": False},
        "group_flags": {"live_notify": True, "meme_push": False, "cards": True, "daily_top": False, "prediction": False},
    },
    "balanced": {
        "id": "balanced", "name": "均衡（推荐）",
        "tagline": "开播提醒 + 系列终局卡（含弹幕高光）+ 高频弹幕 + 看点 + 每日高位",
        "aliases": ("均衡", "均衡模式", "标准", "推荐", "默认", "热闹", "热闹看球", "balanced", "default"),
        "config": {**_BASE_CFG, "meme_push_enabled_global": True, "danmaku_meme_push_enabled": True,
                   "danmaku_meme_min_count": 7, "danmaku_meme_min_senders": 4,
                   "danmaku_meme_min_interval_sec": 180, "danmaku_meme_max_per_hour": 6,
                   "highlight_push_enabled": True, "prediction_enabled": False},
        "group_flags": {"live_notify": True, "meme_push": True, "cards": True, "daily_top": True, "prediction": False},
    },
    "high": {
        "id": "high", "name": "高频",
        "tagline": "均衡全部 + 开播在看卡 + 单图终局卡 + 开赛自动竞猜 + 灵敏弹幕捕捉",
        "aliases": ("高频", "高频模式", "整活", "整活拉满", "狂欢", "拉满", "high", "hype"),
        "config": {**_BASE_CFG, "watch_card_push_enabled": True,
                   "meme_push_enabled_global": True, "danmaku_meme_push_enabled": True,
                   "danmaku_meme_min_count": 5, "danmaku_meme_min_senders": 3,
                   "danmaku_meme_min_interval_sec": 120, "danmaku_meme_max_per_hour": 10,
                   "highlight_push_enabled": True, "highlight_listen_without_monitor": True,
                   "card_theme": "dark", "prediction_enabled": True},
        "group_flags": {"live_notify": True, "meme_push": True, "cards": True, "daily_top": True, "prediction": True},
    },
}
_ALIAS_TO_ID: Dict[str, str] = {
    a.casefold(): pid for pid, spec in PRESETS.items() for a in (pid, *spec["aliases"])
}
def resolve_preset_id(raw: str) -> Optional[str]:
    return _ALIAS_TO_ID.get((raw or "").strip().casefold())
def list_presets() -> List[Dict[str, Any]]:
    return [{"id": p["id"], "name": p["name"], "tagline": p["tagline"]} for p in PRESETS.values()]
def detect_active_preset(config: Dict[str, Any]) -> str:
    if not config.get("meme_push_enabled_global", True) and not config.get("highlight_push_enabled", True):
        return "low"
    if config.get("prediction_enabled", False) or (
        config.get("highlight_listen_without_monitor", False)
        and int(config.get("danmaku_meme_min_count", 7) or 7) <= 5
    ):
        return "high"
    return "balanced"
def preset_config_patch(preset_id: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pid = resolve_preset_id(preset_id)
    if not pid:
        raise ValueError(f"未知模式：{preset_id}（可选：低频 / 均衡 / 高频）")
    spec = PRESETS[pid]
    return dict(spec["config"]), spec
