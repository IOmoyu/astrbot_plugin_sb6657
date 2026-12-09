"""Multi-group QQ GroupMessage validation and UMO migration (Release build)."""
from __future__ import annotations
from typing import Any

# Kept as legacy constants for backward compatibility with existing callers/tests.
TEST_GROUP_ID = "100000001"
ALLOWED_GROUP_UMO_PREFIXES = ("snowluma:GroupMessage:", "aiocqhttp:GroupMessage:")
LEGACY_AIOCQHTTP_TEST_UMO = f"aiocqhttp:GroupMessage:{TEST_GROUP_ID}"
TEST_UMO = f"snowluma:GroupMessage:{TEST_GROUP_ID}"
ALLOWED_TEST_UMOS = frozenset(f"{p}{TEST_GROUP_ID}" for p in ALLOWED_GROUP_UMO_PREFIXES)


def normalize_group_id(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return ""
    text = str(value).strip()
    return "" if text in ("", "0", "None") else text


def is_allowed_group_id(value: Any) -> bool:
    gid = normalize_group_id(value)
    return bool(gid and gid.isascii() and gid.isdigit() and 5 <= len(gid) <= 16)


def group_id_from_umo(umo: Any) -> str:
    text = str(umo or "").strip()
    if not text:
        return ""
    for p in ALLOWED_GROUP_UMO_PREFIXES:
        if text.startswith(p):
            gid = text[len(p):]
            return gid if (gid.isascii() and gid.isdigit() and 5 <= len(gid) <= 16) else ""
    parts = text.split(":")
    if len(parts) == 3 and parts[0].strip() and parts[1] == "GroupMessage":
        gid = parts[2].strip()
        return gid if (gid.isascii() and gid.isdigit() and 5 <= len(gid) <= 16) else ""
    return ""


def is_allowed_umo(umo: Any) -> bool:
    return bool(isinstance(umo, str) and group_id_from_umo(umo))


def _probe_platform_ids(context: Any) -> set[str]:
    ids: set[str] = set()
    pm = getattr(context, "platform_manager", None)
    if pm is None:
        return ids
    try:
        getter = getattr(pm, "get_insts", None)
        insts = getter() if callable(getter) else getattr(pm, "platform_insts", None)
        for inst in (insts or ()):
            try:
                mf = getattr(inst, "meta", None)
                meta = mf() if callable(mf) else mf
                pid = str(getattr(meta, "id", "") or "").strip()
                if pid:
                    ids.add(pid)
            except Exception:
                pass
    except Exception:
        return set()
    return ids


def should_migrate_aiocqhttp_to_snowluma(context: Any) -> bool:
    if context is None:
        return False
    ids = _probe_platform_ids(context)
    if ids:
        return "aiocqhttp" not in ids and "snowluma" in ids
    try:
        g = getattr(context, "get_platform_inst", None)
        if callable(g):
            return g("aiocqhttp") is None and g("snowluma") is not None
    except Exception:
        pass
    return False


def default_umo_for_group(gid: Any, context: Any = None) -> str:
    clean = normalize_group_id(gid)
    if not is_allowed_group_id(clean):
        return ""
    ids = _probe_platform_ids(context) if context is not None else set()
    if "snowluma" in ids:
        prefix = "snowluma"
    elif "aiocqhttp" in ids:
        prefix = "aiocqhttp"
    elif ids:
        prefix = sorted(ids)[0]
    else:
        prefix = "aiocqhttp"
    return f"{prefix}:GroupMessage:{clean}"


def normalize_test_umo(umo: Any, context: Any = None) -> str:
    text = str(umo or "").strip()
    gid = group_id_from_umo(text)
    if not gid:
        return ""
    if text.startswith("aiocqhttp:GroupMessage:") and should_migrate_aiocqhttp_to_snowluma(context):
        return f"snowluma:GroupMessage:{gid}"
    return text
