"""PandaScore free Fixtures API: schedule, match status and final series."""
from __future__ import annotations

import json
import math
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Mapping

try:
    from .external_score import BaseScoreProvider, ExternalMatch, ScoreProviderError
    from .storage_utils import atomic_write_json
except ImportError:
    from external_score import BaseScoreProvider, ExternalMatch, ScoreProviderError
    from storage_utils import atomic_write_json

API_BASE = "https://api.pandascore.co/csgo/matches/"
CAPABILITIES = frozenset({"fixtures", "final_series", "winner", "streams", "roster"})
STATUS = {
    "not_started": "upcoming",
    "running": "live",
    "finished": "completed",
    "canceled": "canceled",
    "cancelled": "canceled",
    "postponed": "postponed",
}
KINDS = ("upcoming", "running", "past")
PAGE_SIZE, MAX_PAGES = 100, 2


def _dict(x: Any) -> dict:
    return x if isinstance(x, dict) else {}


def _list(x: Any) -> list:
    return x if isinstance(x, list) else []


def _id(x: Any) -> str:
    if isinstance(x, int) and not isinstance(x, bool) and x > 0:
        return str(x)
    if isinstance(x, str) and x.isdigit() and not x.startswith("0"):
        return x
    return ""


def _text(x: Any) -> str:
    return x.strip()[:250] if isinstance(x, str) else ""


def _integer(x: Any) -> int | None:
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


def _ts(x: Any) -> float | None:
    if not isinstance(x, str):
        return None
    try:
        d = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return d.timestamp() if d.tzinfo is not None else None
    except (ValueError, OverflowError, OSError):
        return None


def _https_link(x: Any) -> str:
    if not isinstance(x, str) or len(x) > 1000:
        return ""
    try:
        parts = urllib.parse.urlsplit(x)
        if parts.scheme == "https" and parts.hostname:
            return x
    except ValueError:
        pass
    return ""


def parse_fixture(row: Any, *, observed_at: float | None = None) -> ExternalMatch | None:
    r = _dict(row)
    ident = _id(r.get("id"))
    if not ident:
        return None
    opponents = [_dict(_dict(item).get("opponent")) for item in _list(r.get("opponents"))[:2]]
    opponents += [{}] * (2 - len(opponents))
    ids = [_id(team.get("id")) for team in opponents]
    names = [_text(team.get("name")) or "TBD" for team in opponents]
    status = STATUS.get(str(r.get("status") or "").lower(), "unknown")
    score = (None, None)
    w_id = ""
    w_name = ""
    if status == "completed":
        results: dict[str, int | None] = {}
        duplicate = set()
        for item in _list(r.get("results")):
            item = _dict(item)
            k = _id(item.get("team_id"))
            value = _integer(item.get("score"))
            if not k:
                continue
            if k in results:
                duplicate.add(k)
            results[k] = value
        if (all(ids) and ids[0] != ids[1] and not duplicate.intersection(ids)
                and all(results.get(k) is not None for k in ids)):
            candidate = (results[ids[0]], results[ids[1]])
            if candidate != (0, 0):
                score = candidate
    if status == "completed" or (status == "canceled" and r.get("forfeit") is True):
        declared = _id(r.get("winner_id")) or _id(_dict(r.get("winner")).get("id"))
        if declared and ids.count(declared) == 1:
            index = ids.index(declared)
            if names[index] != "TBD":
                w_id, w_name = declared, names[index]
                if None not in score and score[index] <= score[1 - index]:
                    score = (None, None)
    bo = _integer(r.get("number_of_games"))
    if r.get("match_type") not in (None, "best_of") or bo not in (1, 3, 5, 7, 9, 11):
        bo = None
    rosters = [tuple(n for p in _list(team.get("players"))[:20]
                     if (n := _text(_dict(p).get("name"))))
               for team in opponents]
    event_parts = [_text(_dict(r.get(k)).get("name")) for k in ("league", "serie", "tournament")]
    event = " · ".join(dict.fromkeys(x for x in event_parts if x))
    streams = []
    for item in _list(r.get("streams_list"))[:30]:
        item = _dict(item)
        link = _https_link(item.get("raw_url"))
        if link:
            streams.append((item.get("official") is True, link))
    stream_url = next((link for official, link in streams if official), streams[0][1] if streams else "")
    return ExternalMatch(
        source="pandascore",
        match_id=f"pandascore:{ident}",
        team1=names[0], team2=names[1],
        team1_score=score[0], team2_score=score[1], best_of=bo,
        status=status, event=event,
        start_ts=(_ts(r.get("scheduled_at")) if status == "upcoming" else
                  _ts(r.get("begin_at")) or _ts(r.get("scheduled_at"))),
        winner=w_name, winner_id=w_id, stream_url=stream_url,
        roster1=rosters[0], roster2=rosters[1],
        capabilities=CAPABILITIES, observed_at=observed_at,
    )


