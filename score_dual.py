"""5EPlay and Perfect World match feed for sb6657."""

import re
import time
import threading
from copy import deepcopy
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict

try:
    from .external_score import (
        BaseScoreProvider,
        ExternalMatch,
        ScoreProviderError,
        _fivee_row_to_match,
        _fivee_map_name,
    )
    from .dual_codec import parse, compare
    from .dual_http import pull, now
except ImportError:
    from external_score import (
        BaseScoreProvider,
        ExternalMatch,
        ScoreProviderError,
        _fivee_row_to_match,
        _fivee_map_name,
    )
    from dual_codec import parse, compare
    from dual_http import pull, now

LABEL = "5EPlay + 完美电竞"


def wm_match(x):
    a, b = x["team1DTO"], x["team2DTO"]
    e = x.get("csgoEventDTO") or {}
    return ExternalMatch(
        "dual",
        "dual:" + str(int(x["matchId"])),
        a["name"],
        b["name"],
        x.get("score1"),
        x.get("score2"),
        best_of=int(str(x["bo"]).lower().removeprefix("bo")),
        status={1: "live", 2: "upcoming", 3: "completed"}[x["status"]],
        event=e.get("name") or "",
        start_ts=int(x["startTime"]) / 1000,
        raw=dict(
            logo1=a.get("logoBlack"),
            logo2=b.get("logoBlack"),
            event_logo=e.get("thumbnail"),
            origin="完美电竞",
        ),
    )


def stats(sides):
    if len(sides) != 2:
        return {}

    def num(x):
        try:
            return float(x)
        except (ValueError, TypeError):
            return None

    result = {}
    for i, side in enumerate(sides, 1):
        rows = []
        for name, pid, k, d, adr, kast, rating, assist in side:
            if not str(k).isdigit() or not str(d).isdigit():
                continue
            v = num(kast)
            rows.append(
                dict(
                    nick=name,
                    pid=pid,
                    rating=num(rating),
                    a=int(assist) if str(assist).isdigit() else None,
                    k=int(k),
                    d=int(d),
                    adr=num(adr),
                    kast=v / 100 if v is not None else None,
                )
            )
        if len(rows) != 5:
            return {}
        result["team" + str(i)] = rows
    return result


def full_series(x):
    """Only display provider aggregates after reconciling every player with every map."""
    if (
        x["status"] != "final"
        or not x["maps"]
        or None in x["series"]
        or len(x["maps"]) != sum(x["series"])
    ):
        return {}
    totals = stats(x.get("totals", []))
    maps = [stats(mp["players"]) for mp in x["maps"] if mp["status"] == "done"]
    if not totals or not all(maps) or len(maps) != len(x["maps"]):
        return {}
    for key, team in totals.items():
        ids = {p["pid"] for p in team}
        if len(ids) != 5 or not all(v.isdigit() for v in ids):
            return {}
        indices = [{p["pid"]: p for p in m[key]} for m in maps]
        if any(set(index) != ids for index in indices):
            return {}
        for p in team:
            for field in ("k", "d", "a"):
                values = [index[p["pid"]][field] for index in indices]
                if None in values or sum(values) != p[field]:
                    return {}
    return totals


