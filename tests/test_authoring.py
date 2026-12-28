"""Fake transports. No real process, account or user mission."""

import asyncio
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def plugin(name):
    spec = importlib.util.spec_from_file_location("fixture", ROOT / name / "plugin.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class Fake:
    def __init__(self, folder, mod):
        self.folder = folder
        self.tools = mod.TOOLS
        self.calls = []
        self.fail = False

    async def initialize(self):
        pass

    async def list_tools(self):
        return SimpleNamespace(
            tools=[
                SimpleNamespace(
                    name=k, inputSchema={"properties": {name: {} for name in fields}}
                )
                for k, fields in self.tools.items()
            ]
        )

    async def call_tool(self, name, args):
        self.calls.append(name)
        output = self.folder / "result.miz"
        src = self.folder / "copy.miz"
        if name == "dcs_miz_open":
            data = {
                "sessionId": "edit-only",
                "sourceDigest": hashlib.sha256(src.read_bytes()).hexdigest(),
            }
        else:
            assert args["sessionId"] == "edit-only"
            data = {"ok": True}
            if name == "dcs_miz_validate" and self.fail:
                data = {"ok": False, "errors": [{"code": "RADIO_MODULATION_INVALID"}]}
            elif name == "dcs_miz_save_as":
                output.write_bytes(b"mock")
                data = {
                    "saved": True,
                    "outPath": str(output),
                    "digest": hashlib.sha256(b"mock").hexdigest(),
                    "validation": {"ok": True},
                }
        return SimpleNamespace(isError=False, structuredContent=data)


class TestAdapters(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.host = SimpleNamespace(workspace=self.root, fail=self.fail_call)

    def fail_call(self, code, message, **details):
        raise ValueError(code)

    def test_sortie_session_and_failure(self):
        mod = plugin("author.sortie")
        (self.root / "copy.miz").write_bytes(b"original")
        fake = Fake(self.root, mod)
        fake.fail = True
        result = asyncio.run(mod.edit(fake, self.root, 13))
        self.assertEqual(result["error"], "VALIDATION_BLOCKED")
        self.assertNotIn("dcs_miz_save_as", fake.calls)
        fake = Fake(self.root, mod)
        self.assertTrue(asyncio.run(mod.edit(fake, self.root, 13))["saved"])
        self.assertEqual(list(mod.TOOLS), fake.calls)
        self.assertEqual((self.root / "copy.miz").read_bytes(), b"original")

    def test_agentic_fm_unknown_and_baselines(self):
        mod = plugin("author.agentic")
        self.assertEqual(len(mod.invoke(self.host, "examples", {})), 4)
        example = mod.example("Su-27")
        self.assertIsNone(example["flights"][0]["modulation"])
        self.assertEqual(list(mod.unknown_fields({"extra": True}, {})), ["/extra"])
        example["flights"][0]["modulation"] = "FM"
        with self.assertRaisesRegex(ValueError, "ADDON_INCOMPATIBLE"):
            mod.invoke(
                self.host,
                "compile",
                {
                    "spec": example,
                    "python": sys.executable,
                    "output": str(self.root / "fresh.miz"),
                },
            )

    def test_aigle_size_threshold(self):
        mod = plugin("author.aigle")
        self.host.call = lambda *a: {
            "output_digest": "test",
            "members": {"a": {"bytes": 8388609}},
        }
        result = mod.invoke(
            self.host, "inspect", {"path": "test.miz", "python": sys.executable}
        )
        self.assertEqual(result["reason"], "AIGLE_SIZE_LIMIT")
        self.assertEqual(result["runtime"], "NOT_TESTED")

    def test_dms_file_and_sampling(self):
        mod = plugin("evidence.dms")
        src = self.root / "flight.txt.acmi"
        src.write_bytes(b"sample")

        def fake(argv, cwd, timeout):
            self.assertEqual(argv[1], "summarize")
            self.assertIn("--facts", argv)
            self.assertNotIn("--player", argv)
            self.assertEqual(Path(argv[2]).parent, cwd)
            return {"returncode": 0, "stdout": json.dumps([{"type": "tv_test"}])}

        self.host.run = fake
        result = mod.invoke(
            self.host,
            "summarize",
            {
                "path": str(src),
                "executable": sys.executable,
                "facts": True,
                "sample_dt": 2,
            },
        )
        self.assertIsNone(result["session_id"])
        self.assertEqual(result["facts"][0]["type"], "tv_test")
