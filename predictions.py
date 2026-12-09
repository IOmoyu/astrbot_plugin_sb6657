"""Per-group CS2 Match Prediction engine with 5-minute timed window & prefix-free silent tally."""
from __future__ import annotations
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
try:
    from .storage_utils import atomic_write_json, safe_read_json  # type: ignore
    from .team_aliases import canonical_team  # type: ignore
except ImportError:
    from storage_utils import atomic_write_json, safe_read_json  # type: ignore
    from team_aliases import canonical_team  # type: ignore
DEFAULT_WINDOW_SEC = 300.0


@lru_cache(maxsize=2048)
def _norm(name: str) -> str:
    """Preserve the Unicode letters/digits supported before v3.0.0."""
    return "".join(
        ch for ch in (name or "").strip().casefold()
        if ch.isalnum() or "\u4e00" <= ch <= "\u9fff"
    )


def _match_side(pick: str, team_a: str, team_b: str, *, strict: bool = False) -> Optional[str]:
    raw = (pick or "").strip()
    if not raw or len(raw) > 28:
        return None
    low = raw.casefold()
    if low == "1" or (not strict and low in ("a", "左", "主", "主队")):
        return team_a
    if low == "2" or (not strict and low in ("b", "右", "客", "客队")):
        return team_b
    ca, cb = _norm(canonical_team(team_a) or team_a), _norm(canonical_team(team_b) or team_b)
    cp, na, nb, np_ = _norm(canonical_team(raw) or raw), _norm(team_a), _norm(team_b), _norm(raw)
    if cp and (cp == ca or np_ == na):
        return team_a
    if cp and (cp == cb or np_ == nb):
        return team_b
    if strict:
        return None
    hit_a = bool(np_ and len(np_) >= 2 and (np_ in na or np_ in ca)); hit_b = bool(np_ and len(np_) >= 2 and (np_ in nb or np_ in cb))
    return team_a if (hit_a and not hit_b) else (team_b if (hit_b and not hit_a) else None)