class DualProvider(BaseScoreProvider):
    name = "dual"
    capabilities = frozenset(
        {
            "fixtures",
            "final_series",
            "winner",
            "map_scores",
            "live_rounds",
            "player_stats",
        }
    )

    def __init__(self, data_dir, timeout=10, poll_sec=60):
        self.root = Path(data_dir or ".") / "dual_feed"
        self.root.mkdir(parents=True, exist_ok=True)
        self.timeout = min(max(timeout, 3), 20)
        self.ttl = max(60, poll_sec)
        self.lock = threading.RLock()
        self.cache = OrderedDict()
        self.ledger = OrderedDict()
        self.rows = {}
        self.last_error = ""
        self.updated_ts = 0

    def ready(self):
        return True, LABEL + " · 免 Key"

    def _fetch(self, key, sources):
        stamp = time.monotonic()
        cached = self.cache.get(key)
        if cached and stamp - cached[0] < self.ttl:
            return cached[1]
        with ThreadPoolExecutor(2) as pool:
            rows = list(
                pool.map(lambda s: pull(self.root, s, key, self.timeout), sources)
            )
        self.cache[key] = (time.monotonic(), rows)
        self.cache.move_to_end(key)
        while len(self.cache) > 24:
            self.cache.popitem(last=False)
        return rows

    def list_schedule(self):
        with self.lock:
            rows = {}
            errors = []
            for r in self._fetch(now().date().isoformat(), ("schedule", "day")):
                five = r["source"] == "schedule"
                body = r.get("body")
                try:
                    items = (
                        body["matches"] if five else body["matchResponse"]["dtoList"]
                    )
                    if not isinstance(items, list):
                        raise TypeError
                except (KeyError, TypeError):
                    errors.append(
                        ("5EPlay" if five else "完美电竞")
                        + " "
                        + str(r.get("http") or r.get("error", "数据异常"))
                    )
                    continue
                for item in items:
                    try:
                        if five:
                            m = _fivee_row_to_match(item)
                            if not m or not re.fullmatch(r"csgo_mc_[0-9]+", m.match_id):
                                continue
                            m.match_id = "dual:" + m.match_id[8:]
                            m.source = "dual"
                            m.raw["origin"] = "5EPlay"
                        else:
                            m = wm_match(item)
                        if not m.team1 or not m.team2:
                            continue
                        m.detail = False
                        m.raw["mode"] = "schedule"
                        m.capabilities = self.capabilities
                        rows.setdefault(m.match_id, m)
                    except (AttributeError, KeyError, TypeError, ValueError):
                        continue
            self.last_error = " / ".join(errors)
            if len(errors) == 2 or (not rows and errors):
                raise ScoreProviderError(self.last_error)
            self.rows = rows
            self.updated_ts = time.time()
            return deepcopy(sorted(rows.values(), key=lambda m: m.start_ts or 0))

    def list_live(self):
        return [m for m in self.list_schedule() if m.status == "live"]

    def get_match(self, match_id):
        if not re.fullmatch("dual:[0-9]{1,12}", match_id):
            return None
        mid = match_id[5:]
        with self.lock:
            rows = self._fetch(mid, ("five", "wm") if len(mid) >= 7 else ("wm",))
            src, errors = parse(rows, mid)
            self.last_error = " / ".join(f"{k}: {v}" for k, v in errors.items())
            if not src:
                return None
            result = compare(mid, src, self.ledger)
            while len(self.ledger) > 100:
                self.ledger.popitem(last=False)
            mode = result["mode"]
            if mode == "identity_conflict":
                self.last_error = "双方赛事身份不一致"
                return None
            x = src.get("five") or src["wm"]
            a, b = x["teams"]
            m = deepcopy(self.rows.get(match_id)) or ExternalMatch("dual", match_id)
            m.team1, m.team2 = a, b
            if x.get("event"):
                m.event = x["event"]
            if x.get("logos"):
                m.raw["logo1"], m.raw["logo2"] = x["logos"]
            m.raw.update(
                stage=x.get("stage", ""),
                round_log={},
                totals=full_series(x)
                if x["status"] == "final" and None not in x["series"]
                else {},
                observed=rows[0].get("at", ""),
            )
            m.status = {"planned": "upcoming", "live": "live", "final": "completed"}[
                x["status"]
            ]
            m.best_of = x["bo"]
            m.start_ts = x["ts"]
            m.team1_score, m.team2_score = (
                x["series"] if m.status != "upcoming" else (None, None)
            )
            m.detail = True
            m.capabilities = self.capabilities
            m.observed_at = self.updated_ts = time.time()
            m.maps = []
            m.current_map = ""
            m.map_score1 = m.map_score2 = None
            m.raw.update(
                mode=mode,
                origin={
                    "dual": LABEL,
                    "hold": "5EPlay · 双源待核对",
                    "single-five": "5EPlay · 单源",
                    "single-wm": "完美电竞 · 单源",
                }[mode],
                players={},
                veto=[],
            )
            if mode == "hold":
                self.last_error = "双源暂未确认，暂停自动处理"
                m.stale = True
            if mode == "dual" and m.status == "completed":
                m.winner = a if m.team1_score > m.team2_score else b
            for mp in result["maps"]:
                name = _fivee_map_name(mp["name"])
                s, t = mp["score"]
                if mp["status"] == "unconfirmed":
                    continue
                m.maps.append(
                    dict(name=name, s1=s, s2=t, state=mp["status"], winner=None)
                )
                if mp["status"] == "live":
                    m.current_map, m.map_score1, m.map_score2 = name, s, t
                if mp.get("rounds"):
                    m.raw["round_log"][name.lower()] = mp["rounds"]
                data = stats(mp["players"])
                if data:
                    m.raw["players"][name.lower()] = data
            for key, action, side in result["bp"]:
                name = _fivee_map_name(key)
                m.raw["veto"].append(
                    dict(
                        map=name,
                        action="decider" if action == "left" else action,
                        side=side,
                    )
                )
                if (
                    m.status != "completed"
                    and action in ("pick", "left")
                    and not any(z["name"] == name for z in m.maps)
                ):
                    m.maps.append(
                        dict(name=name, s1=None, s2=None, state="pending", winner=None)
                    )
            return m
