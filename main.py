import asyncio
from copy import copy
from uuid import uuid4
import base64
import json
import random
import re
import shlex
import time
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
TZ_SHANGHAI = ZoneInfo('Asia/Shanghai')
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
try:
    from .compat import SCHEMA_VERSION, import_astrbot_core, resolve_plugin_data_dir, safe_save_config, stamp_schema
except ImportError:
    from compat import import_astrbot_core, resolve_plugin_data_dir
AstrBotConfig, logger, Context, EventMessageType, Star, register, filter = import_astrbot_core()
try:
    from .isolation import TEST_GROUP_ID, TEST_UMO, default_umo_for_group, is_allowed_group_id, is_allowed_umo, normalize_test_umo
except ImportError: from isolation import default_umo_for_group, is_allowed_group_id, is_allowed_umo, normalize_test_umo
try:
    from .douyu_live import LiveEdgeDetector, RoomSnapshot, fetch_room_status, format_status_text
    from .douyin_live import DOUYIN_SEC_UID_DEFAULT, DOUYIN_WEB_RID_DEFAULT, fetch_douyin_room_status
    from .live_status import PLATFORM_DOUYIN, PLATFORM_DOUYU, CombinedSnapshot, format_combined_status_text, format_short_status, parse_live_platforms, render_combined_message
except ImportError:
    from douyu_live import LiveEdgeDetector, RoomSnapshot, fetch_room_status
    from douyin_live import DOUYIN_WEB_RID_DEFAULT, fetch_douyin_room_status
    from live_status import PLATFORM_DOUYIN, PLATFORM_DOUYU, CombinedSnapshot, format_short_status, parse_live_platforms, render_combined_message
try:
    from .onair import build_list_text, filter_live_candidates, format_match_brief, is_short_onair_utterance, parse_onair_nl, resolve_confirm_token
except ImportError: from onair import is_short_onair_utterance, parse_onair_nl, resolve_confirm_token
try:
    from .meme_push import MemeItem, PushGate, SeenIdRing, normalize_meme_record, pick_new_memes, render_meme_push_message
except ImportError: from meme_push import MemeItem, PushGate, SeenIdRing, normalize_meme_record, pick_new_memes, render_meme_push_message
try:
    from .danmaku_meme import DEFAULT_MIN_COUNT as DANMAKU_MIN_COUNT, DEFAULT_MIN_SENDERS as DANMAKU_MIN_SENDERS, DEFAULT_WINDOW_SEC as DANMAKU_WINDOW_SEC, DanmakuMemeTracker
except ImportError: from danmaku_meme import DEFAULT_MIN_COUNT as DANMAKU_MIN_COUNT, DEFAULT_MIN_SENDERS as DANMAKU_MIN_SENDERS, DEFAULT_WINDOW_SEC as DANMAKU_WINDOW_SEC, DanmakuMemeTracker
try:
    from .monitor_gate import MonitorGate, parse_bo_from_text
except ImportError: from monitor_gate import MonitorGate, parse_bo_from_text
try:
    from .telemetry import PluginTelemetry
    from .predictions import MatchPredictionStore
    from .team_watch import TeamWatchStore
    from .meme_card import render_meme_card
    from .doctor import format_doctor_text, run_doctor
    from .result_preferences import accepts_result, load_overrides, resolve_frequency
    from . import delivery
    from .presets import MODE_NAMES, INHERIT_ALIASES, PRESETS, detect_active_preset, list_presets, preset_config_patch, resolve_preset_id
    from .quiet_mode import QuietModeStore, parse_quiet_minutes
    from .card_cache import CardRenderCache
    from .command_assist import format_suggestion_reply
    from .storage_utils import atomic_write_json, safe_read_json
except ImportError:
    from telemetry import PluginTelemetry
    from predictions import MatchPredictionStore
    from team_watch import TeamWatchStore
    from meme_card import render_meme_card
    from doctor import format_doctor_text, run_doctor
    from result_preferences import accepts_result, load_overrides, resolve_frequency
    import delivery
    from presets import MODE_NAMES, INHERIT_ALIASES, PRESETS, detect_active_preset, resolve_preset_id
    from quiet_mode import QuietModeStore, parse_quiet_minutes
    from card_cache import CardRenderCache
    from command_assist import format_suggestion_reply
    from storage_utils import atomic_write_json, safe_read_json
try:
    from .douyu_highlights import PROBE_NOTES as HIGHLIGHT_PROBE_NOTES, format_highlight_text
except ImportError: from douyu_highlights import format_highlight_text
try:
    from .douyu_highlight_danmaku import DEFAULT_BASELINE_GRACE_SEC, HIGHLIGHT_TYPES, STATUS_NOTES as HIGHLIGHT_STATUS_NOTES, HighlightIngest, aiodouyu_available, import_aiodouyu, rss_not_true_live
except ImportError:
    from douyu_highlight_danmaku import DEFAULT_BASELINE_GRACE_SEC, HIGHLIGHT_TYPES, HighlightIngest, aiodouyu_available, import_aiodouyu, rss_not_true_live
try:
    from .match_card import render_help_card, render_hltv_style_card, render_map_end_card, render_prediction_card, render_recap_card, render_schedule_card, render_welcome_card
    from .event_names import cn_event_label
    from .push_queue import PRIO_CARD, PRIO_HIGHLIGHT, PRIO_MEME, PushItem, PushQueue
    from . import team_aliases
    from .map_events import MapEndTracker, MapEvent, series_from_maps
    from .team_logos import LogoCache
    from . import preview_samples
except ImportError:
    from match_card import render_help_card, render_hltv_style_card, render_map_end_card, render_prediction_card, render_recap_card, render_schedule_card, render_welcome_card
    from event_names import cn_event_label
    from push_queue import PRIO_CARD, PRIO_HIGHLIGHT, PRIO_MEME, PushItem, PushQueue
    import team_aliases
    from map_events import MapEndTracker, MapEvent, series_from_maps
    from team_logos import LogoCache
    import preview_samples
try:
    from .external_score import ExternalMatch, ScoreService, find_in_pool, is_series_finished, next_in_schedule, parse_teams_from_text
    from .auto_match import Candidate, evaluate_live, evaluate_upcoming, event_profile_for_text, find_by_text, match_event_profile, rank_live, rank_upcoming, sb_tournament_for, short_team, stage_suffix, vs_text
    from .event_tiers import UNKNOWN_EVENT, lookup_event, EventProfile, FEATURED_MIN_RANK, TIER_RANK, edition_for_text, tier_rank
except ImportError:
    from external_score import ExternalMatch, ScoreService, find_in_pool, is_series_finished, next_in_schedule, parse_teams_from_text
    from auto_match import Candidate, evaluate_live, evaluate_upcoming, event_profile_for_text, find_by_text, match_event_profile, rank_live, sb_tournament_for, short_team, vs_text
    from event_tiers import UNKNOWN_EVENT, lookup_event, EventProfile, FEATURED_MIN_RANK, edition_for_text, tier_rank
try:
    from .webui import register_dashboard
except ImportError:
    try:
        from webui import register_dashboard
    except ImportError:
        def register_dashboard(_plugin): return False
@dataclass
class ImageReply:
    path: Optional[Path]; text: str
try:
    from .scoreboard import render_board
except ImportError:
    from scoreboard import render_board
class ApiBusyError(Exception):
    pass
class ApiUnavailableError(Exception):
    pass
class TimedCache:
    def __init__(self): self._store: Dict[str, Tuple[float, Any]] = {}
    def get(self, key: str) -> Any:
        item = self._store.get(key)
        if not item: return None
        expire_at, value = item
        if time.time() >= expire_at:
            self._store.pop(key, None)
            return None
        return value
    def set(self, key: str, value: Any, ttl_sec: float) -> None:
        if ttl_sec <= 0: return
        self._store[key] = (time.time() + ttl_sec, value)
CQ_ANY_RE = re.compile('\\[CQ:[^\\]]+\\]'); WS_RE = re.compile('\\s+'); CMD_RE = re.compile('(?<!\\S)/?6657(?=\\s|$)')
def _get_attr_or_key(obj: Any, name: str, default: Any=None) -> Any:
    if obj is None: return default
    if isinstance(obj, dict): return obj.get(name, default)
    return getattr(obj, name, default)
def _normalize_segment(seg: Any) -> Tuple[Optional[str], Dict[str, Any]]:
    seg_type = _get_attr_or_key(seg, 'type'); data = _get_attr_or_key(seg, 'data', {})
    if data is None: data = {}
    if not isinstance(data, dict):
        try:
            data = dict(data)
        except Exception: data = {}
    return (seg_type, data)
def _coerce_segments(message_obj: Any) -> List[Any]:
    if message_obj is None: return []
    if isinstance(message_obj, list): return message_obj
    for attr in ('segments', 'message', 'message_segments', 'chain', 'message_chain', '_segments', 'content'):
        value = _get_attr_or_key(message_obj, attr)
        if isinstance(value, list): return value
    return []
def sanitize_text(message_segments: Optional[List[Any]]=None, raw_message: Optional[str]=None) -> str:
    parts: List[str] = []
    if message_segments:
        for seg in message_segments:
            seg_type, data = _normalize_segment(seg)
            if seg_type == 'text':
                txt = str(data.get('text', ''))
                if txt: parts.append(txt)
    if not parts and isinstance(raw_message, str): parts.append(CQ_ANY_RE.sub('', raw_message))
    return WS_RE.sub(' ', ''.join(parts)).strip()