class MatchPredictionStore:
    def __init__(self, path: Optional[Path] = None, *, clock=time.time) -> None:
        self._path = Path(path) if path is not None else None; self._clock = clock; self._matches: Dict[str, Dict[str, Any]] = {}
        self._stats: Dict[str, Dict[str, Dict[str, Any]]] = {}; self._active_mid: Optional[str] = None
        raw = safe_read_json(self._path, default=None) if self._path else None
        if isinstance(raw, dict):
            if isinstance(raw.get("matches"), dict):
                self._matches = raw["matches"]
            if isinstance(raw.get("stats"), dict):
                self._stats = raw["stats"]
    def _ts(self, now: Optional[float] = None) -> float:
        return float(self._clock()) if now is None else float(now)
    def _save(self) -> None:
        if self._path is None:
            return
        if len(self._matches) > 30:
            self._matches = dict(sorted(self._matches.items(), key=lambda kv: float(kv[1].get("updated_at") or 0.0), reverse=True)[:30])
        atomic_write_json(self._path, {"matches": self._matches, "stats": self._stats})
    def open_window(self, *, match_id: str, team_a: str, team_b: str, event: str = "",
                    duration_sec: float = DEFAULT_WINDOW_SEC, now: Optional[float] = None) -> Tuple[bool, Dict[str, Any]]:
        mid = str(match_id or "").strip()
        if not mid:
            return False, {}
        existing = self._matches.get(mid)
        # INV-03: Never reopen a settled, closed, or already-opened match window.
        if existing and (existing.get("window_opened") or existing.get("settled") or existing.get("closed")):
            return False, existing
        ts = self._ts(now); rec = existing or {"team_a": team_a, "team_b": team_b, "event": event, "settled": False, "winner": "", "groups": {}}
        rec.update(team_a=team_a, team_b=team_b, event=event, window_opened=True,
                   opened_at=ts, closes_at=ts + max(30.0, float(duration_sec)), closed=False, updated_at=ts)
        self._matches[mid] = rec; self._active_mid = mid; self._save()
        return True, rec
    def is_window_open(self, match_id: str, *, now: Optional[float] = None) -> bool:
        m = self._matches.get(str(match_id or "").strip())
        if not m or m.get("settled") or m.get("closed"):
            return False
        ca = float(m.get("closes_at") or 0.0)
        return True if ca <= 0 else self._ts(now) < ca
    def active_open_match(self, *, now: Optional[float] = None) -> Optional[Tuple[str, Dict[str, Any]]]:
        ts = self._ts(now)
        if self._active_mid:
            m = self._matches.get(self._active_mid)
            if m and m.get("window_opened") and not m.get("closed") and not m.get("settled") and ts < float(m.get("closes_at") or 0.0):
                return self._active_mid, m
        best: Optional[Tuple[str, Dict[str, Any]]] = None
        for mid, m in self._matches.items():
            if m.get("window_opened") and not m.get("closed") and not m.get("settled") and ts < float(m.get("closes_at") or 0.0):
                if best is None or float(m.get("opened_at") or 0.0) > float(best[1].get("opened_at") or 0.0):
                    best = (mid, m)
        self._active_mid = best[0] if best else None
        return best
    def open_but_expired(self, now: Optional[float] = None) -> List[Tuple[str, Dict[str, Any]]]:
        ts = self._ts(now)
        return [(str(mid), m) for mid, m in self._matches.items()
                if isinstance(m, dict) and m.get("window_opened") and not m.get("closed") and not m.get("settled")
                and 0 < float(m.get("closes_at") or 0.0) <= ts]
    def pending_windows(self, now: Optional[float] = None) -> List[Tuple[str, Dict[str, Any]]]:
        ts = self._ts(now)
        return [(str(mid), m) for mid, m in self._matches.items()
                if isinstance(m, dict) and m.get("window_opened") and not m.get("closed") and not m.get("settled")
                and float(m.get("closes_at") or 0.0) > ts]
    def last_closed_match(self, *, now: Optional[float] = None, within_sec: int = 1800) -> Optional[Tuple[str, Dict[str, Any]]]:
        ts = self._ts(now); best: Optional[Tuple[str, Dict[str, Any]]] = None
        for mid, m in self._matches.items():
            if not isinstance(m, dict) or not m.get("window_opened"):
                continue
            ca = float(m.get("closes_at") or 0.0)
            if not (bool(m.get("closed")) or (ca > 0 and ts >= ca)):
                continue
            ref = max(float(m.get("updated_at") or 0.0), ca)
            if ref > 0 and ts - ref <= float(within_sec):
                if best is None or float(m.get("opened_at") or 0.0) > float(best[1].get("opened_at") or 0.0):
                    best = (str(mid), m)
        return best
    def close_window(self, match_id: str, *, now: Optional[float] = None) -> Dict[str, Dict[str, Any]]:
        mid = str(match_id or "").strip(); m = self._matches.get(mid)
        if not m or m.get("closed"):
            return {}
        m["closed"], m["updated_at"] = True, self._ts(now)
        if self._active_mid == mid:
            self._active_mid = None
        self._save()
        return {gid: s for gid in list((m.get("groups") or ())) if (s := self.match_summary(gid, mid))["total"] > 0}
    def try_prefix_free_bet(self, *, group_id: str, user_id: str, user_name: str, raw_text: str,
                            now: Optional[float] = None) -> Optional[Tuple[str, str]]:
        # Fast-path reject long or empty chat messages before touching alias index
        raw = (raw_text or "").strip()
        if not raw or len(raw) > 28:
            return None
        active = self.active_open_match(now=now)
        if not active:
            return None
        mid, m = active; chosen = _match_side(raw, str(m.get("team_a") or ""), str(m.get("team_b") or ""), strict=True)
        if not chosen:
            return None
        gid, uid = str(group_id or "").strip(), str(user_id or "").strip()
        if not gid or not uid:
            return None
        ts = self._ts(now); gmap = m.setdefault("groups", {}).setdefault(gid, {}); prev = gmap.get(uid)
        if prev and prev.get("pick") == chosen and prev.get("name") == (user_name or uid)[:24]:
            return mid, chosen
        gmap[uid] = {"name": (user_name or uid)[:24], "pick": chosen, "ts": ts}; m["updated_at"] = ts; self._save()
        return mid, chosen
    def place_bet(self, *, group_id: str, user_id: str, user_name: str, match_id: str,
                  team_a: str, team_b: str, pick_text: str, event: str = "",
                  now: Optional[float] = None) -> Tuple[bool, str]:
        gid, uid, mid = str(group_id or "").strip(), str(user_id or "").strip(), str(match_id or "").strip()
        if not gid or not uid or not mid:
            return False, "缺少群或比赛信息，无法参与竞猜。"
        chosen = _match_side(pick_text, team_a, team_b, strict=False)
        if not chosen:
            return False, f"未识别队名「{pick_text}」，请选：{team_a} 或 {team_b}（支持别名或 1/2）。"
        m, ts = self._matches.get(mid), self._ts(now)
        if m and m.get("settled"):
            return False, f"本场 {team_a} vs {team_b} 已结算，无法修改预测。"
        if m and (m.get("closed") or (0 < float(m.get("closes_at") or 0.0) <= ts)):
            return False, f"本场 {team_a} vs {team_b} 竞猜已封盘，下场开赛后再上车。"
        if m is None:
            m = self._matches[mid] = {"team_a": team_a, "team_b": team_b, "event": event,
                                      "settled": False, "winner": "", "closed": False, "updated_at": ts, "groups": {}}
        m["updated_at"] = ts; gmap = m.setdefault("groups", {}).setdefault(gid, {}); prev = gmap.get(uid)
        gmap[uid] = {"name": (user_name or uid)[:24], "pick": chosen, "ts": ts}; self._save(); s = self.match_summary(gid, mid, now=ts)
        ratio = f"{team_a} {s['pct_a']}% ({s['count_a']}人) vs {team_b} {s['pct_b']}% ({s['count_b']}人)"
        return True, f"{user_name or uid} {'改押' if prev else '已记'}【{chosen}】\n本群比例：{ratio}"
    def match_summary(self, group_id: str, match_id: str, *, now: Optional[float] = None) -> Dict[str, Any]:
        gid, m = str(group_id or "").strip(), self._matches.get(str(match_id or "").strip())
        if not m:
            return {"count_a": 0, "count_b": 0, "total": 0, "pct_a": 0, "pct_b": 0, "team_a": "", "team_b": "", "settled": False, "closed": False}
        ta, tb = m.get("team_a", ""), m.get("team_b", ""); gmap = (m.get("groups") or {}).get(gid) or {}
        # INV-04: Mutually exclusive bucket assignment prevents double-counting when team_a == team_b.
        ca = cb = 0
        for v in gmap.values():
            p = v.get("pick")
            if p == ta:
                ca += 1
            elif p == tb:
                cb += 1
        tot = ca + cb; pa = int(round(ca * 100 / tot)) if tot else 0; closes_at = float(m.get("closes_at") or 0.0)
        return {
            "team_a": ta, "team_b": tb, "event": m.get("event", ""),
            "count_a": ca, "count_b": cb, "total": tot, "pct_a": pa, "pct_b": (100 - pa) if tot else 0,
            "settled": bool(m.get("settled")),
            "closed": bool(m.get("closed")) or (closes_at > 0 and self._ts(now) >= closes_at),
            "winner": m.get("winner", ""),
        }
    def settle_match(self, match_id: str, winner_team: str, *, now: Optional[float] = None) -> Dict[str, str]:
        mid = str(match_id or "").strip(); m = self._matches.get(mid)
        if not m or m.get("settled"):
            return {}
        ta, tb = m.get("team_a", ""), m.get("team_b", ""); winner = _match_side(winner_team, ta, tb, strict=False)
        if not winner:
            return {}
        ts = self._ts(now); m.update(settled=True, closed=True, winner=winner, updated_at=ts)
        if self._active_mid == mid:
            self._active_mid = None
        announcements: Dict[str, str] = {}
        for gid, gmap in (m.get("groups") or {}).items():
            if not gmap:
                continue
            gstats = self._stats.setdefault(gid, {}); winners, misses = [], []
            for uid, entry in gmap.items():
                name = str(entry.get("name") or uid)
                st = gstats.setdefault(uid, {"name": name, "wins": 0, "losses": 0, "streak": 0, "worst_streak": 0, "last_ts": ts})
                st["name"], st["last_ts"] = name, ts
                if entry.get("pick") == winner:
                    st["wins"] = int(st.get("wins", 0)) + 1; st["streak"] = max(1, int(st.get("streak", 0)) + 1) if int(st.get("streak", 0)) >= 0 else 1
                    winners.append(name)
                else:
                    st["losses"] = int(st.get("losses", 0)) + 1
                    st["streak"] = min(-1, int(st.get("streak", 0)) - 1) if int(st.get("streak", 0)) <= 0 else -1
                    st["worst_streak"] = max(int(st.get("worst_streak", 0)), abs(st["streak"])); misses.append(name)
            lines = [f"竞猜结算：{ta} vs {tb} → {winner} 胜"]
            if winners:
                lines.append(f"命中（{len(winners)}人）：" + "、".join(winners[:8]) + (" 等" if len(winners) > 8 else ""))
            if misses:
                lines.append(f"未中（{len(misses)}人）：" + "、".join(misses[:8]) + (" 等" if len(misses) > 8 else ""))
            announcements[gid] = "\n".join(lines)
        self._save()
        return announcements
    def leaderboard(self, group_id: str, *, limit: int = 5) -> Dict[str, List[Dict[str, Any]]]:
        rows = []
        for uid, st in (self._stats.get(str(group_id or "").strip()) or {}).items():
            w, l = int(st.get("wins", 0)), int(st.get("losses", 0))
            if w + l == 0:
                continue
            rows.append({"user_id": uid, "name": str(st.get("name") or uid), "wins": w, "losses": l,
                         "total": w + l, "win_rate": round(w * 100.0 / (w + l), 1),
                         "streak": int(st.get("streak", 0)), "worst_streak": int(st.get("worst_streak", 0))})
        return {
            "prophets": sorted(rows, key=lambda r: (-r["wins"], -r["win_rate"], r["losses"]))[:limit],
            "jinxes": sorted(rows, key=lambda r: (-r["losses"], r["win_rate"], -r["worst_streak"]))[:limit],
        }
    def format_leaderboard(self, group_id: str) -> str:
        lb = self.leaderboard(group_id, limit=5)
        if not lb["prophets"] and not lb["jinxes"]:
            return "本群还没有已结算的竞猜记录。高频模式下开赛会自动发竞猜消息，直接回复 1 / 2 或队名即可参与。"
        lines = ["本群竞猜榜"]
        if lb["prophets"]:
            lines.append("命中榜 Top 5：")
            lines.extend(f"  {i}. {r['name']} — {r['wins']}胜{r['losses']}负（{r['win_rate']}%）" for i, r in enumerate(lb["prophets"], 1))
        if lb["jinxes"]:
            lines.append("反向榜 Top 5：")
            lines.extend(f"  {i}. {r['name']} — 未中 {r['losses']} 次（{r['win_rate']}%{' · 连黑' + str(r['worst_streak']) if r['worst_streak'] >= 2 else ''}）"
                         for i, r in enumerate(lb["jinxes"], 1))
        return "\n".join(lines)
    def overview_snapshot(self) -> Dict[str, Any]:
        active = [
            {"match_id": mid, "team_a": m.get("team_a", ""), "team_b": m.get("team_b", ""),
             "event": m.get("event", ""), "closed": bool(m.get("closed")), "settled": bool(m.get("settled")),
             "winner": m.get("winner", ""), "total_bets": sum(len(g) for g in (m.get("groups") or {}).values())}
            for mid, m in sorted(self._matches.items(), key=lambda kv: float(kv[1].get("updated_at") or 0.0), reverse=True)[:10]
        ]
        return {"recent_matches": active, "groups_count": len(self._stats)}
