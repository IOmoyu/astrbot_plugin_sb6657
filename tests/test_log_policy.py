"""Guard the AstrBot plugin log policy, including packaged dependencies."""
import ast
import asyncio
from importlib import import_module
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from astrbot.api import logger

ROOT = Path(__file__).resolve().parents[1]


def test_no_stdlib_log_imports():
    files = [*ROOT.glob("*.py"), *(ROOT / "vendor").rglob("*.py"), *(ROOT / "tests").rglob("*.py")]
    violations = []
    for file in files:
        for node in ast.walk(ast.parse(file.read_bytes(), filename=str(file))):
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            if any(name.split(".")[0] == "logging" for name in names):
                violations.append(f"{file.relative_to(ROOT)}:{node.lineno}")
    assert not violations


def test_vendored_log_routing():
    for name in ("client", "hub", "monitor", "replay"):
        module = import_module(f"vendor.aiodouyu.{name}")
        assert module.logger is logger


def test_replay_recovers_from_bad_record():
    module = import_module("vendor.aiodouyu.replay")
    stream = StringIO('invalid\n{"ts":1,"msg":{"type":"chatmsg","txt":"ok"}}\n')

    async def read():
        return [msg async for msg in module.replay(stream)]

    with patch.object(module, "logger", wraps=logger) as spy:
        assert asyncio.run(read()) == [{"type": "chatmsg", "txt": "ok"}]
        spy.debug.assert_called_once()