@register('astrbot_plugin_sb6657', 'IOmoyu', '玩机器 6657 CS2 观赛与烂梗助手：S 级大赛赛况/BP/赛程图卡、斗鱼抖音开播提醒、弹幕高光与 sb6657 烂梗库', '1.1.1', 'https://github.com/IOmoyu/astrbot_plugin_sb6657')
class SB6657BarragePlugin(Star):
    _instance = None
    DEFAULT_TAGS_MAP_JSON = '{"喷玩机器":"00","喷选手":"01","加一":"02","QUQU":"03","木柜子":"05","群魔乱舞":"06","NiKo":"07","ropz":"08","直播间互喷":"09","Donk":"10","伟伟":"11","Zywoo":"12","m0NESY":"13","丰川祥子":"14","device":"15","Twistzz":"16","DOTA":"17","千早爱音":"18","三角初华":"19","Falcons":"20","S1mple":"21","赛事梗":"22","京介":"23","HLTV":"24","Team Spirit":"25","chopper":"26"}'
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context); SB6657BarragePlugin._instance = self; self.config = config; self._unloaded = False
        if config.get("global_push_mode") not in MODE_NAMES:
            config["global_push_mode"] = detect_active_preset(config)
        self._delivery_log = {}
        self._last_card_poll = {}
        self._watch_card_lock = asyncio.Lock()
        self._douyu_check_lock = asyncio.Lock()
        self._douyu_cached = None
        self._heat_state = "checking"
        self._heat_stream = None
        self._heat_last = 0.0
        self._heat_connected = False
        self._terminate_lock = asyncio.Lock(); self._bind_generation = 0; self._bind_tasks: Set[asyncio.Task] = set(); self._cache = TimedCache()
        self._request_lock = asyncio.Lock(); self._last_request_ts = 0.0; self._backoff_until_ts = 0.0; self._fail_count = 0
        self._live_edge = LiveEdgeDetector(); self._last_combined: Optional[CombinedSnapshot] = None; self._douyin_ttwid_cache: Dict[str, str] = {}
        self._live_task: Optional[asyncio.Task] = None; self._live_stop = asyncio.Event(); self._live_lock = asyncio.Lock()
        self._optin_groups: Dict[str, Dict[str, Any]] = {}; self._data_dir = self._resolve_data_dir()
        self._optin_path = self._data_dir / 'live_notify_groups.json'; self._override_path = self._data_dir / 'tonight_override.json'
        self._event_lock_path = self._data_dir / 'event_lock.json'; self._tonight_override: Optional[Dict[str, Any]] = None
        self._event_lock: Optional[Dict[str, Any]] = None; self._last_selection_log_sig: Optional[Tuple[Any, ...]] = None
        self._last_selection_log_ts: float = 0.0; self._onair_candidates: List[Any] = []; self._onair_candidates_ts: float = 0.0
        self._onair_await_until: float = 0.0; self._auto_skip: Set[str] = set(); self._follow_prev_live: bool = False; self._load_optin_groups()
        self._load_tonight_override(); self._load_event_lock(); self._meme_optin_groups: Dict[str, Dict[str, Any]] = {}
        self._meme_optin_path = self._data_dir / 'meme_push_groups.json'; self._meme_seen_path = self._data_dir / 'meme_push_seen.json'
        self._meme_seen = SeenIdRing.load(self._meme_seen_path); self._meme_gate = PushGate(); self._danmaku_meme_gate = PushGate()
        self._meme_task: Optional[asyncio.Task] = None; self._meme_stop = asyncio.Event(); self._meme_lock = asyncio.Lock(); self._meme_last_push_ts = 0.0
        self._meme_last_mode = ''; self._meme_last_match_id = ''; self._load_meme_optin_groups(); self._sync_meme_gate_from_config()
        self._monitor = MonitorGate(self._data_dir / 'monitor_gate.json'); self._highlight_seen_path = self._data_dir / 'highlight_seen.json'
        self._highlight_seen = SeenIdRing.load(self._highlight_seen_path); self._highlight_task: Optional[asyncio.Task] = None
        self._highlight_stop = asyncio.Event(); self._highlight_wake = asyncio.Event(); self._highlight_lock = asyncio.Lock()
        self._highlight_last_note = ''; self._highlight_client_up = False; self._danmaku_last_note = ''; self._danmaku_client_up = False
        self._score = ScoreService(data_dir=self._data_dir); self._score_task: Optional[asyncio.Task] = None; self._score_stop = asyncio.Event()
        self._score_lock = asyncio.Lock(); self._score_last_brief = ''; self._configure_score_provider()
        self._logos = LogoCache(self._data_dir / 'logos', user_agent='sb6657/1.1.1')
        self._score.on_rows = lambda rows: self._logos.index_matches(rows)
        self._map_tracker = MapEndTracker(self._data_dir / 'map_end_state.json'); self._map_push_lock = asyncio.Lock()
        team_aliases.USER_PATH = self._data_dir / 'team_aliases_user.json'; self._push = PushQueue(self._push_send)
        self._watch_card_path = self._data_dir / 'watch_card_sent.json'; self._watch_cards_sent: Dict[str, float] = self._load_watch_cards()
        self._card_optout_path = self._data_dir / 'card_optout_groups.json'; self._card_optout: Dict[str, str] = self._load_card_optout()
        self._telemetry = PluginTelemetry(); self._predictions = MatchPredictionStore(self._data_dir / 'predictions.json')
        self._team_watch = TeamWatchStore(self._data_dir / 'team_watch.json'); self._active_danmaku_tracker: Optional[DanmakuMemeTracker] = None
        self._quiet_mode = QuietModeStore(self._data_dir / 'quiet_mode.json'); self._card_cache = CardRenderCache(max_items=48, ttl_sec=25.0)
        self._result_overrides_path = self._data_dir / 'result_frequency.json'
        self._result_overrides = load_overrides(self._result_overrides_path)
        self._group_modes_path = self._data_dir / 'group_modes.json'; self._group_modes: Dict[str, str] = self._load_group_modes()
        self._prediction_close_tasks: Dict[str, asyncio.Task] = {}; self._daily_top_groups: Dict[str, Dict[str, Any]] = {}
        self._daily_top_path = self._data_dir / 'daily_top_groups.json'; self._daily_top_state_path = self._data_dir / 'daily_top_state.json'
        self._daily_top_task: Optional[asyncio.Task] = None; self._daily_top_stop = asyncio.Event(); self._daily_top_lock = asyncio.Lock()
        self._load_daily_top_groups(); self._maybe_start_live_poller(); self._maybe_start_meme_poller(); self._maybe_start_highlight_poller()
        self._maybe_start_score_poller(); self._maybe_start_daily_top_task()
        try:
            if register_dashboard(self): logger.info('sb6657 dashboard view APIs registered')
            else: logger.info('sb6657 dashboard skipped (register_web_api / astrbot.api.web unavailable)')
        except Exception as exc: logger.warning(f'sb6657 dashboard register failed: {exc!r}')
        self._restore_prediction_close_tasks()
    def _cfg_str(self, key: str, default: str) -> str:
        value = self.config.get(key, default)
        return str(value) if value is not None else default
    def _cfg_int(self, key: str, default: int) -> int:
        try:
            return int(self.config.get(key, default))
        except Exception: return default
    def _cfg_float(self, key: str, default: float) -> float:
        try:
            return float(self.config.get(key, default))
        except Exception: return default
    def _base_url(self) -> str: return self._cfg_str('base_url', 'https://api.hguofichp.cn/machine').rstrip('/')
    def _timeout_sec(self) -> int: return max(1, self._cfg_int('timeout_sec', 8))
    def _min_interval_sec(self) -> float: return max(0.0, self._cfg_float('min_interval_sec', 2.0))
    def _cache_ttl_sec(self) -> int: return max(0, self._cfg_int('cache_ttl_sec', 30))
    def _fetch_page_size(self) -> int: return max(20, min(100, self._cfg_int('pool_page_size', 50)))
    def _max_item_chars(self) -> int: return max(50, self._cfg_int('max_item_chars', 300))
    def _max_return_count(self) -> int: return max(1, min(10, self._cfg_int('max_return_count', 5)))
    def _search_max_len(self) -> int: return max(1, min(200, self._cfg_int('search_max_len', 50)))
    def _site_token(self) -> str: return self._cfg_str('site_token', 'iuX34EcAfw')
    def _default_headers(self) -> Dict[str, str]: return {'Accept': 'application/json, text/plain, */*', 'siteToken': self._site_token()}
    def _load_tags_map(self) -> Dict[str, str]:
        raw = self.config.get('tags_map', self.DEFAULT_TAGS_MAP_JSON); parsed: Dict[str, str] = {}
        if isinstance(raw, dict):
            for k, v in raw.items():
                name = str(k).strip(); tag_id = str(v).strip()
                if name and tag_id: parsed[name] = tag_id
            return parsed
        if not isinstance(raw, str): return parsed
        text = raw.strip()
        if not text: return parsed
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                for k, v in obj.items():
                    name = str(k).strip(); tag_id = str(v).strip()
                    if name and tag_id: parsed[name] = tag_id
        except Exception: logger.warning('sb6657 tags_map 解析失败，请检查 JSON 格式')
        return parsed
    def _parse_tag_terms(self, raw: str, tags_map: Dict[str, str]) -> List[str]:
        text = raw.strip()
        if not text: return []
        normalized = text.replace('，', ',').replace('、', ',')
        if ',' in normalized: return [part.strip() for part in normalized.split(',') if part.strip()]
        try:
            tokens = shlex.split(text)
        except ValueError: tokens = [x for x in text.split() if x]
        if not tokens: return []
        name_lut = {name.lower(): name for name in tags_map.keys()}; id_lut = {tag_id.lower(): tag_id for tag_id in tags_map.values()}
        terms: List[str] = []; idx = 0
        while idx < len(tokens):
            matched = None
            for end in range(len(tokens), idx, -1):
                candidate = ' '.join(tokens[idx:end]).strip(); key = candidate.lower()
                if key in name_lut:
                    matched = name_lut[key]; idx = end
                    break
                if key in id_lut:
                    matched = id_lut[key]; idx = end
                    break
            if matched is not None:
                terms.append(matched)
                continue
            terms.append(tokens[idx]); idx += 1
        return terms
    def _truncate(self, text: str) -> str:
        value = text.strip(); max_chars = self._max_item_chars()
        if len(value) <= max_chars: return value
        return value[:max_chars - 1] + '…'
    def _extract_barrage_text(self, item: Any) -> str:
        if isinstance(item, str): return item
        if isinstance(item, dict):
            for key in ('barrage', 'content', 'text', 'msg', 'message'):
                val = item.get(key)
                if isinstance(val, str) and val.strip(): return val
            for key in ('barrage', 'content', 'text', 'msg', 'message'):
                val = item.get(key)
                if val is not None: return str(val)
            return json.dumps(item, ensure_ascii=False)
        return str(item)
    def _extract_item_tag_ids(self, item: Any) -> Set[str]:
        if not isinstance(item, dict): return set()
        tags: Set[str] = set()
        def _add_tag(value: Any):
            if value is None: return
            if isinstance(value, (int, float)):
                tags.add(str(value).strip())
                return
            if isinstance(value, str):
                for p in value.replace('，', ',').split(','):
                    t = p.strip()
                    if t: tags.add(t)
                return
            if isinstance(value, dict):
                for k in ('tagId', 'dictValue', 'value', 'id'):
                    if k in value: _add_tag(value.get(k))
                return
            if isinstance(value, list):
                for x in value: _add_tag(x)
        for key in ('tags', 'tagIds', 'tag_id', 'tagId', 'dictList', 'tagList', 'labels'):
            if key in item: _add_tag(item.get(key))
        return {x for x in tags if x}
    def _extract_records(self, payload: Any) -> List[Any]:
        if isinstance(payload, list): return payload
        if not isinstance(payload, dict): return []
        data = payload.get('data'); candidates = [payload, data] if data is not None else [payload]
        for obj in candidates:
            if isinstance(obj, list): return obj
            if not isinstance(obj, dict): continue
            for key in ('records', 'list', 'items', 'content', 'rows'):
                value = obj.get(key)
                if isinstance(value, list): return value
        return []
    def _assert_api_success(self, payload: Any) -> None:
        if not isinstance(payload, dict): return
        code = payload.get('code')
        if code is None: return
        try:
            if int(code) == 200: return
        except Exception: pass
        msg = payload.get('msg', 'unknown error')
        raise OSError(f'api response code={code} msg={msg}')
    def _format_lines(self, items: List[str]) -> str:
        if not items: return '没有找到可发送的烂梗。'
        return '\n'.join((f'【{idx}】{txt}' for idx, txt in enumerate(items, start=1)))
    def _build_help_text(self, tags_map: Dict[str, str]) -> str:
        lines = ['6657 常用指令', '群主、群管理员可改本群设置与关注。全局换场、监控、外号维护和体检需 AstrBot 管理员权限。', '【观赛与赛程】', '• 6657 赛况 [队名] — 当前比赛实时赛况图卡', '• 6657 赛程 — 今晚 CS2 重点赛程卡', '• 6657 换 <队名|第N场> — 手动切换在看比赛（支持战队外号）', '• 6657 没看比赛 / 自动匹配 — 暂停今日自动盯场 / 恢复 S 级自动匹配', '• 6657 关注 <队名> / 取关 <队名> / 关注 — 主队开赛提醒', '【弹幕、竞猜与烂梗】', '• 6657 热度 — 实时弹幕流速与热词 Top 5 战报卡', '• 6657 竞猜 / 竞猜榜 — 胜负竞猜卡与战绩榜（开盘期间可发 6657 竞猜 1 或 2）', '• 6657 梗图 [热门|最新|tag 名|关键词] — 生成单条烂梗卡片', '• 6657 1-5 / new / tag <名> / 搜 <词> — 查烂梗', '• 6657 热门 / 热榜 / 烂榜 / 梗师榜 / 大赛', '【群设置与防打扰】', '• 6657 模式 <跟随全局|低频|均衡|高频> — 切换本群推送频率', '• 6657 静音 [分钟|小时] / 解除静音 — 临时暂停自动推送', '• 6657 开播 / 开播提醒 开|关 / 推梗 开|关|状态', '• 6657 新手 / 体检 — 10 秒上手卡 / 一键自检排障']
        if not self._prediction_enabled():
            lines = [line.replace("弹幕、竞猜与烂梗","弹幕与烂梗") for line in lines if "6657 竞猜" not in line]
        if tags_map:
            tag_str = '、'.join((f'{k}({v})' for k, v in list(tags_map.items())[:20])); lines.append(f'常用 tag：{tag_str}')
        return '\n'.join(lines)
    def _message_text(self, event) -> str:
        def _extract_6657_from_text(s: str) -> str:
            if not isinstance(s, str): return ''
            cleaned = CQ_ANY_RE.sub('', s).strip(); m = CMD_RE.search(cleaned)
            if not m: return ''
            return cleaned[m.start():].strip()
        for attr in ('message_str', 'raw_message'):
            value = _get_attr_or_key(event, attr)
            if isinstance(value, str) and value.strip():
                cmd = _extract_6657_from_text(value)
                if cmd: return cmd
                return CQ_ANY_RE.sub('', value).strip()
        segment_text = sanitize_text(_coerce_segments(_get_attr_or_key(event, 'message_obj')))
        if segment_text:
            cmd = _extract_6657_from_text(segment_text)
            if cmd: return cmd
            return segment_text
        for root in (_get_attr_or_key(event, 'message_obj'), _get_attr_or_key(event, 'message'), _get_attr_or_key(event, 'raw_event')):
            if root is None: continue
            for key in ('message_str', 'raw_message'):
                value = _get_attr_or_key(root, key)
                if isinstance(value, str) and value.strip():
                    cmd = _extract_6657_from_text(value)
                    if cmd: return cmd
            for seg_key in ('segments', 'message', 'message_segments', 'chain', 'message_chain', '_segments', 'content'):
                segs = _get_attr_or_key(root, seg_key)
                if not isinstance(segs, list): continue
                merged = sanitize_text(segs)
                if merged:
                    cmd = _extract_6657_from_text(merged)
                    if cmd: return cmd
        return ''
    def _extract_cmd_arg(self, text: str) -> Optional[str]:
        if not isinstance(text, str): return None
        t = text.strip(); m = CMD_RE.match(t)
        if not m: return None
        return t[m.end():].strip()
    async def _http_json(self, method: str, path: str, params: Optional[Dict[str, Any]]=None, body: Optional[Dict[str, Any]]=None) -> Any:
        url = f"{self._base_url()}/{path.lstrip('/')}"
        if params:
            q = urllib.parse.urlencode(params); url = f'{url}?{q}'
        headers = self._default_headers(); data_bytes = None
        if method.upper() == 'POST':
            headers['Content-Type'] = 'application/json'; data_bytes = json.dumps(body or {}, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(url=url, method=method.upper(), headers=headers, data=data_bytes)
        def _do_request():
            with urllib.request.urlopen(req, timeout=self._timeout_sec()) as resp:
                return resp.read().decode('utf-8', errors='replace')
        raw_text = await asyncio.to_thread(_do_request)
        try:
            return json.loads(raw_text)
        except Exception: return {'raw': raw_text}
    async def _call_api(self, cache_key: str, fetch_coro_factory):
        cached = self._cache.get(cache_key)
        if cached is not None: return cached
        if self._request_lock.locked(): raise ApiBusyError('当前请求较多，请稍等 1-2 秒再试')
        async with self._request_lock:
            second_cached = self._cache.get(cache_key)
            if second_cached is not None: return second_cached
            now = time.time()
            if now < self._backoff_until_ts:
                remain = int(max(1, self._backoff_until_ts - now))
                raise ApiUnavailableError(f'接口暂时不可用，请约 {remain} 秒后再试')
            delta = now - self._last_request_ts; min_interval = self._min_interval_sec()
            if delta < min_interval: await asyncio.sleep(min_interval - delta)
            try:
                result = await fetch_coro_factory(); self._last_request_ts = time.time(); self._fail_count = 0; self._backoff_until_ts = 0.0
                self._cache.set(cache_key, result, self._cache_ttl_sec())
                return result
            except (urllib.error.URLError, TimeoutError, asyncio.TimeoutError, OSError) as exc:
                self._last_request_ts = time.time(); self._fail_count += 1; backoff_steps = [5, 15, 60]
                wait_sec = backoff_steps[min(self._fail_count - 1, len(backoff_steps) - 1)]; self._backoff_until_ts = self._last_request_ts + wait_sec
                logger.warning(f'sb6657 请求失败，进入退避 {wait_sec}s: {exc!r}')
                raise ApiUnavailableError('接口暂时不可用，请稍后再试')
    async def _page_fetch(self, tag_ids: Optional[List[str]], page_size: int) -> List[Dict[str, Any]]:
        tags = ','.join(tag_ids or []); cache_key = f"page_raw:{tags or 'ALL'}:{page_size}"
        async def _fetch():
            params = {'pageNum': 1, 'pageSize': page_size}
            if tags: params['tags'] = tags
            payload = await self._http_json('GET', 'Page', params=params); self._assert_api_success(payload); records = self._extract_records(payload)
            result: List[Dict[str, Any]] = []
            for rec in records:
                text = self._extract_barrage_text(rec).strip()
                if not text: continue
                result.append({'text': self._truncate(text), 'tags': sorted(list(self._extract_item_tag_ids(rec))), 'raw': rec})
            return result
        return await self._call_api(cache_key, _fetch)
    async def _search_remote(self, keyword: str) -> List[str]:
        cache_key = f'search:{keyword}'
        async def _fetch():
            payload = await self._http_json('POST', 'pageSearch', body={'barrage': keyword, 'sort': 0, 'pageNum': 1, 'pageSize': 20})
            self._assert_api_success(payload); records = self._extract_records(payload); out: List[str] = []
            for rec in records:
                txt = self._extract_barrage_text(rec).strip()
                if txt: out.append(self._truncate(txt))
            return out
        return await self._call_api(cache_key, _fetch)
    def _item_texts(self, items: List[Dict[str, Any]]) -> List[str]: return [str(x.get('text', '')).strip() for x in items if str(x.get('text', '')).strip()]
    def _as_data_obj(self, payload: Any) -> Any:
        if isinstance(payload, dict) and 'data' in payload: return payload.get('data')
        return payload
    def _match_list_from_payload(self, payload: Any) -> List[Dict[str, Any]]:
        records = self._extract_records(payload); out: List[Dict[str, Any]] = []
        for rec in records:
            if isinstance(rec, dict): out.append(rec)
        return out
    def _format_match_line(self, m: Dict[str, Any]) -> str:
        mid = m.get('id', '?'); name = str(m.get('matchesName') or m.get('name') or '(未命名)').strip()
        loc = str(m.get('matchesLocation') or m.get('location') or '').strip(); level = str(m.get('level') or '').strip()
        start = str(m.get('startTime') or '').strip(); end = str(m.get('endTime') or '').strip(); bits = [f'#{mid} {name}']
        if level: bits.append(f'[{level}]')
        if loc: bits.append(loc)
        if start or end: bits.append(f'{start}~{end}'.strip('~'))
        return ' '.join(bits)
    def _format_meme_with_meta(self, item: Any, meta_key: Optional[str]=None) -> str:
        text = self._truncate(self._extract_barrage_text(item).strip())
        if not text: return ''
        extras: List[str] = []
        if isinstance(item, dict):
            cnt = item.get('cnt')
            if cnt is not None and str(cnt).strip() != '': extras.append(f'复制{cnt}')
            if meta_key and item.get(meta_key) is not None:
                try:
                    extras.append(f'{meta_key}={float(item.get(meta_key)):.1f}')
                except Exception: extras.append(f'{meta_key}={item.get(meta_key)}')
        if extras: return f"{text}（{' / '.join(extras)}）"
        return text
    async def _fetch_match_list(self) -> List[Dict[str, Any]]:
        cache_key = 'getMatchList'
        async def _fetch():
            payload = await self._http_json('GET', 'getMatchList'); self._assert_api_success(payload)
            return self._match_list_from_payload(payload)
        return await self._call_api(cache_key, _fetch)
    async def _fetch_in_progress_match(self) -> Any:
        cache_key = 'InProgressMatch'
        async def _fetch():
            payload = await self._http_json('GET', 'InProgressMatch'); self._assert_api_success(payload)
            return self._as_data_obj(payload)
        return await self._call_api(cache_key, _fetch)
    async def _fetch_match_page(self, match_id: Any, page_size: int=10) -> List[Any]:
        mid = str(match_id).strip(); cache_key = f'matchPageList:{mid}:{page_size}'
        async def _fetch():
            payload = await self._http_json('GET', 'matchPageList', params={'matchId': mid, 'pageNum': 1, 'pageSize': page_size})
            self._assert_api_success(payload)
            return self._extract_records(payload)
        return await self._call_api(cache_key, _fetch)
    async def _fetch_hot_24h(self) -> List[Any]:
        cache_key = 'hotBarrageOf24H'
        async def _fetch():
            payload = await self._http_json('GET', 'hotBarrageOf24H'); self._assert_api_success(payload)
            return self._extract_records(payload)
        return await self._call_api(cache_key, _fetch)
    async def _fetch_stale_board(self, kind: str) -> List[Any]:
        path = f'stale/{kind}'; cache_key = path
        async def _fetch():
            payload = await self._http_json('GET', path); self._assert_api_success(payload)
            return self._extract_records(payload)
        return await self._call_api(cache_key, _fetch)
    async def _fetch_growth_rank(self) -> List[Any]:
        cache_key = 'growth/rank'
        async def _fetch():
            payload = await self._http_json('GET', 'growth/rank'); self._assert_api_success(payload)
            return self._extract_records(payload)
        return await self._call_api(cache_key, _fetch)
    def _resolve_match_from_list(self, matches: List[Dict[str, Any]], query: str) -> Optional[Dict[str, Any]]:
        q = (query or '').strip()
        if not q: return None
        if q.isdigit():
            for m in matches:
                if str(m.get('id')) == q: return m
            return None
        q_low = q.lower(); exact: List[Dict[str, Any]] = []; partial: List[Dict[str, Any]] = []
        for m in matches:
            name = str(m.get('matchesName') or '').strip()
            if not name: continue
            name_low = name.lower()
            if name_low == q_low: exact.append(m)
            elif q_low in name_low: partial.append(m)
        if exact: return exact[0]
        if len(partial) == 1: return partial[0]
        if len(partial) > 1: return {'__ambiguous__': partial}
        return None
    async def _cmd_match_list(self) -> str:
        matches = await self._fetch_match_list()
        if not matches: return '暂时没有赛事梗专题。'
        lines = [self._format_match_line(m) for m in matches[:10]]; header = f'烂梗库投稿专题（共 {len(matches)}，显示前 {len(lines)}）：'
        return header + '\n' + '\n'.join((f'【{i}】{line}' for i, line in enumerate(lines, start=1)))
    async def _cmd_in_progress(self) -> str:
        data = await self._fetch_in_progress_match()
        if data is None: return '当前没有进行中的赛事投稿专题。\n可用 6657 大赛 查看列表，或用 6657 赛事梗 <编号|赛事名> 查看。'
        if isinstance(data, dict):
            line = self._format_match_line(data)
            return f'进行中赛事（站内投稿关联，非斗鱼在播）：\n{line}'
        return f'进行中赛事：{data}'
    async def _cmd_match_memes(self, arg: str) -> str:
        arg = (arg or '').strip(); match_obj: Optional[Dict[str, Any]] = None; matches: List[Dict[str, Any]] = []
        if arg:
            matches = await self._fetch_match_list(); resolved = self._resolve_match_from_list(matches, arg)
            if resolved and resolved.get('__ambiguous__'):
                cands = resolved['__ambiguous__']; preview = '\n'.join((self._format_match_line(m) for m in cands[:8]))
                return f'赛事名「{arg}」匹配到多个，请改用 编号：\n{preview}'
            if resolved: match_obj = resolved
            else:
                hint = '\n'.join((self._format_match_line(m) for m in matches[:8])) if matches else '(无大赛数据)'
                return f'未找到赛事「{arg}」。可用大赛示例：\n{hint}'
        else:
            data = await self._fetch_in_progress_match()
            if isinstance(data, dict) and data.get('id') is not None: match_obj = data
            else:
                matches = await self._fetch_match_list(); hint = '\n'.join((self._format_match_line(m) for m in matches[:8])) if matches else '(无大赛数据)'
                return f'当前没有进行中赛事，请指定 编号 或赛事名。\n用法：6657 赛事梗 <编号|赛事名>\n示例：\n{hint}'
        mid = match_obj.get('id'); name = str(match_obj.get('matchesName') or '').strip() or str(mid)
        records = await self._fetch_match_page(mid, page_size=max(5, self._max_return_count()))
        if not records: return f'{name} (#{mid}) 暂无关联烂梗。'
        max_n = self._max_return_count(); lines: List[str] = []
        for rec in records:
            line = self._format_meme_with_meta(rec)
            if line: lines.append(line)
            if len(lines) >= max_n: break
        if not lines: return f'{name} (#{mid}) 暂无关联烂梗。'
        body = self._format_lines(lines)
        return f'赛事梗 · {name} (#{mid})：\n{body}'
    async def _cmd_hot_24h(self) -> str:
        records = await self._fetch_hot_24h()
        if not records: return '近 24 小时暂无热门烂梗。'
        max_n = self._max_return_count(); lines: List[str] = []
        for rec in records:
            line = self._format_meme_with_meta(rec)
            if line: lines.append(line)
            if len(lines) >= max_n: break
        if not lines: return '近 24 小时暂无热门烂梗。'
        return '近 24h 热门烂梗：\n' + self._format_lines(lines)
    async def _cmd_stale_hot(self) -> str:
        records = await self._fetch_stale_board('hot')
        if not records: return '热度榜暂无数据。'
        max_n = self._max_return_count(); lines: List[str] = []
        for rec in records:
            line = self._format_meme_with_meta(rec, meta_key='hotScore')
            if line: lines.append(line)
            if len(lines) >= max_n: break
        if not lines: return '热度榜暂无数据。'
        return '烂梗热度榜：\n' + self._format_lines(lines)
    async def _cmd_stale_rank(self) -> str:
        records = await self._fetch_stale_board('rank')
        if not records: return '烂度榜暂无数据。'
        max_n = self._max_return_count(); lines: List[str] = []
        for rec in records:
            line = self._format_meme_with_meta(rec, meta_key='staleScore')
            if line: lines.append(line)
            if len(lines) >= max_n: break
        if not lines: return '烂度榜暂无数据。'
        return '烂梗烂度榜：\n' + self._format_lines(lines)
    async def _cmd_growth_rank(self) -> str:
        records = await self._fetch_growth_rank()
        if not records: return '站内梗师榜暂无数据。'
        max_n = min(10, max(5, self._max_return_count())); lines: List[str] = []
        for idx, rec in enumerate(records[:max_n], start=1):
            if not isinstance(rec, dict): continue
            name = str(rec.get('userName') or f"user{rec.get('userId', '?')}").strip(); level = str(rec.get('levelName') or '').strip()
            exp = rec.get('exp'); submits = rec.get('totalSubmit'); bits = [name]
            if level: bits.append(level)
            if exp is not None: bits.append(f'经验{exp}')
            if submits is not None: bits.append(f'投稿{submits}')
            lines.append(f'【{idx}】' + ' · '.join(bits))
        if not lines: return '站内梗师榜暂无数据。'
        return '站内梗师榜：\n' + '\n'.join(lines)
    def _resolve_data_dir(self) -> Path:
        return resolve_plugin_data_dir('astrbot_plugin_sb6657')
    def _douyu_room_id(self) -> str: return self._cfg_str('douyu_room_id', '6657').strip() or '6657'
    def _douyu_rid(self) -> str: return self._cfg_str('douyu_rid', '6979222').strip() or '6979222'
    def _douyin_web_rid(self) -> str: return self._cfg_str('douyin_web_rid', DOUYIN_WEB_RID_DEFAULT).strip() or DOUYIN_WEB_RID_DEFAULT
    def _live_platforms(self) -> List[str]: return parse_live_platforms(self.config.get('live_platforms', 'douyu,douyin'))
    def _live_poll_sec(self) -> float: return max(60.0, self._cfg_float('live_poll_sec', 90.0))
    def _live_notify_cooldown_sec(self) -> float: return max(0.0, self._cfg_float('live_notify_cooldown_sec', 1800.0))
    def _live_notify_enabled_global(self) -> bool:
        raw = self.config.get('live_notify_enabled_global', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _live_notify_message(self) -> str: return self._cfg_str('live_notify_message', '玩机器开播了。')
    def _offline_notify_message(self) -> str: return self._cfg_str('offline_notify_message', '玩机器下播了。')
    def _normalize_umo(self, umo: Any) -> str: return normalize_test_umo(umo, getattr(self, 'context', None))
    def _migrate_optin_stores_if_needed(self) -> bool:
        # Platform instances may appear/change without replacing the Context.
        # Recheck the small test-group stores so late startup and reloads migrate.
        changed_any = False
        for store_attr, save_attr in (('_optin_groups', '_save_optin_groups'), ('_meme_optin_groups', '_save_meme_optin_groups'), ('_daily_top_groups', '_save_daily_top_groups')):
            store = getattr(self, store_attr, None)
            if not isinstance(store, dict): continue
            store_changed = False
            for gid, meta in list(store.items()):
                if not is_allowed_group_id(gid) or not isinstance(meta, dict): continue
                raw_umo = str(meta.get('umo') or '').strip(); norm_umo = self._normalize_umo(raw_umo)
                if norm_umo and norm_umo != raw_umo:
                    meta['umo'] = norm_umo; store_changed = True
            if store_changed:
                changed_any = True; saver = getattr(self, save_attr, None)
                if callable(saver): saver()
        card_optout = getattr(self, '_card_optout', None)
        if isinstance(card_optout, dict):
            card_changed = False
            for gid, val in list(card_optout.items()):
                if not is_allowed_group_id(gid): continue
                raw_val = str(val or '').strip(); norm_val = self._normalize_umo(raw_val)
                if norm_val and norm_val != raw_val:
                    card_optout[gid] = norm_val; card_changed = True
            if card_changed:
                changed_any = True; self._save_card_optout()
        return changed_any
    def _load_optin_groups(self) -> None:
        try:
            if self._optin_path.exists():
                obj = json.loads(self._optin_path.read_text(encoding='utf-8')); groups = obj.get('groups') if isinstance(obj, dict) else None
                if isinstance(groups, dict):
                    cleaned: Dict[str, Dict[str, Any]] = {}; migrated = False
                    for gid, meta in groups.items():
                        if not is_allowed_group_id(gid) or not isinstance(meta, dict) or (not is_allowed_umo(meta.get('umo'))): continue
                        raw_umo = str(meta.get('umo') or '').strip(); norm_umo = self._normalize_umo(raw_umo) or raw_umo
                        if norm_umo != raw_umo: migrated = True
                        cleaned[str(gid)] = {'umo': norm_umo, 'enabled': meta.get('enabled', True) is True}
                    self._optin_groups = cleaned
                    if migrated: self._save_optin_groups()
                    return
        except Exception as exc: logger.warning(f'sb6657 读取开播提醒订阅失败: {exc!r}')
        self._optin_groups = {}
    def _save_optin_groups(self) -> None:
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True); payload = {'groups': self._optin_groups}
            atomic_write_json(self._optin_path, payload)
        except Exception as exc: logger.warning(f'sb6657 保存开播提醒订阅失败: {exc!r}')
    def _extract_group_id(self, event) -> Optional[str]:
        if event is None: return None
        for getter_name in ('get_group_id',):
            getter = getattr(event, getter_name, None)
            if callable(getter):
                try:
                    gid = getter()
                    if gid is not None and str(gid).strip(): return str(gid).strip()
                except Exception: pass
        for attr in ('group_id', 'groupId'):
            val = _get_attr_or_key(event, attr)
            if val is not None and str(val).strip() and (str(val) not in ('0', '')): return str(val).strip()
        for root_name in ('message_obj', 'raw_event', 'message'):
            root = _get_attr_or_key(event, root_name)
            if root is None: continue
            for attr in ('group_id', 'groupId', 'group'):
                val = _get_attr_or_key(root, attr)
                if isinstance(val, dict): val = val.get('id') or val.get('group_id')
                if val is not None and str(val).strip() and (str(val) not in ('0', '')): return str(val).strip()
        return None
    def _is_test_group_event(self, event) -> bool:
        if not is_allowed_group_id(self._extract_group_id(event)): return False
        umo = self._extract_umo(event)
        return (not self._unloaded and is_allowed_umo(umo)
                and umo.rsplit(":", 1)[-1] == str(self._extract_group_id(event)))
    def _extract_umo(self, event) -> str:
        if event is None: return ''
        for attr in ('unified_msg_origin', 'session_id', 'session'):
            val = _get_attr_or_key(event, attr)
            if val is not None and str(val).strip(): return str(val).strip()
        getter = getattr(event, 'get_session_id', None)
        if callable(getter):
            try:
                val = getter()
                if val is not None and str(val).strip(): return str(val).strip()
            except Exception: pass
        return ''
    def _maybe_start_live_poller(self) -> None:
        if self._unloaded: return
        if self._live_task and (not self._live_task.done()): return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError: return
        self._live_stop.clear(); self._live_task = loop.create_task(self._live_poll_loop(), name='sb6657-douyu-live-poll')
    async def terminate(self):
        async with self._terminate_lock:
            if self._unloaded: return
            self._unloaded = True; self._bind_generation += 1
            if SB6657BarragePlugin._instance is self: SB6657BarragePlugin._instance = None
            tasks = set(self._bind_tasks)
            for name in ('live', 'meme', 'highlight', 'daily_top', 'score'):
                getattr(self, f'_{name}_stop').set(); task = getattr(self, f'_{name}_task'); setattr(self, f'_{name}_task', None)
                if task is not None: tasks.add(task)
            for task in list(self._prediction_close_tasks.values()): tasks.add(task)
            self._prediction_close_tasks.clear()
            for task in tasks: task.cancel()
            if tasks: await asyncio.gather(*tasks, return_exceptions=True)
            self._bind_tasks.clear()
            try:
                await self._push.aclose()
            except Exception as exc: logger.warning(f'sb6657 push shutdown failed: {exc!r}')
            for store, path in ((self._meme_seen, self._meme_seen_path), (self._highlight_seen, self._highlight_seen_path)):
                try:
                    store.save(path)
                except Exception as exc: logger.warning(f'sb6657 save on unload failed: {exc!r}')
    async def _fetch_douyu_snapshot(self) -> RoomSnapshot:
        rid = self._douyu_rid()
        # The live and heat tasks may wake together. Share only recent successful polls.
        async with self._douyu_check_lock:
            cached = self._douyu_cached
            if cached and cached[0] == rid and time.monotonic() - cached[1] < 5:
                return cached[2]
            snap = await asyncio.to_thread(fetch_room_status, rid, timeout=float(self._timeout_sec()))
            self._douyu_cached = (rid, time.monotonic(), snap)
            return snap
    async def _fetch_douyin_snapshot(self):
        web_rid = self._douyin_web_rid()
        def _do(): return fetch_douyin_room_status(web_rid, timeout=float(self._timeout_sec()), ttwid_cache=self._douyin_ttwid_cache)
        return await asyncio.to_thread(_do)
    async def _fetch_combined_snapshot(self) -> CombinedSnapshot:
        enabled = self._live_platforms(); douyu = None; douyin = None; errors = {}; tasks = []
        if PLATFORM_DOUYU in enabled: tasks.append(('douyu', self._fetch_douyu_snapshot()))
        if PLATFORM_DOUYIN in enabled: tasks.append(('douyin', self._fetch_douyin_snapshot()))
        if tasks:
            results = await asyncio.gather(*(coro for _, coro in tasks), return_exceptions=True)
            for (name, _), result in zip(tasks, results):
                if isinstance(result, Exception):
                    errors[name] = repr(result); logger.warning(f'sb6657 {name} live fetch failed: {result!r}')
                elif name == 'douyu': douyu = result
                else: douyin = result
        snap = CombinedSnapshot(enabled=enabled, douyu=douyu, douyin=douyin, errors=errors); self._last_combined = snap
        return snap
    async def _cmd_live_status(self) -> str:
        try:
            snap = await self._fetch_combined_snapshot()
        except Exception as exc:
            logger.warning(f'sb6657 开播状态查询失败: {exc!r}')
            return '直播状态暂时查不到，稍后再试。'
        return self._cmd_live_status_text(snap)
    async def _cmd_live_notify_toggle(self, event, turn_on: bool) -> str:
        gid = self._extract_group_id(event)
        if not self._is_test_group_event(event): return '开播提醒只能在群聊里开关。'
        umo = self._extract_umo(event)
        if turn_on:
            self._optin_groups[gid] = {'umo': umo, 'enabled': True}; self._save_optin_groups(); self._maybe_start_live_poller()
            return '已开启开播提醒。'
        meta = self._optin_groups.get(gid)
        if meta:
            meta['enabled'] = False; self._optin_groups[gid] = meta
        else: self._optin_groups[gid] = {'umo': umo, 'enabled': False}
        self._save_optin_groups()
        return '已关闭开播提醒。'
    def _enabled_optin_umos(self) -> List[Tuple[str, str]]:
        self._migrate_optin_stores_if_needed(); out: List[Tuple[str, str]] = []
        for gid, meta in self._optin_groups.items():
            if not isinstance(meta, dict): continue
            if meta.get('enabled') is not True: continue
            umo = self._normalize_umo(meta.get('umo'))
            if umo and is_allowed_group_id(gid) and is_allowed_umo(umo): out.append((str(gid), umo))
        return out
    async def _push_send(self, umo: str, item: 'PushItem') -> bool:
        kind = item.kind
        if kind == "prediction" and not self._prediction_enabled(): return False
        umo = self._normalize_umo(umo)
        if self._unloaded or not is_allowed_umo(umo): return False
        gid = str(umo).rsplit(":", 1)[-1]

        def mark(status, detail=""):
            delivery.record_delivery(self, gid, kind, status, detail)
            try:
                self._telemetry.record_push(kind, getattr(item, "text", "") or f"[{kind}]",
                                            group_count=int(status == "sent"), status=status, detail=detail)
            except Exception:
                pass
            return status == "sent"

        if kind in ("meme", "highlight", "merged") and not delivery.extras_allowed(self, gid):
            return mark("skipped", "群模式已切换为低频")
        if kind in ("map", "final", "golive"):
            if (gid, umo) not in self._map_card_targets():
                return mark("skipped", "图卡订阅已变更")
            if kind == "golive":
                if not self._watch_eligible(item.match_id, gid):
                    return mark("skipped", "盯场或首卡设置已变更")
            elif not accepts_result(self, gid, kind):
                return mark("skipped", "赛果频率已变更")
        if getattr(self, "_quiet_mode", None) and self._quiet_mode.is_quiet(gid):
            return mark("muted", "群处于临时静音")
        try:
            chain = item.chain
            if chain is None:
                from astrbot.api.event import MessageChain
                chain = MessageChain().message(item.text)
            if await self.context.send_message(umo, chain) is False:
                logger.warning("sb6657 adapter did not accept %s", kind)
                return mark("failed", "发送平台未接收，请检查群通道")
        except Exception as exc:
            logger.warning("sb6657 %s send failed: %r", kind, exc)
            return mark("failed", "发送异常，请检查连接")
        if kind == "golive":
            self._watch_cards_sent[f"{item.match_id}:live:{gid}"] = time.time()
            self._save_watch_cards()
        return mark("sent")
    async def _push_many(self, umos: List[str], kind: str, prio: int, *, text: str='', chain: Any=None) -> int:
        n = 0
        for umo in umos:
            umo = self._normalize_umo(umo)
            if self._unloaded or not is_allowed_umo(umo): continue
            state = await self._push.submit(umo, kind, prio=prio, text=text, chain=chain)
            if state == "queued":
                delivery.record_delivery(self, umo.rsplit(":", 1)[-1], kind, "queued")
            if state != "failed": n += 1
        return n
    async def _send_live_notify(self, text: str, *, kind: str='notice', prio: int=PRIO_CARD) -> int:
        targets = [umo for gid, umo in self._enabled_optin_umos()
                   if kind != "highlight" or delivery.extras_allowed(self, gid)]
        return await self._push_many(targets, kind, prio, text=text)
    async def _live_poll_loop(self) -> None:
        logger.info('sb6657 live poller started (douyu+douyin OR)')
        try:
            await asyncio.wait_for(self._live_stop.wait(), timeout=3.0)
            return
        except asyncio.TimeoutError: pass
        while not self._live_stop.is_set():
            try:
                followed = None
                async with self._live_lock:
                    snap = await self._fetch_combined_snapshot(); notify_on = self._live_notify_enabled_global() and bool(self._enabled_optin_umos())
                    if snap.douyu is not None and snap.douyu.is_live and self._heat_state in ("offline", "unknown", "checking"):
                        self._highlight_wake.set()
                    if not snap.usable: logger.warning('sb6657 live poll: no platform returned a snapshot, skip edge')
                    elif snap.uncertain: logger.warning('sb6657 live poll: uncertain (errors=%s), not treating as offline', snap.errors)
                    else:
                        if snap.is_live:
                            self._follow_prev_live = True; self._auto_enable_meme_groups()
                            if not self._score_available() and not self._monitor.active and self._monitor.stopped_reason not in ('manual', 'clear'):
                                # Zero-key mode follows the broadcast, never guesses a match.
                                self._monitor.arm(reason='live-only')
                                self._maybe_start_meme_poller(); self._maybe_start_highlight_poller()
                            try:
                                followed = await self._auto_follow()
                            except Exception as follow_exc: logger.warning(f'sb6657 auto-follow failed: {follow_exc!r}')
                        elif self._follow_prev_live:
                            self._follow_prev_live = False; self._monitor.disarm(reason='offline')
                        if notify_on:
                            edge = self._live_edge.update(snap.is_live, time.time(), self._live_notify_cooldown_sec())
                            if edge == 'online':
                                msg = render_combined_message(self._live_notify_message(), snap=snap, douyu_short_id=self._douyu_room_id(), douyin_web_rid=self._douyin_web_rid(), default='玩机器开播了。')
                                pin = self._get_active_override()
                                watch = self._watching_line(pin, self._score.bound if getattr(self, '_score', None) else None)
                                if watch: msg = f'{msg.rstrip()}\n{watch}'
                                n = await self._send_live_notify(msg)
                                logger.info('sb6657 live edge online sent=%s platforms=%s title=%r', n, snap.live_platforms, snap.room_name())
                            elif edge == 'offline':
                                msg = render_combined_message(self._offline_notify_message(), snap=snap, douyu_short_id=self._douyu_room_id(), douyin_web_rid=self._douyin_web_rid(), default='玩机器下播了。')
                                n = await self._send_live_notify(msg); logger.info(f'sb6657 live edge offline sent={n} platforms={snap.enabled}')
                if followed is not None:
                    try:
                        await self._push_watch_card(followed)
                    except asyncio.CancelledError: raise
                    except Exception as card_exc: logger.warning(f'sb6657 watch card failed: {card_exc!r}')
            except asyncio.CancelledError: raise
            except Exception as exc: logger.warning(f'sb6657 live poll tick failed: {exc!r}')
            interval = self._live_poll_sec()
            try:
                await asyncio.wait_for(self._live_stop.wait(), timeout=interval)
                break
            except asyncio.TimeoutError: continue
        logger.info('sb6657 live poller stopped')
    def _sync_meme_gate_from_config(self) -> None:
        self._meme_gate.min_interval_sec = max(30.0, self._cfg_float('meme_push_min_interval_sec', 120.0))
        self._meme_gate.max_per_hour = max(1, self._cfg_int('meme_push_max_per_hour', 10))
        self._danmaku_meme_gate.min_interval_sec = max(30.0, min(600.0, self._cfg_float('danmaku_meme_min_interval_sec', 180.0)))
        self._danmaku_meme_gate.max_per_hour = max(1, min(30, self._cfg_int('danmaku_meme_max_per_hour', 6)))
    def _meme_poll_sec(self) -> float: return max(60.0, self._cfg_float('meme_push_poll_sec', 90.0))
    def _meme_push_enabled_global(self) -> bool:
        raw = self.config.get('meme_push_enabled_global', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _meme_prefer_submit(self) -> bool:
        raw = self.config.get('meme_push_prefer_submit', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off')
        return bool(raw)
    def _meme_push_message(self) -> str: return self._cfg_str('meme_push_message', '【新烂梗】{text}')
    def _meme_push_max_batch(self) -> int: return max(1, min(3, self._cfg_int('meme_push_max_batch', 1)))
    def _danmaku_meme_enabled(self) -> bool:
        raw = self.config.get('danmaku_meme_push_enabled', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _danmaku_meme_message(self) -> str: return self._cfg_str('danmaku_meme_message', '【高频弹幕】{text}')
    def _danmaku_window_sec(self) -> float: return max(60.0, min(180.0, self._cfg_float('danmaku_meme_window_sec', DANMAKU_WINDOW_SEC)))
    def _danmaku_min_count(self) -> int: return max(3, min(50, self._cfg_int('danmaku_meme_min_count', DANMAKU_MIN_COUNT)))
    def _danmaku_min_senders(self) -> int: return max(2, min(30, self._cfg_int('danmaku_meme_min_senders', DANMAKU_MIN_SENDERS)))
    def _danmaku_meme_want_listen(self) -> bool: return bool(self._danmaku_meme_enabled() and self._meme_push_enabled_global() and self._meme_targets())
    def _load_meme_optin_groups(self) -> None:
        try:
            if self._meme_optin_path.exists():
                obj = json.loads(self._meme_optin_path.read_text(encoding='utf-8')); groups = obj.get('groups') if isinstance(obj, dict) else None
                if isinstance(groups, dict):
                    cleaned: Dict[str, Dict[str, Any]] = {}; migrated = False
                    for gid, meta in groups.items():
                        if not is_allowed_group_id(gid) or not isinstance(meta, dict) or (not is_allowed_umo(meta.get('umo'))): continue
                        raw_umo = str(meta.get('umo') or '').strip(); norm_umo = self._normalize_umo(raw_umo) or raw_umo
                        if norm_umo != raw_umo: migrated = True
                        cleaned[str(gid)] = {'umo': norm_umo, 'enabled': meta.get('enabled', True) is True, 'match_id': str(meta.get('match_id') or '').strip()}
                    self._meme_optin_groups = cleaned
                    if migrated: self._save_meme_optin_groups()
                    return
        except Exception as exc: logger.warning(f'sb6657 读取推梗订阅失败: {exc!r}')
        self._meme_optin_groups = {}
    def _save_meme_optin_groups(self) -> None:
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True); atomic_write_json(self._meme_optin_path, {'groups': self._meme_optin_groups})
        except Exception as exc: logger.warning(f'sb6657 保存推梗订阅失败: {exc!r}')
    def _enabled_meme_optins(self) -> List[Tuple[str, Dict[str, Any]]]:
        self._migrate_optin_stores_if_needed(); out: List[Tuple[str, Dict[str, Any]]] = []
        for gid, meta in self._meme_optin_groups.items():
            if not isinstance(meta, dict) or meta.get('enabled') is not True: continue
            umo = self._normalize_umo(meta.get('umo'))
            if umo and is_allowed_group_id(gid) and is_allowed_umo(umo): out.append((str(gid), meta))
        return out
    def _meme_targets(self):
        return [(gid, meta) for gid, meta in self._enabled_meme_optins() if delivery.extras_allowed(self, gid)]

    def _auto_enable_meme_groups(self) -> int:
        if not self._meme_push_enabled_global(): return 0
        added = 0
        for gid, umo in self._enabled_optin_umos():
            if gid in self._meme_optin_groups: continue
            self._meme_optin_groups[gid] = {'umo': umo, 'enabled': True, 'match_id': ''}; added += 1
        if added:
            self._save_meme_optin_groups(); self._maybe_start_meme_poller(); logger.info(f'sb6657 meme push auto-enabled for {added} group(s)')
        return added
    def _maybe_start_meme_poller(self) -> None:
        if self._unloaded: return
        if self._meme_task and (not self._meme_task.done()): return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError: return
        self._meme_stop.clear(); self._meme_task = loop.create_task(self._meme_poll_loop(), name='sb6657-meme-push-poll')
    def _cmd_meme_toggle(self, event, turn_on: bool) -> str:
        gid = self._extract_group_id(event)
        if not self._is_test_group_event(event): return '推梗只能在群聊里开关。'
        umo = self._extract_umo(event); meta = self._meme_optin_groups.get(gid) or {}
        meta = {'umo': umo or str(meta.get('umo') or ''), 'enabled': bool(turn_on), 'match_id': str(meta.get('match_id') or '').strip()}
        self._meme_optin_groups[gid] = meta; self._save_meme_optin_groups()
        if turn_on:
            self._maybe_start_meme_poller(); self._meme_seen.baselined = False
            try:
                self._meme_seen.save(self._meme_seen_path)
            except Exception: pass
            return '已开启推梗。'
        return '已关闭推梗。'
    async def _cmd_meme_bind_match(self, event, arg: str) -> str:
        gid = self._extract_group_id(event)
        if not self._is_test_group_event(event): return '推梗赛事绑定只能在群聊里设置。'
        meta = self._meme_optin_groups.get(gid) or {'umo': self._extract_umo(event), 'enabled': True, 'match_id': ''}; arg = (arg or '').strip()
        if arg in ('清', '取消', '清除', 'off', 'clear', '0'):
            meta['match_id'] = ''; self._meme_optin_groups[gid] = meta; self._save_meme_optin_groups()
            return '已清除本群的赛事绑定。'
        match_id = ''; label = ''
        if arg.isdigit():
            match_id = arg; label = f'#{match_id}'
        else:
            try:
                matches = await self._fetch_match_list(); resolved = self._resolve_match_from_list(matches, arg)
                if resolved and resolved.get('__ambiguous__'):
                    preview = '\n'.join((self._format_match_line(m) for m in resolved['__ambiguous__'][:6]))
                    return f'赛事名「{arg}」匹配多个，请用 编号：\n{preview}'
                if not resolved: return f'未找到赛事「{arg}」。可用 6657 大赛 查看列表。'
                match_id = str(resolved.get('id')); label = self._format_match_line(resolved)
            except Exception as exc: return f'解析赛事失败：{exc}'
        meta['match_id'] = match_id
        if not meta.get('umo'): meta['umo'] = self._extract_umo(event)
        self._meme_optin_groups[gid] = meta; self._save_meme_optin_groups(); self._meme_seen.baselined = False
        try:
            self._meme_seen.save(self._meme_seen_path)
        except Exception: pass
        return f'本群推梗已绑定：{label}。'
    def _cmd_meme_status(self, event) -> str:
        gid = self._extract_group_id(event); meta = (self._meme_optin_groups.get(gid) if gid else None) or {}
        if meta: enabled = bool(meta.get('enabled'))
        else: enabled = bool(gid and (self._optin_groups.get(gid) or {}).get('enabled'))
        last = self._meme_last_push_ts; last_s = datetime.fromtimestamp(float(last), TZ_SHANGHAI).strftime('%m-%d %H:%M') if last else '还没推过'
        if not self._danmaku_meme_enabled(): danmaku_state = '关'
        elif not self._meme_push_enabled_global(): danmaku_state = '关（推梗总开关已关）'
        elif self._danmaku_client_up and self._danmaku_meme_want_listen(): danmaku_state = '已连弹幕'
        else: danmaku_state = '待机不连'
        return f"本群推梗：{('开' if enabled else '关')}\n高频弹幕：{danmaku_state}\n上次推送：{last_s}"
    async def _resolve_push_match_id(self) -> Tuple[str, str]:
        for _, meta in self._meme_targets():
            mid = str(meta.get('match_id') or '').strip()
            if mid: return (mid, 'match')
        try:
            prog = await self._fetch_in_progress_match()
            if isinstance(prog, dict) and prog.get('id') is not None: return (str(prog.get('id')), 'match-inprogress')
        except Exception: pass
        return ('', 'site-page')
    async def _fetch_memes_for_push(self, match_id: str) -> Tuple[List[MemeItem], str]:
        if match_id:
            records = await self._fetch_match_page(match_id, page_size=20); items: List[MemeItem] = []
            for rec in records:
                it = normalize_meme_record(rec, source='match', match_id=match_id, event_type='submit')
                if it: items.append(it)
            return (items, 'match')
        cache_key = 'meme_push_page:20'
        async def _fetch():
            payload = await self._http_json('GET', 'Page', params={'pageNum': 1, 'pageSize': 20}); self._assert_api_success(payload)
            return self._extract_records(payload)
        records = await self._call_api(cache_key, _fetch); items = []
        for rec in records:
            it = normalize_meme_record(rec, source='page', event_type='submit')
            if it: items.append(it)
        return (items, 'site-page')
    def _compose_meme_push_message(self, it: MemeItem, *, mode: str, match_label: str='') -> str:
        body = self._truncate(it.text)
        return render_meme_push_message(self._meme_push_message(), MemeItem(it.meme_id, body, it.source, it.event_type, it.match_id, it.raw), mode=mode, match_label=match_label)
    def _compose_danmaku_meme_message(self, text: str) -> str:
        body = self._truncate(str(text or '').strip())
        return render_meme_push_message(self._danmaku_meme_message(), MemeItem('', body, 'danmaku', 'danmaku', '', None), mode='danmaku')
    async def _push_danmaku_candidate(self, text: str, *, now: Optional[float]=None) -> int:
        if not self._danmaku_meme_enabled() or not self._meme_push_enabled_global() or (not self._meme_targets()): return 0
        body = str(text or '').strip()
        if not body: return 0
        it = MemeItem('', body, 'danmaku', 'danmaku', '', None); keys = it.dedupe_keys()
        if any((key in self._meme_seen for key in keys)):
            self._meme_seen.mark_many(keys)
            return 0
        when = time.time() if now is None else float(now)
        if not self._meme_gate.allow(when):
            logger.info('sb6657 danmaku meme rate-limited; skip phrase')
            return 0
        if not self._danmaku_meme_gate.allow(when):
            logger.info('sb6657 danmaku meme path-limited; skip phrase')
            return 0
        msg = self._compose_danmaku_meme_message(body); n = await self._send_meme_push_text(msg)
        if n > 0:
            self._meme_gate.mark_sent(when); self._danmaku_meme_gate.mark_sent(when); self._meme_last_push_ts = when; self._meme_seen.mark_many(keys)
            try:
                self._meme_seen.save(self._meme_seen_path)
            except Exception: pass
            logger.info('sb6657 danmaku meme sent=%s text=%s', n, body[:40])
        return n
    async def _cmd_meme_push_preview(self) -> str:
        try:
            match_id = self._monitor.match_id or (await self._resolve_push_match_id())[0]; items, mode = await self._fetch_memes_for_push(match_id)
        except Exception as exc:
            logger.warning(f'sb6657 推梗预览拉取失败: {exc!r}')
            return '梗暂时拉不到，稍后再试。'
        if not items: return '现在没有可推的梗。'
        ring = SeenIdRing(); ring.baselined = True; fresh, _ = pick_new_memes(items, ring, prefer_submit=self._meme_prefer_submit(), max_new=1)
        it = (fresh or items)[0]
        return self._compose_meme_push_message(it, mode=mode, match_label=match_id)
    async def _send_meme_push_text(self, text: str) -> int:
        umos = [str(meta.get('umo') or '').strip() for _gid, meta in self._meme_targets()]
        return await self._push_many([u for u in umos if u], 'meme', PRIO_MEME, text=text)
    async def _meme_poll_loop(self) -> None:
        logger.info('sb6657 meme push poller started')
        try:
            await asyncio.wait_for(self._meme_stop.wait(), timeout=5.0)
            return
        except asyncio.TimeoutError: pass
        while not self._meme_stop.is_set():
            try:
                self._sync_meme_gate_from_config()
                if self._meme_push_enabled_global() and self._meme_targets() and self._monitor.active:
                    async with self._meme_lock:
                        if self._monitor.match_id: match_id, mode_hint = (self._monitor.match_id, 'monitor-pin')
                        else: match_id, mode_hint = await self._resolve_push_match_id()
                        items, mode = await self._fetch_memes_for_push(match_id); self._meme_last_mode = mode; self._meme_last_match_id = match_id
                        fresh, did_base = pick_new_memes(items, self._meme_seen, prefer_submit=self._meme_prefer_submit(), max_new=self._meme_push_max_batch())
                        try:
                            self._meme_seen.save(self._meme_seen_path)
                        except Exception: pass
                        if did_base: logger.info(f'sb6657 meme push baseline set mode={mode} n={len(items)}')
                        elif fresh:
                            now = time.time()
                            for it in fresh:
                                if not self._meme_gate.allow(now):
                                    logger.info('sb6657 meme push rate-limited; skip remaining')
                                    break
                                msg = self._compose_meme_push_message(it, mode=mode, match_label=match_id); n = await self._send_meme_push_text(msg)
                                if n > 0:
                                    self._meme_gate.mark_sent(now); self._meme_last_push_ts = now; now = time.time()
                                    logger.info(f'sb6657 meme push sent={n} id={it.meme_id} mode={mode}')
            except asyncio.CancelledError: raise
            except Exception as exc: logger.warning(f'sb6657 meme poll tick failed: {exc!r}')
            try:
                await asyncio.wait_for(self._meme_stop.wait(), timeout=self._meme_poll_sec())
                break
            except asyncio.TimeoutError: continue
        logger.info('sb6657 meme push poller stopped')
    def _override_ttl_sec(self) -> float: return max(3600.0, self._cfg_float('tonight_override_ttl_sec', 86400.0))
    def _onair_await_sec(self) -> float: return max(60.0, self._cfg_float('onair_await_sec', 900.0))
    def _onair_mark_await(self) -> None: self._onair_await_until = time.time() + self._onair_await_sec()
    def _onair_awaiting(self) -> bool: return time.time() < float(self._onair_await_until or 0.0)
    def _load_tonight_override(self) -> None:
        self._tonight_override = None
        try:
            if not self._override_path.exists(): return
            obj = json.loads(self._override_path.read_text(encoding='utf-8'))
            if not isinstance(obj, dict): return
            text = str(obj.get('text') or '').strip()
            if not text: return
            expire_at = obj.get('expire_at')
            try:
                expire_at_f = float(expire_at) if expire_at is not None else 0.0
            except Exception: expire_at_f = 0.0
            if expire_at_f and time.time() >= expire_at_f:
                try:
                    self._override_path.unlink(missing_ok=True)
                except Exception: pass
                return
            self._tonight_override = {'kind': str(obj.get('kind') or ('match' if obj.get('match_id') is not None else 'text')), 'text': text, 'match_id': obj.get('match_id'), 'match_name': obj.get('match_name'), 'label': obj.get('label'), 'set_at': obj.get('set_at'), 'expire_at': expire_at_f, 'set_by_group': obj.get('set_by_group'), 'auto': bool(obj.get('auto')), 'bo': obj.get('bo'), 'match_end_ymd': obj.get('match_end_ymd'), 'external_match_id': str(obj.get('external_match_id') or ''), 'external_source': str(obj.get('external_source') or ''), 'pin_status': str(obj.get('pin_status') or ''), 'event_key': str(obj.get('event_key') or ''), 'event_edition': str(obj.get('event_edition') or ''), 'event_label': str(obj.get('event_label') or ''), 'event_tier': str(obj.get('event_tier') or ''), 'event_priority': obj.get('event_priority')}
        except Exception as exc:
            logger.warning(f'sb6657 读取在播钉死失败: {exc!r}'); self._tonight_override = None
    def _lock_expire_at(self, set_at: Any, expire_at: Any, end_ymd: str) -> float:
        try:
            expire = float(expire_at or 0.0)
        except Exception: expire = 0.0
        if expire > 0: return expire
        end = str(end_ymd or '').strip()[:10]
        if end.count('-') == 2:
            try:
                y, m, d = map(int, end.split('-'))
                return (datetime(y, m, d, tzinfo=TZ_SHANGHAI) + timedelta(days=1)).timestamp()
            except Exception: pass
        try:
            base = float(set_at or 0.0)
        except Exception: base = 0.0
        if base <= 0: base = time.time()
        return base + 12 * 3600.0
    def _lock_edition(self, edition: str, end_ymd: str, *labels: str) -> str:
        token = str(edition or '').strip()
        if token: return token
        return edition_for_text(*labels, str(end_ymd or '')) if any((str(x or '').strip() for x in labels)) or end_ymd else ''
    def _load_event_lock(self) -> None:
        self._event_lock = None
        try:
            if not self._event_lock_path.exists(): return
            obj = json.loads(self._event_lock_path.read_text(encoding='utf-8'))
            if not isinstance(obj, dict): return
            key = str(obj.get('event_key') or '').strip()
            if not key: return
            end_ymd = str(obj.get('end_ymd') or '').strip()[:10]
            if end_ymd and end_ymd.count('-') != 2: end_ymd = ''
            expire_at = self._lock_expire_at(obj.get('set_at'), obj.get('expire_at'), end_ymd)
            if expire_at and time.time() >= expire_at:
                self._event_lock_path.unlink(missing_ok=True)
                return
            if end_ymd:
                try:
                    y, m, d = map(int, end_ymd.split('-'))
                    if self._now_shanghai().date() > date(y, m, d):
                        self._event_lock_path.unlink(missing_ok=True)
                        return
                except Exception: end_ymd = ''
            edition = self._lock_edition(str(obj.get('event_edition') or ''), end_ymd, str(obj.get('event_label') or ''))
            self._event_lock = {'event_key': key, 'event_label': str(obj.get('event_label') or ''), 'event_tier': str(obj.get('event_tier') or ''), 'event_priority': obj.get('event_priority'), 'event_edition': edition, 'end_ymd': end_ymd, 'set_at': obj.get('set_at'), 'expire_at': expire_at}
            self._save_event_lock()
        except Exception as exc:
            logger.warning(f'sb6657 读取赛事锁失败: {exc!r}'); self._event_lock = None
    def _save_event_lock(self) -> None:
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True)
            if not self._event_lock:
                if self._event_lock_path.exists(): self._event_lock_path.unlink(missing_ok=True)
                return
            atomic_write_json(self._event_lock_path, self._event_lock)
        except Exception as exc: logger.warning(f'sb6657 保存赛事锁失败: {exc!r}')
    def _set_event_lock(self, profile: EventProfile, end_ymd: str='') -> None:
        if not profile or not profile.key: return
        now = time.time(); end = str(end_ymd or '').strip()[:10]
        if end and end.count('-') != 2: end = ''
        expire_at = self._lock_expire_at(now, 0.0, end); edition = self._lock_edition(profile.edition, end, profile.label or profile.key)
        self._event_lock = {'event_key': profile.key, 'event_label': profile.label or profile.key, 'event_tier': profile.tier, 'event_priority': profile.priority, 'event_edition': edition, 'end_ymd': end, 'set_at': now, 'expire_at': expire_at}
        self._save_event_lock()
    def _clear_event_lock(self) -> None:
        self._event_lock = None; self._save_event_lock()
    def _active_event_lock(self) -> Optional[Dict[str, Any]]:
        lock = self._event_lock
        if not lock: return None
        if tier_rank(str(lock.get('event_tier') or '')) < FEATURED_MIN_RANK:
            self._clear_event_lock()
            return None
        end = str(lock.get('end_ymd') or '').strip()[:10]; expire_at = self._lock_expire_at(lock.get('set_at'), lock.get('expire_at'), end)
        if expire_at and time.time() >= expire_at:
            self._clear_event_lock()
            return None
        if end.count('-') == 2:
            try:
                y, m, d = map(int, end.split('-'))
                if self._now_shanghai().date() > date(y, m, d):
                    self._clear_event_lock()
                    return None
            except Exception: pass
        return lock
    def _log_selection(self, action: str, *, chosen: Optional[Any]=None, candidates: Sequence[Any]=(), event: Optional[EventProfile]=None, reason: str='') -> None:
        self._selection_wait = ""
        if action == "wait":
            self._selection_wait = ("赛事间歇，等待同一赛事的下一场" if event else "当前没有符合自动选场条件的 S / S+ 赛事")
        cands = list(candidates or []); chosen_id = ''; event_key = event.key if event is not None else ''
        if chosen is not None:
            m = getattr(chosen, 'match', chosen); chosen_id = str(getattr(m, 'match_id', '') or '')
        sig = (action, chosen_id, event_key, tuple((str(getattr(getattr(c, 'match', c), 'match_id', '')) for c in cands[:8]))); now = time.time()
        if sig == self._last_selection_log_sig: return
        if action in ('keep', 'wait') and self._last_selection_log_sig:
            prev = self._last_selection_log_sig
            if prev[0] == action and prev[2] == event_key and (now - self._last_selection_log_ts < 600.0): return
        self._last_selection_log_sig = sig; self._last_selection_log_ts = now; chosen_c = chosen if isinstance(chosen, Candidate) else None
        missing = sorted(set(chosen_c.missing if chosen_c else ())); signals = sorted(set(chosen_c.signals if chosen_c else ()))
        tier = event.tier if event is not None else chosen_c.event.tier if chosen_c else 'unknown'
        names = ','.join((c.brief() for c in cands[:8])) if cands else '-'
        chosen_text = vs_text(chosen_c.match) if chosen_c else str((chosen or {}).get('text') or '') if isinstance(chosen, dict) else ''
        logger.info('sb6657 selection prediction=1 action=%s event=%s tier=%s chosen=%s candidates=%s signals=%s missing=%s reason=%s', action, event_key or '-', tier or 'unknown', chosen_text or chosen_id or '-', names, '|'.join(signals) or '-', '|'.join(missing) or '-', reason or '-')
    def _save_tonight_override(self) -> None:
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True)
            if not self._tonight_override:
                if self._override_path.exists(): self._override_path.unlink(missing_ok=True)
                return
            atomic_write_json(self._override_path, self._tonight_override)
        except Exception as exc: logger.warning(f'sb6657 保存在播钉死失败: {exc!r}')
    def _get_active_override(self) -> Optional[Dict[str, Any]]:
        self._load_tonight_override()
        pin = self._tonight_override
        if pin and pin.get('external_source') not in (None,'','dual','fixture','sample'):
            return None
        return pin
    def _set_onair_pin(self, event, *, text: str, kind: str='text', match_id: Any=None, match_name: Optional[str]=None, label: Optional[str]=None, ext: Optional[ExternalMatch]=None, auto: bool=False, end_ymd: str='', selection: Optional[Dict[str, Any]]=None) -> str:
        text = (text or '').strip()
        if not text: return '内容为空。'
        self._bind_generation += 1; now = time.time(); ttl = self._override_ttl_sec(); gid = self._extract_group_id(event) if event is not None else None
        bo = (ext.best_of if ext is not None and ext.best_of else None) or parse_bo_from_text(text); ext_id = ext.match_id if ext is not None else ''
        ext_src = ext.source if ext is not None else ''; selection = dict(selection or {}) if auto else {}
        self._tonight_override = {'kind': kind, 'text': text, 'match_id': match_id, 'match_name': match_name or text, 'label': label, 'bo': bo, 'match_end_ymd': end_ymd, 'set_at': now, 'expire_at': now + ttl, 'set_by_group': gid, 'auto': bool(auto), 'external_match_id': ext_id, 'external_source': ext_src, 'pin_status': (ext.status if ext is not None else '') or '', 'event_key': str(selection.get('event_key') or ''), 'event_edition': str(selection.get('event_edition') or ''), 'event_label': str(selection.get('event_label') or ''), 'event_tier': str(selection.get('event_tier') or ''), 'event_priority': selection.get('event_priority')}
        self._save_tonight_override(); self._monitor.match_id = str(match_id) if match_id is not None else ''; self._monitor.external_match_id = ext_id
        self._monitor.external_source = ext_src
        self._monitor.arm(reason='auto' if auto else 'manual-pick', match_id=match_id, match_name=str(match_name or text), bo=bo, match_end_ymd=end_ymd)
        self._monitor.match_end_ymd = str(end_ymd or '').strip()[:10]; self._monitor.bo = bo; self._monitor.save()
        if auto and selection and selection.get('event_key'):
            profile = EventProfile(key=str(selection.get('event_key') or ''), label=str(selection.get('event_label') or ''), tier=str(selection.get('event_tier') or 'unknown'), rank=tier_rank(str(selection.get('event_tier') or '')), priority=int(selection.get('event_priority') or 0), source='pin', edition=str(selection.get('event_edition') or ''))
            self._set_event_lock(profile, end_ymd)
        elif not auto:
            man_prof = match_event_profile(ext, (), self._now_shanghai().date()) if ext is not None else UNKNOWN_EVENT
            if man_prof.known and man_prof.featured:
                self._set_event_lock(man_prof, end_ymd)
            else:
                self._clear_event_lock()
        if ext is not None:
            self._score.bound = ext; self._score_last_brief = ext.short_text()
            if (not getattr(ext, 'stale', False) and ext.status == 'live'
                    and ext_id not in self._map_tracker.state
                    and (ext.source != 'dual' or ext.raw.get("mode") == "dual")):
                self._map_tracker.evaluate(ext, finished=False)
        else: self._score.clear_bound()
        self._meme_seen.baselined = False; self._highlight_seen.baselined = False
        try:
            self._meme_seen.save(self._meme_seen_path); self._highlight_seen.save(self._highlight_seen_path)
        except Exception: pass
        self._maybe_start_meme_poller(); self._maybe_start_highlight_poller(); self._maybe_start_score_poller()
        if ext is None: self._schedule_external_bind(text, event_hint=str(match_name or ''))
        return f'在看：{text}'
    def _cmd_tonight_clear(self) -> str:
        self._bind_generation += 1; cur = ''
        if self._tonight_override: cur = str(self._tonight_override.get('external_match_id') or '')
        cur = cur or self._monitor.external_match_id
        if cur: self._auto_skip.add(cur)
        self._tonight_override = None; self._save_tonight_override(); self._clear_event_lock(); self._monitor.disarm(reason='clear')
        self._monitor.external_match_id = ''; self._monitor.external_source = ''; self._monitor.save()
        try:
            self._score.clear_bound()
        except Exception: pass
        return '已取消。'
    def _is_no_match_today(self) -> bool:
        pin = self._get_active_override()
        return bool(pin and str(pin.get('kind') or '') == 'no_match')
    def _cmd_no_match_today(self, event=None) -> str:
        self._bind_generation += 1
        now_dt = self._now_shanghai()
        end_of_day = now_dt.replace(hour=23, minute=59, second=59, microsecond=0).timestamp()
        gid = self._extract_group_id(event) if event is not None else None
        self._tonight_override = {
            'kind': 'no_match',
            'text': '今日没在看比赛',
            'match_id': None,
            'match_name': '今日没在看比赛',
            'label': '今日没在看比赛',
            'bo': None,
            'match_end_ymd': now_dt.strftime('%Y-%m-%d'),
            'set_at': time.time(),
            'expire_at': max(time.time() + 60.0, end_of_day),
            'set_by_group': gid,
            'auto': False,
            'external_match_id': '',
            'external_source': '',
            'pin_status': 'no_match',
            'event_key': '',
            'event_edition': '',
            'event_label': '',
            'event_tier': '',
            'event_priority': None,
        }
        self._save_tonight_override(); self._clear_event_lock(); self._monitor.disarm(reason='no_match')
        self._monitor.external_match_id = ''; self._monitor.external_source = ''; self._monitor.save()
        try:
            self._score.clear_bound()
        except Exception: pass
        return '已标记今日没在看比赛，暂停自动盯场（次日自动恢复，或发 6657 自动匹配）。'
    def _cmd_auto_match_resume(self) -> str:
        self._auto_skip.clear()
        self._tonight_override = None; self._save_tonight_override(); self._clear_event_lock()
        self._monitor.external_match_id = ''; self._monitor.external_source = ''; self._monitor.save()
        try:
            self._score.clear_bound()
        except Exception: pass
        return '已恢复自动匹配（仅追踪 S / S+ 级大赛）。'
    def _quick_lock_options(self) -> List[Dict[str, Any]]:
        score = getattr(self, '_score', None)
        if score is None: return []
        today = self._now_shanghai().date()
        pool: List[ExternalMatch] = []
        seen = set()
        for src_list in (getattr(score, 'cache_live', None) or [], getattr(score, 'cache_upcoming', None) or []):
            for m in src_list:
                mid = str(getattr(m, 'match_id', '') or '')
                if not mid or mid in seen: continue
                if getattr(m, 'status', '') not in ('live', 'upcoming'): continue
                if (m.team1 or '').strip().upper() in ('', 'TBD') or (m.team2 or '').strip().upper() in ('', 'TBD'): continue
                if m.status == 'upcoming' and m.start_ts and not self._is_today_ts(m.start_ts): continue
                seen.add(mid); pool.append(m)
        out: List[Dict[str, Any]] = []
        for m in pool:
            prof = match_event_profile(m, (), today)
            tier = prof.tier if prof.known else ''
            featured = bool(prof.known and prof.featured)
            ev = cn_event_label(m.event or '') or str(m.event or '')
            if m.status == 'live':
                sc = f'{m.team1_score}:{m.team2_score}' if m.team1_score is not None and m.team2_score is not None else ''
                prefix = f'[LIVE {sc}]' if sc else '[LIVE]'
            else:
                tm = datetime.fromtimestamp(m.start_ts, TZ_SHANGHAI).strftime('%H:%M') if m.start_ts else '待定'
                prefix = f'[{tm}]'
            tag = f' ({tier})' if tier and tier not in ('below', 'unknown') else ''
            label = f'{prefix} {vs_text(m)} · {ev}{tag}' if ev else f'{prefix} {vs_text(m)}{tag}'
            out.append({
                'match_id': m.match_id,
                'label': label,
                'status': m.status,
                'tier': tier,
                'featured': featured,
                'rank': prof.rank,
                'start_ts': float(m.start_ts or 0),
            })
        out.sort(key=lambda r: (0 if r['featured'] else 1, 0 if r['status'] == 'live' else 1, -r['rank'], r['start_ts']))
        return out[:20]
    async def _cmd_quick_lock(self, event, value: str) -> str:
        val = str(value or '').strip()
        if not val or val == 'auto':
            return self._cmd_auto_match_resume()
        if val == 'no_match':
            return self._cmd_no_match_today(event)
        pool = list(getattr(self._score, 'cache_live', None) or []) + list(getattr(self._score, 'cache_upcoming', None) or [])
        target = self._match_from_pool(val, pool)
        if target is None:
            try:
                schedule = await self._schedule_matches()
                target = self._match_from_pool(val, schedule)
            except Exception: target = None
        if target is None:
            return '未在当前赛程中找到该场比赛。'
        await self._pin_live_match(event, target, auto=False)
        return f'已锁定：{vs_text(target)}'
    def _live_titles(self) -> List[str]:
        snap = self._last_combined; out: List[str] = []
        if snap is None: return out
        for plat in (snap.douyin, snap.douyu):
            if plat is not None and plat.is_live and getattr(plat, 'room_name', ''): out.append(str(plat.room_name))
        return out
    async def _sb_tournaments(self) -> List[Dict[str, Any]]:
        # Match ranking and labels use the dual feed only. Meme commands keep their own index.
        return []
    async def _live_matches(self) -> List[ExternalMatch]:
        if not self._score_available(): return []
        try:
            return list(await asyncio.to_thread(lambda: self._score.refresh_live()))
        except Exception as exc:
            logger.warning(f'sb6657 live match fetch failed: {exc!r}')
            return []
    def _today_bounds(self) -> Tuple[Any, float, float]:
        now = self._now_shanghai(); start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=0)
        return (now.date(), start.timestamp(), end.timestamp())
    def _upcoming_window_sec(self) -> float:
        _today, _start, end = self._today_bounds()
        return max(3 * 3600.0, end - self._now_shanghai().timestamp())
    def _shanghai_date(self, ts: Optional[float]) -> Optional[Any]:
        if ts is None: return None
        try:
            return datetime.fromtimestamp(float(ts), TZ_SHANGHAI).date()
        except Exception: return None
    def _is_today_ts(self, ts: Optional[float]) -> bool:
        today, start, end = self._today_bounds()
        if ts is None: return False
        try:
            val = float(ts)
        except Exception: return False
        return start <= val <= end
    def _start_label(self, m: Optional[ExternalMatch]) -> str:
        if m is None or not m.start_ts: return ''
        when = datetime.fromtimestamp(m.start_ts, TZ_SHANGHAI); today = self._now_shanghai().date()
        if when.date() == today: return when.strftime('%H:%M 开赛')
        if (when.date() - today).days == 1: return when.strftime('明天 %H:%M 开赛')
        return when.strftime('%m-%d %H:%M 开赛')
    def _watching_text(self, pin: Optional[Dict[str, Any]]=None, m: Optional[ExternalMatch]=None) -> str:
        vs = ''
        if m is not None and not self._score_output_allowed(m): m = None
        if pin and pin.get('external_source') not in (None,'','dual','fixture','sample'): pin = None
        if m is not None: vs = vs_text(m)
        elif pin: vs = str(pin.get('text') or '').strip()
        if not vs: return ''
        status = (m.status if m is not None else str((pin or {}).get('pin_status') or '')).strip()
        if status == 'upcoming':
            start = self._start_label(m)
            vs = f'{vs}（{start}，还没开打）' if start else f'{vs}（还没开打）'
        return self._source_note(vs, m, str((pin or {}).get('external_match_id') or ''))
    def _watching_line(self, pin: Optional[Dict[str, Any]]=None, m: Optional[ExternalMatch]=None) -> str:
        text = self._watching_text(pin, m)
        return f'在看：{text}' if text else ''
    def _clear_pin(self, *, skip_id: str='') -> None:
        self._bind_generation += 1
        if skip_id: self._auto_skip.add(skip_id)
        self._tonight_override = None; self._save_tonight_override()
        if self._monitor.active: self._monitor.disarm(reason='clear')
        self._monitor.external_match_id = ''; self._monitor.external_source = ''; self._monitor.save()
        try:
            self._score.clear_bound()
        except Exception: pass
    def _mark_pin_status(self, status: str) -> None:
        if not self._tonight_override: return
        self._tonight_override['pin_status'] = status; self._save_tonight_override()
    async def _ensure_match_detail(self, m: ExternalMatch) -> ExternalMatch:
        fn = getattr(self._score, 'ensure_detail', None)
        if not callable(fn) or not m or (not m.match_id): return m
        try:
            got = await asyncio.to_thread(fn, m.match_id)
        except Exception: return m
        if not got and m.source == 'dual':
            m.raw['origin'] = m.raw.get('origin','') + ' · 仅赛程，详情不可用'
        return got or m
    def _is_active_live(self, m: Optional[ExternalMatch]) -> bool: return bool(m is not None and m.status == 'live' and not getattr(m, 'stale', False) and (not self._series_finished(m)))
    async def _first_true_live(self, ranked: Sequence[ExternalMatch]) -> Optional[ExternalMatch]:
        for cand in ranked:
            if cand.match_id in self._auto_skip: continue
            checked = await self._ensure_match_detail(cand)
            if self._is_active_live(checked): return checked
            if checked.status == 'completed' or self._series_finished(checked): self._auto_skip.add(checked.match_id)
        return None
    async def _schedule_matches(self) -> List[ExternalMatch]:
        fn = getattr(self._score, 'list_schedule', None) or getattr(self._score.provider, 'list_schedule', None)
        if callable(fn):
            try:
                return list(await asyncio.to_thread(fn))
            except Exception as exc: logger.warning(f'sb6657 schedule fetch failed: {exc!r}')
        out: List[ExternalMatch] = []; seen = set()
        for group in (list(getattr(self._score, 'cache_live', None) or []), await self._upcoming_matches()):
            for m in group:
                if m.match_id and m.match_id not in seen:
                    seen.add(m.match_id); out.append(m)
        return out
    def _match_from_pool(self, mid: str, pool: Sequence[ExternalMatch]) -> Optional[ExternalMatch]:
        mid = (mid or '').strip(); team1 = team2 = ''; bound = getattr(self._score, 'bound', None)
        if bound is not None: team1, team2 = (bound.team1 or '', bound.team2 or '')
        if not (team1 and team2):
            pin = getattr(self, '_tonight_override', None) or {}; parsed = parse_teams_from_text(str(pin.get('text') or ''))
            if parsed: team1, team2 = parsed
        return find_in_pool(mid, pool, team1=team1, team2=team2)
    def _pin_is_stale(self, pin: Optional[Dict[str, Any]], *, live_hit: Optional[ExternalMatch], found: Optional[ExternalMatch]) -> bool:
        if not pin: return False
        if live_hit is not None and live_hit.status == 'live': return False
        if found is not None:
            if found.status == 'live': return False
            if found.status == 'completed' or self._series_finished(found): return True
            if found.status == 'upcoming': return not self._is_today_ts(found.start_ts)
        set_day = self._shanghai_date(pin.get('set_at')); today = self._now_shanghai().date()
        if set_day is not None and set_day < today: return True
        return False
    async def _upcoming_matches(self, within_sec: Optional[float]=None) -> List[ExternalMatch]:
        fn = getattr(self._score, 'list_upcoming', None) or getattr(self._score.provider, 'list_upcoming', None)
        if not callable(fn): return []
        if within_sec is None: within_sec = self._upcoming_window_sec()
        try:
            return list(await asyncio.to_thread(lambda: fn(within_sec=within_sec)))
        except TypeError:
            try:
                return list(await asyncio.to_thread(fn))
            except Exception: return []
        except Exception: return []
    async def _rank_live(self, live: List[ExternalMatch], *, event_key: str='', featured_only: bool=False) -> List[ExternalMatch]:
        sb = await self._sb_tournaments() if live else []
        return rank_live(live, titles=self._live_titles(), sb_matches=sb, today=self._now_shanghai().date(), event_key=event_key, featured_only=featured_only)
    async def _pin_live_match(self, event, m: ExternalMatch, *, auto: bool) -> str:
        sb = await self._sb_tournaments(); today = self._now_shanghai().date(); sbt = sb_tournament_for(m, sb, today)
        match_id = sbt.get('id') if sbt else None; name = str(sbt.get('matchesName') or '') if sbt else m.event
        profile = match_event_profile(m, sb, today, sbt=sbt); selection = profile.to_pin() if auto and profile.known else None
        end_ymd = str(sbt.get('endTime') or '')[:10] if sbt else ''
        if not end_ymd and self._event_lock and (self._event_lock.get('event_key') == profile.key):
            lock_edition = str(self._event_lock.get('event_edition') or '')
            if lock_edition and lock_edition == profile.edition: end_ymd = str(self._event_lock.get('end_ymd') or '')[:10]
        return self._set_onair_pin(event, text=vs_text(m), kind='match' if sbt else 'text', match_id=match_id, match_name=name, ext=m, auto=auto, end_ymd=end_ymd, selection=selection)
    def _rearm_after_offline(self) -> None:
        if not self._monitor.active and self._monitor.stopped_reason in ('offline', 'bo_end', 'match_end'):
            self._monitor.arm(reason='auto'); self._maybe_start_meme_poller(); self._maybe_start_highlight_poller(); self._maybe_start_score_poller()
    def _pin_event_profile(self, pin: Optional[Dict[str, Any]], found: Optional[ExternalMatch], live_hit: Optional[ExternalMatch], sb: Sequence[Dict[str, Any]], today: date) -> EventProfile:
        if not pin: return EventProfile()
        key = str(pin.get('event_key') or '').strip(); tier = str(pin.get('event_tier') or '').strip()
        if key and tier:
            try:
                priority = int(pin.get('event_priority') or 0)
            except Exception: priority = 0
            edition = str(pin.get('event_edition') or '').strip()
            if not edition:
                guess = event_profile_for_text(str(pin.get('event_label') or ''), str(pin.get('match_name') or ''), str(pin.get('text') or ''))
                if guess.known and guess.key == key: edition = guess.edition
            return EventProfile(key=key, label=str(pin.get('event_label') or key), tier=tier, rank=tier_rank(tier), priority=priority, source='pin', edition=edition)
        for m in (found, live_hit):
            if m is None: continue
            got = match_event_profile(m, sb, today)
            if got.known: return got
        return event_profile_for_text(str(pin.get('event_label') or ''), str(pin.get('match_name') or ''), str(pin.get('text') or ''))
    async def _first_true_candidate(self, ranked: Sequence[Candidate]) -> Optional[Tuple[Candidate, ExternalMatch]]:
        for cand in ranked:
            if cand.match.match_id in self._auto_skip: continue
            checked = await self._ensure_match_detail(cand.match)
            if self._is_active_live(checked): return (cand, checked)
            if checked.status == 'completed' or self._series_finished(checked): self._auto_skip.add(checked.match_id)
        return None
    def _should_migrate_low_tier_pin(self, pin: Dict[str, Any], current: EventProfile, live: Sequence[ExternalMatch], sb: Sequence[Dict[str, Any]], today: date, titles: Sequence[str]) -> bool:
        if not pin.get('auto'): return False
        if current.known and current.featured: return False
        if pin.get('event_key'):
            try:
                age = time.time() - float(pin.get('set_at') or 0.0)
            except Exception: age = 0.0
            if age < 600.0: return False
        ranked = evaluate_live(live, titles=titles, sb_matches=sb, today=today, skip_ids=list(self._auto_skip), featured_only=True)
        for cand in ranked:
            if current.key and cand.event.key == current.key: continue
            if cand.event.featured and cand.event.rank > current.rank: return True
        return False
    async def _auto_follow(self) -> Optional[ExternalMatch]:
        if not self._score_available(): return None
        pin = self._get_active_override()
        if pin and str(pin.get('kind') or '') == 'no_match':
            return None
        live = await self._live_matches(); today = self._now_shanghai().date(); sb = await self._sb_tournaments()
        titles = self._live_titles(); cur = ''
        if pin: cur = str(pin.get('external_match_id') or self._monitor.external_match_id or '')
        live_hit = self._match_from_pool(cur, live) if cur else None; finished_hit: Optional[ExternalMatch] = None
        if live_hit is not None and live_hit.status == 'live':
            live_hit = await self._ensure_match_detail(live_hit)
            if not self._is_active_live(live_hit):
                finished_hit = live_hit; live_hit = None
        schedule = await self._schedule_matches(); found = finished_hit or (self._match_from_pool(cur, schedule) if cur else None)
        if found is not None and getattr(found, 'stale', False): found = None
        if found is None and cur:
            fn = getattr(self._score, 'get_match', None) or getattr(self._score.provider, 'get_match', None)
            if callable(fn):
                try:
                    found = await asyncio.to_thread(fn, cur)
                except Exception: found = None
        if found is not None and getattr(found, 'stale', False): found = None
        if pin and self._monitor.active and found is not None and found.status == 'completed' and not getattr(found, 'stale', False):
            # The score poller owns terminal notifications and prediction settlement.
            return None
        if pin:
            profile = self._pin_event_profile(pin, found, live_hit, sb, today)
            if pin.get('auto') and profile.featured and (not self._event_lock): self._set_event_lock(profile, str(pin.get('match_end_ymd') or ''))
            if self._should_migrate_low_tier_pin(pin, profile, live, sb, today, titles):
                ranked = evaluate_live(live, titles=titles, sb_matches=sb, today=today, skip_ids=list(self._auto_skip), featured_only=True)
                self._log_selection('switch', chosen=ranked[0] if ranked else None, candidates=ranked, event=ranked[0].event if ranked else None, reason='legacy automatic low-tier pin, higher-tier event has live evidence')
                keep_ev = self._event_lock if (self._event_lock and tier_rank(str(self._event_lock.get('event_tier') or '')) >= FEATURED_MIN_RANK) else None
                self._clear_pin(skip_id=cur)
                if not keep_ev: self._clear_event_lock()
                pin, cur, found, live_hit = (None, '', None, None)
            elif not pin.get('auto'):
                ended = found is not None and (found.status == 'completed' or self._series_finished(found))
                if not ended:
                    if live_hit is not None and self._is_active_live(live_hit):
                        self._rearm_after_offline(); prev = str((pin or {}).get('pin_status') or '')
                        if prev == 'upcoming':
                            self._mark_pin_status('live')
                            if self._score.bound is None or self._score.bound.match_id != live_hit.match_id: self._score.bound = live_hit
                            self._log_selection('keep', chosen=live_hit, event=profile if profile.known else None, reason='manual pin went live')
                            return live_hit
                    elif found is not None and found.status == 'upcoming' and self._is_today_ts(found.start_ts):
                        self._mark_pin_status('upcoming')
                        if self._score.bound is None or self._score.bound.match_id != found.match_id: self._score.bound = found
                    self._log_selection('keep', chosen=found or live_hit, event=profile if profile.known else None, reason='manual pin is protected from automatic changes')
                    return None
                self._clear_pin(); self._clear_event_lock(); pin, cur, found, live_hit = (None, '', None, None)
            elif self._pin_is_stale(pin, live_hit=live_hit, found=found):
                skip = cur if found is not None and (found.status == 'completed' or self._series_finished(found)) else ''
                self._log_selection('switch', event=profile if profile.known else None, reason='pinned series finished or event lock expired')
                self._clear_pin(skip_id=skip)
                if self._event_lock and tier_rank(str(self._event_lock.get('event_tier') or '')) < FEATURED_MIN_RANK: self._clear_event_lock()
                pin, cur, found, live_hit = (None, '', None, None)
            else:
                if live_hit is not None and self._is_active_live(live_hit):
                    self._rearm_after_offline(); prev = str((pin or {}).get('pin_status') or '')
                    if prev == 'upcoming':
                        self._mark_pin_status('live')
                        if self._score.bound is None or self._score.bound.match_id != live_hit.match_id: self._score.bound = live_hit
                        self._log_selection('keep', chosen=live_hit, event=profile if profile.known else None, reason='pinned upcoming match is now live')
                        return live_hit
                    self._log_selection('keep', chosen=live_hit, event=profile if profile.known else None, reason='pinned series is still live; no ordinary score-gap switch')
                    return None
                if found is not None and found.status == 'upcoming' and self._is_today_ts(found.start_ts):
                    self._mark_pin_status('upcoming')
                    if self._score.bound is None or self._score.bound.match_id != found.match_id: self._score.bound = found
                    self._log_selection('keep', chosen=found, event=profile if profile.known else None, reason='pinned upcoming match is still today')
                    return None
                if found is not None and found.status == 'live':
                    self._log_selection('keep', chosen=found, event=profile if profile.known else None, reason='pinned source still says live even though the list omitted it')
                    return None
                self._log_selection('keep', event=profile if profile.known else None, reason='temporary list omission is not a series end')
                return None
        lock = self._active_event_lock(); today, start_ts, end_ts = self._today_bounds()
        if lock:
            lock_event = EventProfile(key=str(lock.get('event_key') or ''), label=str(lock.get('event_label') or ''), tier=str(lock.get('event_tier') or 'unknown'), rank=tier_rank(str(lock.get('event_tier') or '')), priority=int(lock.get('event_priority') or 0), source='event_lock', edition=str(lock.get('event_edition') or ''))
            lock_edition = lock_event.edition
            ranked = evaluate_live(live, titles=titles, sb_matches=sb, today=today, skip_ids=list(self._auto_skip), event_key=lock_event.key, event_edition=lock_edition)
            hit = await self._first_true_candidate(ranked)
            if hit is not None:
                cand, checked = hit; await self._pin_live_match(None, checked, auto=True); self._mark_pin_status('live')
                self._log_selection('choose', chosen=cand, candidates=ranked, event=cand.event, reason='featured event lock has a live series')
                return checked
            upcoming = await self._upcoming_matches()
            ranked_up = evaluate_upcoming(upcoming, titles=titles, sb_matches=sb, today=today, skip_ids=list(self._auto_skip), today_start_ts=start_ts, today_end_ts=end_ts, event_key=lock_event.key, event_edition=lock_edition)
            if ranked_up:
                best_up = replace(ranked_up[0], match=await self._ensure_match_detail(ranked_up[0].match))
                await self._pin_live_match(None, best_up.match, auto=True); self._mark_pin_status('upcoming')
                self._log_selection('choose', chosen=best_up, candidates=ranked_up, event=best_up.event, reason='featured event lock waits for its next series')
                return best_up.match
            self._log_selection('wait', event=lock_event, reason='featured event between series; not padding with a lower-tier event')
            return None
        ranked = evaluate_live(live, titles=titles, sb_matches=sb, today=today, skip_ids=list(self._auto_skip), featured_only=True)
        self._onair_candidates = [c.match for c in ranked]; self._onair_candidates_ts = time.time(); hit = await self._first_true_candidate(ranked)
        if hit is not None:
            cand, checked = hit; await self._pin_live_match(None, checked, auto=True); self._mark_pin_status('live')
            self._log_selection('choose', chosen=cand, candidates=ranked, event=cand.event, reason='highest-tier event with a live series')
            return checked
        upcoming = await self._upcoming_matches()
        ranked_up = evaluate_upcoming(upcoming, titles=titles, sb_matches=sb, today=today, skip_ids=list(self._auto_skip), today_start_ts=start_ts, today_end_ts=end_ts, featured_only=True)
        best_up = replace(ranked_up[0], match=await self._ensure_match_detail(ranked_up[0].match)) if ranked_up else None
        if best_up is not None:
            await self._pin_live_match(None, best_up.match, auto=True); self._mark_pin_status('upcoming')
            self._log_selection('choose', chosen=best_up, candidates=ranked_up, event=best_up.event, reason='highest-tier event with a soon upcoming series')
            return best_up.match
        if pin:
            logger.info(f"sb6657 auto-follow no featured match today, clear pin {pin.get('text') or cur}"); self._clear_pin()
        self._log_selection('wait', reason='no S/S+ event evidence; leaving selection empty')
        return None
    def _cmd_live_status_text(self, snap) -> str:
        pin = self._get_active_override(); bound = self._score.bound if getattr(self, '_score', None) else None
        if bound is not None and pin:
            mid = str(pin.get('external_match_id') or '')
            if mid and str(getattr(bound, 'match_id', '')) != mid: bound = None
        watching = self._watching_text(pin, bound) if pin and snap.is_live else ''
        return format_short_status(snap, douyu_short_id=self._douyu_room_id(), douyin_web_rid=self._douyin_web_rid(), watching=watching)
    @staticmethod
    def _parse_pick_index(arg: str) -> Optional[int]:
        t = (arg or '').strip(); m = re.fullmatch('第?\\s*([0-9]{1,2}|[一二两三四五六七八九十]|[A-La-l])\\s*(?:场|个)?', t)
        if not m: return None
        return resolve_confirm_token(m.group(1), 26)
    async def _cmd_live_list(self, *, interactive=True) -> str:
        live = await self._live_matches(); ranked = await self._rank_live(live)
        if interactive:
            self._onair_candidates = ranked
            self._onair_candidates_ts = time.time()
        if not ranked: return '暂无进行中的比赛。'
        lines = [f'{i}. {vs_text(m)}' for i, m in enumerate(ranked, 1)]
        if interactive:
            self._onair_mark_await()
            lines.append('换：6657 第二场 / 6657 换 队名')
        return self._source_note('\n'.join(lines), ranked[0])
    async def _cmd_switch(self, event, arg: str) -> str:
        arg = (arg or '').strip()
        if not arg: return await self._cmd_live_list()
        idx = self._parse_pick_index(arg)
        if idx is not None:
            cands = self._onair_candidates
            if not cands or time.time() - self._onair_candidates_ts > 120:
                cands = await self._rank_live(await self._live_matches()); self._onair_candidates = cands; self._onair_candidates_ts = time.time()
            if not cands: return '暂无进行中的比赛。'
            cands = [m for m in cands if self._score_output_allowed(m)]
            if idx >= len(cands): return f'只有 {len(cands)} 场在打。'
            await self._pin_live_match(event, cands[idx], auto=False)
            return self._source_note(f'已切换：{vs_text(cands[idx])}', cands[idx])
        pool = await self._live_matches(); pool = pool + await self._upcoming_matches(); hits = find_by_text(arg, pool)
        if hits:
            hits.sort(key=lambda m: (m.status != 'live', m.start_ts or 0)); await self._pin_live_match(event, hits[0], auto=False)
            return self._source_note(f'已切换：{vs_text(hits[0])}', hits[0])
        if parse_teams_from_text(arg):
            self._set_onair_pin(event, text=arg, kind='text')
            return f'已切换：{arg}'
        return f'没有找到「{arg}」的比赛。'
    async def _cmd_tonight_set(self, event, text: str) -> str:
        return await self._cmd_switch(event, text)
    async def _cmd_confirm(self, event, arg: str) -> str:
        return await self._cmd_switch(event, arg)
    async def _cmd_whats_on(self) -> str:
        pin = self._get_active_override()
        if not pin or not pin.get('text'): return '还没有在看的比赛。'
        bound = self._score.bound if getattr(self, '_score', None) else None
        if bound is not None:
            mid = str(pin.get('external_match_id') or '')
            if mid and str(getattr(bound, 'match_id', '')) != mid: bound = None
        line = self._watching_line(pin, bound); name = str(pin.get('match_name') or '')
        if name and name != str(pin.get('text') or '') and (name not in line): return f'{line}（{name}）'
        return line or '还没有在看的比赛。'
    def _cmd_monitor_status(self) -> str:
        pin = self._get_active_override(); lines = [f"监控：{('开' if self._monitor.active else '关')}"]
        if pin and pin.get('text'): lines.append(self._source_note(f"在看：{pin['text']}", match_id=str(pin.get('external_match_id') or '')))
        bound = self._score.bound
        if bound is not None and self._score_output_allowed(bound): lines.append(f'比分：{bound.short_text()}')
        if self._highlight_last_note: lines.append(f'看点：{self._highlight_last_note[:80]}')
        return '\n'.join(lines)
    def _cmd_monitor_on(self) -> str:
        pin = self._get_active_override()
        if not pin or not pin.get('text'):
            if self._score_available(): return '还没有在看的比赛，开播后会自动预测。也可以 6657 换 队名。'
            self._monitor.arm(reason='manual-live-only')
            self._maybe_start_meme_poller(); self._maybe_start_highlight_poller(); self._highlight_wake.set()
            return '直播监控已开（不含赛况；未配置数据源）。'
        self._bind_generation += 1; self._monitor.bind_from_pin(pin)
        self._monitor.arm(reason='manual', match_id=pin.get('match_id'), match_name=str(pin.get('match_name') or pin.get('text') or ''), bo=pin.get('bo'), match_end_ymd=str(pin.get('match_end_ymd') or ''), external_match_id=pin.get('external_match_id') or self._monitor.external_match_id, external_source=str(pin.get('external_source') or self._monitor.external_source or ''))
        self._meme_seen.baselined = False; self._highlight_seen.baselined = False
        try:
            self._meme_seen.save(self._meme_seen_path); self._highlight_seen.save(self._highlight_seen_path)
        except Exception: pass
        self._maybe_start_meme_poller(); self._maybe_start_highlight_poller(); self._maybe_start_score_poller(); self._highlight_wake.set()
        return '监控已开。'
    def _cmd_monitor_off(self) -> str:
        self._bind_generation += 1; was = self._monitor.disarm(reason='manual')
        return '监控已停。' if was else '监控本来就是关的。'
    def _daily_top_enabled_global(self) -> bool:
        raw = self.config.get('daily_top_enabled', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _daily_top_hm(self) -> Tuple[int, int]:
        raw = self._cfg_str('daily_top_time', '20:00').strip(); m = re.fullmatch('(\\d{1,2}):(\\d{2})', raw)
        if not m: return (20, 0)
        hour, minute = (int(m.group(1)), int(m.group(2)))
        if 0 <= hour <= 23 and 0 <= minute <= 59: return (hour, minute)
        return (20, 0)
    def _now_shanghai(self) -> datetime: return datetime.now(TZ_SHANGHAI)
    def _load_daily_top_groups(self) -> None:
        try:
            if self._daily_top_path.exists():
                obj = json.loads(self._daily_top_path.read_text(encoding='utf-8')); groups = obj.get('groups') if isinstance(obj, dict) else None
                if isinstance(groups, dict):
                    cleaned: Dict[str, Dict[str, Any]] = {}; migrated = False
                    for gid, meta in groups.items():
                        if not is_allowed_group_id(gid) or not isinstance(meta, dict) or (not is_allowed_umo(meta.get('umo'))): continue
                        raw_umo = str(meta.get('umo') or '').strip(); norm_umo = self._normalize_umo(raw_umo) or raw_umo
                        if norm_umo != raw_umo: migrated = True
                        cleaned[str(gid)] = {'umo': norm_umo, 'enabled': meta.get('enabled', True) is True}
                    self._daily_top_groups = cleaned
                    if migrated: self._save_daily_top_groups()
                    return
        except Exception as exc: logger.warning(f'sb6657 读取今日高位订阅失败: {exc!r}')
        self._daily_top_groups = {}
    def _save_daily_top_groups(self) -> None:
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True); atomic_write_json(self._daily_top_path, {'groups': self._daily_top_groups})
        except Exception as exc: logger.warning(f'sb6657 保存今日高位订阅失败: {exc!r}')
    def _enabled_daily_top_optins(self) -> List[Tuple[str, str]]:
        self._migrate_optin_stores_if_needed(); out: List[Tuple[str, str]] = []
        for gid, meta in self._daily_top_groups.items():
            if not delivery.extras_allowed(self, gid): continue
            if not isinstance(meta, dict) or meta.get('enabled') is not True: continue
            umo = self._normalize_umo(meta.get('umo'))
            if umo and is_allowed_group_id(gid) and is_allowed_umo(umo): out.append((str(gid), umo))
        return out
    def _daily_top_last_sent_date(self) -> str:
        try:
            if self._daily_top_state_path.exists():
                obj = json.loads(self._daily_top_state_path.read_text(encoding='utf-8'))
                if isinstance(obj, dict): return str(obj.get('last_sent_date') or '')
        except Exception: pass
        return ''
    def _save_daily_top_last_sent(self, day: str) -> None:
        try:
            self._data_dir.mkdir(parents=True, exist_ok=True)
            atomic_write_json(self._daily_top_state_path, {'last_sent_date': day})
        except Exception as exc: logger.warning(f'sb6657 保存今日高位发送记录失败: {exc!r}')
    def _maybe_start_daily_top_task(self) -> None:
        if self._unloaded: return
        if self._daily_top_task and (not self._daily_top_task.done()): return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError: return
        self._daily_top_stop.clear(); self._daily_top_task = loop.create_task(self._daily_top_loop(), name='sb6657-daily-top')
    def _daily_top_items_from_records(self, records: List[Any], limit: int=5) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        for rec in records or []:
            text = self._truncate(self._extract_barrage_text(rec).strip())
            if not text: continue
            cnt = None
            if isinstance(rec, dict) and rec.get('cnt') is not None and (str(rec.get('cnt')).strip() != ''): cnt = str(rec.get('cnt')).strip()
            items.append({'rank': len(items) + 1, 'text': text, 'copy_count': cnt})
            if len(items) >= limit: break
        return items
    def _lookup_known_umo(self, gid: str) -> str:
        self._migrate_optin_stores_if_needed(); gid = str(gid or '').strip()
        if not gid: return ''
        for store in (self._daily_top_groups, self._optin_groups, self._meme_optin_groups):
            meta = (store or {}).get(gid) or {}
            if isinstance(meta, dict):
                umo = self._normalize_umo(meta.get('umo'))
                if is_allowed_umo(umo): return umo
        return ''
    def _resolve_umo_for_gid(self, gid: str, explicit: str='') -> str:
        if not is_allowed_group_id(gid): return ''
        candidate = str(explicit or '').strip() or self._lookup_known_umo(str(gid).strip())
        if candidate: return self._normalize_umo(candidate)
        return default_umo_for_group(gid, getattr(self, 'context', None))
    def _format_daily_top(self, records: List[Any], limit: int=5) -> str:
        items = self._daily_top_items_from_records(records, limit)
        if not items: return ''
        lines = []
        for it in items:
            line = it['text']
            if it.get('copy_count'): line = f"{line}（复制{it['copy_count']}）"
            lines.append(f"{it['rank']}. {line}")
        return '今日高位 Top\n' + '\n'.join(lines)
    def _daily_top_should_fire(self) -> bool:
        if not self._daily_top_enabled_global(): return False
        if not self._enabled_daily_top_optins(): return False
        now = self._now_shanghai(); hour, minute = self._daily_top_hm(); slot = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if now < slot: return False
        today = now.date().isoformat()
        return self._daily_top_last_sent_date() != today
    def _build_daily_top_image_chain(self, path: Path):
        abs_path = str(Path(path).resolve())
        try:
            from astrbot.api.event import MessageChain
        except Exception as exc:
            logger.error(f'sb6657 今日高位无法构造 MessageChain: {exc!r}')
            return None
        if hasattr(MessageChain, 'file_image'):
            try:
                return MessageChain().file_image(abs_path)
            except Exception as exc: logger.warning(f'sb6657 MessageChain.file_image 失败，改试 Image.fromFileSystem: {exc!r}')
        try:
            from astrbot.api.message_components import Image
        except Exception as exc:
            logger.error(f'sb6657 今日高位无法导入 Image 组件: {exc!r}')
            return None
        try:
            return MessageChain(chain=[Image.fromFileSystem(abs_path)])
        except TypeError:
            try:
                chain = MessageChain()
                if hasattr(chain, 'chain'):
                    chain.chain.append(Image.fromFileSystem(abs_path))
                    return chain
            except Exception as exc:
                logger.error(f'sb6657 今日高位构造图片消息失败: {exc!r}')
                return None
        except Exception as exc:
            logger.error(f'sb6657 今日高位构造图片消息失败: {exc!r}')
            return None
    async def _send_daily_top_image(self, path: Path) -> int:
        targets = self._enabled_daily_top_optins()
        if not targets: return 0
        message_chain = self._build_daily_top_image_chain(path); sent = 0
        for gid, umo in targets:
            umo = self._normalize_umo(umo)
            if not is_allowed_group_id(gid) or not is_allowed_umo(umo): continue
            try:
                if message_chain is not None and hasattr(self.context, 'send_message'):
                    if await self.context.send_message(umo, message_chain) is not False:
                        sent += 1
                else: logger.warning(f'sb6657 今日高位无法发送到群 {gid}（缺少 MessageChain/send_message）')
            except Exception as exc: logger.warning(f'sb6657 今日高位发送失败 group={gid}: {exc!r}')
        return sent
    def _render_with_font(self, renderer, *args, **kwargs):
        try:
            from .daily_top_card import render_with_cjk_font
        except ImportError: from daily_top_card import render_with_cjk_font
        return render_with_cjk_font(self._cfg_str('cjk_font_path', ''), renderer, *args, match_palette=self._cfg_str('match_palette','cobalt'), **kwargs)
    async def _render_daily_top_png(self, items: List[Dict[str, Any]], out_path: Optional[Path]=None) -> Path:
        try:
            from .daily_top_card import render_daily_top_card
        except ImportError: from daily_top_card import render_daily_top_card
        if out_path is None: out_path = self._data_dir / 'cards' / 'daily_top.png'
        return self._render_with_font(render_daily_top_card, items, out_path=out_path, when=self._now_shanghai(), theme=self._card_theme())
    async def _daily_top_card_reply(self) -> ImageReply:
        try:
            records = await self._fetch_hot_24h()
        except Exception as exc:
            logger.warning(f'sb6657 今日高位生成失败: {exc!r}'); self._last_card_image = None
            return ImageReply(None, '近 24 小时暂无热门烂梗。')
        items = self._daily_top_items_from_records(records, 5)
        if not items:
            self._last_card_image = None
            return ImageReply(None, '近 24 小时暂无热门烂梗。')
        try:
            expected = self._request_card_path('daily_top'); path = await self._render_daily_top_png(items, out_path=expected)
            path = expected if path and Path(path) == expected and expected.is_file() else None
        except Exception as exc:
            logger.warning(f'sb6657 今日高位图渲染失败: {exc!r}'); self._last_card_image = None
            return ImageReply(None, self._format_daily_top(records, 5))
        out = Path(path) if path and Path(path).exists() else None; self._last_card_image = out
        return ImageReply(out, self._format_daily_top(records, 5))
    async def _run_daily_top_push(self) -> int:
        today = self._now_shanghai().date().isoformat()
        try:
            records = await self._fetch_hot_24h()
        except Exception as exc:
            logger.warning(f'sb6657 今日高位拉取失败: {exc!r}')
            return 0
        items = self._daily_top_items_from_records(records, 5)
        if not items:
            self._save_daily_top_last_sent(today); logger.info('sb6657 今日高位暂无数据，本日不再重试')
            return 0
        try:
            path = await self._render_daily_top_png(items)
        except Exception as exc:
            logger.error(f'sb6657 今日高位图片渲染失败，本次不推、不记已发送: {exc!r}')
            return 0
        sent = await self._send_daily_top_image(path)
        if sent:
            self._save_daily_top_last_sent(today); logger.info(f'sb6657 今日高位已推送图片 groups={sent} path={path}')
        else: logger.warning('sb6657 今日高位图片已生成但没有成功发到任何群，本日稍后重试')
        return sent
    async def _daily_top_preview_payload(self, *, theme: str='') -> Dict[str, Any]:
        import base64
        try:
            from .daily_top_card import SAMPLE_ITEMS, format_shanghai_date, render_daily_top_card
        except ImportError: from daily_top_card import SAMPLE_ITEMS, format_shanghai_date, render_daily_top_card
        source = 'fixture'; items: List[Dict[str, Any]] = []
        try:
            records = await self._fetch_hot_24h(); items = self._daily_top_items_from_records(records, 5)
            if items: source = 'live'
        except Exception as exc: logger.warning(f'sb6657 今日高位预览拉取失败，改用样例: {exc!r}')
        if not items:
            items = [dict(row) for row in SAMPLE_ITEMS]; source = 'fixture'
        out_path = self._data_dir / 'cards' / 'daily_top_preview.png'
        path = self._render_with_font(render_daily_top_card, items, out_path=out_path, when=self._now_shanghai(), theme=theme or self._card_theme())
        data = Path(path).read_bytes()
        return {'ok': True, 'source': source, 'date': format_shanghai_date(self._now_shanghai()), 'mime': 'image/png', 'image_base64': base64.b64encode(data).decode('ascii'), 'count': len(items)}
    async def _daily_top_loop(self) -> None:
        logger.info('sb6657 daily top scheduler started')
        try:
            await asyncio.wait_for(self._daily_top_stop.wait(), timeout=5.0)
            return
        except asyncio.TimeoutError: pass
        while not self._daily_top_stop.is_set():
            try:
                if self._daily_top_should_fire():
                    async with self._daily_top_lock:
                        if self._daily_top_should_fire(): await self._run_daily_top_push()
            except asyncio.CancelledError: raise
            except Exception as exc: logger.warning(f'sb6657 今日高位调度异常: {exc!r}')
            try:
                await asyncio.wait_for(self._daily_top_stop.wait(), timeout=30.0)
                return
            except asyncio.TimeoutError: pass
    def _maybe_start_highlight_poller(self) -> None:
        if self._unloaded: return
        if hasattr(self, '_highlight_wake'): self._highlight_wake.set()
        if self._highlight_task and (not self._highlight_task.done()): return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError: return
        self._highlight_stop.clear()
        if hasattr(self, '_highlight_wake'): self._highlight_wake.clear()
        self._highlight_task = loop.create_task(self._highlight_poll_loop(), name='sb6657-highlight-listen')
    def _highlight_poll_sec(self) -> float: return max(30.0, self._cfg_float('highlight_poll_sec', 120.0))
    def _highlight_enabled(self) -> bool:
        raw = self.config.get('highlight_push_enabled', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _highlight_listen_without_monitor(self) -> bool:
        raw = self.config.get('highlight_listen_without_monitor', False)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _highlight_want_listen(self) -> bool:
        return (self._highlight_enabled() and (self._highlight_listen_without_monitor() or self._monitor.active)
                and any(delivery.extras_allowed(self, gid) for gid, _ in self._enabled_optin_umos()))

    def _heat_enabled(self) -> bool:
        return self._flag("danmaku_heat_enabled") and PLATFORM_DOUYU in self._live_platforms()

    def _listen_want_listen(self) -> bool:
        return self._heat_enabled() or self._highlight_want_listen() or self._danmaku_meme_want_listen()

    def _reset_heat(self, state="offline") -> None:
        self._heat_connected = False
        self._active_danmaku_tracker = None
        self._heat_stream = None
        self._heat_state = state
        self._heat_last = 0.0
        if state == "offline":
            self._douyu_cached = None

    def _session_tracker(self, rid, start, heat):
        old = self._heat_stream
        if heat and old and old[0] == rid and not (old[1] and start and old[1] != start):
            tracker = self._active_danmaku_tracker
        else:
            tracker = None
        if tracker is None:
            tracker = DanmakuMemeTracker(window_sec=self._danmaku_window_sec(),
                                          min_count=self._danmaku_min_count(),
                                          min_senders=self._danmaku_min_senders())
            self._heat_last = 0.0
        else:
            tracker.window_sec = self._danmaku_window_sec()
            tracker.min_count = self._danmaku_min_count()
            tracker.min_senders = self._danmaku_min_senders()
        if heat:
            self._heat_stream = (rid, start or (old[1] if old and old[0] == rid else None))
            self._active_danmaku_tracker = tracker
            self._heat_state = "connecting"
        return tracker

    async def _highlight_idle(self, timeout: float) -> bool:
        if self._highlight_stop.is_set(): return True
        self._highlight_wake.clear(); tasks = [asyncio.create_task(self._highlight_stop.wait()), asyncio.create_task(self._highlight_wake.wait())]
        try:
            await asyncio.wait(tasks, timeout=max(1.0, float(timeout)), return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks: task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        return self._highlight_stop.is_set()
    async def _highlight_poll_loop(self) -> None:
        logger.info('sb6657 highlight/danmaku listener started')
        try:
            if await self._highlight_idle(3.0): return
            while not self._highlight_stop.is_set():
                try:
                    if not self._heat_enabled():
                        self._reset_heat("disabled")
                    self._maybe_stop_for_match_end(); want_highlight = self._highlight_want_listen(); want_danmaku = self._danmaku_meme_want_listen()
                    if not (want_highlight or want_danmaku or self._heat_enabled()):
                        self._highlight_client_up = False; self._danmaku_client_up = False
                        if self._highlight_listen_without_monitor(): self._highlight_last_note = '待机：需看点开关开、且有开播提醒 opt-in 群（不用开赛事监控）'
                        else: self._highlight_last_note = '待机：需监控开启、看点开关开、且有开播提醒 opt-in 群'
                        self._danmaku_last_note = '待机不连：需推梗开关开、推梗群 opt-in、且真实开播'
                        if await self._highlight_idle(self._highlight_poll_sec()): return
                        continue
                    try:
                        # Heat and official highlights only need Douyu. Never poll Douyin here.
                        enabled = self._live_platforms()
                        last = self._last_combined
                        combined = CombinedSnapshot(
                            enabled=enabled,
                            douyu=await self._fetch_douyu_snapshot() if PLATFORM_DOUYU in enabled else None,
                            douyin=last.douyin if last and PLATFORM_DOUYIN in enabled else None,
                        )
                    except Exception as exc:
                        self._heat_state = "unknown"
                        self._highlight_client_up = False; self._danmaku_client_up = False; self._highlight_last_note = f'房间状态查询失败，稍后再试：{exc!r}'[:160]
                        self._danmaku_last_note = '待机不连：房间状态查询失败'[:160]; logger.warning(f'sb6657 highlight live check failed: {exc!r}')
                        if await self._highlight_idle(min(60.0, self._highlight_poll_sec())): return
                        continue
                    snap = combined.douyu; douyin_live = bool(combined.douyin is not None and combined.douyin.is_live)
                    if snap is None or not snap.is_live or getattr(snap, "is_loop", False):
                        if snap is None:
                            self._heat_state = "unknown"
                        else:
                            self._reset_heat()
                            self._douyu_cached = (self._douyu_rid(), time.monotonic(), snap)
                        self._highlight_client_up = False; self._danmaku_client_up = False
                        if douyin_live:
                            self._highlight_last_note = '抖音在播，但本场看点只走斗鱼官方弹幕（aiodouyu）；抖音没有对应的官方看点接口，不连接、不推看点'
                            self._danmaku_last_note = '待机不连：抖音在播，高频弹幕只走斗鱼弹幕（aiodouyu）'
                        elif snap is None and PLATFORM_DOUYU in combined.enabled:
                            err = combined.errors.get(PLATFORM_DOUYU) or '斗鱼状态未知'; self._highlight_last_note = f'不连接弹幕：斗鱼查询失败（{err}）'[:160]
                            self._danmaku_last_note = '待机不连：斗鱼状态未知'[:160]
                        else:
                            state = '视频轮播中' if snap is not None and snap.is_loop else '未开播'; self._highlight_last_note = f'不连接弹幕：当前{state}（不算真实开播）'
                            self._danmaku_last_note = f'待机不连：当前{state}（不算真实开播）'
                        if await self._highlight_idle(self._highlight_poll_sec()): return
                        continue
                    ok, lib_note = aiodouyu_available()
                    if not ok:
                        self._heat_state = "unavailable"
                        self._highlight_client_up = False; self._danmaku_client_up = False; self._highlight_last_note = lib_note[:160]
                        self._danmaku_last_note = f'待机不连：{lib_note}'[:160]
                        if await self._highlight_idle(self._highlight_poll_sec()): return
                        continue
                    want_highlight = self._highlight_want_listen(); want_danmaku = self._danmaku_meme_want_listen()
                    if not (want_highlight or want_danmaku or self._heat_enabled()): continue
                    async with self._highlight_lock:
                        await self._highlight_listen_session(snap, want_highlight=want_highlight, want_danmaku=want_danmaku)
                except asyncio.CancelledError: raise
                except Exception as exc:
                    self._heat_state = "reconnecting"
                    self._highlight_client_up = False; self._danmaku_client_up = False; self._highlight_last_note = f'看点监听异常：{exc!r}'[:160]
                    self._danmaku_last_note = f'弹幕监听异常：{exc!r}'[:160]; logger.warning(f'sb6657 highlight listen tick failed: {exc!r}')
                    if await self._highlight_idle(15.0): return
        finally:
            self._highlight_client_up = False; self._danmaku_client_up = False; logger.info('sb6657 highlight/danmaku listener stopped')
    async def _highlight_listen_session(self, snap, *, want_highlight: Optional[bool]=None, want_danmaku: Optional[bool]=None) -> None:
        if want_highlight is None: want_highlight = self._highlight_want_listen()
        if want_danmaku is None: want_danmaku = self._danmaku_meme_want_listen()
        heat = self._heat_enabled()
        if not heat:
            self._reset_heat("disabled")
        if snap is None or not getattr(snap, "is_live", False) or getattr(snap, "is_loop", False):
            self._reset_heat("unknown" if snap is None else "offline")
            state = '视频轮播' if bool(getattr(snap, 'is_loop', False)) else '未开播'; self._highlight_client_up = False; self._danmaku_client_up = False
            if want_highlight: self._highlight_last_note = f'不连接弹幕：当前{state}（不算真实开播）'
            if want_danmaku: self._danmaku_last_note = f'待机不连：当前{state}（不算真实开播）'
            return
        rid = str(getattr(snap, 'rid', '') or self._douyu_rid()); show_start = getattr(snap, 'show_time', None)
        ingest = HighlightIngest(self._highlight_seen, grace_sec=DEFAULT_BASELINE_GRACE_SEC); ingest.on_session_start()
        if not (want_highlight or want_danmaku or heat):
            return
        tracker = self._session_tracker(rid, show_start, heat) if want_danmaku or heat else None
        aiodouyu = import_aiodouyu(); types: Set[str] = set()
        if want_highlight: types.update(HIGHLIGHT_TYPES)
        if tracker is not None: types.add('chatmsg')
        types.add('rss')
        client = aiodouyu.DanmakuClient(int(rid), types=types, transport='auto', emit_connection_events=True)
        if want_highlight: self._highlight_last_note = f'正在连接弹幕 rid={rid}'
        if want_danmaku: self._danmaku_last_note = f'正在连接弹幕 rid={rid}'
        last_live_check = time.time()
        next_msg = None
        agen = None
        try:
            async with client:
                self._heat_connected = False
                last_check = time.monotonic()
                self._highlight_client_up = self._danmaku_client_up = False
                agen = client.__aiter__()
                while not self._highlight_stop.is_set():
                    if self._highlight_wake.is_set() or time.monotonic() - last_check >= 2.0:
                        self._highlight_wake.clear()
                        last_check = time.monotonic()
                        if (heat, want_highlight, want_danmaku) != (self._heat_enabled(), self._highlight_want_listen(), self._danmaku_meme_want_listen()):
                            break
                        if tracker is not None:
                            tracker.window_sec = self._danmaku_window_sec()
                            tracker.min_count = self._danmaku_min_count()
                            tracker.min_senders = self._danmaku_min_senders()
                    # An idle check must not cancel __anext__ and close the generator.
                    if next_msg is None:
                        next_msg = asyncio.ensure_future(agen.__anext__())
                    ready, _ = await asyncio.wait({next_msg}, timeout=2.0)
                    msg = None
                    if ready:
                        try:
                            msg = next_msg.result()
                        except StopAsyncIteration:
                            break
                        finally:
                            next_msg = None
                    now = time.time()
                    if want_highlight and ingest.close_grace_if_due(now=now):
                        try:
                            self._highlight_seen.save(self._highlight_seen_path)
                        except Exception: pass
                        self._highlight_last_note = '基线窗口结束（未收到快照则只推此后新看点）'
                    if now - last_live_check >= 60.0:
                        last_live_check = now
                        try:
                            live_snap = await self._fetch_douyu_snapshot()
                        except Exception as exc:
                            logger.warning(f'sb6657 highlight mid-session live check failed: {exc!r}'); live_snap = None
                        if live_snap is not None and (not live_snap.is_live or getattr(live_snap, "is_loop", False)):
                            self._reset_heat()
                            self._douyu_cached = (self._douyu_rid(), time.monotonic(), live_snap)
                            state = '视频轮播' if live_snap.is_loop else '未开播'; self._highlight_last_note = f'中途确认已{state}，断开看点连接'
                            self._danmaku_last_note = f'中途确认已{state}，断开弹幕连接'
                            break
                        if live_snap is not None and getattr(live_snap, 'show_time', None):
                            if (show_start and live_snap.show_time != show_start) or str(getattr(live_snap, "rid", "") or rid) != rid:
                                self._reset_heat("connecting")
                                break
                            show_start = live_snap.show_time
                            if heat: self._heat_stream = (rid, show_start)
                    if msg is None: continue
                    if msg.get("type") == "aiodouyu.disconnected":
                        self._highlight_client_up = self._danmaku_client_up = False
                        self._heat_connected = False
                        self._heat_state = "reconnecting"
                        self._danmaku_last_note = "弹幕连接中断，正在重连"
                        continue
                    if not self._heat_connected and not self._highlight_client_up and not self._danmaku_client_up:
                        self._heat_connected = heat
                        self._highlight_client_up = bool(want_highlight)
                        self._danmaku_client_up = bool(want_danmaku)
                        if want_highlight: self._highlight_last_note = "已连接弹幕，等待斗鱼看点"
                        if want_danmaku: self._danmaku_last_note = "正在统计高频弹幕"
                    if msg.get("type") == "aiodouyu.connected":
                        continue
                    not_live = rss_not_true_live(msg)
                    if not_live is True:
                        self._reset_heat()
                        self._highlight_last_note = '弹幕 rss 显示非真实开播，断开看点连接'; self._danmaku_last_note = '弹幕 rss 显示非真实开播，断开弹幕连接'
                        break
                    mtype = str(msg.get('type') or '')
                    if want_highlight and mtype in HIGHLIGHT_TYPES and self._highlight_want_listen():
                        result = ingest.ingest(msg, now=now, expect_rid=rid, show_start_ts=show_start)
                        if result.baselined_now or result.to_push:
                            try:
                                self._highlight_seen.save(self._highlight_seen_path)
                            except Exception: pass
                        if result.baselined_now:
                            logger.info('sb6657 highlight %s', result.note); self._highlight_last_note = result.note
                        for it in result.to_push:
                            text = format_highlight_text(it); n = await self._send_live_notify(text, kind='highlight', prio=PRIO_HIGHLIGHT)
                            logger.info('sb6657 highlight pushed id=%s groups=%s title=%s', it.hid, n, (it.title or '')[:40])
                            self._highlight_last_note = f'已推看点 {it.title}'[:160]
                        continue
                    if tracker is not None and mtype == 'chatmsg':
                        sender = msg.get('uid') or msg.get('nn') or ''
                        phrase = tracker.observe(msg.get('txt'), sender, now=now)
                        if heat: self._heat_last = now
                        if phrase and want_danmaku and self._danmaku_meme_want_listen():
                            n = await self._push_danmaku_candidate(phrase, now=now)
                            if n > 0: self._danmaku_last_note = f'已推高频弹幕 {phrase}'[:160]
                            else: self._danmaku_last_note = f'高频弹幕未推（已去过重或限速）：{phrase}'[:160]
        finally:
            self._heat_connected = False
            if heat and self._heat_stream:
                self._heat_state = "reconnecting"
            if next_msg is not None:
                next_msg.cancel()
                await asyncio.gather(next_msg, return_exceptions=True)
            if agen is not None and hasattr(agen, "aclose"):
                try:
                    await agen.aclose()
                except Exception:
                    pass
            self._highlight_client_up = False; self._danmaku_client_up = False
            try:
                await asyncio.wait_for(client.close(), timeout=3.0)
            except Exception: pass
            try:
                self._highlight_seen.save(self._highlight_seen_path)
            except Exception: pass
    def _maybe_stop_for_match_end(self) -> None:
        from datetime import date
        end = (self._monitor.match_end_ymd or '').strip()[:10]
        if not end or end.count('-') != 2: return
        try:
            y, m, d = map(int, end.split('-')); end_d = date(y, m, d)
        except Exception: return
        if date.today() > end_d:
            if self._monitor.disarm(reason='match_end'): logger.info(f'sb6657 monitor stopped: match_end_ymd={end}')
    def _score_output_allowed(self, match=None, match_id=''):
        if getattr(match,'source','') not in ('','dual','fixture','sample'): return False
        return not match_id or ':' not in match_id or match_id.startswith(('dual:', 'sample:', 'fixture:'))
    @staticmethod
    def _source_note(text, match=None, match_id=''):
        origin = getattr(match,'raw',{}).get('origin')
        return text + '\n' + origin if origin and origin not in text else text
    def _configure_score_provider(self) -> None:
        provider = (self._cfg_str('external_score_provider', 'auto') or 'auto').strip().lower()
        timeout = max(8.0, self._cfg_float('timeout_sec', 8.0))
        if not self._external_score_enabled():
            provider = 'none'
        if provider == 'fixture' and getattr(self._score.provider, 'name', '') == 'fixture':
            return
        old = self._score.provider
        self._score.configure_provider(provider, timeout=timeout, poll_sec=self._score_poll_sec())
        if old is not self._score.provider:
            self._bind_generation = getattr(self, '_bind_generation', 0) + 1
            self._score_last_brief = ''
            self._onair_candidates = []; self._onair_candidates_ts = 0.0
            if getattr(self, '_monitor', None) and self._monitor.external_source != self._score.provider.name:
                self._monitor.external_match_id = ''; self._monitor.external_source = ''; self._monitor.save()
            pin = getattr(self, '_tonight_override', None)
            if pin and pin.get('external_source') != self._score.provider.name:
                if pin.get('external_source'):
                    pin.update(external_match_id='', external_source=''); self._save_tonight_override()
    def _external_score_enabled(self) -> bool:
        raw = self.config.get('external_score_enabled', True)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _score_available(self) -> bool:
        if not self._external_score_enabled(): return False
        self._configure_score_provider()
        return bool(self._score.provider.ready()[0])
    def _score_unavailable_text(self) -> str:
        return '外部赛事数据已关闭，请开启 external_score_enabled 并将来源设为 auto（5EPlay + 完美电竞）。'
    def _score_poll_sec(self) -> float: return max(60.0, self._cfg_float('external_score_poll_sec', 60.0))
    def _score_token(self) -> tuple:
        pin = self._tonight_override or {}
        return (self._bind_generation, id(self._score.provider), pin.get('set_at'), pin.get('match_id'), pin.get('text'), self._monitor.active, self._monitor.match_id, self._monitor.external_match_id)
    def _query_score_service(self) -> ScoreService:
        self._configure_score_provider(); query = copy(self._score); query.on_rows = None
        return query
    def _commit_score(self, token: tuple, m: Optional[ExternalMatch], note: str='') -> bool:
        if self._unloaded or token != self._score_token() or (not self._monitor.active) or (m is None) or getattr(m, 'stale', False): return False
        self._score.bound = m
        if note: self._score.last_bind_note = note
        self._score_last_brief = m.format_brief()
        if m.match_id != self._monitor.external_match_id or m.source != self._monitor.external_source or (m.best_of and (not self._monitor.bo)):
            self._monitor.external_match_id = m.match_id; self._monitor.external_source = m.source; self._monitor.bo = self._monitor.bo or m.best_of
            self._monitor.save()
        pin = self._tonight_override
        if pin is not None and (pin.get('external_match_id') != m.match_id or pin.get('external_source') != m.source):
            pin.update(external_match_id=m.match_id, external_source=m.source)
            if m.best_of and (not pin.get('bo')): pin['bo'] = m.best_of
            self._save_tonight_override()
        return True
    def _schedule_external_bind(self, pin_text: str, *, event_hint: str='') -> None:
        if self._unloaded or not self._external_score_enabled(): return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError: return
        query = self._query_score_service(); token = self._score_token()
        if not query.provider.ready()[0]: return
        async def _job():
            try:
                match, note = await asyncio.to_thread(query.bind_from_pin, pin_text, event_hint=event_hint)
                if self._commit_score(token, match, note): logger.info(f'sb6657 external bind: {match.format_brief()}')
            except Exception as exc: logger.warning(f'sb6657 external bind failed: {exc!r}')
        task = loop.create_task(_job(), name='sb6657-external-bind'); self._bind_tasks.add(task); task.add_done_callback(self._bind_tasks.discard)
    def _maybe_start_score_poller(self) -> None:
        if self._unloaded: return
        if self._score_task and (not self._score_task.done()): return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError: return
        self._score_stop.clear(); self._score_task = loop.create_task(self._score_poll_loop(), name='sb6657-score-poll')
    async def _score_poll_loop(self) -> None:
        logger.info('sb6657 external score poller started')
        try:
            await asyncio.wait_for(self._score_stop.wait(), timeout=12.0)
            return
        except asyncio.TimeoutError: pass
        while not self._score_stop.is_set():
            try:
                if self._score_available() and (self._monitor.active or bool(self._team_watch.all_groups())):
                    async with self._score_lock:
                        pin = self._get_active_override() or {}; query = self._query_score_service(); token = self._score_token()
                        t0_poll = time.monotonic()
                        polled = None
                        if self._monitor.active:
                            polled = await asyncio.to_thread(self._query_score_tick, query, self._monitor.external_match_id, str(pin.get('text') or self._monitor.match_name or ''), str(pin.get('match_name') or self._monitor.match_name or ''))
                        if self._team_watch.all_groups():
                            cached_m = list(await asyncio.to_thread(query.refresh_live))
                            await self._check_team_watch_alerts([x for x in cached_m if not getattr(x, 'stale', False)])
                        if polled is not None and not getattr(polled, 'stale', False):
                            lat_ms = int((time.monotonic() - t0_poll) * 1000)
                            self._telemetry.record_source_ok(str(polled.source or 'unknown'), latency_ms=lat_ms)
                        if token == self._score_token() and self._score.provider is query.provider:
                            self._score.last_matches = query.last_matches
                            self._score.updated_ts = query.updated_ts
                            self._score.last_error = query.last_error
                            if self._monitor.active:
                                reason = ""
                                if polled is None or polled.stale:
                                    reason = "本轮未取得可用比分，等待下次核对"
                                self._last_card_poll = dict(mid=self._monitor.external_match_id, at=int(time.time()), reason=reason)
                        if self._commit_score(token, polled, query.last_bind_note):
                            self._score.last_poll_ts = query.last_poll_ts; await self._after_score_poll(polled)
            except asyncio.CancelledError: raise
            except Exception as exc: logger.warning(f'sb6657 score poll tick failed: {exc!r}')
            try:
                await asyncio.wait_for(self._score_stop.wait(), timeout=self._score_poll_sec())
                break
            except asyncio.TimeoutError: continue
        logger.info('sb6657 external score poller stopped')
    @staticmethod
    def _query_score_tick(query: ScoreService, mid: str, text: str, hint: str) -> Optional[ExternalMatch]:
        if not query.provider.ready()[0]: return None
        if not mid and text:
            match, _note = query.bind_from_pin(text, event_hint=hint); mid = match.match_id if match else ''
        polled = query.poll_bound(mid) if mid else None
        if polled is not None and not getattr(polled, 'detail', False):
            enrich = getattr(query.provider, 'enrich_match', None)
            if callable(enrich):
                try:
                    polled = enrich(polled) or polled
                    if getattr(query, 'bound', None) and query.bound.match_id == polled.match_id:
                        query.bound = polled
                except Exception:
                    pass
            else:
                svc_detail = getattr(query, 'ensure_detail', None)
                if callable(svc_detail):
                    try:
                        polled = svc_detail(polled.match_id) or polled
                    except Exception:
                        pass
        return polled
    def _series_finished(self, m: ExternalMatch) -> bool:
        if getattr(m, 'stale', False): return False
        if m.source == 'dual': return m.status == 'completed' and m.raw.get('mode') == 'dual'
        return is_series_finished(best_of=m.best_of, team1_score=m.team1_score, team2_score=m.team2_score, status=m.status)
    async def _after_score_poll(self, m: ExternalMatch) -> None:
        token = self._score_token(); finished = self._series_finished(m)
        pending = m.stale or (m.source == "dual" and m.raw.get("mode") != "dual")
        self._last_card_poll = dict(mid=m.match_id, at=int(time.time()),
                                    reason="等待 5EPlay 与完美电竞确认" if pending else "")
        try:
            if pending: return
            if not finished and str(getattr(m, 'status', '') or '').lower() == 'live': await self._maybe_open_prediction_window(m)
            await self._sweep_expired_prediction_windows(); ev = self._map_tracker.evaluate(m, finished=finished)
            if finished and (ev is None or ev.kind != 'final'): await self._settle_finished_predictions(m, (m.team1_score, m.team2_score))
            if ev is not None:
                async with self._map_push_lock:
                    await self._push_map_event(m, ev)
            elif not finished and m.status == "live" and hasattr(self, "_watch_card_lock") and token == self._score_token():
                await self._push_watch_card(m)
        except asyncio.CancelledError: raise
        except Exception as exc: logger.warning(f'sb6657 map-end push failed: {exc!r}')
        if finished and (not self._unloaded) and (token == self._score_token()) and self._monitor.disarm(reason='bo_end'):
            logger.info(f'sb6657 monitor stopped: bo_end {m.format_brief()}'); watch_ids = getattr(self._score.provider, 'watch_ids', None)
            if isinstance(watch_ids, set): watch_ids.discard(m.match_id)
            self._clear_pin(skip_id=m.match_id)
            try:
                nxt = await self._auto_follow()
            except Exception as follow_exc:
                logger.warning(f'sb6657 auto-follow after series end failed: {follow_exc!r}'); nxt = None
            if nxt is not None:
                try:
                    await self._push_watch_card(nxt)
                except Exception as card_exc: logger.warning(f'sb6657 watch card after series end failed: {card_exc!r}')
    def _map_card_targets(self) -> List[Tuple[str, str]]:
        seen: Set[str] = set(); out: List[Tuple[str, str]] = []
        pairs = list(self._enabled_optin_umos()) + [(gid, str(meta.get('umo') or '').strip()) for gid, meta in self._enabled_meme_optins()]
        for gid, umo in pairs:
            if not is_allowed_group_id(gid) or not is_allowed_umo(umo): continue
            if umo and umo.rsplit(':', 1)[-1] == str(gid) and gid not in seen and (str(gid) not in self._card_optout):
                seen.add(gid); out.append((gid, umo))
        return out
    def _load_card_optout(self) -> Dict[str, str]:
        try:
            obj = json.loads(self._card_optout_path.read_text(encoding='utf-8')); groups = obj.get('groups') if isinstance(obj, dict) else None
            if isinstance(groups, dict):
                cleaned: Dict[str, str] = {}; migrated = False
                for g, u in groups.items():
                    if not g or not is_allowed_group_id(g): continue
                    raw_u = str(u or '').strip(); norm_u = self._normalize_umo(raw_u) or raw_u
                    if norm_u != raw_u: migrated = True
                    cleaned[str(g)] = norm_u
                if migrated:
                    self._card_optout = cleaned; self._save_card_optout()
                return cleaned
        except Exception: pass
        return {}
    def _save_card_optout(self) -> None:
        try:
            self._card_optout_path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_json(self._card_optout_path, {'groups': self._card_optout})
        except Exception as exc: logger.warning(f'sb6657 保存图卡开关失败: {exc!r}')
    def _set_group_cards(self, gid: str, umo: str, enabled: bool) -> None:
        gid = str(gid)
        if not (is_allowed_group_id(gid) and is_allowed_umo(umo) and (type(enabled) is bool)): return
        if enabled: self._card_optout.pop(gid, None)
        else: self._card_optout[gid] = str(umo or '')
        self._save_card_optout()
    def _flag(self, key: str, default: bool=True) -> bool:
        raw = self.config.get(key, default)
        if isinstance(raw, str): return raw.strip().lower() not in ('0', 'false', 'no', 'off', '关')
        return bool(raw)
    def _player_stats_enabled(self) -> bool: return self._flag('player_stats_enabled')
    def _map_end_push_enabled(self) -> bool: return self._flag('map_end_push_enabled')
    async def _render_map_event_card(self, m: ExternalMatch, ev: MapEvent, *, sample: bool=False, next_match: Any='lookup') -> Optional[Path]:
        event = cn_event_label(m.event or '') or (m.event or '') if sample else await self._event_label(m); stamp = self._score_stamp(); raw = m.raw or {}
        bo_n = self._monitor.bo or m.best_of
        def _work() -> Optional[Path]:
            logo_a, logo_b, event_logo = self._team_logos(m); players = None
            if self._player_stats_enabled() and (not sample) and 'player_stats' in getattr(m, 'capabilities', ()):
                players = m.raw.get('totals') if ev.kind == 'final' else m.raw.get('players', {}).get(ev.map_name.lower())
            foot = self._card_footnote(m, stamp=stamp, players=bool(players), sample=sample); tag = 'final' if ev.kind == 'final' else str(ev.map_index)
            if ev.kind != 'final' or not self._flag('series_next_match_enabled'): nxt = None
            elif next_match != 'lookup': nxt = next_match
            else: nxt = self._next_match_for(m)
            if players and m.source=='dual':
                target = self._data_dir / 'cards' / f'map_end_{ev.match_id.replace(":", "_")}_{tag}.png'
                return self._render_with_font(render_board, m, players, ev.kind, target, (logo_a, logo_b), ev=ev, nxt=nxt, highlight=self._series_danmaku_highlight() if ev.kind=='final' else '')
            path, _ = self._render_with_font(render_map_end_card, event=event, team_a=short_team(m.team1), team_b=short_team(m.team2), series=ev.series, map_name=ev.map_name, map_no=ev.map_no, map_score=ev.map_score, maps=ev.maps, next_map=ev.next_map, final=ev.kind == 'final', bo=f'BO{bo_n}' if bo_n else '', players=players, footnote=foot, out_path=self._data_dir / 'cards' / (f'preview_map_{tag}.png' if sample else f'map_end_{ev.match_id.replace(":", "_")}_{tag}.png'), event_logo=event_logo, logo_a=logo_a, logo_b=logo_b, next_match=nxt, series_winner=short_team(m.winner) if getattr(m, 'winner', '') else '', danmaku_highlight=self._series_danmaku_highlight() if ev.kind == 'final' else '')
            return path
        return await asyncio.to_thread(_work)
    def _map_event_text(self, m: ExternalMatch, ev: MapEvent) -> str:
        a, b = ev.series; line = f"{short_team(m.team1)} {('-' if a is None else a)}:{('-' if b is None else b)} {short_team(m.team2)}"
        if ev.kind == 'final' and getattr(m, 'winner', ''): line += ' · 获胜：' + m.winner
        if ev.kind == 'map':
            ra = '-' if ev.map_score[0] is None else ev.map_score[0]; rb = '-' if ev.map_score[1] is None else ev.map_score[1]
            line += f' · {ev.map_name} {ra}:{rb}'
        return self._source_note(line, m)
    async def _settle_finished_predictions(self, m: ExternalMatch, series: tuple) -> None:
        if not self._prediction_enabled(): return
        if m.source == "dual" and not self._series_finished(m): return
        if not self._score_output_allowed(m): return
        try:
            self._predictions.close_window(m.match_id); task = self._prediction_close_tasks.pop(str(m.match_id or ''), None)
            if task is not None and (not task.done()): task.cancel()
        except Exception as exc: logger.info(f'sb6657 结算前关闭竞猜窗口跳过: {exc!r}')
        a, b = series
        winner = getattr(m, 'winner', '')
        if winner not in (m.team1, m.team2):
            winner = m.team1 if a is not None and b is not None and a > b else m.team2 if a is not None and b is not None and b > a else ''
        if not winner or getattr(m, 'stale', False): return
        try:
            announcements = self._predictions.settle_match(m.match_id, winner)
        except Exception as exc:
            logger.warning(f'sb6657 竞猜自动结算失败: {exc!r}')
            return
        notice = self.config.get('prediction_settlement_notice', 'follow')
        if not announcements or notice not in ('follow', 'on'): return
        for gid, umo in self._map_card_targets():
            if notice == 'follow' and not accepts_result(self, gid, 'final'): continue
            if gid not in announcements or not is_allowed_group_id(gid) or (not is_allowed_umo(umo)): continue
            try:
                await self._push.submit(umo, 'prediction', prio=PRIO_CARD, text=self._source_note(announcements[gid], m))
            except Exception as exc: logger.warning(f'sb6657 竞猜结算通知失败: {exc!r}')
    async def _push_map_event(self, m: ExternalMatch, ev: MapEvent) -> int:
        if not self._score_output_allowed(m): return 0
        if ev.kind == 'final': await self._settle_finished_predictions(m, ev.series)
        if not self._map_end_push_enabled(): return 0
        targets = [(gid, umo) for gid, umo in self._map_card_targets()
                   if accepts_result(self, gid, ev.kind)]
        if not targets: return 0
        path: Optional[Path] = None
        try:
            path = await self._render_map_event_card(m, ev)
        except Exception as exc: logger.warning(f'sb6657 map-end card render failed: {exc!r}')
        chain = self._build_daily_top_image_chain(path) if path and Path(path).exists() else None
        if chain is None:
            try:
                from astrbot.api.event import MessageChain
                chain = MessageChain().message(self._map_event_text(m, ev))
            except Exception as exc:
                logger.warning(f'sb6657 map-end text chain failed: {exc!r}')
                return 0
        sent = await self._push_many([umo for _gid, umo in targets], 'final' if ev.kind == 'final' else 'map', PRIO_CARD, chain=chain)
        logger.info(f'sb6657 map-end {ev.kind} pushed key={ev.key} groups={sent}')
        return sent
    async def _resolve_card_match(self, arg: str) -> Optional[ExternalMatch]:
        arg = (arg or '').strip()
        if not self._score_available(): return None
        live = await self._live_matches(); upcoming = await self._upcoming_matches()
        if arg:
            pool = live + upcoming
            existing = {m.match_id for m in pool}
            if self._score.provider.name == 'dual':
                pool += [m for m in await self._schedule_matches() if m.match_id not in existing and m.status == 'completed']
            hits = find_by_text(arg, pool); hits.sort(key=lambda m: (m.status != 'live', m.status != 'upcoming', -(m.start_ts or 0)))
            if not hits: return None
            return await self._ensure_match_detail(hits[0])
        pin = self._get_active_override(); cur = str((pin or {}).get('external_match_id') or self._monitor.external_match_id or '')
        if cur:
            hit = self._match_from_pool(cur, list(live) + list(upcoming))
            if hit is None:
                fn = getattr(self._score, 'get_match', None) or getattr(self._score.provider, 'get_match', None)
                if callable(fn):
                    try:
                        hit = await asyncio.to_thread(fn, cur)
                    except Exception: hit = None
            if hit is not None:
                hit = await self._ensure_match_detail(hit)
                if getattr(hit, 'stale', False): return hit
                if hit.status != 'completed' or self._is_active_live(hit):
                    if hit.status != 'completed': return hit
        if live:
            ranked = await self._rank_live(live); chosen = await self._first_true_live(ranked)
            if chosen is not None: return chosen
        return None
    async def _event_label(self, m: ExternalMatch) -> str:
        sb = await self._sb_tournaments(); sbt = sb_tournament_for(m, sb, self._now_shanghai().date())
        base = str(sbt.get('matchesName') or '') if sbt else ''
        return cn_event_label(m.event or '', base_override=base) or (m.event or '')
    def _score_stamp(self) -> str:
        updated = getattr(self._score, 'updated_ts', 0.0) or getattr(self._score.provider, 'updated_ts', 0.0) or 0.0
        return datetime.fromtimestamp(updated, TZ_SHANGHAI).strftime('%H:%M') if updated else ''
    def _card_footnote(self, m: Optional[ExternalMatch]=None, *, stamp: str='', players: bool=False, sample: bool=False) -> str:
        stamp = (getattr(m,'raw',{}) or {}).get('observed','')[11:16] or stamp or self._score_stamp(); bits: List[str] = []; src = (getattr(m, 'source', '') or '').strip().lower() if m is not None else ''
        if sample or src == 'sample': bits.append('示例数据')
        elif src == 'dual': bits.append(m.raw.get('origin','5EPlay + 完美电竞'))
        elif src: bits.append(src)
        if m is not None and getattr(m, 'stale', False): bits.append('缓存 · 更新暂不可用')
        if stamp: bits.append(stamp)
        return ' · '.join(bits)
    def _next_match_for(self, m: ExternalMatch) -> Optional[Dict[str, str]]:
        fn = getattr(self._score, 'list_schedule', None) or getattr(self._score.provider, 'list_schedule', None)
        if not callable(fn): return None
        try:
            nxt = next_in_schedule(fn(), m)
        except Exception as exc:
            logger.warning(f'sb6657 next match lookup failed: {exc!r}')
            return None
        if nxt is None or nxt.start_ts is None: return None
        when = datetime.fromtimestamp(nxt.start_ts, TZ_SHANGHAI); today = self._now_shanghai().date()
        if when.date() == today: label = when.strftime('%H:%M')
        elif (when.date() - today).days == 1: label = when.strftime('明天 %H:%M')
        else: label = when.strftime('%m-%d %H:%M')
        def nm(x: str) -> str:
            x = short_team(x)
            return '待定' if not x or x.upper() == 'TBD' else x
        return {'time': label, 'team_a': nm(nxt.team1), 'team_b': nm(nxt.team2)}
    def _team_logos(self, m: ExternalMatch) -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
        raw = m.raw or {}; self._logos.index_matches([m])
        la, lb, evl = self._logos.match_logos(m.team1, str(raw.get('logo1') or ''), m.team2, str(raw.get('logo2') or ''), str(raw.get('event_logo') or ''))
        if getattr(m, 'source', '') == 'sample':
            fix_dir = Path(__file__).resolve().parent / 'fixtures' / 'team_logos'
            def _sample_logo(name: str, cur: Optional[Path]) -> Optional[Path]:
                if cur is not None: return cur
                key = (name or '').strip().lower().replace(' ', '_')
                for cand in (key, key.split('_')[0]):
                    fp = fix_dir / f'{cand}.png'
                    if fp.is_file(): return fp
                return None
            la = _sample_logo(m.team1, la); lb = _sample_logo(m.team2, lb)
        return (la, lb, evl)
    async def _render_series_card(self, m: ExternalMatch, out_path: Path, *, banner: str='', sample: bool=False) -> Optional[Path]:
        scored = m.team1_score is not None and m.team2_score is not None; score_label = m.series_label().replace(':', ' : ') if scored else '- : -'
        stamp = self._score_stamp(); footnote = self._card_footnote(m, stamp=stamp, sample=sample); start_label = ''
        if m.status == 'upcoming' and m.start_ts: start_label = datetime.fromtimestamp(m.start_ts, TZ_SHANGHAI).strftime('%H:%M 开赛')
        event = cn_event_label(m.event or '') or (m.event or '') if sample else await self._event_label(m)
        def _work() -> Optional[Path]:
            logo_a, logo_b, event_logo = self._team_logos(m)
            if not banner and not sample and m.source=='dual' and self._player_stats_enabled():
                table = m.raw.get('totals') if m.status=='completed' else m.raw.get('players',{}).get(m.current_map.lower())
                if table:
                    return self._render_with_font(render_board,m,table,'final' if m.status=='completed' else 'live',out_path,(logo_a,logo_b),banner=banner)
            path, _ = self._render_with_font(render_hltv_style_card, title=vs_text(m), team_a=short_team(m.team1), team_b=short_team(m.team2), score=score_label, event=event, bo=f'BO{m.best_of}' if m.best_of else '', footnote=footnote, out_path=out_path, status=m.status, start_label=start_label, maps=m.maps if m.status in ('live', 'completed') else None, winner=short_team(m.winner) if getattr(m, 'winner', '') else '', logo_a=logo_a, logo_b=logo_b, event_logo=event_logo, banner=banner, veto=tuple((getattr(m, 'raw', None) or {}).get('veto') or ()))
            return path
        return await asyncio.to_thread(_work)
    def _request_card_path(self, kind: str) -> Path:
        root = self._data_dir / 'cards' / 'replies'; root.mkdir(parents=True, exist_ok=True); now = time.time()
        if now >= getattr(self, '_next_reply_cleanup', 0):
            self._next_reply_cleanup = now + 3600
            for old in root.glob('*.png'):
                try:
                    if old.stat().st_mtime < now - 86400: old.unlink()
                except OSError: pass
        return root / f'{kind}_{uuid4().hex}.png'
    async def _match_card_reply(self, arg: str='', *, group_id: str='') -> ImageReply:
        if not self._score_available(): return ImageReply(None, self._score_unavailable_text())
        try:
            m = await self._resolve_card_match(arg)
        except Exception as exc:
            logger.warning(f'sb6657 赛况查询失败: {exc!r}'); m = None
        if m is not None and not self._score_output_allowed(m):
            self._last_card_image = None
            return ImageReply(None, self._score_unavailable_text())
        if m is None:
            self._last_card_image = None
            if self._score.last_error and not self._score.last_matches:
                return ImageReply(None, '赛事源暂不可用，请稍后重试。')
            return ImageReply(None, '暂无进行中的比赛。' if not (arg or '').strip() else f'没有找到「{arg.strip()}」的比赛。')
        path_obj = None
        try:
            expected = self._request_card_path('match'); result = await self._render_series_card(m, expected)
            if result and Path(result) == expected and expected.is_file(): path_obj = expected
        except Exception as exc: logger.warning(f'sb6657 赛况图渲染失败: {exc!r}')
        text = self._source_note(m.short_text(), m)
        if getattr(m, 'stream_url', ''): text += '\n直播：' + m.stream_url
        if getattr(m, 'stale', False) and '缓存' not in text: text += '\n（缓存，更新暂不可用）'
        if path_obj and Path(path_obj).exists():
            self._last_card_image = Path(path_obj)
            return ImageReply(Path(path_obj), text)
        self._last_card_image = None
        return ImageReply(None, text)
    def _load_watch_cards(self) -> Dict[str, float]:
        try:
            obj = json.loads(self._watch_card_path.read_text(encoding='utf-8')); sent = obj.get('sent') if isinstance(obj, dict) else None
            if isinstance(sent, dict): return {str(k): float(v) for k, v in sent.items()}
        except Exception: pass
        return {}
    def _save_watch_cards(self) -> None:
        try:
            if len(self._watch_cards_sent) > 512:
                keep = sorted(self._watch_cards_sent.items(), key=lambda kv: kv[1])[-512:]; self._watch_cards_sent = dict(keep)
            self._watch_card_path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_json(self._watch_card_path, {'sent': self._watch_cards_sent})
        except Exception: pass
    def _watch_eligible(self, mid, gid):
        if not mid or not self._monitor.active or self._monitor.external_match_id != mid:
            return False
        bound = self._score.bound
        if (not bound or bound.match_id != mid or bound.status != "live" or bound.stale
                or (bound.source == "dual" and bound.raw.get("mode") != "dual")):
            return False
        return (delivery.watch_allowed(self, gid)
                and all(key not in self._watch_cards_sent for key in (mid, f"{mid}:live", f"{mid}:live:{gid}")))

    async def _push_watch_card(self, m: ExternalMatch) -> int:
        if not self._score_output_allowed(m) or m.status != "live" or m.stale:
            return 0
        if m.source == "dual" and m.raw.get("mode") != "dual":
            return 0
        mid = m.match_id
        async with self._watch_card_lock:
            targets = [(gid, umo) for gid, umo in self._map_card_targets()
                       if self._watch_eligible(mid, gid) and not self._push.has_watch(umo, mid)
                       and not self._quiet_mode.is_quiet(gid)]
            if not targets: return 0
            path = None
            try:
                path = await self._render_series_card(m, self._data_dir / "cards" / f"watch_{mid.replace(':', '_')}.png", banner="")
            except Exception as exc:
                logger.warning("sb6657 watch render failed: %r", exc)
            chain = self._build_daily_top_image_chain(path) if path and Path(path).exists() else None
            text = self._source_note(f"正在关注 {vs_text(m)}", m) if chain is None else ""
            n = 0
            for gid, umo in targets:
                if not self._watch_eligible(mid, gid): continue
                status = await self._push.submit(umo, "golive", prio=PRIO_CARD, text=text, chain=chain, match_id=mid)
                if status == "queued": delivery.record_delivery(self, gid, "golive", "queued")
                if status != "failed": n += 1
            return n
    async def _help_card_reply(self, match: Optional[ExternalMatch]=None, *, out_name: str='help_card.png') -> ImageReply:
        m: Optional[ExternalMatch] = match
        if m is None:
            try:
                m = await asyncio.wait_for(self._resolve_card_match(''), timeout=8.0)
            except Exception: m = None
        commands = [('6657 赛况', '查实时赛况与 BP 选图'), ('6657 换 队名', '认错场时切换比赛'), ('6657 推梗 关', '关掉本群自动推梗')]; hint = '发 6657 help 看全部指令'
        out_path = self._data_dir / 'cards' / out_name
        def _work() -> Tuple[Optional[Path], str]:
            summary = None
            if m is not None:
                scored = m.team1_score is not None and m.team2_score is not None; detail = ''
                if m.status == 'upcoming': detail = self._start_label(m) or '还没开打'
                elif m.status == 'live' and m.current_map and m.map_label(): detail = f'{m.current_map} {m.map_label()}' + (f'・{m.current_half}' if m.current_half else '')
                logo_a, logo_b, _ev = self._team_logos(m)
                summary = {'team_a': short_team(m.team1), 'team_b': short_team(m.team2), 'score': m.series_label().replace(':', ' : ') if scored else '- : -', 'status': m.status, 'detail': detail, 'logo_a': logo_a, 'logo_b': logo_b}
            return self._render_with_font(render_help_card, summary=summary, commands=commands, hint=hint, footnote=self._card_footnote(m) if m is not None else '', out_path=out_path, plugin_logo=Path(__file__).resolve().parent / 'logo.png')
        try:
            path, text = await asyncio.to_thread(_work)
        except Exception as exc:
            logger.warning(f'sb6657 帮助图卡渲染失败: {exc!r}'); path, text = (None, '\n'.join((f'{c}\u3000{d}' for c, d in commands)) + f'\n{hint}')
        out = ImageReply(Path(path) if path and Path(path).exists() else None, self._source_note(text, m)); self._last_card_image = out.path
        return out
    async def _card_preview_payload(self, kind: str, *, theme: str='') -> Dict[str, Any]:
        kind = (kind or '').strip(); titles = preview_samples.card_titles()
        if kind not in titles: raise ValueError('未知卡片')
        chosen_theme = (theme or self._card_theme() or 'light').strip().lower()
        if chosen_theme not in ('light', 'dark'): chosen_theme = 'light'
        if kind == 'daily_top':
            data = await self._daily_top_preview_payload(theme=chosen_theme); data['kind'] = kind; data['title'] = titles[kind]
            data['sample'] = data.get('source') != 'live'; data['note'] = '近 24 小时最火的五条' if not data['sample'] else '示例内容'
            return data
        cards = self._data_dir / 'cards'; live: Optional[ExternalMatch] = None
        try:
            live = await asyncio.wait_for(self._resolve_card_match(''), timeout=10.0)
        except Exception: live = None
        sample = False; note = ''; path: Optional[Path] = None
        if kind in ('match', 'golive'):
            m = live
            if m is None and kind == 'match': return {'ok': True, 'kind': kind, 'title': titles[kind], 'sample': False, 'empty': True, 'note': '现在没有在看的比赛', 'mime': 'image/png', 'image_base64': ''}
            if m is None: m, sample = (preview_samples.sample_live_match(), True)
            banner = f'玩机器在看：{vs_text(m)}' if kind == 'golive' else ''
            path = await self._render_series_card(m, cards / f'preview_{kind}.png', banner=banner, sample=sample); note = f'{vs_text(m)}'
        elif kind == 'map_end':
            m, ev = (live, None)
            if m is not None:
                done = [i for i, x in enumerate(m.maps or []) if x.get('state') == 'done']
                if done:
                    from_map = done[-1]; maps = [dict(x) for x in m.maps]; nxt = next((x.get('name') for x in maps[from_map + 1:] if x.get('name')), '')
                    sc = (maps[from_map].get('s1'), maps[from_map].get('s2'))
                    ev = MapEvent('map', m.match_id, from_map, from_map + 1, str(maps[from_map].get('name') or ''), sc, series_from_maps(maps, done), str(nxt or ''), maps)
            if ev is None or m is None:
                m, ev = preview_samples.sample_map_event(False); sample = True
            path = await self._render_map_event_card(m, ev, sample=sample); note = f'{vs_text(m)} · 第{ev.map_no}张'
        elif kind == 'series_end':
            m, ev = (None, None); recent = None
            if live is not None and live.status == 'completed' and live.maps: recent = live
            if recent is not None:
                maps = [dict(x) for x in recent.maps]; done = [i for i, x in enumerate(maps) if x.get('state') == 'done'] or [len(maps) - 1]
                idx = done[-1]; series = (recent.team1_score, recent.team2_score)
                if series[0] is None or series[1] is None: series = series_from_maps(maps, done)
                m = recent
                ev = MapEvent('final', recent.match_id, idx, idx + 1, str(maps[idx].get('name') or ''), (maps[idx].get('s1'), maps[idx].get('s2')), series, '', maps)
            else:
                m, ev = preview_samples.sample_map_event(True); sample = True
            nxt_arg: Any = preview_samples.SAMPLE_NEXT if sample else 'lookup'
            path = await self._render_map_event_card(m, ev, sample=sample, next_match=nxt_arg); note = f'{vs_text(m)} · 系列赛战报'
        elif kind == 'help':
            m = live
            if m is None: m, sample = (preview_samples.sample_live_match(), True)
            rep = await self._help_card_reply(m, out_name='preview_help.png'); path = rep.path; note = '发 6657 时的小卡'
        elif kind == 'schedule':
            rows = self._build_schedule_rows()
            if not rows: rows, sample = (preview_samples.sample_schedule_rows(), True)
            watching_id = live.match_id if live is not None else preview_samples.SAMPLE_ID if sample else ''
            out_p, _ = await asyncio.to_thread(self._render_with_font, render_schedule_card, rows, subtitle='5EPlay + 完美电竞', watching_id=watching_id, out_path=cards / 'preview_schedule.png')
            path = out_p; note = f'共 {len(rows)} 场重点赛程'
        elif kind == 'recap':
            vel = self._danmaku_velocity_snapshot()
            if not vel.get('total_observed'): vel, sample = (preview_samples.sample_velocity(), True)
            w_txt = f'玩机器在看：{vs_text(live)}' if live is not None else '玩机器在看：Vitality 1:0 G2 · Mirage 12-10' if sample else ''
            cnt = self._telemetry.counters
            out_p, _ = await asyncio.to_thread(self._render_with_font, render_recap_card, velocity=vel, watching_text=w_txt, highlights_count=cnt.get('highlights_pushed', 6 if sample else 0), pushes_count=cnt.get('pushes_sent', 14 if sample else 0), out_path=cards / 'preview_recap.png')
            path = out_p; note = f"弹幕流速 {vel.get('msgs_per_min', 0)} 条/分 · {vel.get('hype_level', '平静')}"
        elif kind == 'meme':
            sample = True; meme_text = '这把 Vitality 打得像在打休闲，ZywOo 一枪三个把对面心态打没了'; meme_cnt: Any = 428
            try:
                hot = await self._fetch_hot_24h()
                if hot:
                    meme_text = str(hot[0].get('barrage') or hot[0].get('text') or meme_text)
                    meme_cnt = hot[0].get('cnt') or hot[0].get('copy_count') or meme_cnt; sample = False
            except Exception: pass
            out_p = await asyncio.to_thread(self._render_with_font, render_meme_card, meme_text, out_path=cards / f'preview_meme_{chosen_theme}.png', copy_count=meme_cnt, title='热门烂梗', subtitle='sb6657 实时热榜', theme=chosen_theme)
            path = out_p; note = f"{('暗黑' if chosen_theme == 'dark' else '浅色')}主题单条梗卡"
        elif kind == 'welcome':
            sample = live is None; w_txt = f'玩机器在看：{vs_text(live)}' if live is not None else '玩机器在看：Vitality 1:0 G2 · Mirage 12-10'
            pid = detect_active_preset(self.config if isinstance(self.config, dict) else {})
            pname = PRESETS.get(pid, PRESETS['balanced'])['name'].split('（')[0]
            has_g = any((isinstance(r, dict) and r.get('enabled') for r in (self._optin_groups or {}).values()))
            out_p, _ = await asyncio.to_thread(self._render_with_font, render_welcome_card, group_enabled=has_g, preset_name=pname, watching_text=w_txt, out_path=cards / 'preview_welcome.png')
            path = out_p; note = '新群 10 秒上手引导卡'
        elif kind == 'prediction':
            m_p = live or preview_samples.sample_live_match(); sample = live is None; la, lb = (None, None)
            if hasattr(self, '_logos'):
                try:
                    la, lb, _ev_l = await asyncio.to_thread(self._team_logos, m_p)
                except Exception: la, lb = (None, None)
            out_p, _ = await asyncio.to_thread(self._render_with_font, render_prediction_card, team_a=m_p.team1, team_b=m_p.team2, event=cn_event_label(m_p.event) or 'CS2 群聊竞猜', count_a=17 if sample else 0, count_b=8 if sample else 0, pct_a=68 if sample else 50, pct_b=32 if sample else 50, logo_a=la, logo_b=lb, out_path=cards / 'preview_prediction.png')
            path = out_p; note = f'{m_p.team1} vs {m_p.team2} 竞猜卡'
        if path is None or not Path(path).exists(): raise RuntimeError('这张卡暂时画不出来')
        if sample: note = '示例数据 · ' + note
        else: note = '当前比赛 · ' + note
        encoded = Path(path).read_bytes()
        return {'ok': True, 'kind': kind, 'title': titles[kind], 'sample': sample, 'note': note, 'mime': 'image/png', 'image_base64': base64.b64encode(encoded).decode('ascii')}
    async def _cmd_match_card(self, arg: str='') -> str:
        rep = await self._match_card_reply(arg)
        return rep.text
    async def _send_image_reply(self, event, path: Optional[Path]) -> bool:
        if path is None: return False
        chain = self._build_daily_top_image_chain(path)
        if chain is None: return False
        if not self._is_test_group_event(event): return False
        umo = self._extract_umo(event)
        if umo and (not is_allowed_umo(umo)): return False
        if umo and hasattr(self.context, 'send_message'):
            try:
                if await self.context.send_message(umo, chain) is not False:
                    return True
            except Exception as exc: logger.warning(f'sb6657 图卡 context.send_message 失败: {exc!r}')
        sender = getattr(event, 'send', None)
        if callable(sender):
            try:
                await sender(chain)
                return True
            except Exception as exc: logger.warning(f'sb6657 图卡 event.send 失败: {exc!r}')
        return False
    @staticmethod
    def _bot_admin(event) -> bool:
        try:
            return event.is_admin() is True
        except Exception:
            return False

    def _group_manager(self, event) -> bool:
        if self._bot_admin(event):
            return True
        try:
            raw = event.message_obj.raw_message
            sender = _get_attr_or_key(raw, "sender")
            return (str(_get_attr_or_key(raw, "group_id")) == str(self._extract_group_id(event))
                    and str(_get_attr_or_key(sender, "user_id")) == str(event.get_sender_id())
                    and str(event.get_sender_id()).isdigit()
                    and _get_attr_or_key(sender, "role") in ("owner", "admin"))
        except Exception:
            return False

    _GLOBAL_DENIED = "此操作影响所有订阅群，仅 AstrBot 管理员可用。"
    _GROUP_DENIED = "请由本群群主、群管理员或 AstrBot 管理员操作。"

    async def _dispatch_onair_action(self, event, action: str, arg: Optional[str]) -> Optional[str]:
        if action in ('confirm', 'clear', 'switch_text') and not self._bot_admin(event):
            return self._GLOBAL_DENIED
        if action == 'list': return await self._cmd_live_list(interactive=self._bot_admin(event))
        if action == 'confirm': return await self._cmd_switch(event, arg or '')
        if action == 'clear': return self._cmd_tonight_clear()
        if action == 'switch_text': return await self._cmd_switch(event, arg or '')
        if action == 'whats_on': return await self._cmd_whats_on()
        return None
    async def _reply(self, event, text: str):
        yield event.plain_result(text)
    def _card_theme(self) -> str:
        t = self._cfg_str('card_theme', 'dark').strip().lower()
        return t if t in ('light', 'dark') else 'light'
    def _prediction_enabled(self) -> bool: return str(self.config.get('prediction_enabled', False)).strip().lower() in ('true','1','yes','on')
    def _team_watch_enabled(self) -> bool: return self._flag('team_watch_enabled')
    def _series_danmaku_highlight(self) -> str:
        if not self._flag('series_highlight_enabled'): return ''
        try:
            vel = self._danmaku_velocity_snapshot()
        except Exception:
            return ''
        peak = int(vel.get('peak_msgs_per_min') or 0)
        phrases = vel.get('top_phrases') or []
        top_txt = str((phrases[0] or {}).get('text') or '').strip() if phrases else ''
        bits = []
        if peak > 0: bits.append(f'峰值 {peak} 条/分')
        if top_txt: bits.append(f'热词「{top_txt[:18]}」')
        return ' · '.join(bits)
    def _danmaku_velocity_snapshot(self) -> Dict[str, Any]:
        enabled = self._heat_enabled()
        tr = getattr(self, "_active_danmaku_tracker", None) if enabled else None
        connected = bool(tr is not None and self._heat_connected)
        state = getattr(self, "_heat_state", "checking") if enabled else "disabled"
        if connected:
            state = "live" if tr.total_observed else "waiting"
        data = tr.velocity_snapshot() if tr is not None else dict(
            msgs_per_min=0, peak_msgs_per_min=0, unique_senders_per_min=0, hype_level="平静",
            hype_code="calm", total_observed=0, top_phrases=[], recent_emitted=[])
        data.update(state=state, connected=connected,
                    last_message_at=int(self._heat_last) if tr else 0)
        return data
    def _build_schedule_rows(self) -> List[Dict[str, Any]]:
        rows_out: List[Dict[str, Any]] = []
        try:
            cached = list(getattr(self._score, 'last_matches', None) or [])
        except Exception: cached = []
        for m in cached:
            if not self._score_output_allowed(m): continue
            st = str(getattr(m, 'status', '') or '').lower()
            if st not in ('live', 'upcoming'): continue
            sc = ''
            if st == 'live' and getattr(m, 'team1_score', None) is not None and (getattr(m, 'team2_score', None) is not None): sc = f'{m.team1_score}:{m.team2_score}'
            t_lbl = ''; sts = getattr(m, 'start_ts', None)
            if sts:
                try:
                    t_lbl = datetime.fromtimestamp(float(sts), TZ_SHANGHAI).strftime('%H:%M')
                except Exception: t_lbl = ''
            tier = ''
            try:
                prof = lookup_event(getattr(m, 'event', '') or ''); tier = str(getattr(prof, 'tier', '') or '')
            except Exception: tier = ''
            bo_v = getattr(m, 'best_of', None)
            rows_out.append({'source': str(getattr(m, 'source', '') or ''), 'match_id': str(getattr(m, 'match_id', '') or ''), 'team1': str(getattr(m, 'team1', '') or 'TBD'), 'team2': str(getattr(m, 'team2', '') or 'TBD'), 'score': sc, 'status': st, 'time_label': t_lbl, 'bo': f'BO{bo_v}' if bo_v else '', 'tier': tier if tier in ('S+', 'S', 'A+', 'A') else '', 'event': cn_event_label(str(getattr(m, 'event', '') or '')) + (' · 缓存' if getattr(m, 'stale', False) else '')})
        rows_out.sort(key=lambda r: (0 if r['status'] == 'live' else 1, r['time_label'] or '99:99'))
        return rows_out[:8]
    async def _cmd_schedule_card(self):
        if not self._score_available(): return self._score_unavailable_text()
        try:
            await asyncio.wait_for(self._schedule_matches(), timeout=20.0)
        except Exception: pass
        rows = self._build_schedule_rows()
        if not rows: return '当前未取得赛程；请稍后重试。'
        watching_id = str(getattr(self._monitor, 'external_match_id', '') or '')
        cache_key = self._card_cache.fingerprint('schedule', {'rows': rows, 'w': watching_id, 'f': self._cfg_str('cjk_font_path', ''),'palette':self._cfg_str('match_palette','cobalt')})
        cached = self._card_cache.get(cache_key)
        if cached is not None: return ImageReply(cached[0], cached[1])
        out_path = self._request_card_path('schedule')
        try:
            path, text = await asyncio.to_thread(self._render_with_font, render_schedule_card, rows, subtitle='5EPlay + 完美电竞', watching_id=watching_id, out_path=out_path)
            self._telemetry.inc('cards_rendered')
            if path and Path(path).exists(): self._card_cache.put(cache_key, Path(path), text)
            return ImageReply(Path(path) if path and Path(path).exists() else None, text)
        except Exception as exc:
            logger.warning(f'sb6657 赛程卡渲染失败: {exc!r}')
            return '暂无可展示的重点赛程，请稍后重试。'
    async def _cmd_meme_card(self, arg: str=''):
        query = (arg or '').strip(); text = ''; copy_count: Any = None; title = '热门烂梗'; subtitle = 'sb6657 烂梗库'
        if query.lower().startswith('tag ') and query[4:].strip():
            tag_name = query[4:].strip()
            tags_map = self._load_tags_map()
            code = tags_map.get(tag_name)
            if not code:
                for k, v in tags_map.items():
                    if k.lower() == tag_name.lower():
                        code, tag_name = v, k
                        break
            if not code: return f'未找到标签「{tag_name}」。'
            pool = self._item_texts(await self._page_fetch(code, self._fetch_page_size()))
            if not pool: return f'标签「{tag_name}」下暂无烂梗。'
            text = random.choice(pool[:10]); title = f'#{tag_name}'
        elif query in ('最新', 'new', 'NEW'):
            pool = self._item_texts(await self._page_fetch(None, 5))
            if not pool: return '暂时没有可用烂梗。'
            text = pool[0]; title = '最新投稿'
        elif query and query not in ('热门', '随机'):
            hits = await self._search_remote(query)
            if not hits: return f'没有搜到与「{query}」相关的烂梗。'
            text = hits[0]; title = f'搜索 · {query[:10]}'
        elif query == '热门':
            items = await self._fetch_hot_24h()
            if items:
                pick = random.choice(items[:5]); text = str(pick.get('barrage') or pick.get('text') or '')
                copy_count = pick.get('cnt') or pick.get('copy_count'); title = '24h 热门'
        if not text:
            pool = self._item_texts(await self._page_fetch(None, self._fetch_page_size()))
            if not pool: return '暂时没有可用烂梗。'
            text = random.choice(pool); title = '随机烂梗'
        out_path = self._data_dir / 'cards' / 'meme_latest.png'
        try:
            path = await asyncio.to_thread(self._render_with_font, render_meme_card, text, out_path=out_path, copy_count=copy_count, title=title, subtitle=subtitle, theme=self._card_theme())
            self._telemetry.inc('cards_rendered')
            return ImageReply(Path(path), text)
        except Exception as exc:
            logger.warning(f'sb6657 梗图渲染失败: {exc!r}')
            return text
    async def _cmd_recap_card(self):
        vel = self._danmaku_velocity_snapshot()
        if vel["state"] != "live":
            return {"disabled": "尚未开启斗鱼弹幕热度统计。", "offline": "斗鱼未开播或正在轮播，弹幕统计休眠中。",
                    "waiting": "斗鱼弹幕已连接，正在等待第一条弹幕。", "unavailable": "弹幕组件不可用，请检查 aiodouyu。"
                   }.get(vel["state"], "正在检查斗鱼弹幕连接，暂时没有可用的实时读数。")
        live = None
        try:
            live = await asyncio.wait_for(self._resolve_card_match(''), timeout=6.0)
        except Exception: live = None
        w_txt = f'玩机器在看：{vs_text(live)}' if live is not None else ''; cnt = self._telemetry.counters
        cache_key = self._card_cache.fingerprint('recap', {'source':getattr(live,'source',''),'v': vel, 'w': w_txt, 'h': cnt.get('highlights_pushed', 0), 'p': cnt.get('pushes_sent', 0), 'f': self._cfg_str('cjk_font_path', ''),'palette':self._cfg_str('match_palette','cobalt')})
        cached = self._card_cache.get(cache_key)
        if cached is not None: return ImageReply(cached[0], cached[1])
        out_path = self._request_card_path('recap')
        try:
            path, text = await asyncio.to_thread(self._render_with_font, render_recap_card, velocity=vel, watching_text=w_txt, highlights_count=cnt.get('highlights_pushed', 0), pushes_count=cnt.get('pushes_sent', 0), out_path=out_path)
            self._telemetry.inc('cards_rendered')
            if path and Path(path).exists(): self._card_cache.put(cache_key, Path(path), text)
            return ImageReply(Path(path) if path and Path(path).exists() else None, text)
        except Exception as exc:
            logger.warning(f'sb6657 热度战报卡渲染失败: {exc!r}')
            return f"当前弹幕流速：{vel.get('msgs_per_min', 0)} 条/分（{vel.get('hype_level', '平静')}）"
    def _load_group_modes(self) -> Dict[str, str]:
        try:
            raw = safe_read_json(self._group_modes_path, default={})
            if isinstance(raw, dict): return {str(k): str(v) for k, v in raw.items() if str(v) in ('low', 'balanced', 'high')}
        except Exception: pass
        return {}
    def _group_mode(self, gid: str) -> str:
        return delivery.mode_for(self, gid)

    def _set_group_mode(self, gid: str, mode: str) -> str:
        if not is_allowed_group_id(gid) or mode not in (*MODE_NAMES, "inherit"):
            raise ValueError("无效的群号或模式")
        updated = self._group_modes.copy()
        if mode == "inherit":
            updated.pop(gid, None)
        else:
            updated[gid] = mode
        atomic_write_json(self._group_modes_path, updated)
        self._group_modes = updated
        if hasattr(self, "_highlight_wake"):
            self._highlight_wake.set()
        actual = MODE_NAMES[self._group_mode(gid)]
        return f"本群跟随全局（{actual}）" if mode == "inherit" else f"本群单独使用{actual}模式"

    async def _react_ok_emoji(self, event) -> bool:
        gid = self._extract_group_id(event)
        if not gid or not is_allowed_group_id(gid): return False
        mid_raw = None; msg_obj = getattr(event, 'message_obj', None)
        if msg_obj is not None: mid_raw = getattr(msg_obj, 'message_id', None)
        if mid_raw in (None, ''): mid_raw = getattr(event, 'message_id', None)
        if mid_raw in (None, ''): mid_raw = getattr(event, 'msg_id', None)
        try:
            mid = int(str(mid_raw).strip())
        except Exception: return False
        if mid == 0: return False
        attempts: List[Tuple[str, Any, bool]] = []; bot = getattr(event, 'bot', None)
        if bot is not None:
            attempts.append(('bot.set_msg_emoji_like', getattr(bot, 'set_msg_emoji_like', None), False))
            attempts.append(('bot.call_action', getattr(bot, 'call_action', None), True)); api = getattr(bot, 'api', None)
            if api is not None: attempts.append(('bot.api.call_action', getattr(api, 'call_action', None), True))
        ctx = getattr(self, 'context', None)
        if ctx is not None:
            pid = ''; getter = getattr(event, 'get_platform_id', None)
            if callable(getter):
                try:
                    pid = str(getter() or '')
                except Exception: pid = ''
            for name in [n for n in (pid, 'snowluma') if n]:
                inst = None; lookup = getattr(ctx, 'get_platform_inst', None)
                if callable(lookup):
                    try:
                        inst = lookup(name)
                    except Exception: inst = None
                inst_bot = getattr(inst, 'bot', None) if inst is not None else None; fn = getattr(inst_bot, 'set_msg_emoji_like', None)
                if callable(fn): attempts.append((f'platform[{name}].bot.set_msg_emoji_like', fn, False))
        for name, fn, is_action in attempts:
            if not callable(fn): continue
            try:
                if is_action: await fn('set_msg_emoji_like', message_id=mid, emoji_id='124', set=True)
                else: await fn(message_id=mid, emoji_id='124', set=True)
                return True
            except Exception as exc: logger.info(f'sb6657 贴表情 {name} 失败: {exc!r}')
        logger.warning('sb6657 贴表情 👌 失败：没有可用的 set_msg_emoji_like 调用路径')
        return False
    async def _maybe_open_prediction_window(self, m: ExternalMatch, *, duration_sec: Optional[float]=None) -> bool:
        if not self._prediction_enabled(): return False
        if duration_sec is None:
            duration_sec = 60.0 * max(1, min(30, self._cfg_int('prediction_window_minutes', 5)))
        if m is None or (m.source == 'dual' and m.raw.get('mode') != 'dual') or not self._score_output_allowed(m) or getattr(m, 'stale', False) or str(getattr(m, 'status', '') or '').lower() != 'live' or m.team1 in ('', 'TBD') or m.team2 in ('', 'TBD'): return False
        self._migrate_optin_stores_if_needed()
        high_targets = [(gid, self._normalize_umo(meta.get('umo'))) for gid, meta in (self._optin_groups or {}).items() if isinstance(meta, dict) and meta.get('enabled') and is_allowed_group_id(gid) and is_allowed_umo(meta.get('umo'))]
        if not high_targets: return False
        opened, _rec = self._predictions.open_window(match_id=m.match_id, team_a=m.team1, team_b=m.team2, event=cn_event_label(m.event) or m.event, duration_sec=duration_sec)
        if not opened: return False
        mins = max(1, int(round(duration_sec / 60.0))); ev_lbl = cn_event_label(m.event); head = f'【{ev_lbl}】' if ev_lbl else ''
        instruction = ('直接回复 1 / 2 或队名外号即可参与，记票后贴 👌'
                       if self._flag('prediction_bare_reply') else '发送「6657 竞猜 1」或「6657 竞猜 2」参与')
        msg = f'🎲 {head}本场竞猜开启（{mins} 分钟后封盘）\n1. {m.team1}  vs  2. {m.team2}\n{instruction}'
        for _gid, umo in high_targets: await self._push.submit(umo, 'prediction', prio=PRIO_CARD, text=msg)
        self._schedule_prediction_close(m, delay_sec=duration_sec)
        return True
    def _prediction_close_notify_empty(self) -> bool:
        value = self.config.get('prediction_close_notify_empty', True)
        if isinstance(value, str): return value.strip().lower() in ('1', 'true', 'yes', 'on')
        return bool(value)
    def _prediction_notify_targets(self) -> List[Tuple[str, str]]:
        out: List[Tuple[str, str]] = []
        for gid, meta in (self._optin_groups or {}).items():
            if not isinstance(meta, dict) or meta.get('enabled') is not True: continue
            if not is_allowed_group_id(gid): continue
            umo = self._normalize_umo(meta.get('umo'))
            if is_allowed_umo(umo): out.append((str(gid), umo))
        return out
    def _schedule_prediction_close(self, m: ExternalMatch, *, delay_sec: float=300.0) -> None:
        self._schedule_prediction_close_for(str(m.match_id or ''), m.team1, m.team2, str(m.event or ''), delay_sec=delay_sec, match=m)
    def _schedule_prediction_close_for(self, match_id: str, team_a: str, team_b: str, event_label: str='', *, delay_sec: float, match: Any=None) -> None:
        mid = str(match_id or ''); old = self._prediction_close_tasks.pop(mid, None)
        if old and (not old.done()): old.cancel()
        async def _closer():
            try:
                await asyncio.sleep(max(1.0, float(delay_sec))); await self._close_prediction_window_and_push(mid, team_a, team_b, event_label, m=match)
            except asyncio.CancelledError: return
            except Exception as exc: logger.warning(f'sb6657 竞猜自动封盘失败: {exc!r}')
        try:
            self._prediction_close_tasks[mid] = asyncio.create_task(_closer())
        except RuntimeError: pass
    def _stop_predictions(self):
        for task in self._prediction_close_tasks.values():
            task.cancel()
        self._prediction_close_tasks.clear()
        now = time.time()
        for mid, _ in self._predictions.pending_windows(now) + self._predictions.open_but_expired(now):
            self._predictions.close_window(mid, now=now)

    def _restore_prediction_close_tasks(self) -> None:
        if not self._prediction_enabled():
            self._stop_predictions()
            return
        try:
            now = time.time()
            for mid, rec in self._predictions.pending_windows(now):
                remaining = float(rec.get('closes_at') or 0.0) - now
                self._schedule_prediction_close_for(mid, str(rec.get('team_a') or ''), str(rec.get('team_b') or ''), str(rec.get('event') or ''), delay_sec=max(1.0, remaining))
            for mid, _rec in self._predictions.open_but_expired(now): self._predictions.close_window(mid, now=now)
        except Exception as exc: logger.warning(f'sb6657 恢复竞猜封盘任务失败: {exc!r}')
    async def _sweep_expired_prediction_windows(self) -> int:
        if not self._prediction_enabled(): return 0
        closed = 0
        for mid, rec in self._predictions.open_but_expired(time.time()):
            task = self._prediction_close_tasks.pop(mid, None)
            if task is not None and (not task.done()): task.cancel()
            try:
                closed += await self._close_prediction_window_and_push(mid, str(rec.get('team_a') or ''), str(rec.get('team_b') or ''), str(rec.get('event') or ''))
            except Exception as exc: logger.warning(f'sb6657 竞猜补封盘失败 {mid}: {exc!r}')
        return closed
    async def _close_prediction_window_and_push(self, match_id: str, team_a: str, team_b: str, event_label: str='', *, m: Any=None) -> int:
        if not self._prediction_enabled(): return 0
        summaries = self._predictions.close_window(match_id)
        if not self._score_output_allowed(match_id=match_id): return 0
        if not summaries:
            if not self._prediction_close_notify_empty(): return 0
            label = cn_event_label(event_label) or event_label or 'CS2 群聊竞猜'; text = f'🎲【{label}】本场竞猜已封盘（0 人参与）。'
            for _gid, umo in self._prediction_notify_targets():
                try:
                    await self._push.submit(umo, 'prediction', prio=PRIO_CARD, text=text)
                except Exception as exc: logger.warning(f'sb6657 封盘空提示发送失败: {exc!r}')
            return 0
        la, lb = (None, None)
        if m is not None and hasattr(self, '_logos'):
            try:
                la, lb, _ev_l = await asyncio.to_thread(self._team_logos, m)
            except Exception: la, lb = (None, None)
        self._migrate_optin_stores_if_needed(); sent = 0
        for gid, s in summaries.items():
            if not is_allowed_group_id(gid): continue
            umo = self._normalize_umo((self._optin_groups.get(gid) or {}).get('umo'))
            if not is_allowed_umo(umo): continue
            out_path = self._request_card_path('prediction_closed')
            try:
                path, text = await asyncio.to_thread(self._render_with_font, render_prediction_card, team_a=team_a, team_b=team_b, event=cn_event_label(event_label) or 'CS2 群聊竞猜', count_a=s['count_a'], count_b=s['count_b'], pct_a=s['pct_a'], pct_b=s['pct_b'], settled=False, closed=True, logo_a=la, logo_b=lb, out_path=out_path)
                chain = self._build_daily_top_image_chain(Path(path)) if path and Path(path).exists() else None
                if chain is not None: await self._push.submit(umo, 'prediction', prio=PRIO_CARD, chain=chain)
                else: await self._push.submit(umo, 'prediction', prio=PRIO_CARD, text=text)
                sent += 1
            except Exception as exc: logger.warning(f'sb6657 封盘图卡发送失败: {exc!r}')
        return sent
    async def _cmd_predict(self, event, arg: str) -> str:
        if not self._prediction_enabled(): return '竞猜已关闭。'
        if not self._score_available(): return self._score_unavailable_text()
        gid = self._extract_group_id(event)
        if not gid: return '竞猜仅支持在群聊中使用。'
        live = None
        try:
            live = await asyncio.wait_for(self._resolve_card_match(''), timeout=8.0)
        except Exception: live = None
        if live is None or getattr(live, 'stale', False) or live.status != 'live': return '当前没有可确认的进行中比赛，暂时无法竞猜。'
        if not arg:
            s = self._predictions.match_summary(gid, live.match_id); la, lb = (None, None)
            if hasattr(self, '_logos'):
                try:
                    la, lb, _ev_l = await asyncio.to_thread(self._team_logos, live)
                except Exception: la, lb = (None, None)
            out_path = self._request_card_path('prediction')
            try:
                path, text = await asyncio.to_thread(self._render_with_font, render_prediction_card, team_a=live.team1, team_b=live.team2, event=cn_event_label(live.event) or 'CS2 群聊竞猜', count_a=s['count_a'], count_b=s['count_b'], pct_a=s['pct_a'] if s['total'] else 50, pct_b=s['pct_b'] if s['total'] else 50, settled=bool(s.get('settled')), winner=str(s.get('winner') or ''), logo_a=la, logo_b=lb, out_path=out_path)
                self._telemetry.inc('cards_rendered')
                if path and Path(path).exists(): return ImageReply(Path(path), text)
            except Exception as exc_pr: logger.warning(f'sb6657 竞猜卡渲染失败: {exc_pr!r}')
            if s['total'] == 0: return f'🎲 当前竞猜：{live.team1} vs {live.team2}\n发送「6657 押 队名」即可参与。'
            return f"🎲 当前竞猜：{live.team1} vs {live.team2}\n本群支持率：{live.team1} {s['pct_a']}% ({s['count_a']}人) vs {live.team2} {s['pct_b']}% ({s['count_b']}人)"
        uid = str(getattr(event, 'get_sender_id', lambda: '')() or getattr(event, 'sender_id', '') or 'user')
        uname = str(getattr(event, 'get_sender_name', lambda: '')() or getattr(event, 'sender_name', '') or uid)
        if not self._predictions.is_window_open(live.match_id):
            return '本场竞猜尚未开启或已封盘，未记票。'
        _ok, msg = self._predictions.place_bet(group_id=gid, user_id=uid, user_name=uname, match_id=live.match_id, team_a=live.team1, team_b=live.team2, pick_text=arg, event=live.event)
        if _ok: await self._react_ok_emoji(event)
        return self._source_note(msg, live)
    def _looks_like_closed_pick(self, text: str, team_a: str, team_b: str) -> bool:
        raw = CQ_ANY_RE.sub('', str(text or '')); raw = re.sub('@[^\\s@]+', ' ', raw); token = raw.strip().strip('，,。.!！?？:：;； ')
        if not token or len(token) > 28: return False
        low = token.casefold()
        if low in ('1', '2', 'a', 'b'): return True
        canon = team_aliases.canonical_team(token)
        if not canon: return False
        return canon in (team_aliases.canonical_team(team_a) or team_a, team_aliases.canonical_team(team_b) or team_b)
    def _closed_pick_reply(self, rec: Dict[str, Any]) -> str:
        closes_at = float(rec.get('closes_at') or 0.0)
        try:
            hhmm = datetime.fromtimestamp(closes_at, tz=ZoneInfo('Asia/Shanghai')).strftime('%H:%M')
        except Exception: hhmm = '--:--'
        return f'本场竞猜已于 {hhmm} 封盘，未记票。'
    def _cmd_predict_leaderboard(self, event) -> str:
        if not self._prediction_enabled(): return '竞猜已关闭。'
        gid = self._extract_group_id(event)
        if not gid: return '毒奶榜仅支持在群聊中查看。'
        text = self._predictions.format_leaderboard(gid)
        return text
    def _cmd_team_watch(self, event, action: str, arg: str) -> str:
        if not self._team_watch_enabled(): return '主队关注功能已在配置中关闭。'
        gid = self._extract_group_id(event)
        if not gid: return '主队关注仅支持在群聊中使用。'
        if action == 'add':
            _ok, msg = self._team_watch.add_team(gid, arg)
            return msg
        if action == 'remove':
            _ok, msg = self._team_watch.remove_team(gid, arg)
            return msg
        teams = self._team_watch.list_teams(gid)
        if not teams: return '本群还没有关注任何队伍。发「6657 关注队伍 小蜜蜂」即可订阅！'
        return '⭐ 本群关注队伍（' + str(len(teams)) + '）：' + '、'.join(teams)
    async def _cmd_welcome_card(self, event):
        gid = self._extract_group_id(event); enabled = bool(gid and (self._optin_groups.get(gid) or {}).get('enabled'))
        pid = detect_active_preset(self.config if isinstance(self.config, dict) else {})
        pname = PRESETS.get(pid, PRESETS['balanced'])['name'].split('（')[0]; live = None
        try:
            live = await asyncio.wait_for(self._resolve_card_match(''), timeout=5.0)
        except Exception: live = None
        w_txt = f'玩机器在看：{vs_text(live)}' if live is not None else ''; out_path = self._data_dir / 'cards' / 'welcome_latest.png'
        try:
            path, text = await asyncio.to_thread(self._render_with_font, render_welcome_card, group_enabled=enabled, preset_name=pname, watching_text=w_txt, out_path=out_path)
            self._telemetry.inc('cards_rendered')
            return ImageReply(Path(path) if path and Path(path).exists() else None, text)
        except Exception: return '请群管理员发 6657 开播提醒 开，发 6657 赛况 查实时赛况，发 6657 help 看全部指令。'
    def _cmd_doctor(self, event) -> str:
        gid = self._extract_group_id(event) or ''
        return format_doctor_text(run_doctor(self, group_id=gid))
    def _cmd_quiet(self, event, arg: str, *, unmute: bool=False) -> str:
        gid = self._extract_group_id(event)
        if not self._is_test_group_event(event): return '临时静音仅支持在群聊中使用。'
        if unmute: return self._quiet_mode.unmute(gid)
        mins = parse_quiet_minutes(arg); _, msg = self._quiet_mode.mute(gid, mins)
        return msg
    def _cmd_preset_group(self, event, arg: str) -> str:
        gid = str(self._extract_group_id(event) or "")
        if not self._is_test_group_event(event) or not is_allowed_group_id(gid):
            return "模式切换仅支持群聊。"
        mode = "inherit" if arg.strip().casefold() in INHERIT_ALIASES else resolve_preset_id(arg)
        if not mode:
            source = "单独设置" if gid in self._group_modes else "跟随全局"
            return f"本群{source}（{MODE_NAMES[self._group_mode(gid)]}）\n6657 模式 跟随全局 / 低频 / 均衡 / 高频"
        msg = self._set_group_mode(gid, mode)
        if not any(g == gid for g, _ in self._map_card_targets()):
            return msg + "。当前未订阅图卡，切换模式不会自动订阅。"
        result = {'map': '每张地图', 'series': '仅终局', 'off': '关闭'}[resolve_frequency(self, gid)]
        return f"{msg}。赛果推送为{result}。"
    def _cmd_add_alias(self, arg: str) -> str:
        parts = (arg or '').strip().split(None, 1)
        if len(parts) < 2: return '用法：6657 加外号 <战队名> <外号>（例：6657 加外号 Vitality 蜜蜂哥）'
        try:
            canon, alias = team_aliases.add_user_alias(parts[0], parts[1])
            return f'✅ 已为【{canon}】添加自定义外号「{alias}」，立即生效且升级插件不会覆盖！'
        except Exception as exc: return f'添加外号失败：{exc}'
    async def _check_team_watch_alerts(self, matches: Sequence[Any]) -> int:
        if not self._team_watch_enabled() or not hasattr(self, '_team_watch'): return 0
        self._migrate_optin_stores_if_needed(); sent_n = 0
        for m in matches or []:
            if not self._score_output_allowed(m) or str(getattr(m, 'status', '') or '').lower() != 'live': continue
            mid = str(getattr(m, 'match_id', '') or ''); ta = str(getattr(m, 'team1', '') or ''); tb = str(getattr(m, 'team2', '') or '')
            hits = self._team_watch.matching_groups_for_match(mid, ta, tb)
            for gid, matched_teams in hits:
                if not is_allowed_group_id(gid): continue
                umo = self._normalize_umo((self._optin_groups.get(gid) or {}).get('umo') or (self._meme_optin_groups.get(gid) or {}).get('umo'))
                if not umo or not is_allowed_umo(umo): continue
                ev_cn = cn_event_label(str(getattr(m, 'event', '') or '')); teams_lbl = ' / '.join(matched_teams)
                msg = f"⭐ 主队开赛提醒：【{teams_lbl}】正在比赛！\n{ta} vs {tb}（{ev_cn or 'CS2 赛事'}）\n发送「6657 赛况」查看赛事与终局图卡"
                await self._push.submit(umo, 'team_watch', prio=PRIO_CARD, text=self._source_note(msg, m)); self._team_watch.mark_notified(gid, mid); sent_n += 1
        return sent_n
    def _cmd_team_info(self, arg: str) -> str:
        raw = (arg or '').strip()
        if not raw: return '用法：6657 查队 <队名/外号>（如 6657 查队 小蜜蜂）'
        canon = team_aliases.canonical_team(raw) or raw; aliases = team_aliases.aliases_for(canon) if hasattr(team_aliases, 'aliases_for') else []
        lines = [f'🛡 战队档案：{canon}']
        if aliases: lines.append('常用外号：' + ' / '.join(aliases[:10]))
        try:
            cached = list(getattr(self._score, 'last_matches', None) or [])
            hits = [m for m in cached if canon.casefold() in (str(m.team1).casefold(), str(m.team2).casefold()) or raw.casefold() in (str(m.team1).casefold(), str(m.team2).casefold())]
            if hits:
                m0 = hits[0]
                if self._score_output_allowed(m0): lines.append(self._source_note(f'近期赛程：{m0.team1} vs {m0.team2}（{m0.status} · {cn_event_label(m0.event)}）', m0))
            else: lines.append('近期赛程：当前缓存赛程中暂无对局')
        except Exception: pass
        return '\n'.join(lines)
    async def _dispatch(self, event, cmd: str, tags_map: Dict[str, str]):
        max_n = self._max_return_count()
        if not self._is_test_group_event(event): return None
        if not cmd: return await self._help_card_reply()
        if cmd == 'help': return self._build_help_text(tags_map)
        if cmd in ('监控状态', '监控'): return self._cmd_monitor_status()
        if cmd in ('监控开', '监控开启', '开始监控'):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_monitor_on()
        if cmd in ('监控停', '监控关', '停止监控', '监控关闭'):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_monitor_off()
        if cmd in ('比分', '外部比分', 'score', '赛况', '卡片') or cmd.startswith(('赛况 ', '卡片 ', '比分 ')):
            arg = cmd.split(None, 1)[1].strip() if ' ' in cmd else ''
            return await self._match_card_reply(arg, group_id=self._extract_group_id(event) or '')
        if cmd == '换': return await self._cmd_live_list(interactive=self._bot_admin(event))
        if cmd.startswith('换 '):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return await self._cmd_switch(event, cmd[1:].strip())
        if cmd in ('没看比赛', '没播比赛', '暂停盯场', '今日没看比赛'):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_no_match_today(event)
        if cmd in ('自动匹配', '恢复自动匹配', '自动盯场'):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_auto_match_resume()
        if cmd in ('赛程', '今晚赛程', '今日赛程', '赛程卡', '列表'): return await self._cmd_schedule_card()
        if cmd == '梗图' or cmd.startswith('梗图 '): return await self._cmd_meme_card(cmd[len('梗图'):].strip())
        if cmd in ('战报', '热度', '热词', '弹幕热度', '弹幕热词'): return await self._cmd_recap_card()
        if cmd in ('毒奶榜', '预测榜', '预言家榜', '竞猜榜'): return self._cmd_predict_leaderboard(event)
        if cmd in ('竞猜', '押', '押注', '毒奶') or cmd.startswith(('竞猜 ', '押 ', '押注 ', '毒奶 ')):
            arg = cmd.split(None, 1)[1].strip() if ' ' in cmd else ''
            return await self._cmd_predict(event, arg)
        if cmd.startswith(('关注队伍 ', '订阅队伍 ', '关注 ')) or cmd in ('关注队伍', '订阅队伍'):
            arg = cmd.split(None, 1)[1].strip() if ' ' in cmd else ''
            if not self._group_manager(event): return self._GROUP_DENIED
            return self._cmd_team_watch(event, 'add', arg)
        if cmd.startswith(('取消关注 ', '取消订阅 ', '取关 ')) or cmd in ('取消关注', '取消订阅', '取关'):
            arg = cmd.split(None, 1)[1].strip() if ' ' in cmd else ''
            if not self._group_manager(event): return self._GROUP_DENIED
            return self._cmd_team_watch(event, 'remove', arg)
        if cmd in ('关注列表', '我的主队', '关注'): return self._cmd_team_watch(event, 'list', '')
        if cmd == '查队' or cmd.startswith('查队 '): return self._cmd_team_info(cmd[len('查队'):].strip())
        if cmd in ('新手', '怎么用', '教程', '指南', '菜单', '上手', 'start'): return await self._cmd_welcome_card(event)
        if cmd in ('体检', '诊断', '自检', 'doctor'):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_doctor(event)
        if cmd in ('解除静音', '取消静音', '恢复推送', '取消勿扰'):
            if not self._group_manager(event): return self._GROUP_DENIED
            return self._cmd_quiet(event, '', unmute=True)
        if cmd in ('静音', '勿扰') or cmd.startswith(('静音 ', '勿扰 ')):
            arg = cmd.split(None, 1)[1].strip() if ' ' in cmd else ''
            if not self._group_manager(event): return self._GROUP_DENIED
            return self._cmd_quiet(event, arg, unmute=False)
        if cmd == '模式': return self._cmd_preset_group(event, '')
        if cmd.startswith('模式 '):
            if not self._group_manager(event): return self._GROUP_DENIED
            return self._cmd_preset_group(event, cmd[len('模式'):].strip())
        if cmd == '加外号' or cmd.startswith('加外号 '):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_add_alias(cmd[len('加外号'):].strip())
        if cmd == '推梗' or cmd.startswith('推梗 '):
            arg = cmd[len('推梗'):].strip()
            if arg in ('开', '开启', 'on', 'enable', '1'):
                if not self._group_manager(event): return self._GROUP_DENIED
                return self._cmd_meme_toggle(event, True)
            if arg in ('关', '关闭', 'off', 'disable', '0'):
                if not self._group_manager(event): return self._GROUP_DENIED
                return self._cmd_meme_toggle(event, False)
            if arg == '状态' or arg.startswith('状态'): return self._cmd_meme_status(event)
            if arg.startswith('赛事'):
                sub = arg[len('赛事'):].strip()
                if not self._group_manager(event): return self._GROUP_DENIED
                return await self._cmd_meme_bind_match(event, sub)
            return '用法：6657 推梗 开/关'
        if cmd in ('当前在播', '在播什么', '在播'): return await self._cmd_whats_on()
        if cmd in ('直播列表', 'live', 'Live', 'LIVE', '赛事列表', '当前赛事') or cmd.startswith('直播列表 '): return await self._cmd_live_list(interactive=self._bot_admin(event))
        if cmd in ('取消在播', '换播', '清钉', '清除在播', '在播取消'):
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return self._cmd_tonight_clear()
        if cmd == '确认' or cmd.startswith('确认 ') or cmd == '在播确认' or cmd.startswith('在播确认 '):
            arg = cmd[len('在播确认'):].strip() if cmd.startswith('在播确认') else cmd[len('确认'):].strip()
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return await self._cmd_switch(event, arg)
        if cmd == '今晚播' or cmd.startswith('今晚播 ') or cmd == '在播设' or cmd.startswith('在播设 '):
            arg = cmd[len('在播设'):].strip() if cmd.startswith('在播设') else cmd[len('今晚播'):].strip()
            if arg in ('清', '取消', '清除', '关', 'off', 'clear', 'reset'):
                if not self._bot_admin(event): return self._GLOBAL_DENIED
                return self._cmd_tonight_clear()
            if not arg: return await self._cmd_whats_on()
            if not self._bot_admin(event): return self._GLOBAL_DENIED
            return await self._cmd_switch(event, arg)
        nl = None if cmd.isdigit() or len(cmd) == 1 else parse_onair_nl(cmd)
        if nl:
            out = await self._dispatch_onair_action(event, nl['action'], nl.get('arg'))
            if out is not None: return out
        if cmd in ('开播状态', '开播'): return await self._cmd_live_status()
        if cmd == '开播提醒' or cmd.startswith('开播提醒 '):
            arg = cmd[len('开播提醒'):].strip()
            if arg in ('开', '开启', 'on', 'enable', '1'):
                if not self._group_manager(event): return self._GROUP_DENIED
                return await self._cmd_live_notify_toggle(event, True)
            if arg in ('关', '关闭', 'off', 'disable', '0'):
                if not self._group_manager(event): return self._GROUP_DENIED
                return await self._cmd_live_notify_toggle(event, False)
            gid = self._extract_group_id(event); enabled = bool(gid and (self._optin_groups.get(gid) or {}).get('enabled'))
            return f"本群开播提醒：{('已开启' if enabled else '未开启')}（6657 开播提醒 开/关）"
        if cmd == '大赛': return await self._cmd_match_list()
        if cmd == '进行中': return await self._cmd_in_progress()
        if cmd == '赛事梗' or cmd.startswith('赛事梗 '):
            arg = cmd[len('赛事梗'):].strip()
            return await self._cmd_match_memes(arg)
        if cmd in ('热门', '24h热门', '24h'): return await self._cmd_hot_24h()
        if cmd == '热榜': return await self._cmd_stale_hot()
        if cmd == '烂榜': return await self._cmd_stale_rank()
        if cmd == '梗师榜': return await self._cmd_growth_rank()
        if cmd.isdigit():
            n = int(cmd)
            if n < 1 or n > 5: return '数量仅支持 1-5，例如：6657 3'
            pool = self._item_texts(await self._page_fetch(None, self._fetch_page_size()))
            if not pool: return '暂时没有可用烂梗。'
            k = min(n, len(pool), max_n)
            return self._format_lines(random.sample(pool, k=k))
        if cmd == 'new':
            pool = self._item_texts(await self._page_fetch(None, max(1, min(5, max_n))))
            if not pool: return '暂时没有可用烂梗。'
            return self._format_lines(pool[:1])
        if cmd.startswith('tag '):
            names = self._parse_tag_terms(cmd[4:], tags_map)
            if not names: return '用法：6657 tag <name> (<name>...)'
            name_to_id_ci = {k.lower(): v for k, v in tags_map.items()}; id_ci = {v.lower(): v for v in tags_map.values()}; known_ids: List[str] = []
            unknown: List[str] = []
            for name in names:
                key = name.lower()
                if key in name_to_id_ci: known_ids.append(name_to_id_ci[key])
                elif key in id_ci: known_ids.append(id_ci[key])
                else: unknown.append(name)
            deduped_ids = list(dict.fromkeys(known_ids))
            if not deduped_ids: return '全部 tag 都未识别，请使用 6657 help 查看 tag 列表。'
            items = self._item_texts(await self._page_fetch(deduped_ids, max(20, min(50, max_n * 4)))); body = self._format_lines(items[:min(5, max_n)])
            if unknown: body += '\n未识别：' + '、'.join(unknown)
            return body
        if cmd.startswith(('搜烂梗', '搜 ')) or cmd == '搜':
            keyword = (cmd[len('搜烂梗'):] if cmd.startswith('搜烂梗') else cmd[len('搜'):]).strip()
            if not keyword: return '用法：6657 搜烂梗 <关键词>'
            if len(keyword) > self._search_max_len(): return f'关键词过长（>{self._search_max_len()}），请缩短后重试。'
            remote_hits = await self._search_remote(keyword)
            if not remote_hits: return '没有搜到相关烂梗。'
            return self._format_lines(remote_hits[:min(5, max_n)])
        sug = format_suggestion_reply(cmd)
        if sug: return sug
        return self._build_help_text(tags_map)
    @filter.event_message_type(EventMessageType.ALL)
    async def on_all_message(self_or_event, event=None):
        if event is None:
            event = self_or_event; self = SB6657BarragePlugin._instance
            if self is None: return
        else: self = self_or_event
        if not self._is_test_group_event(event): return
        self._maybe_start_live_poller(); self._maybe_start_meme_poller(); self._maybe_start_highlight_poller(); self._maybe_start_daily_top_task()
        text = self._message_text(event); cmd = self._extract_cmd_arg(text); bare_nl = False
        if cmd is None:
            raw = ''
            for attr in ('message_str', 'raw_message'):
                v = _get_attr_or_key(event, attr)
                if isinstance(v, str) and v.strip():
                    raw = v
                    break
            cleaned = CQ_ANY_RE.sub('', text or raw or '').strip()
            has_reply = isinstance(raw, str) and ('[CQ:reply' in raw or 'reply' in raw[:80].lower())
            if self._onair_awaiting() and self._bot_admin(event) and is_short_onair_utterance(cleaned) and (has_reply or len(cleaned) <= 24):
                cmd = cleaned; bare_nl = True
            else:
                gid_now = self._extract_group_id(event)
                if (gid_now and self._prediction_enabled() and self._flag('prediction_bare_reply')
                        and (self._optin_groups.get(gid_now) or {}).get('enabled') is True):
                    active = self._predictions.active_open_match()
                    if active and self._score_output_allowed(match_id=active[0]):
                        uid = str(getattr(event, 'get_sender_id', lambda: '')() or getattr(event, 'sender_id', '') or '')
                        uname = str(getattr(event, 'get_sender_name', lambda: '')() or getattr(event, 'sender_name', '') or uid)
                        hit = self._predictions.try_prefix_free_bet(group_id=gid_now, user_id=uid, user_name=uname, raw_text=cleaned)
                        if hit: await self._react_ok_emoji(event)
                        return
                    late = self._predictions.last_closed_match(now=time.time(), within_sec=1800)
                    if late and self._score_output_allowed(match_id=late[0]) and self._looks_like_closed_pick(cleaned, str(late[1].get('team_a') or ''), str(late[1].get('team_b') or '')):
                        event.stop_event()
                        async for r in self._reply(event, self._source_note(self._closed_pick_reply(late[1]), match_id=late[0])):
                            yield r
                        return
                return
        try:
            if bare_nl:
                nl = parse_onair_nl(cmd)
                if not nl: return
                response = await self._dispatch_onair_action(event, nl['action'], nl.get('arg'))
                if response is None: return
            else:
                tags_map = self._load_tags_map(); response = await self._dispatch(event, cmd, tags_map)
            event.stop_event()
        except ApiBusyError as exc:
            event.stop_event(); response = str(exc)
        except ApiUnavailableError as exc:
            event.stop_event(); response = str(exc)
        except Exception as exc:
            event.stop_event(); logger.exception(f'sb6657 插件处理失败: {exc!r}'); response = '处理失败，请稍后重试。'
        if isinstance(response, ImageReply):
            if await self._send_image_reply(event, response.path): return
            response = response.text
        async for r in self._reply(event, response):
            yield r
