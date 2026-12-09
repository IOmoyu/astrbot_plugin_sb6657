"""Detect finished maps / finished series on the followed match, once each."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from .storage_utils import atomic_write_json, safe_read_json  # type: ignore
except ImportError:
    from storage_utils import atomic_write_json, safe_read_json  # type: ignore

MAX_REMEMBERED = 30


@dataclass
class MapEvent:
    kind: str  # "map" | "final"
    match_id: str
    map_index: int
    map_no: int
    map_name: str
    map_score: tuple
    series: tuple
    next_map: str
    maps: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.match_id}:final" if self.kind == "final" else f"{self.match_id}:{self.map_index}:{self.map_name}"


def done_indices(maps: List[Dict[str, Any]], finished: bool) -> List[int]:
    """Indices of maps that are genuinely over (never emitting 0:0 live-flicker maps)."""
    out: List[int] = []
    for i, mp in enumerate(maps):
        state = mp.get("state")
        if state == "done":
            out.append(i)
            continue
        if state == "live":
            has_score = (mp.get("s1") or 0) + (mp.get("s2") or 0) > 0
            if not has_score:
                continue
            later_started = any(later.get("state") in ("done", "live") for later in maps[i + 1 :])
            if later_started or finished:
                out.append(i)
    return out


def series_from_maps(maps: List[Dict[str, Any]], indices: List[int]) -> tuple:
    w1 = w2 = 0
    for i in indices:
        a, b = maps[i].get("s1"), maps[i].get("s2")
        if a is not None and b is not None:
            w1 += int(a > b)
            w2 += int(b > a)
    return w1, w2


def next_map_name(maps: List[Dict[str, Any]], after_index: int) -> str:
    for mp in maps[after_index + 1 :]:
        if mp.get("state") in ("pending", "live") and mp.get("name"):
            return str(mp["name"])
    return ""


class MapEndTracker:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else None
        obj = safe_read_json(self.path, default=None) if self.path else None
        self.state: Dict[str, Dict[str, Any]] = (
            obj["matches"] if isinstance(obj, dict) and isinstance(obj.get("matches"), dict) else {}
        )

    def _save(self) -> None:
        if not self.path:
            return
        try:
            if len(self.state) > MAX_REMEMBERED:
                self.state = dict(sorted(self.state.items(), key=lambda kv: kv[1].get("ts", 0))[-MAX_REMEMBERED:])
            atomic_write_json(self.path, {"matches": self.state}, indent=None)  # type: ignore[arg-type]
        except Exception:
            pass

    @staticmethod
    def _seen_indices(seen_list: List[str]) -> set[int]:
        """Extract canonical map indices so late map-name fill-ins never cause duplicates."""
        out: set[int] = set()
        for k in seen_list or ():
            head = str(k).split(":", 1)[0]
            if head.isdigit():
                out.add(int(head))
        return out

    def evaluate(self, m: Any, *, finished: bool) -> Optional[MapEvent]:
        mid = str(getattr(m, "match_id", "") or "")
        maps = [dict(x) for x in (getattr(m, "maps", None) or [])]
        rec = self.state.get(mid)
        if not mid:
            return None
        if not maps and not (rec and rec.get("last_maps")):
            # Series-level results without map details (e.g. PandaScore free tier or
            # Liquipedia before/without wikitext detail). Establish a live baseline,
            # then emit the final series event once without inventing a map.
            if rec is None:
                self.state[mid] = {"seen": [], "final": bool(finished), "ts": time.time(), "last_maps": []}
                self._save()
                return None
            if finished and not rec.get("final"):
                rec.update(final=True, ts=time.time())
                self._save()
                return MapEvent("final", mid, -1, 0, "", (None, None),
                                (getattr(m, "team1_score", None), getattr(m, "team2_score", None)), "", [])
            return None
        if not maps:
            if not (finished and rec and not rec.get("final") and rec.get("last_maps")):
                return None
            maps = [dict(x) for x in rec["last_maps"]]
        done = done_indices(maps, finished)
        if rec is None:
            self.state[mid] = {
                "seen": [self._mkey(maps, i) for i in done],
                "final": bool(finished), "ts": time.time(), "last_maps": maps,
            }
            self._save()
            return None
        seen_raw = set(rec.get("seen") or [])
        seen_idx = self._seen_indices(list(seen_raw))
        new = [i for i in done if i not in seen_idx]
        series = (getattr(m, "team1_score", None), getattr(m, "team2_score", None))
        ev: Optional[MapEvent] = None
        if finished and not rec.get("final"):
            idx = done[-1] if done else len(maps) - 1
            if series[0] is None or series[1] is None:
                series = series_from_maps(maps, done)
            ev = self._event("final", mid, maps, idx, series)
            rec["final"] = True
        elif new and not finished:
            idx = new[-1]
            ev = self._event("map", mid, maps, idx, series_from_maps(maps, [i for i in done if i <= idx]))
        if new:
            seen_raw.update(self._mkey(maps, i) for i in new)
            rec["seen"] = sorted(seen_raw)
        if getattr(m, "maps", None):
            rec["last_maps"] = maps
        if ev is not None or new or getattr(m, "maps", None):
            rec["ts"] = time.time()
            self._save()
        return ev

    @staticmethod
    def _mkey(maps: List[Dict[str, Any]], i: int) -> str:
        return f"{i}:{maps[i].get('name', '')}"

    @staticmethod
    def _event(kind: str, mid: str, maps: List[Dict[str, Any]], idx: int, series: tuple) -> MapEvent:
        if kind == "final":
            for x in maps:
                if x.get("state") == "live" and (x.get("s1") or 0) + (x.get("s2") or 0) > 0:
                    x["state"] = "done"
        mp = maps[idx]
        return MapEvent(
            kind=kind, match_id=mid, map_index=idx, map_no=idx + 1,
            map_name=str(mp.get("name") or ""), map_score=(mp.get("s1"), mp.get("s2")),
            series=series, next_map="" if kind == "final" else next_map_name(maps, idx), maps=maps,
        )
