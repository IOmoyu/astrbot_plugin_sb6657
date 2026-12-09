"""Thread-safe content-hash TTL/LRU image render cache."""
from __future__ import annotations
import hashlib, json, threading, time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
def _has_typed_keys(obj: Any) -> bool:
    if isinstance(obj, dict):
        return any(not isinstance(key, str) for key in obj) or any(
            _has_typed_keys(value) for value in obj.values()
        )
    if isinstance(obj, (list, tuple)):
        return any(_has_typed_keys(value) for value in obj)
    return False


def _canon(obj: Any) -> Any:
    """Canonical form for the original, all-string-key JSON payloads."""
    if isinstance(obj, dict):
        return {key: _canon(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_canon(x) for x in obj]
    return obj


def _typed_canon(obj: Any) -> Any:
    """Tag mixed-key data so integer 1 cannot overwrite string '1'."""
    if isinstance(obj, dict):
        entries = [[_typed_canon(key), _typed_canon(value)] for key, value in obj.items()]
        entries.sort(key=lambda entry: json.dumps(entry[0], ensure_ascii=False, sort_keys=True))
        return ["dict", entries]
    if isinstance(obj, (list, tuple)):
        return ["tuple" if isinstance(obj, tuple) else "list", [_typed_canon(value) for value in obj]]
    if isinstance(obj, frozenset):
        values = [_typed_canon(value) for value in obj]
        values.sort(key=lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True))
        return ["frozenset", values]
    if obj is None:
        return ["none"]
    if isinstance(obj, bool):
        return ["bool", obj]
    if isinstance(obj, str):
        return ["str", obj]
    if isinstance(obj, int):
        return ["int", str(obj)]
    if isinstance(obj, float):
        return ["float", repr(obj)]
    if isinstance(obj, bytes):
        return ["bytes", obj.hex()]
    cls = type(obj)
    return [f"{cls.__module__}.{cls.__qualname__}", str(obj)]


class CardRenderCache:
    """Caches rendered PNG paths keyed by SHA-256 fingerprint of render inputs."""
    def __init__(self, *, max_items: int = 48, ttl_sec: float = 25.0, clock=time.time) -> None:
        self.max_items = max(8, int(max_items)); self.ttl_sec = max(1.0, float(ttl_sec)); self._clock = clock
        self._store: "OrderedDict[str, Tuple[float, Path, str]]" = OrderedDict(); self._lock = threading.Lock(); self.hits = self.misses = 0
    @staticmethod
    def fingerprint(kind: str, payload: Any) -> str:
        if _has_typed_keys(payload):
            # A separate envelope also prevents user-provided string keys from
            # impersonating the internal type tags. Ordinary payloads retain
            # their previous fingerprints for compatibility.
            canonical = {"k": kind, "p": _typed_canon(payload), "key_schema": "typed-v1"}
        else:
            canonical = {"k": kind, "p": _canon(payload)}
        raw = json.dumps(canonical, ensure_ascii=False, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    def get(self, key: str) -> Optional[Tuple[Path, str]]:
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self.misses += 1
                return None
            ts, path, text = entry
            if (float(self._clock()) - ts) > self.ttl_sec or not path.is_file():
                self._store.pop(key, None); self.misses += 1
                return None
            self._store.move_to_end(key); self.hits += 1
            return path, text
    def put(self, key: str, path: Path, text: str = "") -> None:
        with self._lock:
            self._store[key] = (float(self._clock()), Path(path), text); self._store.move_to_end(key)
            while len(self._store) > self.max_items:
                self._store.popitem(last=False)
    def clear(self) -> None:
        with self._lock:
            self._store.clear()
    def stats(self) -> Dict[str, Any]:
        with self._lock:
            tot = self.hits + self.misses
            return {"entries": len(self._store), "hits": self.hits, "misses": self.misses,
                    "hit_rate_pct": round(self.hits * 100.0 / tot, 1) if tot else 0.0}
