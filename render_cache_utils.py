"""Bounded PNG-byte caching without retaining caller-owned output paths.

The renderer still controls all visual output and text fallback. Cached bytes are
copied atomically to every requested destination; an existing file is never taken
as proof that it contains the right image.
"""

from __future__ import annotations

import copy
import dataclasses
import functools
import hashlib
import inspect
import json
import os
import tempfile
import threading
import time
from collections import OrderedDict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Optional


def file_stamp(path: Any) -> tuple:
    """Track missing files, replacements, and edits of caller-selected assets."""
    p = Path(path).expanduser()
    try:
        stat = p.stat()
        return (str(p), stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)
    except OSError:
        return (str(p), None)


def _canonical(value: Any) -> Any:
    """Preserve key types and reject unsupported mutable/custom objects."""
    if value is None:
        return ["none"]
    if isinstance(value, bool):
        return ["bool", value]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        return ["float", value.hex()]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, Path):
        return ["path", file_stamp(value)]
    if isinstance(value, datetime):
        return ["datetime", value.isoformat(), value.fold]
    if isinstance(value, date):
        return ["date", value.isoformat()]
    if isinstance(value, bytes):
        return ["bytes", hashlib.sha256(value).hexdigest()]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return ["dataclass", type(value).__module__, type(value).__qualname__,
                [[f.name, _canonical(getattr(value, f.name))] for f in dataclasses.fields(value)]]
    if isinstance(value, dict):
        pairs = [[_canonical(k), _canonical(v)] for k, v in value.items()]
        pairs.sort(key=lambda item: json.dumps(item[0], ensure_ascii=False))
        return ["dict", pairs]
    if isinstance(value, (tuple, list)):
        return [type(value).__name__, [_canonical(x) for x in value]]
    raise TypeError(f"Unsupported render cache input: {type(value).__name__}")


def _asset_stamps(value: Any, name: str = "") -> Any:
    """Also observe string paths nested in summaries (for example logo_a)."""
    if isinstance(value, Path):
        return file_stamp(value)
    if isinstance(value, str) and value and (name.endswith("_path") or "logo" in name):
        return file_stamp(value)
    if isinstance(value, dict):
        return [[str(k), _asset_stamps(v, str(k))] for k, v in value.items()]
    if isinstance(value, (list, tuple)):
        return [_asset_stamps(v, name) for v in value]
    return None


class PngByteCache:
    """A process-local LRU limited by entry count, bytes, and monotonic TTL."""

    def __init__(self, max_items: int = 64, max_bytes: int = 16 * 1024 * 1024,
                 ttl_sec: float = 300.0, clock: Callable[[], float] = time.monotonic):
        self.max_items = max(1, int(max_items))
        self.max_bytes = max(1, int(max_bytes))
        self.ttl_sec = max(0.0, float(ttl_sec))
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, tuple] = OrderedDict()
        self._bytes = 0

    def get(self, key: str) -> Optional[tuple]:
        with self._lock:
            item = self._entries.get(key)
            if item is None:
                return None
            created, data, tail = item
            if self._clock() - created >= self.ttl_sec:
                self._entries.pop(key)
                self._bytes -= len(data)
                return None
            self._entries.move_to_end(key)
            return data, tail

    def put(self, key: str, data: bytes, tail: Optional[tuple]) -> None:
        if len(data) > self.max_bytes:
            return
        with self._lock:
            previous = self._entries.pop(key, None)
            if previous is not None:
                self._bytes -= len(previous[1])
            self._entries[key] = (self._clock(), data, tail)
            self._bytes += len(data)
            while len(self._entries) > self.max_items or self._bytes > self.max_bytes:
                _, oldest = self._entries.popitem(last=False)
                self._bytes -= len(oldest[1])

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._bytes = 0

    def stats(self) -> dict:
        with self._lock:
            return {"entries": len(self._entries), "bytes": self._bytes,
                    "max_items": self.max_items, "max_bytes": self.max_bytes}


PNG_CACHE = PngByteCache()


def _atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".png", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(name, path)
    finally:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass


def cached_png(context: Callable[[], Any], *, cache: PngByteCache = PNG_CACHE):
    """Cache explicit-path renders while retaining the original callable contract.

    Unsupported inputs and omitted output paths use the original renderer. A
    fallback such as ``(None, text)`` is never cached. Render misses use a private
    temporary output so concurrent writers cannot poison cache bytes.
    """
    def decorate(renderer: Callable):
        signature = inspect.signature(renderer)
        identity = f"{renderer.__module__}.{renderer.__qualname__}"

        @functools.wraps(renderer)
        def wrapped(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            destination = bound.arguments.get("out_path")
            if destination is None:
                return renderer(*args, **kwargs)
            try:
                values = copy.deepcopy(dict(bound.arguments))
                values.pop("out_path", None)
                assets = _asset_stamps(values)
                payload = _canonical([identity, values, assets, context()])
                raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
                key = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            except (TypeError, ValueError, RecursionError, OSError):
                return renderer(*args, **kwargs)

            out = Path(destination)
            hit = cache.get(key)
            if hit is not None:
                data, tail = hit
                _atomic_bytes(out, data)
                return (out, *tail) if tail is not None else out

            out.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix=f".{out.name}.", suffix=".png", dir=out.parent)
            os.close(fd)
            temporary = Path(name)
            try:
                values["out_path"] = temporary
                result = renderer(**values)
                actual = result[0] if isinstance(result, tuple) else result
                if actual is None:
                    return result
                if Path(actual) != temporary:
                    # The original callable retains authority over unusual outputs.
                    return result
                data = temporary.read_bytes()
                tail = tuple(result[1:]) if isinstance(result, tuple) else None
                os.replace(temporary, out)
                cache.put(key, data, tail)
                return (out, *tail) if tail is not None else out
            finally:
                try:
                    temporary.unlink()
                except FileNotFoundError:
                    pass

        wrapped.render_cache = cache
        return wrapped
    return decorate
