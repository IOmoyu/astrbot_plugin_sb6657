"""AstrBot cross-version compatibility & post-1.0.0 data schema migration."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple

SCHEMA_VERSION = 1


def import_astrbot_core() -> Tuple[Any, Any, Any, Any, Any, Any]:
    """Import AstrBot APIs with fallback between newer split modules and legacy api.all."""
    from astrbot.api import AstrBotConfig, logger
    try:
        from astrbot.api.star import Context, Star, register
    except ImportError:
        from astrbot.api.all import Context, Star, register
    try:
        from astrbot.api.event import EventMessageType, filter as event_filter
    except ImportError:
        from astrbot.api.all import EventMessageType
        from astrbot.api.event import filter as event_filter
    return AstrBotConfig, logger, Context, EventMessageType, Star, register, event_filter


def resolve_plugin_data_dir(plugin_name: str) -> Path:
    """Resolve plugin data directory across AstrBot versions (StarTools with/without arg -> fallback)."""
    try:
        from astrbot.api.star import StarTools
        for args in ((plugin_name,), ()):
            try:
                d = StarTools.get_data_dir(*args)
                if d:
                    p = Path(str(d))
                    p.mkdir(parents=True, exist_ok=True)
                    return p
            except TypeError:
                continue
    except Exception:
        pass
    for base in (Path('data/plugin_data') / plugin_name, Path('/tmp') / plugin_name):
        try:
            base.mkdir(parents=True, exist_ok=True)
            return base
        except OSError:
            continue
    return Path('/tmp')


def safe_save_config(config: Any) -> bool:
    """Persist AstrBotConfig safely across versions (supports dict configs in tests/older hosts)."""
    saver = getattr(config, 'save_config', None)
    if callable(saver):
        try:
            saver()
            return True
        except Exception:
            return False
    return False


def stamp_schema(payload: Dict[str, Any], *, version: int = SCHEMA_VERSION) -> Dict[str, Any]:
    """Return a shallow copy tagged with `_schema_version` without stripping unknown future fields."""
    out = dict(payload)
    out.setdefault('_schema_version', int(version))
    return out


def read_schema_version(payload: Any) -> int:
    if isinstance(payload, dict):
        try:
            return int(payload.get('_schema_version') or 0)
        except (TypeError, ValueError):
            return 0
    return 0
