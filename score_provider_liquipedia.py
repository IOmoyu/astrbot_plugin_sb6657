"""Liquipedia MediaWiki API provider for CS2 schedule, live matches & per-map details.

Follows Liquipedia MediaWiki API etiquette:
- Uses api.php only (never fetches rendered HTML pages).
- Sends a descriptive User-Agent and Accept-Encoding: gzip.
- Caches action=parse (Liquipedia:Matches) for >= 60s (above the 30s floor).
- Fetches per-event wikitext via action=query&prop=revisions (cached 45s) with
  a >= 2.1s global minimum gap between HTTP calls.
- Respects HTTP 429 Retry-After and backs off cleanly while preserving stale cache.
"""
from __future__ import annotations

import gzip
import json
import math
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

try:
    from . import lp_detail
    from .external_score import (
        BaseScoreProvider,
        ExternalMatch,
        ScoreProviderError,
        _parse_liquipedia_matches_html,
        apply_wikitext_detail,
    )
except ImportError:
    import lp_detail
    from external_score import (
        BaseScoreProvider,
        ExternalMatch,
        ScoreProviderError,
        _parse_liquipedia_matches_html,
        apply_wikitext_detail,
    )

API_URL = "https://liquipedia.net/counterstrike/api.php"
DEFAULT_USER_AGENT = "astrbot-sb6657/1.0.0 (CS2 group watch plugin; MediaWiki API; polite cache)"
CAPABILITIES = frozenset({"fixtures", "final_series", "winner", "map_scores", "live_rounds"})

PARSE_CACHE_TTL_SEC = 60.0
DETAIL_CACHE_TTL_SEC = 45.0
MIN_REQUEST_GAP_SEC = 2.1
DETAIL_CACHE_MAX_PAGES = 16


