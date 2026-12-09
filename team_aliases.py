"""Team aliases: short names and Chinese nicknames -> one canonical team (O(1) cached)."""
from __future__ import annotations
import difflib, json, re, time, unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple
TABLE_PATH = Path(__file__).resolve().parent / "team_aliases.json"; USER_PATH: Optional[Path] = None; _KEY_STRIP_RE = re.compile(r"[\s.'’\-_·]+")
def key_of(text: str) -> str:
    return _KEY_STRIP_RE.sub("", unicodedata.normalize("NFKC", text or "").strip().lower())
def _has_cjk(text: str) -> bool:
    return any("\u2e80" <= ch <= "\u9fff" for ch in (text or ""))
def _read(path: Optional[Path]) -> Dict[str, List[str]]:
    if not path:
        return {}
    try:
        obj = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}
    teams = obj.get("teams") if isinstance(obj, dict) else None
    if not isinstance(teams, dict):
        return {}
    return {c: [str(n) for n in ns if isinstance(n, str) and n.strip()]
            for c, ns in teams.items() if isinstance(c, str) and isinstance(ns, list)}
class AliasIndex:
    def __init__(self, teams: Dict[str, List[str]]) -> None:
        self.teams = teams; self._by_key: Dict[str, str] = {}
        for canon, names in teams.items():
            for name in (canon, *names):
                k = key_of(name)
                if k and k not in self._by_key:
                    self._by_key[k] = canon
        self._cjk_keys: Tuple[Tuple[str, str], ...] = tuple(
            (a, c) for a, c in self._by_key.items() if _has_cjk(a) and len(a) >= 2
        )
        self._ascii_keys: List[str] = [a for a in self._by_key if not _has_cjk(a)]; self._resolve_cached = lru_cache(maxsize=2048)(self._resolve_uncached)
    def aliases_of(self, canon: str) -> List[str]:
        return [canon, *self.teams.get(canon, [])]
    def cjk_aliases_of(self, canon: str) -> List[str]:
        return [a for a in self.aliases_of(canon) if _has_cjk(a)]
    def exact(self, text: str) -> Optional[str]:
        return self._by_key.get(key_of(text))
    def _resolve_uncached(self, text: str) -> Optional[str]:
        k = key_of(text)
        if not k:
            return None
        hit = self._by_key.get(k)
        if hit:
            return hit
        if _has_cjk(k):
            lk = len(k); found = {c for a, c in self._cjk_keys if 0 < lk - len(a) <= 2 and a in k}
            return next(iter(found)) if len(found) == 1 else None
        if len(k) < 4:
            return None
        close = difflib.get_close_matches(k, self._ascii_keys, n=3, cutoff=0.82); teams = {self._by_key[c] for c in close}
        return next(iter(teams)) if len(teams) == 1 else None
    def resolve(self, text: str) -> Optional[str]:
        return self._resolve_cached(str(text or ""))
_cache_state: Dict[str, object] = {"user_path": None, "stamp": "", "checked_at": 0.0, "idx": None}
def _stat_stamp(user_path: Optional[Path]) -> str:
    parts = []
    for p in (TABLE_PATH, user_path):
        try:
            parts.append(f"{p}:{Path(p).stat().st_mtime_ns}" if p else "")
        except Exception:
            parts.append("")
    return "|".join(parts)
def load_index(user_path: Optional[Path] = None) -> AliasIndex:
    now = time.monotonic(); idx = _cache_state["idx"]
    if idx is not None and _cache_state["user_path"] == user_path and (now - float(_cache_state["checked_at"])) < 1.0:
        return idx  # type: ignore[return-value]
    stamp = _stat_stamp(user_path)
    if idx is not None and _cache_state["user_path"] == user_path and _cache_state["stamp"] == stamp:
        _cache_state["checked_at"] = now
        return idx  # type: ignore[return-value]
    teams = _read(TABLE_PATH)
    for canon, names in _read(user_path).items():
        teams[canon] = list(dict.fromkeys([*teams.get(canon, []), *names]))
    idx = AliasIndex(teams); _cache_state.update(user_path=user_path, stamp=stamp, checked_at=now, idx=idx)
    return idx
def default_index() -> AliasIndex:
    return load_index(USER_PATH)
def resolve_alias(text: str) -> Optional[str]:
    return default_index().resolve(text)
canonical_team = resolve_alias
def aliases_for(team_name: str) -> List[str]:
    idx = default_index(); canon = idx.resolve(team_name)
    return idx.aliases_of(canon) if canon else []
def cjk_aliases_for(team_name: str) -> List[str]:
    idx = default_index(); canon = idx.resolve(team_name)
    return idx.cjk_aliases_of(canon) if canon else []
def load_user_aliases(user_path: Optional[Path] = None) -> Dict[str, List[str]]:
    return _read(user_path or USER_PATH)
def _write_user_aliases(teams: Dict[str, List[str]], user_path: Optional[Path] = None) -> None:
    target = user_path or USER_PATH
    if not target:
        raise RuntimeError("用户别名表路径尚未初始化")
    try:
        from .storage_utils import atomic_write_json  # type: ignore
    except ImportError:
        from storage_utils import atomic_write_json  # type: ignore
    atomic_write_json(Path(target), {"teams": {k: list(dict.fromkeys(v)) for k, v in teams.items() if k and v}}); _cache_state["idx"] = None
def add_user_alias(team_name: str, alias: str, *, user_path: Optional[Path] = None) -> Tuple[str, str]:
    rt, ra = (team_name or "").strip(), (alias or "").strip()
    if not rt or not ra:
        raise ValueError("用法：6657 加外号 <战队名> <外号>")
    canon = load_index(user_path or USER_PATH).resolve(rt) or rt; ut = load_user_aliases(user_path); lst = list(ut.get(canon, []))
    if key_of(ra) not in {key_of(x) for x in lst}:
        lst.append(ra); ut[canon] = lst; _write_user_aliases(ut, user_path)
    return canon, ra
def remove_user_alias(team_name: str, alias: str, *, user_path: Optional[Path] = None) -> bool:
    rt, ra = (team_name or "").strip(), (alias or "").strip(); ut, ka, kt = load_user_aliases(user_path), key_of(ra), key_of(rt); changed = False
    for canon in list(ut):
        if key_of(canon) == kt or canon == rt:
            new = [x for x in ut[canon] if key_of(x) != ka]
            if len(new) != len(ut[canon]):
                changed = True
                if new:
                    ut[canon] = new
                else:
                    ut.pop(canon, None)
    if changed:
        _write_user_aliases(ut, user_path)
    return changed
