"""One field list for the dashboard controls and server-side validation."""
import json
import math
import re
from pathlib import Path

try:
    from .presets import PRESETS
    from .live_status import parse_live_platforms
except ImportError:
    from presets import PRESETS
    from live_status import parse_live_platforms

_SCHEMA = json.loads(Path(__file__).with_name("_conf_schema.json").read_text("utf-8"))


def field(key, title, hint="", *, advanced=False, kind=None, choices=None,
          unit="", minimum=None, maximum=None):
    spec = _SCHEMA[key]
    if key == "global_push_mode":
        spec = dict(spec, default="balanced")
    control = kind or {"string": "text", "int": "number", "float": "number", "bool": "bool"}[spec["type"]]
    row = dict(key=key, title=title, kind=control, hint=hint, advanced=advanced, default=spec["default"])
    if choices:
        row.update(kind="radio", choices=choices)
    if control == "number":
        row.update(unit=unit, min=minimum, max=maximum, step=1 if spec["type"] == "int" else "any")
    return row


def advanced(*args, **kwargs):
    return field(*args, **kwargs, advanced=True)


def number(key, title, unit, lo, hi=None, hint=""):
    return advanced(key, title, hint, unit=unit, minimum=lo, maximum=hi)


def block(title, *fields):
    return dict(title=title, fields=fields)


LIVE_HINT = "支持 {platform} 平台、{url} 链接、{room_name} 标题、{owner} 主播"
SECTIONS = {
    "match": [
        block("赛果推送",
              field("map_end_push_enabled", "自动发送战报", "仅发给订阅群。关闭后仍可手动查赛况。"),
              field("result_frequency", "默认发送时机", choices={
                  "follow": "跟随群模式", "series": "仅发终局", "map": "每张地图"})),
        block("图卡内容",
              field("watch_card_push_enabled", "首张赛况卡", "高频群锁定进行中的比赛后发一次，需双源确认。手动查比分不会开启盯场。"),
              field("player_stats_enabled", "选手数据", "有完整数据时展示 K / A / D、ADR 等统计。"),
              advanced("series_highlight_enabled", "终局弹幕高光", "仅展示已采集的内容。"),
              advanced("series_next_match_enabled", "下一场预告", "有后续赛程时附在终局卡底部。")),
        block("数据与盯场",
              advanced("external_score_enabled", "赛事数据总开关", "赛程、比分与自动竞猜依赖赛事数据。"),
              advanced("external_score_provider", "数据来源", "双源确认后才自动推送赛果。", choices={"auto":"5EPlay + 完美电竞","none":"停用"}),
              number("external_score_poll_sec", "赛事刷新间隔", "秒", 60, hint="至少 60 秒，所有群共享缓存。"),
              number("onair_await_sec", "候选比赛回复时限", "秒", 60, hint="发出列表后，群友可在这段时间内回复场次。"),
              number("tonight_override_ttl_sec", "手动锁定有效期", "秒", 3600, hint="至少 1 小时，默认 24 小时。")),
    ],
    "live": [
        block("开播与下播",
              field("live_notify_enabled_global", "直播提醒", "只给已订阅开播提醒的群发消息。"),
              field("live_platforms", "检测平台", choices={"douyu,douyin":"双平台","douyu":"仅斗鱼","douyin":"仅抖音"}),
              number("live_poll_sec", "直播检测间隔", "秒", 60),
              number("live_notify_cooldown_sec", "提醒冷却", "秒", 0, hint="避免短暂断流时重复提醒。")),
        block("提醒文案",
              field("live_notify_message", "开播文案", LIVE_HINT, kind="textarea"),
              advanced("offline_notify_message", "下播文案", LIVE_HINT, kind="textarea")),
        block("直播间",
              advanced("douyu_room_id", "斗鱼短号", "用于直播间链接。"),
              advanced("douyu_rid", "斗鱼真实房间 ID", "用于开播检测和弹幕连接。"),
              advanced("douyin_web_rid", "抖音直播间号", "填写直播间网址末尾的房间号。")),
    ],
    "chat": [
        block("弹幕热度",
              field("danmaku_heat_enabled", "开播时统计热度", "斗鱼开播后常驻，轮播和下播时休眠。只在内存统计，不发群消息，不调用 AI。")),
        block("高频弹幕",
              field("danmaku_meme_push_enabled", "推送重复出现的弹幕", "需同时开启自动推梗，并在群管理中订阅推梗。"),
              number("danmaku_meme_window_sec", "统计窗口", "秒", 60, 180),
              number("danmaku_meme_min_count", "最少出现次数", "次", 3, 50),
              number("danmaku_meme_min_senders", "不同发言人数", "人", 2, 30),
              number("danmaku_meme_min_interval_sec", "两次推送最小间隔", "秒", 30, 600),
              number("danmaku_meme_max_per_hour", "每小时上限", "条", 1, 30),
              advanced("danmaku_meme_message", "弹幕文案", "用 {text} 插入弹幕原文。", kind="textarea")),
        block("斗鱼看点",
              field("highlight_push_enabled", "推送直播看点", "仅在斗鱼真实开播时生效。"),
              advanced("highlight_listen_without_monitor", "未盯场时也监听", "关闭时只在盯场期间监听看点。"),
              number("highlight_poll_sec", "未连接时复查间隔", "秒", 30)),
    ],
    "meme": [
        block("自动推梗",
              field("meme_push_enabled_global", "推梗总开关", "同时控制新梗和高频弹幕，不影响手动查梗。"),
              advanced("meme_push_prefer_submit", "优先推送投稿梗"),
              number("meme_push_poll_sec", "新梗检测间隔", "秒", 60),
              number("meme_push_min_interval_sec", "两次推梗最小间隔", "秒", 30),
              number("meme_push_max_per_hour", "每小时上限", "条", 1),
              number("meme_push_max_batch", "单次最多推送", "条", 1, 3),
              advanced("meme_push_message", "推梗文案", "支持 {text}、{id}、{mode}、{match}、{type}", kind="textarea")),
        block("今日高位",
              field("daily_top_enabled", "自动发送榜单", "在群管理中单独订阅。"),
              field("daily_top_time", "推送时间", "北京时间，24 小时制。", kind="time")),
        block("查询与搜索",
              number("max_return_count", "单次返回上限", "条", 1, 10),
              number("max_item_chars", "单条输出上限", "字", 50),
              number("search_max_len", "搜索词长度上限", "字", 1, 200),
              number("pool_page_size", "随机抽取样本量", "条", 20, 100)),
    ],
    "play": [
        block("胜负竞猜",
              field("prediction_enabled", "开启竞猜", "默认关闭。关闭会结束当前窗口，保留历史记录，本场不再开盘。"),
              number("prediction_window_minutes", "开盘时长", "分钟", 1, 30, "从下一次开盘起生效。"),
              advanced("prediction_bare_reply", "允许直接回复参与", "关闭后只接受「6657 竞猜 1」等指令，普通数字不会记票。"),
              advanced("prediction_close_notify_empty", "无人参与时也通知封盘"),
              advanced("prediction_settlement_notice", "结算通知", "仅发给有人参与且允许接收图卡的订阅群。关闭通知仍会记录战绩。",
                       choices={"follow":"跟随赛果","on":"单独通知","off":"仅记战绩"})),
        block("主队关注", field("team_watch_enabled", "主队开赛提醒", "群友可用「6657 关注 G2」订阅。")),
    ],
    "theme": [
        block("控制面板与赛事图卡", field("match_palette", "配色", kind="palette")),
        block("烂梗与榜单", advanced("card_theme", "梗卡与今日高位底色", choices={"light":"浅色","dark":"深色"})),
        block("文字渲染", advanced("cjk_font_path", "中文字体路径", "填写服务器上的字体文件或目录，留空自动查找。")),
    ],
    "preset": [
        block("全局默认",
              field("global_push_mode", "推送模式", "只影响跟随全局的群。模式不修改功能开关、群订阅或弹幕阈值。", choices={
                  "low":"低频", "balanced":"均衡", "high":"高频"})),
    ],
    "system": [
        block("请求与缓存",
              number("timeout_sec", "请求超时", "秒", 1, hint="赛事接口单独限制在 8–20 秒。"),
              number("min_interval_sec", "梗库请求间隔", "秒", 0, hint="限制访问梗库的频率，与比赛刷新间隔无关。"),
              number("cache_ttl_sec", "梗库缓存时间", "秒", 0)),
    ],
}