def _retry_after(value: Any, *, now: float | None = None) -> float | None:
    if value is None:
        return None
    try:
        retry = float(value)
        return max(0.0, retry) if math.isfinite(retry) else None
    except (TypeError, ValueError):
        try:
            current = datetime.now(timezone.utc) if now is None else datetime.fromtimestamp(now, timezone.utc)
            return max(0.0, (parsedate_to_datetime(str(value)) - current).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def fetch_mediawiki_json(
    url: str,
    headers: Mapping[str, str],
    timeout: float,
) -> Tuple[Dict[str, Any], Mapping[str, str]]:
    """Fetch JSON from MediaWiki api.php with gzip decompression."""
    req = urllib.request.Request(url, method="GET")
    for key, value in headers.items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            raw = res.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ScoreProviderError("Liquipedia response too large")
            enc = str(res.headers.get("Content-Encoding") or "").lower()
            if "gzip" in enc or raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            data = json.loads(raw.decode("utf-8", errors="replace"))
            if not isinstance(data, dict):
                raise ScoreProviderError("Liquipedia invalid JSON payload")
            return data, res.headers
    except urllib.error.HTTPError as exc:
        retry = _retry_after(exc.headers.get("Retry-After") if exc.headers else None)
        raise ScoreProviderError(
            f"Liquipedia HTTP {exc.code}",
            code=exc.code,
            retry_after=retry,
        ) from None
    except ScoreProviderError:
        raise
    except Exception as exc:
        raise ScoreProviderError(f"Liquipedia 请求失败 ({type(exc).__name__})") from None


class LiquipediaProvider(BaseScoreProvider):
    """Zero-key CS2 schedule, live score and per-map detail provider."""

    name = "liquipedia"
    capabilities = CAPABILITIES

    def __init__(
        self,
        *,
        timeout: float = 15.0,
        poll_sec: float = PARSE_CACHE_TTL_SEC,
        detail_ttl: float = DETAIL_CACHE_TTL_SEC,
        user_agent: str = DEFAULT_USER_AGENT,
        fetch: Callable = fetch_mediawiki_json,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.timeout = min(30.0, max(5.0, float(timeout)))
        self.cache_ttl = max(35.0, float(poll_sec))
        self.detail_ttl = max(30.0, float(detail_ttl))
        self._ua = (user_agent or DEFAULT_USER_AGENT).strip()
        self._fetch = fetch
        self._clock = clock
        self._wall = wall_clock
        self._sleep = sleeper

        self._lock = threading.RLock()
        self._last_http = float("-inf")
        self._next_fetch = float("-inf")
        self._backoff_until = float("-inf")
        self._failures = 0
        self._cache: List[ExternalMatch] = []
        self._has_snapshot = False
        self._last_error = ""
        self.updated_ts = 0.0
        # event_page -> (fetched_mono, parsed_wikitext_matches)
        self._detail_cache: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}

    def ready(self) -> Tuple[bool, str]:
        return True, "免 Key · 赛程/直播局分/单图详情（Liquipedia CC-BY-SA）"

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    def has_cache(self) -> bool:
        with self._lock:
            return self._has_snapshot

    def in_backoff(self) -> bool:
        with self._lock:
            return self._clock() < self._backoff_until

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": self._ua,
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }

    def _call_api(self, params: Mapping[str, Any]) -> Dict[str, Any]:
        now = self._clock()
        if now < self._backoff_until:
            raise ScoreProviderError("Liquipedia 冷却中", retry_after=self._backoff_until - now)
        gap = MIN_REQUEST_GAP_SEC - (now - self._last_http)
        if gap > 0:
            self._sleep(gap)
        self._last_http = self._clock()
        qs = urllib.parse.urlencode(params)
        payload, _headers = self._fetch(f"{API_URL}?{qs}", self._headers(), self.timeout)
        if "error" in payload and isinstance(payload["error"], dict):
            info = str(payload["error"].get("info") or payload["error"].get("code") or "api error")
            raise ScoreProviderError(f"Liquipedia API: {info[:120]}")
        return payload

    def _read_snapshot(self, *, mark_stale: bool = False) -> List[ExternalMatch]:
        rows = deepcopy(self._cache)
        if mark_stale or self._last_error:
            for row in rows:
                row.stale = True
        return rows

    def cached_matches(self) -> List[ExternalMatch]:
        if not self._lock.acquire(blocking=False):
            return self._read_snapshot(mark_stale=True)
        try:
            return self._read_snapshot(mark_stale=self._clock() >= self._next_fetch)
        finally:
            self._lock.release()

    def _record_failure(self, exc: Exception) -> float:
        self._failures = min(6, self._failures + 1)
        code = exc.code if isinstance(exc, ScoreProviderError) else None
        retry = exc.retry_after if isinstance(exc, ScoreProviderError) else None
        delay = min(600.0, 30.0 * (2 ** (self._failures - 1)))
        if code == 429:
            delay = max(delay, 120.0)
        if isinstance(retry, (int, float)) and math.isfinite(retry):
            delay = max(delay, retry)
        self._backoff_until = max(self._backoff_until, self._clock() + delay)
        self._last_error = str(exc) if isinstance(exc, ScoreProviderError) else f"Liquipedia 刷新失败 ({type(exc).__name__})"
        return delay

    def list_schedule(self) -> List[ExternalMatch]:
        with self._lock:
            now = self._clock()
            if now < max(self._next_fetch, self._backoff_until):
                if self._has_snapshot:
                    return self.cached_matches()
                raise ScoreProviderError(self._last_error or "Liquipedia 等待下次刷新")
            try:
                payload = self._call_api({
                    "action": "parse",
                    "page": "Liquipedia:Matches",
                    "prop": "text",
                    "format": "json",
                    "formatversion": "2",
                })
                parse_obj = payload.get("parse") if isinstance(payload.get("parse"), dict) else {}
                html = parse_obj.get("text")
                if isinstance(html, dict):
                    html = html.get("*")
                if not isinstance(html, str) or not html:
                    raise ScoreProviderError("Liquipedia 返回空赛程页面")
                observed = self._wall()
                rows = _parse_liquipedia_matches_html(html, now=observed)
                for row in rows:
                    row.capabilities = CAPABILITIES
                    row.observed_at = observed
                self._cache = rows
                self._has_snapshot = True
                self.updated_ts = observed
                self._last_error = ""
                self._failures = 0
                self._next_fetch = self._clock() + self.cache_ttl
                return self._read_snapshot()
            except Exception as exc:
                delay = self._record_failure(exc)
                self._next_fetch = max(self._next_fetch, self._clock() + min(delay, self.cache_ttl))
                if not self._has_snapshot:
                    code = exc.code if isinstance(exc, ScoreProviderError) else None
                    raise ScoreProviderError(self._last_error, code=code, retry_after=delay) from None
                return self._read_snapshot(mark_stale=True)

    def _fetch_event_wikitext_matches(self, event_page: str) -> List[Dict[str, Any]]:
        page = (event_page or "").strip().strip("/")
        if not page:
            return []
        with self._lock:
            now = self._clock()
            cached = self._detail_cache.get(page)
            if cached is not None and (now - cached[0]) < self.detail_ttl:
                return cached[1]
            if now < self._backoff_until:
                return cached[1] if cached is not None else []
            try:
                payload = self._call_api({
                    "action": "query",
                    "prop": "revisions",
                    "titles": page,
                    "rvprop": "content",
                    "rvslots": "main",
                    "format": "json",
                    "formatversion": "2",
                })
                pages = (payload.get("query") or {}).get("pages") if isinstance(payload.get("query"), dict) else None
                wikitext = ""
                if isinstance(pages, list) and pages:
                    revs = pages[0].get("revisions") if isinstance(pages[0], dict) else None
                    if isinstance(revs, list) and revs:
                        slots = revs[0].get("slots") if isinstance(revs[0], dict) else None
                        if isinstance(slots, dict) and isinstance(slots.get("main"), dict):
                            wikitext = str(slots["main"].get("content") or "")
                        elif isinstance(revs[0], dict):
                            wikitext = str(revs[0].get("content") or "")
                parsed = lp_detail.parse_wikitext_matches(wikitext) if wikitext else []
                self._detail_cache[page] = (self._clock(), parsed)
                if len(self._detail_cache) > DETAIL_CACHE_MAX_PAGES:
                    oldest_key = min(self._detail_cache, key=lambda k: self._detail_cache[k][0])
                    self._detail_cache.pop(oldest_key, None)
                return parsed
            except Exception as exc:
                self._record_failure(exc)
                return cached[1] if cached is not None else []

    def enrich_match(self, match: ExternalMatch) -> ExternalMatch:
        """Enrich a match with per-map scores and current round/half from event wikitext."""
        if not match or not match.event_page:
            return match
        wm = self._fetch_event_wikitext_matches(match.event_page)
        if wm:
            apply_wikitext_detail(match, wm)
        return match

    def list_live(self) -> List[ExternalMatch]:
        return [m for m in self.list_schedule() if m.status == "live"]

    def list_upcoming(self, within_sec: float = 3 * 3600) -> List[ExternalMatch]:
        now = self._wall()
        return [
            m for m in self.list_schedule()
            if m.status == "upcoming"
            and m.start_ts is not None
            and now <= m.start_ts <= now + within_sec
        ]

    def list_recent(self, limit: int = 20) -> List[ExternalMatch]:
        rows = [m for m in self.list_schedule() if m.status == "completed"]
        return sorted(rows, key=lambda m: m.start_ts or 0.0, reverse=True)[:limit]

    def get_match(self, match_id: str) -> Optional[ExternalMatch]:
        mid = str(match_id or "").strip()
        return next((m for m in self.list_schedule() if m.match_id == mid), None)