def fetch_json(url: str, headers: Mapping[str, str], timeout: float):
    req = urllib.request.Request(url, method="GET")
    for key, value in headers.items():
        req.add_unredirected_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            data = res.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise ScoreProviderError("PandaScore response too large")
            return json.loads(data), res.headers
    except urllib.error.HTTPError as e:
        raise ScoreProviderError(
            f"PandaScore HTTP {e.code}", code=e.code,
            retry_after=_retry_after(e.headers.get("Retry-After") if e.headers else None),
        ) from None
    except ScoreProviderError:
        raise
    except Exception as exc:
        raise ScoreProviderError(f"PandaScore 请求失败 ({type(exc).__name__})") from None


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


class InstallationQuota:
    """Lightweight rate-limit ledger with optional JSON persistence."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._lock = threading.RLock()
        self._mem = self._empty()

    @staticmethod
    def _empty() -> dict:
        return {"next_batch": 0.0, "blocked_until": 0.0, "calls": []}

    @contextmanager
    def locked(self):
        with self._lock:
            yield

    def _read(self) -> dict:
        if self.path is None or not self.path.exists():
            return deepcopy(self._mem)
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(state, dict):
                return self._empty()
            return {
                "next_batch": float(state.get("next_batch", 0.0) or 0.0),
                "blocked_until": float(state.get("blocked_until", 0.0) or 0.0),
                "calls": [float(t) for t in (state.get("calls") or []) if isinstance(t, (int, float))],
            }
        except (OSError, ValueError, TypeError):
            # Corrupt or unreadable file: recover cleanly instead of bricking refreshes.
            return self._empty()

    def _write(self, state: dict) -> None:
        self._mem = deepcopy(state)
        if self.path is None:
            return
        try:
            atomic_write_json(self.path, state, indent=None)
        except OSError:
            pass

    def _at(self, now: float) -> dict:
        state = self._read()
        # Drop calls outside the 1-hour window (also gracefully recovers from clock jumps).
        state["calls"] = [t for t in state["calls"] if 0.0 <= now - t < 3600.0]
        return state

    def start_batch(self, now: float) -> None:
        state = self._at(now)
        until = max(state["next_batch"], state["blocked_until"])
        if now < until:
            raise ScoreProviderError("PandaScore 冷却中", retry_after=until - now)
        state["next_batch"] = now + 60.0
        self._write(state)

    def reserve(self, now: float) -> None:
        state = self._at(now)
        if now < state["blocked_until"]:
            raise ScoreProviderError("PandaScore 冷却中", retry_after=state["blocked_until"] - now)
        minute = [t for t in state["calls"] if now - t < 60.0]
        if len(state["calls"]) >= 900 or len(minute) >= 50:
            until = max(
                state["calls"][0] + 3600.0 if len(state["calls"]) >= 900 else now,
                minute[0] + 60.0 if len(minute) >= 50 else now,
            )
            state["blocked_until"] = max(state["blocked_until"], until)
            self._write(state)
            raise ScoreProviderError("PandaScore 本地限流暂停", retry_after=until - now)
        state["calls"].append(now)
        state["next_batch"] = max(state["next_batch"], now + 60.0)
        self._write(state)

    def pause(self, now: float, delay: float) -> None:
        state = self._at(now)
        if not math.isfinite(delay) or delay < 0.0:
            delay = 3600.0
        state["blocked_until"] = max(state["blocked_until"], now + delay)
        self._write(state)

    def finish_batch(self, now: float) -> None:
        state = self._at(now)
        state["next_batch"] = max(state["next_batch"], now + 60.0)
        self._write(state)


class PandaScoreProvider(BaseScoreProvider):
    name = "pandascore"
    capabilities = CAPABILITIES
    cache_ttl = 60.0

    def __init__(self, api_key: str, *, timeout: float = 12.0,
                 fetch: Callable = fetch_json, clock: Callable = time.monotonic,
                 wall_clock: Callable = time.time, quota: InstallationQuota | None = None) -> None:
        self._key = (api_key or "").strip()
        self.timeout = min(30.0, max(2.0, float(timeout)))
        self._fetch = fetch
        self._clock, self._wall = clock, wall_clock
        self._quota = quota if quota is not None else InstallationQuota()
        self._lock = threading.RLock()
        self._next_fetch = float("-inf")
        self._backoff_until = float("-inf")
        self._failures = 0
        self._cache: list[ExternalMatch] = []
        self._has_snapshot = False
        self._last_error = ""
        self.updated_ts = 0.0

    def ready(self) -> tuple[bool, str]:
        if not self._key:
            return False, "未配置 PandaScore API Key"
        if any(c.isspace() or not c.isascii() for c in self._key):
            return False, "PandaScore API Key 格式无效"
        return True, "赛程与完赛系列比分"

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

    def _reserve_request(self) -> None:
        now = self._clock()
        if now < self._backoff_until:
            raise ScoreProviderError("PandaScore 暂停请求", retry_after=self._backoff_until - now)
        self._quota.reserve(self._wall())

    def _page(self, kind: str, page: int) -> list:
        assert kind in KINDS and 1 <= page <= MAX_PAGES
        self._reserve_request()
        sort = "-begin_at" if kind == "past" else "begin_at"
        qs = urllib.parse.urlencode({"per_page": PAGE_SIZE, "page": page, "sort": sort})
        payload, headers = self._fetch(
            f"{API_BASE}{kind}?{qs}",
            {
                "Authorization": f"Bearer {self._key}",
                "Accept": "application/json",
                "User-Agent": "astrbot-sb6657/pandascore-fixtures",
            },
            self.timeout,
        )
        if not isinstance(payload, list):
            raise ScoreProviderError("PandaScore invalid fixture response")
        try:
            remaining = int(headers.get("X-Rate-Limit-Remaining", ""))
            if remaining <= 0:
                retry = _retry_after(headers.get("Retry-After"), now=self._wall())
                delay = retry if retry is not None and retry > 0 else 3600.0
                self._backoff_until = max(self._backoff_until, self._clock() + delay)
                self._quota.pause(self._wall(), delay)
        except (AttributeError, TypeError, ValueError):
            pass
        return payload

    def _read_snapshot(self, *, mark_stale: bool = False) -> list[ExternalMatch]:
        rows = deepcopy(self._cache)
        if mark_stale or self._last_error:
            for row in rows:
                row.stale = True
        return rows

    def cached_matches(self) -> list[ExternalMatch]:
        if not self._lock.acquire(blocking=False):
            return self._read_snapshot(mark_stale=True)
        try:
            return self._read_snapshot(mark_stale=self._clock() >= self._next_fetch)
        finally:
            self._lock.release()

    def list_schedule(self) -> list[ExternalMatch]:
        ok, reason = self.ready()
        if not ok:
            raise ScoreProviderError(reason)
        with self._lock:
            now = self._clock()
            if now < max(self._next_fetch, self._backoff_until):
                if self._has_snapshot:
                    return self.cached_matches()
                raise ScoreProviderError(self._last_error or "PandaScore 等待下次刷新")
            try:
                with self._quota.locked():
                    self._quota.start_batch(self._wall())
                    try:
                        merged: dict[str, ExternalMatch] = {}
                        observed_at = self._wall()
                        for kind in KINDS:
                            for page in range(1, MAX_PAGES + 1):
                                raw = self._page(kind, page)
                                for item in raw:
                                    m = parse_fixture(item, observed_at=observed_at)
                                    if m is not None:
                                        merged[m.match_id] = m
                                if len(raw) < PAGE_SIZE:
                                    break
                        self._cache = list(merged.values())
                        self._has_snapshot = True
                        self.updated_ts = self._wall()
                        self._last_error = ""
                        self._failures = 0
                    except Exception as exc:
                        self._failures = min(8, self._failures + 1)
                        code = exc.code if isinstance(exc, ScoreProviderError) else None
                        retry = exc.retry_after if isinstance(exc, ScoreProviderError) else None
                        delay = min(1800.0, 60.0 * 2 ** (self._failures - 1))
                        if code in (401, 403):
                            delay = max(delay, 900.0)
                        if isinstance(retry, (int, float)) and math.isfinite(retry):
                            delay = max(delay, retry)
                        self._backoff_until = max(self._backoff_until, self._clock() + delay)
                        self._quota.pause(self._wall(), delay)
                        raise
                    finally:
                        self._quota.finish_batch(self._wall())
            except Exception as exc:
                code = exc.code if isinstance(exc, ScoreProviderError) else None
                retry = exc.retry_after if isinstance(exc, ScoreProviderError) else None
                if type(code) is int:
                    self._last_error = f"PandaScore HTTP {code}"
                elif isinstance(exc, ScoreProviderError) and str(exc):
                    msg = str(exc)
                    self._last_error = "PandaScore 刷新失败" if (self._key and self._key in msg) else msg
                else:
                    self._last_error = f"PandaScore 刷新失败 ({type(exc).__name__})"
                delay = 60.0
                if isinstance(retry, (int, float)) and math.isfinite(retry):
                    delay = max(delay, retry)
                self._backoff_until = max(self._backoff_until, self._clock() + delay)
                if not self._has_snapshot:
                    raise ScoreProviderError(self._last_error, code=code, retry_after=delay) from None
            finally:
                self._next_fetch = self._clock() + self.cache_ttl
            return self._read_snapshot()

    def list_live(self) -> list[ExternalMatch]:
        return [m for m in self.list_schedule() if m.status == "live"]

    def list_upcoming(self, within_sec: float = 3 * 3600) -> list[ExternalMatch]:
        now = self._wall()
        return [m for m in self.list_schedule() if m.status == "upcoming"
                and m.start_ts is not None and now <= m.start_ts <= now + within_sec]

    def list_recent(self, limit: int = 20) -> list[ExternalMatch]:
        rows = [m for m in self.list_schedule() if m.status == "completed"]
        return sorted(rows, key=lambda m: m.start_ts or 0.0, reverse=True)[:limit]

    def get_match(self, match_id: str) -> ExternalMatch | None:
        return next((m for m in self.list_schedule() if m.match_id == str(match_id)), None)
