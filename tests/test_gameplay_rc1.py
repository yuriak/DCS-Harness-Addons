"""R3 / R4 and A09. The fake Host cannot send RPCs or run executables."""

import hashlib
import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from test_gameplay import Failure, Host, plugin


class GameplayControl(unittest.TestCase):
    def setup_package(self, package):
        self.module = plugin(package)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.host = Host(temp.name, package)
        self.host.paused = False
        self.host.generation = 1
        self.host.input_boundary = 0
        return self.host

    def invoke(self, command, **args):
        return self.module.invoke(self.host, command, args)

    def click(self, number, choice="invite", age=0):
        self.host.inputs.insert(
            0,
            {
                "choice_id": "game.director:default:" + choice,
                "event_id": number,
                "input_id": "42:" + str(number),
                "received_at": (datetime.now(UTC) - timedelta(seconds=age)).isoformat(),
                "mission_time": 20,
            },
        )

    def test_first_menu_has_its_own_live_boundary(self):
        host = self.setup_package("game.director")
        host.input_boundary = None
        call = host.call
        host.call = lambda pkg, cmd, args: (
            {"session_id": "42", "after_id": 4}
            if cmd == "boundary"
            else call(pkg, cmd, args)
        )
        self.invoke("open")
        self.click(4)
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("activate", input_id="42:4")
        self.click(5)
        self.invoke("activate", input_id="42:5")

    def test_invitation_before_pause(self):
        host = self.setup_package("game.director")
        self.invoke("open")
        self.click(11)
        self.invoke("observe")
        host.generation += 2
        host.input_boundary = 11
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("activate", input_id="42:11")
        self.assertFalse(self.invoke("report")["actions"])

    def test_delayed_pause_input_then_new_invite_and_handoff(self):
        host = self.setup_package("game.director")
        self.invoke("open")
        self.click(3)
        self.invoke("observe")
        host.paused = True
        host.generation += 1
        self.click(4)
        host.paused = False
        host.generation += 1
        host.input_boundary = 4
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("activate", input_id="42:4")
        self.assertFalse(self.invoke("report")["actions"])
        self.click(7)
        self.invoke("activate", input_id="42:7")
        host.generation += 2
        host.input_boundary = 7
        host.sample["reserve"].update(active=True, alive=True, speed=0, airborne=False)
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("start", input_id="42:7")
        self.click(9, "handoff")
        host.generation += 2
        host.input_boundary = 9
        self.assertIn("residual", self.invoke("observe"))
        self.click(10)
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("open")
        self.assertEqual([c[1] for c in host.calls].count("init"), 1)
        self.assertEqual([c[2].get("method") for c in host.calls].count("Activate"), 1)

    def test_unverifiable_and_expired(self):
        for age, boundary, corrupt in (
            (301, 0, False),
            (-20, 0, False),
            (1, None, False),
            (1, 0, True),
        ):
            with self.subTest(age=age, boundary=boundary, corrupt=corrupt):
                host = self.setup_package("game.director")
                self.invoke("open")
                self.click(2, age=age)
                if boundary is None:
                    host.generation += 2
                host.input_boundary = boundary
                if corrupt:
                    host.inputs[0]["received_at"] = "invalid"
                with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
                    self.invoke("activate", input_id="42:2")

    def test_same_generation_restarted_host_cannot_borrow_disk_intent(self):
        host = self.setup_package("game.director")
        self.invoke("open")
        self.click(1)
        self.invoke("observe")
        host.state = None
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("activate", input_id="42:1")

    def test_elapsed_realtime_while_simulation_stopped(self):
        self.setup_package("game.director")
        self.invoke("open")
        self.click(2, age=299)
        with patch("time.monotonic", return_value=100):
            self.invoke("observe")
        with (
            patch("time.monotonic", return_value=102),
            self.assertRaisesRegex(Failure, "WRITE_REVOKED"),
        ):
            self.invoke("activate", input_id="42:2")

    def test_flag_during_pause_and_resume_gap(self):
        host = self.setup_package("training.timer")
        host.start_background = lambda _, fn: fn
        original = host.call
        events = []

        class Steps:
            ticks = iter(
                [
                    (1, False, False, 0),
                    (2, True, False, 1),
                    (3, False, False, 2),  # completed before first poll after resume
                    (3, False, False, 2),
                    (3, False, False, 3),
                    (3, False, False, 3),
                    (3, False, True, 4),
                    (3, False, False, 4),
                    (3, False, False, 5),
                ]
            )

            def wait(self, delay):
                try:
                    host.generation, host.paused, host.muted, host.flag = next(
                        self.ticks
                    )
                except StopIteration:
                    return True

            def is_set(self):
                return False

        def call(pkg, cmd, args):
            if pkg == "subscriptions":
                events.append((args["data"]["round"], args.get("control_generation")))
            elif pkg == "grpc":
                return {"value": host.flag}
            return original(pkg, cmd, args)

        host.call = call
        self.module._listen(host, "tag")(Steps())
        self.assertEqual(events, [(3, 3), (5, 3)])

    def test_revoked_timer_stop_preserves_listener(self):
        host = self.setup_package("training.timer")
        host.sample = {"state": "finished"}
        worker = host.state = Mock()
        host.paused = True
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("stop")
        self.assertIs(host.state, worker)
        worker.stop_event.set.assert_not_called()
        self.assertFalse(host.calls)

    def test_denied_director_stop_does_not_close_or_ack(self):
        host = self.setup_package("game.director")
        self.invoke("open")
        self.click(12)
        host.paused = True
        for command in ("observe", "stop"):
            with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
                self.invoke(command)
        self.assertEqual(len(host.inputs), 1)
        self.assertFalse(self.invoke("report")["closed"])

    def test_muted_announcement_does_not_reserve(self):
        host = self.setup_package("training.timer")
        host.sample = {
            "history": [{"round": 1, "reason": "finished", "seconds": 7}],
            "group_id": 4,
        }
        host.muted = True
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke("announce", round=1, frequency=251000000, coalition="red")
        self.assertFalse(list(host.workspace.glob("announce-*")))
        self.assertFalse(any(pkg == "addons" for pkg, _, _ in host.calls))

    def test_voice_pause_cycle_between_lookup_and_fallback(self):
        host = self.setup_package("voice.srs")
        original = host.call

        def call(pkg, cmd, args):
            if args.get("method") == "GetClients":
                host.generation += 2
            return original(pkg, cmd, args)

        host.call = call
        with self.assertRaisesRegex(Failure, "WRITE_REVOKED"):
            self.invoke(
                "say", text="test", frequency=250000000, coalition="red", group_id=1
            )
        self.assertFalse(any(pkg == "f10" for pkg, _, _ in host.calls))

    def test_empty_load_reply_and_revocation(self):
        for index, payload in enumerate(
            ("", "{}", "[]", "null", '""', "false", '"   "', "revoked")
        ):
            with self.subTest(payload=payload):
                host = self.setup_package("sim.dcsctl")
                exe = host.workspace / "dcsctl.exe"
                exe.touch()
                cfg = {
                    "exe": str(exe),
                    "config": "D:/Test Config/test.toml",
                    "profile": "lab",
                    "test_profile": True,
                    "windows_share": "D:/Sim Trial",
                    "local_share": str(host.workspace),
                }
                (host.workspace / "dcsctl.json").write_text(
                    json.dumps(cfg), encoding="utf8"
                )
                copy = Path(host.workspace / "trial.miz")
                copy.write_bytes(b"trial")
                args = {
                    "profile": "lab",
                    "allow_restart_and_config_write": True,
                    "operation_id": f"case{index}",
                    "copy": copy.name,
                    "sha256": hashlib.sha256(copy.read_bytes()).hexdigest(),
                }
                original = host.run

                def run(argv, original=original, payload=payload, host=host, **kwargs):
                    reply = original(argv, **kwargs)
                    if "load" in argv:
                        reply["stdout"] = payload
                    elif payload == "revoked":
                        host.generation += 2
                    return reply

                host.run = run
                revoked = payload == "revoked"
                with self.assertRaisesRegex(
                    Failure, "WRITE_REVOKED" if revoked else "EFFECT_UNKNOWN"
                ):
                    self.invoke("load", **args)
                if not revoked:
                    with self.assertRaisesRegex(Failure, "RESOURCE_BUSY"):
                        self.invoke("load", **args)
                self.assertEqual(
                    sum("load" in cmd for cmd in host.executed), 0 if revoked else 1
                )
