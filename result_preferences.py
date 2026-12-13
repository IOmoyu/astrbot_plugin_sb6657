"""Delivery choices never create subscriptions or expand message destinations."""
from pathlib import Path

try:
    from .isolation import is_allowed_group_id
    from .storage_utils import atomic_write_json, safe_read_json
except ImportError:
    from isolation import is_allowed_group_id
    from storage_utils import atomic_write_json, safe_read_json

GROUP_OPTIONS = ("inherit", "off", "series", "map")


def load_overrides(path: Path) -> dict[str, str]:
    raw = safe_read_json(path, default={})
    if not isinstance(raw, dict):
        return {}
    return {gid: mode for gid, mode in raw.items()
            if is_allowed_group_id(gid) and mode in GROUP_OPTIONS[1:]}


def set_override(plugin, gid: str, frequency: str) -> None:
    if not is_allowed_group_id(gid) or frequency not in GROUP_OPTIONS:
        raise ValueError("请选择有效的群和赛果频率")
    updated = dict(plugin._result_overrides)
    if frequency == "inherit":
        updated.pop(gid, None)
    else:
        updated[gid] = frequency
    atomic_write_json(plugin._result_overrides_path, updated)
    plugin._result_overrides = updated


def resolve_frequency(plugin, gid: str) -> str:
    if (not plugin._map_end_push_enabled()
            or not plugin._external_score_enabled()
            or plugin.config.get("external_score_provider", "auto") == "none"
            or gid in getattr(plugin, "_card_optout", {})):
        return "off"
    mode = getattr(plugin, "_result_overrides", {}).get(gid, "inherit")
    if mode == "inherit":
        # A local group mode also overrides the global cadence.
        explicit = getattr(plugin, "_group_modes", {}).get(gid)
        mode = "follow" if explicit in ("low", "balanced", "high") else plugin.config.get("result_frequency", "follow")
    if mode == "follow":
        return "map" if plugin._group_mode(gid) == "high" else "series"
    return mode if mode in ("map", "series") else "off"


def accepts_result(plugin, gid: str, kind: str) -> bool:
    mode = resolve_frequency(plugin, gid)
    return mode == "map" or (kind == "final" and mode == "series")
