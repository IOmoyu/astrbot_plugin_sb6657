"""O(1) incremental sliding-window danmaku phrase engine with clustering & velocity telemetry."""
from __future__ import annotations
from functools import lru_cache
import re, time, unicodedata
from collections import Counter, defaultdict, deque
from typing import Any, Deque, Dict, List, Optional, Tuple
try:
    from .meme_push import normalize_text_key  # type: ignore
except ImportError:
    from meme_push import normalize_text_key  # type: ignore
DEFAULT_WINDOW_SEC, DEFAULT_MIN_COUNT, DEFAULT_MIN_SENDERS, MAX_EVENTS = 75.0, 7, 4, 4000
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None); _WS_RE = re.compile(r"\s+")
_WORDISH_RE = re.compile(r"[0-9A-Za-z\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"); _REPEAT_RE = re.compile(r"^(.)\1+$", re.DOTALL)
_TRAILING_PARTICLES_RE = re.compile(r"[吧啊呀呢啦哦噢哈嘛哇呗咯]+$"); _NON_WORD_RE = re.compile(r"[^0-9a-z\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
_GIFT_THANKS_RE = re.compile(
    r"(谢谢|感谢|多谢|thank|thx).{0,16}(老板|礼物|飞机|火箭|办卡|超管|关注|订阅|送的)|老板大气|大气大气|感谢送的|谢谢送的", re.I
)
BOILERPLATE = frozenset({
    "来了", "来了来了", "来了老弟", "打卡", "签到", "哈哈", "呵呵", "嘿嘿", "嘻嘻",
    "啊啊", "啊啊啊", "emmm", "emm", "233", "2333", "23333", "晚上好", "早上好", "下午好", "大家好", "在吗", "主播好",
})
def normalize_danmaku_text(text: object) -> str:
    s = str(text or "")
    if not s.isascii():
        s = unicodedata.normalize("NFKC", s).translate(_ZERO_WIDTH)
    return _WS_RE.sub(" ", s).strip()
def danmaku_text_key(text: object) -> str:
    return normalize_text_key(normalize_danmaku_text(text))
def _cluster_from_norm(norm: str) -> str:
    base = _NON_WORD_RE.sub("", norm.casefold())
    if len(base) >= 5:
        stripped = _TRAILING_PARTICLES_RE.sub("", base)
        if len(stripped) >= 4:
            return stripped
    return base
def danmaku_cluster_key(text: object) -> str:
    return _cluster_from_norm(normalize_danmaku_text(text))
def is_gift_thanks(text: object) -> bool:
    return bool(_GIFT_THANKS_RE.search(normalize_danmaku_text(text)))
def _is_meaningful_norm(norm: str) -> bool:
    if not norm:
        return False
    compact = _WS_RE.sub("", norm)
    if len(compact) < 3 or not _WORDISH_RE.search(compact) or _REPEAT_RE.fullmatch(compact):
        return False
    return compact.casefold() not in BOILERPLATE and not _GIFT_THANKS_RE.search(norm)
def is_meaningful_danmaku(text: object) -> bool:
    return _is_meaningful_norm(normalize_danmaku_text(text))
def _hype_level(mpm: float) -> Tuple[str, str]:
    if mpm >= 120:
        return "极高", "nuclear"
    if mpm >= 50:
        return "高", "high"
    return ("中", "warm") if mpm >= 15 else ("低", "calm")

@lru_cache(maxsize=1024)
def _parse_danmaku_cached(raw: str):
    display = normalize_danmaku_text(raw)
    if not _is_meaningful_norm(display):
        return None
    key = _cluster_from_norm(display)
    return (display, key) if key else None

class DanmakuMemeTracker:
    def __init__(self, *, window_sec: float = DEFAULT_WINDOW_SEC, min_count: int = DEFAULT_MIN_COUNT,
                 min_senders: int = DEFAULT_MIN_SENDERS, clock=time.time) -> None:
        self.window_sec = max(10.0, float(window_sec)); self.min_count = max(2, int(min_count)); self.min_senders = max(2, int(min_senders))
        self._clock = clock; self._events: Deque[Tuple[float, str, str, str]] = deque()
        self._raw_ticks: Deque[Tuple[float, str]] = deque(maxlen=60000); self._counts: Dict[str, int] = defaultdict(int)
        self._sender_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._text_counts: Dict[str, Counter[str]] = defaultdict(Counter); self._emitted: Dict[str, float] = {}
        self._recent_emitted: Deque[Dict[str, Any]] = deque(maxlen=30); self._last_emitted_gc: float = 0.0; self.total_observed = 0
        self.peak_msgs_per_min = 0.0
    def observe(self, text: object, sender: object, *, now: Optional[float] = None) -> Optional[str]:
        when = float(self._clock()) if now is None else float(now); who = str(sender or "").strip(); self.total_observed += 1
        self._raw_ticks.append((when, who))
        while self._raw_ticks and self._raw_ticks[0][0] <= when - 60:
            self._raw_ticks.popleft()
        self.peak_msgs_per_min = max(self.peak_msgs_per_min, len(self._raw_ticks))
        if not who:
            return None
        parsed = _parse_danmaku_cached(str(text or ""))
        if parsed is None:
            return None
        display, key = parsed
        self._events.append((when, key, display, who)); self._counts[key] += 1; self._sender_counts[key][who] += 1; self._text_counts[key][display] += 1
        self._prune(when)
        if self._counts.get(key, 0) >= self.min_count and len(self._sender_counts.get(key, ())) >= self.min_senders:
            last = self._emitted.get(key)
            if last is None or (when - last) >= self.window_sec:
                best = self._best_display(key) or display; self._emitted[key] = when
                self._recent_emitted.appendleft({"text": best, "count": self._counts[key], "senders": len(self._sender_counts[key]), "ts": when})
                self._drop_key(key)
                return best
        return None
    def _best_display(self, key: str) -> str:
        tc = self._text_counts.get(key)
        # INV-08: Most frequent verbatim phrasing, tie-broken by shortest clean form.
        return max(tc.items(), key=lambda kv: (kv[1], -len(kv[0])))[0] if tc else ""
    def _dec_sample(self, ev: Tuple[float, str, str, str]) -> None:
        _, k, txt, snd = ev; c = self._counts.get(k, 0) - 1
        if c <= 0:
            self._counts.pop(k, None); self._sender_counts.pop(k, None); self._text_counts.pop(k, None)
            return
        self._counts[k] = c; sc = self._sender_counts.get(k)
        if sc is not None:
            v = sc.get(snd, 0) - 1
            if v <= 0:
                sc.pop(snd, None)
            else:
                sc[snd] = v
        tc = self._text_counts.get(k)
        if tc is not None:
            v = tc.get(txt, 0) - 1
            if v <= 0:
                tc.pop(txt, None)
            else:
                tc[txt] = v
    def _prune(self, now: float) -> None:
        cutoff, raw_cutoff = now - self.window_sec, now - 60.0; evs, raw = self._events, self._raw_ticks
        while evs and evs[0][0] < cutoff:
            self._dec_sample(evs.popleft())
        while len(evs) > MAX_EVENTS:
            self._dec_sample(evs.popleft())
        while raw and raw[0][0] <= raw_cutoff:
            raw.popleft()
        if self._emitted and (now - self._last_emitted_gc) >= self.window_sec:
            self._last_emitted_gc = now; lim = self.window_sec * 4
            for k in [k for k, ts in self._emitted.items() if now - ts > lim]:
                self._emitted.pop(k, None)
    def _drop_key(self, key: str) -> None:
        self._events = deque(ev for ev in self._events if ev[1] != key); self._counts.pop(key, None); self._sender_counts.pop(key, None)
        self._text_counts.pop(key, None)
    def top_phrases(self, *, limit: int = 8, now: Optional[float] = None) -> List[Dict[str, Any]]:
        self._prune(float(self._clock()) if now is None else float(now))
        ranked = sorted(self._counts.items(), key=lambda kv: (-kv[1], -len(self._sender_counts.get(kv[0], ()))))[:max(1, int(limit))]
        return [{"text": self._best_display(k) or k, "count": int(cnt), "senders": len(self._sender_counts.get(k, ()))} for k, cnt in ranked if cnt > 0]
    def velocity_snapshot(self, *, now: Optional[float] = None) -> Dict[str, Any]:
        when = float(self._clock()) if now is None else float(now); self._prune(when); mpm = float(len(self._raw_ticks))
        if mpm > self.peak_msgs_per_min:
            self.peak_msgs_per_min = mpm
        lbl, code = _hype_level(mpm)
        return {
            "msgs_per_min": int(round(mpm)), "peak_msgs_per_min": int(round(self.peak_msgs_per_min)),
            "unique_senders_per_min": len({s for _, s in self._raw_ticks if s}),
            "hype_level": lbl, "hype_code": code, "total_observed": self.total_observed,
            "top_phrases": self.top_phrases(limit=6, now=when), "recent_emitted": list(self._recent_emitted)[:10],
        }
    def recent_emitted(self, *, limit: int = 10) -> List[Dict[str, Any]]:
        return list(self._recent_emitted)[:max(1, int(limit))]
    def reset(self) -> None:
        self.total_observed = self.peak_msgs_per_min = 0
        for obj in (self._events, self._raw_ticks, self._counts, self._sender_counts, self._text_counts, self._emitted, self._recent_emitted):
            obj.clear()
normalize_text, text_key, should_count_danmaku = normalize_danmaku_text, danmaku_text_key, is_meaningful_danmaku
DanmakuCounter = DanmakuFrequencyFilter = DanmakuMemeTracker
__all__ = ["DanmakuCounter", "DanmakuFrequencyFilter", "DanmakuMemeTracker", "danmaku_cluster_key",
           "danmaku_text_key", "is_gift_thanks", "is_meaningful_danmaku", "normalize_danmaku_text",
           "normalize_text", "should_count_danmaku", "text_key"]
