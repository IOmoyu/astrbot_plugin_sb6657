"""Effective subscription and score state shared by the dashboard and delivery code."""
from __future__ import annotations

import time

try:
    from .isolation import _probe_platform_ids, group_id_from_umo
    from .result_preferences import resolve_frequency
    from .presets import detect_active_preset
except ImportError:
    from isolation import _probe_platform_ids, group_id_from_umo
    from result_preferences import resolve_frequency
    from presets import detect_active_preset


def flag(plugin, key, default=True):
    raw = getattr(plugin,"config",{}).get(key, default)
    return str(raw).strip().lower() not in ("", "0", "false", "off", "no", "关")


def mode_for(plugin, gid):
    stored = getattr(plugin, "_group_modes", {}).get(str(gid))
    if stored in ("low", "balanced", "high"):
        return stored
    return detect_active_preset(getattr(plugin,"config",{}))


def extras_allowed(plugin, gid):
    return mode_for(plugin, gid) != "low"


def watch_allowed(plugin, gid):
    return (mode_for(plugin, gid) == "high"
            and flag(plugin, "watch_card_push_enabled")
            and flag(plugin, "external_score_enabled")
            and getattr(plugin,"config",{}).get("external_score_provider") != "none"
            and gid not in getattr(plugin, "_card_optout", {}))


def channel_issue(plugin, gid, umo):
    if group_id_from_umo(umo) != str(gid):
        return "群号与发送通道不匹配"
    known = _probe_platform_ids(getattr(plugin, "context", None))
    if known and umo.split(":", 1)[0] not in known:
        return "找不到订阅的 QQ 适配器，请检查发送通道"
    return ""


def describe_group(plugin, row):
    """Separate intended preferences from the current ability to deliver."""
    gid = row["group_id"]
    mode = mode_for(plugin, gid)
    attached = row["cards_active"] and row["cards"]
    watch = bool(attached and watch_allowed(plugin, gid))
    results = resolve_frequency(plugin, gid) if attached and hasattr(plugin, "_map_end_push_enabled") else "off"
    notes = []
    if not row["cards_active"]:
        notes.append("未订阅开播或推梗")
    elif not row["cards"]:
        notes.append("本群图卡已关闭")
    elif not flag(plugin, "external_score_enabled") or getattr(plugin,"config",{}).get("external_score_provider") == "none":
        notes.append("赛事数据已停用")
    else:
        if not flag(plugin, "map_end_push_enabled"):
            notes.append("自动战报总开关已关")
        elif results == "off":
            notes.append("本群赛果已关闭")
        if mode == "high" and not watch:
            notes.append("首张赛况卡已关")
    problem = channel_issue(plugin, gid, row["umo"])
    if problem:
        notes.insert(0, problem)
    quiet = getattr(plugin, "_quiet_mode", None)
    if quiet and quiet.is_quiet(gid):
        notes.insert(0, "临时静音中")
    return dict(mode_effective=mode, watch_effective=watch,
                result_effective=results, card_notes=notes,
                last_delivery=dict(getattr(plugin, "_delivery_log", {}).get(gid, {})))


def record_delivery(plugin, gid, kind, status, detail=""):
    """Show the most recent automatic card attempt without storing message content."""
    if kind not in ("golive", "map", "final"):
        return
    if not hasattr(plugin, "_delivery_log"):
        plugin._delivery_log = {}
    plugin._delivery_log[gid] = dict(kind=kind, status=status, detail=detail, at=int(time.time()))


def score_state(plugin):
    mon = getattr(plugin, "_monitor", None)
    active = bool(getattr(mon, "active", False))
    mid = getattr(mon, "external_match_id", "")
    bound = getattr(getattr(plugin, "_score", None), "bound", None)
    task = getattr(plugin, "_score_task", None)
    poll = getattr(plugin, "_last_card_poll", {})
    if not mid or poll.get("mid") != mid:
        poll = {}
    state = "waiting"
    if not flag(plugin, "external_score_enabled") or getattr(plugin,"config",{}).get("external_score_provider") == "none":
        state, text = "disabled", "赛事数据已关闭"
    elif not active:
        reason = getattr(mon, "stopped_reason", "")
        text = {"manual": "已手动停止盯场", "clear": "已取消盯场", "no_match": "已标记今天没有比赛",
                "bo_end": "上场已结束，等待下一场", "offline": "直播已结束，盯场已停止",
                "match_end": "赛事已结束"}.get(reason, "尚未锁定比赛，手动查询不会启动盯场")
        if reason not in ("manual", "clear", "no_match", "offline"):
            text = (getattr(plugin, "_selection_wait", "") or text) + "。自动仅选 S / S+，其他场次可用 6657 换 队名"
    elif not task or task.done():
        state, text = "error", "赛事轮询任务未运行"
    elif not mid:
        text = "已开启监控，尚未绑定具体比赛"
    elif poll.get("reason"):
        text = poll["reason"]
    elif not bound or getattr(bound, "match_id", "") != mid:
        text = "已绑定比赛，等待首次轮询"
    elif getattr(bound, "status", "") == "upcoming":
        text = "已锁定赛程，等待开赛"
    elif getattr(bound, "source", "") == "dual" and (bound.raw.get("mode") != "dual" or bound.stale):
        text = "等待 5EPlay 与完美电竞确认"
    elif getattr(bound, "status", "") == "live":
        state, text = "ready", "已锁定比赛，等待下一次图终或终局"
    else:
        text = "等待赛事状态更新"
    return dict(state=state, text=text, last_poll=poll.get("at", 0),
                match_id=mid if active else "")
