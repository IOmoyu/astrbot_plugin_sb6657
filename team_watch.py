"""Per-group favorite CS2 team subscription store with match-start alert dedupe."""
from __future__ import annotations
import time
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple
try:
    from .storage_utils import atomic_write_json, safe_read_json  # type: ignore
    from .team_aliases import canonical_team  # type: ignore
except ImportError:
    from storage_utils import atomic_write_json, safe_read_json  # type: ignore
    from team_aliases import canonical_team  # type: ignore
@lru_cache(maxsize=2048)
def _norm(name: str) -> str:
    """Match Unicode team names without collapsing them to the empty string."""
    return "".join(
        ch for ch in (name or "").strip().casefold()
        if ch.isalnum() or "\u4e00" <= ch <= "\u9fff"
    )


class TeamWatchStore:
    def __init__(self, path: Optional[Path] = None, *, clock=time.time) -> None:
        self._path = Path(path) if path is not None else None; self._clock = clock; self._groups: Dict[str, List[str]] = {}
        self._notified: Dict[str, float] = {}; raw = safe_read_json(self._path, default=None) if self._path else None
        if isinstance(raw, dict):
            if isinstance(raw.get("groups"), dict):
                self._groups = {str(k): [str(x) for x in v] for k, v in raw["groups"].items() if isinstance(v, list)}
            if isinstance(raw.get("notified"), dict):
                self._notified = {str(k): float(v) for k, v in raw["notified"].items() if isinstance(v, (int, float))}
    def _save(self, *, now: Optional[float] = None) -> None:
        if self._path is None:
            return
        ts = float(self._clock()) if now is None else float(now); cutoff = ts - 48 * 3600
        self._notified = {k: v for k, v in self._notified.items() if v >= cutoff}
        atomic_write_json(self._path, {"groups": self._groups, "notified": self._notified})
    def resolve_team(self, raw_name: str) -> str:
        s = (raw_name or "").strip()
        return (canonical_team(s) or s) if s else ""
    def add_team(self, group_id: str, raw_name: str) -> Tuple[bool, str]:
        gid, team = str(group_id or "").strip(), self.resolve_team(raw_name)
        if not gid or not team:
            return False, "用法：6657 关注队伍 <队名>（如 6657 关注队伍 小蜜蜂）"
        tn = _norm(team)
        if not tn:
            return False, "队名至少需要包含一个字母或数字。"
        lst = self._groups.get(gid) or []
        if any(_norm(t) == tn for t in lst):
            return False, f"本群已经关注了【{team}】。"
        if len(lst) >= 12:
            return False, "每个群最多关注 12 支队伍，请先取消不常看的队伍。"
        lst.append(team)
        self._groups[gid] = lst
        self._save()
        return True, f"⭐ 本群已关注【{team}】！开赛时将自动提醒（当前关注 {len(lst)} 支）。"
    def remove_team(self, group_id: str, raw_name: str) -> Tuple[bool, str]:
        gid, team = str(group_id or "").strip(), self.resolve_team(raw_name)
        if not gid or not team:
            return False, "用法：6657 取消关注 <队名>"
        lst = self._groups.get(gid) or []
        tn = _norm(team)
        if not tn:
            return False, f"本群未关注【{team}】。"
        new_lst = [t for t in lst if _norm(t) != tn]
        if len(new_lst) == len(lst):
            return False, f"本群未关注【{team}】。"
        if new_lst:
            self._groups[gid] = new_lst
        else:
            self._groups.pop(gid, None)
        self._save()
        return True, f"已取消关注【{team}】。"
    def list_teams(self, group_id: str) -> List[str]:
        return list(self._groups.get(str(group_id or "").strip()) or [])
    def all_groups(self) -> Dict[str, List[str]]:
        return {k: list(v) for k, v in self._groups.items() if v}
    def matching_groups_for_match(self, match_id: str, team_a: str, team_b: str) -> List[Tuple[str, List[str]]]:
        mid = str(match_id or "").strip()
        if not mid:
            return []
        targets = {x for x in (_norm(self.resolve_team(team_a)), _norm(self.resolve_team(team_b))) if x}
        if not targets:
            return []
        out: List[Tuple[str, List[str]]] = []
        for gid, teams in self._groups.items():
            if f"{gid}|{mid}" in self._notified:
                continue
            hits = [t for t in teams if _norm(t) in targets]
            if hits:
                out.append((gid, hits))
        return out
    def mark_notified(self, group_id: str, match_id: str, *, now: Optional[float] = None) -> None:
        ts = float(self._clock()) if now is None else float(now); self._notified[f"{str(group_id).strip()}|{str(match_id).strip()}"] = ts
        self._save(now=ts)