FIELDS = {f["key"]: f for blocks in SECTIONS.values() for section in blocks for f in section["fields"]}
# Restrict the view to the fields above. Do not export arbitrary plugin config or credentials.
EDITABLE_CONFIG = {k: ({"string":"str"}.get(_SCHEMA[k]["type"], _SCHEMA[k]["type"]), f["default"])
                   for k, f in FIELDS.items()}
PANEL = {"sections": SECTIONS, "presets": {k: p["config"] for k,p in PRESETS.items()}}


def normalized_platforms(value):
    platforms = parse_live_platforms(value)
    return "douyu,douyin" if len(platforms) == 2 else platforms[0]


def checked_value(key, raw, parse_bool):
    field = FIELDS[key]
    typ, _ = EDITABLE_CONFIG[key]
    label = field["title"]
    if typ == "bool":
        return parse_bool(raw)
    if typ in ("int", "float"):
        try:
            if isinstance(raw, bool):
                raise ValueError
            value = float(raw)
            if not math.isfinite(value) or (typ == "int" and not value.is_integer()):
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{label}的数值无效") from None
        lo, hi = field["min"], field["max"]
        if value < lo or (hi is not None and value > hi):
            interval = f"{lo}–{hi}" if hi is not None else f"至少 {lo}"
            raise ValueError(f"{label}应为{interval} {field['unit']}")
        return int(value) if typ == "int" else value
    if not isinstance(raw, str):
        raise ValueError(f"{label}需填写文本")
    if key == "daily_top_time":
        if not re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d", raw.strip()):
            raise ValueError("推送时间应为 00:00 至 23:59")
        return raw.strip().zfill(5)
    allowed = field.get("choices") or _SCHEMA[key].get("options")
    if allowed and raw not in allowed:
        raise ValueError(f"无效的{label}选项")
    return raw
