"""Replace a JSON state file only after the complete new file is flushed.

This protects an individual file from partial writes. It is not a transaction
across multiple stores, nor a guarantee about power-loss durability on every FS.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_json(path: Path, data: Any, *, indent: int = 2) -> None:
    target = Path(path)
    payload = json.dumps(data, ensure_ascii=False, indent=indent)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            # A failed flush/fsync must leave the old state in place.
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            # os.replace already removed the temporary on the success path.
            # Cleanup must not mask a write/replace failure on the error path.
            pass


def safe_read_json(path: Path, default: Any = None) -> Any:
    target = Path(path)
    if not target.is_file():
        return default
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return default
