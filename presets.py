"""Frequency-based Scene Modes (低频 / 均衡 / 高频)."""
from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
# A mode is a delivery policy. It must never toggle a subscription or a master switch.
MODE_NAMES = {"low": "低频", "balanced": "均衡", "high": "高频"}
INHERIT_ALIASES = ("跟随", "跟随全局", "继承", "继承全局", "默认模式", "inherit", "global")
PRESETS = {
    "low": {
        "id": "low", "name": "低频", "tagline": "开播提醒和终局战报",
        "aliases": ("低频", "低频模式", "安静", "安静观赛", "静音观赛", "极简", "省心", "low", "quiet"),
    },
    "balanced": {
        "id": "balanced", "name": "均衡", "tagline": "增加推梗、弹幕、看点和今日高位",
        "aliases": ("均衡", "均衡模式", "标准", "推荐", "默认", "热闹", "热闹看球", "balanced", "default"),
    },
    "high": {
        "id": "high", "name": "高频", "tagline": "另发首张赛况卡和单图战报",
        "aliases": ("高频", "高频模式", "整活", "整活拉满", "狂欢", "high", "hype"),
    },
}
for _mode, _spec in PRESETS.items():
    _spec["config"] = {"global_push_mode": _mode}

_ALIAS_TO_ID: Dict[str, str] = {
    a.casefold(): pid for pid, spec in PRESETS.items() for a in (pid, *spec["aliases"])
}
def resolve_preset_id(raw: str) -> Optional[str]:
    return _ALIAS_TO_ID.get((raw or "").strip().casefold())
def list_presets() -> List[Dict[str, Any]]:
    return [{"id": p["id"], "name": p["name"], "tagline": p["tagline"]} for p in PRESETS.values()]
def detect_active_preset(config: Dict[str, Any]) -> str:
    saved = config.get("global_push_mode", "legacy")
    if saved in MODE_NAMES:
        return saved
    # Only for installations predating the explicit selector.
    if not config.get("meme_push_enabled_global", True) and not config.get("highlight_push_enabled", True):
        return "low"
    try:
        threshold = int(config.get("danmaku_meme_min_count", 7) or 7)
    except (ValueError, TypeError):
        threshold = 7
    if config.get("highlight_listen_without_monitor", False) and threshold <= 5:
        return "high"
    return "balanced"
def preset_config_patch(preset_id: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pid = resolve_preset_id(preset_id)
    if not pid:
        raise ValueError(f"未知模式：{preset_id}（可选：低频 / 均衡 / 高频）")
    spec = PRESETS[pid]
    return dict(spec["config"]), spec
