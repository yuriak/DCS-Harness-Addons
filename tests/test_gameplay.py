"""No clients launched. Lua fixture runs only in the centralized offline suite."""

import concurrent.futures
import hashlib
import importlib.util
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def plugin(package):
    spec = importlib.util.spec_from_file_location(
        "fixture", ROOT / package / "plugin.py"
    )
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


class Failure(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class Host:
    epoch = "42"
    muted = False
    paused = False
    generation = 1
    input_boundary = 0

    def __init__(self, directory, package):
        self.owner = package + "/default"
        self.root, self.workspace = ROOT / package, Path(directory)
        self.calls, self.executed, self.inputs, self.clients = [], [], [], []
        self.menu = self.state = None
        self.uncertain = False
        self.sample = {
            "player": {
                "active": True,
                "alive": True,
                "occupied": True,
                "id": 1,
                "side": 1,
            },
            "reserve": {
                "found": True,
                "active": False,
                "occupied": False,
                "id": 2,
                "side": 1,
            },
            "t": 20,
        }

    def require_active(self):
        if self.paused:
            raise Failure("WRITE_REVOKED")

    def reserve(self, key):
        return {"holders": [self.owner]}

    def fail(self, code, message, **kwargs):
        raise Failure(code)

    def call(self, plugin, cmd, args):
        self.calls.append((plugin, cmd, args))
        if plugin == "events" and cmd == "boundary":
            return {"session_id": self.epoch, "after_id": 0}
        if plugin == "events":
            return {
                "events": [
                    {"session_id": "41", "id": 11},
                    {"session_id": "42", "id": 12},
                ]
            }
        if plugin == "lua":
            if 'id="Start"' in args["code"]:
                return {"result": {"issued": True}}
            return {"result": self.sample}
        if cmd == "recent":
            for row in self.inputs:
                row.setdefault("received_at", datetime.now(UTC).isoformat())
                row.setdefault("event_id", int(row["input_id"].split(":")[1]))
                row.setdefault("session_id", self.epoch)
            return {"inputs": list(self.inputs)}
        if cmd == "ack":
            self.inputs.clear()
        if args.get("method") == "GetClients":
            return {"clients": self.clients}
        if args.get("method") == "Transmit":
            if self.uncertain:
                raise TimeoutError
            return {"duration_ms": 1200}
        return {}

    def run(self, argv, cwd, timeout=30, env=None, managed=False):
        if managed != bool({"start", "load", "screenshot"}.intersection(argv)):
            raise AssertionError("Unexpected managed process classification")
        self.executed.append(argv)
        if "--version" in argv:
            data = "dcsctl 0.3.2\r\n"
        elif "wait-log" in argv:
            return {"stdout": '{"matched":false}', "returncode": 1, "stderr": ""}
        else:
            data = json.dumps(
                "loaded" if "load" in argv else {"running": True, "token": "removed"}
            )
        return {"stdout": data, "returncode": 0, "stderr": ""}


class Gameplay(unittest.TestCase):
    def host(self, name):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Host(directory.name, name), plugin(name)

    def test_profile_gate_and_spaces(self):
        host, module = self.host("sim.dcsctl")
        self.assertIn("session attach", module.invoke(host, "manual", {})["next"])
        with self.assertRaisesRegex(Failure, "CAPABILITY_UNAVAILABLE"):
            module.invoke(host, "status", {})
        exe = host.workspace / "dcsctl.exe"
        exe.touch()
        cfg = {
            "exe": str(exe),
            "profile": "lab",
            "config": "D:/Test profile/config.toml",
            "local_share": str(host.workspace),
            "windows_share": "D:/Test Area",
            "test_profile": True,
        }
        (host.workspace / "dcsctl.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.assertNotIn("token", module.invoke(host, "status", {})["reply"])
        self.assertEqual(
            module.invoke(host, "wait-log", {"pattern": "OK"})["reason"], "timeout"
        )
        self.assertIn("--from-end", host.executed[-1])
        for a in (
            {"profile": "default", "allow_restart_and_config_write": True},
            {"profile": "lab"},
        ):
            with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
                module.invoke(host, "load", a)
        self.assertFalse(any("load" in cmd for cmd in host.executed))
        copy = host.workspace / "试飞 1.miz"
        copy.write_bytes(b"fixture")
        data = {
            "profile": "lab",
            "allow_restart_and_config_write": True,
            "copy": copy.name,
            "operation_id": "load-1",
            "sha256": hashlib.sha256(copy.read_bytes()).hexdigest(),
        }
        result = module.invoke(host, "load", data)
        self.assertEqual(result["effect"], "unverified")
        self.assertEqual(host.executed[-1][-1], r"D:\Test Area\试飞 1.miz")
        with self.assertRaisesRegex(Failure, "RESOURCE_BUSY"):
            module.invoke(host, "load", data)
        copy.write_bytes(b"changed")
        with self.assertRaisesRegex(Failure, "INVALID_ARGUMENT"):
            module.invoke(host, "load", data)
        for path in ("../test.png", "D:test.png", "x/y.png", "x.miz"):
            with self.assertRaisesRegex(Failure, "INVALID_ARGUMENT"):
                module.invoke(host, "screenshot", {"profile": "lab", "png": path})

    def test_radio_evidence_and_fallback(self):
        host, module = self.host("voice.srs")
        args = {
            "group_id": 9,
            "text": "<demo> & one",
            "frequency": 251000000,
            "coalition": "red",
        }
        result = module.invoke(host, "say", args)
        self.assertEqual(result["reason"], "no_clients")
        self.assertEqual(host.calls[-1][2]["scope"], "group")
        host.clients = [
            {
                "unit": {"coalition": "COALITION_RED", "group": {"id": 9}},
                "frequencies": ["252000000"],
            }
        ]
        self.assertEqual(module.invoke(host, "say", args)["reason"], "not_tuned")
        host.clients[0]["frequencies"][0] = "251000000"
        result = module.invoke(host, "say", args)
        self.assertTrue(result["voice_accepted"])
        self.assertEqual(result["heard"], "unverified")
        self.assertEqual(host.calls[-1][2]["request"]["ssml"], "&lt;demo&gt; &amp; one")
        host.uncertain = True
        with self.assertRaisesRegex(Failure, "EFFECT_UNKNOWN"):
            module.invoke(host, "say", args)
        self.assertEqual(host.calls[-1][2]["method"], "Transmit")
        self.assertEqual(len(module._queues), 0)
        with self.assertRaisesRegex(Failure, "INVALID_ARGUMENT"):
            module.invoke(host, "say", dict(args, frequency=251))
        host.muted = True
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            module.invoke(host, "say", args)

    def test_queued_voice_revocation(self):
        host, module = self.host("voice.srs")
        entered = threading.Event()
        host2 = Host(host.workspace, "voice.srs")
        host2.owner = "voice.srs/other"

        def wait_for_lane():
            entered.set()
            with module._lane(host2, 251000000):
                self.fail("revoked")

        with (
            concurrent.futures.ThreadPoolExecutor(1) as pool,
            module._lane(host, 251000000),
        ):
            pending = pool.submit(wait_for_lane)
            self.assertTrue(entered.wait(1))
            host2.muted = True
            module.cleanup(host2)
            with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
                pending.result(timeout=1)
        self.assertEqual(module._queues, {})

    def test_director_invite_hold_and_handoff(self):
        host, module = self.host("game.director")
        module.invoke(host, "open", {})
        host.inputs.append(
            {"choice_id": "hold", "input_id": "42:1", "mission_time": 12}
        )
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            module.invoke(host, "activate", {"input_id": "42:1"})
        host.inputs.append(
            {"choice_id": "invite", "input_id": "42:2", "mission_time": 15}
        )
        module.invoke(host, "activate", {"input_id": "42:2"})
        with self.assertRaisesRegex(Failure, "RESOURCE_BUSY"):
            module.invoke(host, "activate", {"input_id": "42:2"})
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            module.invoke(host, "start", {"input_id": "42:2"})
        host.sample["reserve"].update(
            active=True, alive=True, speed=0, x=0, z=0, airborne=False
        )
        module.invoke(host, "start", {"input_id": "42:2"})
        self.assertEqual(module.invoke(host, "report", {})["movement"], "unknown")
        host.sample["t"] += 45
        host.sample["reserve"]["x"] = 55
        module.invoke(host, "observe", {})
        report = module.invoke(host, "report", {})
        self.assertEqual(report["movement"], "observed")
        self.assertEqual([e["id"] for e in report["events"]], [12])
        host.inputs.append(
            {"choice_id": "handoff", "input_id": "42:3", "mission_time": 61}
        )
        self.assertIn("residual", module.invoke(host, "observe", {}))
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            module.invoke(host, "open", {})
        host.epoch = "43"
        self.assertFalse(module.invoke(host, "report", {})["actions"])

    def test_director_never_replays_uncertain_activation(self):
        host, module = self.host("game.director")
        module.invoke(host, "open", {})
        host.inputs.append(
            {"choice_id": "invite", "input_id": "42:1", "mission_time": 15}
        )
        original = host.call

        def interrupted(plugin, cmd, args):
            if args.get("method") == "Activate":
                raise Failure("EFFECT_UNKNOWN")
            return original(plugin, cmd, args)

        host.call = interrupted
        with self.assertRaisesRegex(Failure, "EFFECT_UNKNOWN"):
            module.invoke(host, "activate", {"input_id": "42:1"})
        host.call = original
        with self.assertRaisesRegex(Failure, "RESOURCE_BUSY"):
            module.invoke(host, "activate", {"input_id": "42:1"})
        report = module.invoke(host, "report", {})
        self.assertEqual(report["actions"]["activate"]["result"], "unknown")

    def test_resume_without_mission_or_menu(self):
        host, module = self.host("training.timer")
        module.invoke(host, "course", {})
        self.assertEqual(module.cleanup(host)["state"], "no_owned_timer")
        self.assertEqual(host.calls, [])

    def test_listener_uses_typed_flag_and_single_emit(self):
        host, module = self.host("training.timer")

        def call(plugin, command, args):
            host.calls.append((plugin, command, args))
            return {"value": 1}

        host.call = call
        host.start_background = lambda _, fn: fn

        class Steps:
            ticks = 0

            def is_set(self):
                return self.ticks > 2

            def wait(self, delay):
                self.ticks += 1
                return self.is_set()

        module._listen(host, "abc")(Steps())
        self.assertEqual(
            [p for p, _, _ in host.calls], ["grpc", "subscriptions", "grpc"]
        )
        self.assertEqual(host.calls[0][2]["method"], "GetUserFlag")
        self.assertEqual(host.calls[1][2]["action"], "finish")
        self.assertEqual(host.calls[1][2]["session_epoch"], "42")

    def test_rebind_training_and_liaison(self):
        host, module = self.host("training.timer")
        course = dict(
            group="Test Flight",
            unit="Lead",
            aircraft="UH-1H",
            gates=[dict(x=0, z=40, radius=60, low=10, high=500)],
        )
        self.assertEqual(module.invoke(host, "course", {"course": course}), course)
        course["gates"] *= 2
        with self.assertRaises(Failure):
            module.invoke(host, "course", {"course": course})
        host, module = self.host("game.director")
        with self.assertRaises(Failure):
            module.invoke(host, "open", {"roles": {"player": "A", "reserve": "A"}})

    def test_timer_escaped_data(self):
        host, module = self.host("training.timer")
        self.assertEqual(len(module.invoke(host, "course", {})["gates"]), 3)
        self.assertNotIn("return", module._literal('";return 5 --'))

    @unittest.skipUnless(
        shutil.which("lua5.1"),
        "Install a Lua 5.1 interpreter to run the simulation fixture.",
    )
    def test_timer_crossings_and_stop(self):
        subprocess.run(
            [
                "lua5.1",
                str(ROOT / "tests/timer_fixture.lua"),
                str(ROOT / "training.timer/course.lua"),
            ],
            timeout=5,
            check=True,
        )
