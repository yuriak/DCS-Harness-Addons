"""One cooperative flight. F10 requests inform a human or Agent choice."""

import hashlib
import json
import math
import os
import threading
import time
import uuid
from datetime import UTC, datetime

PLUGIN_NAME = "game.director"
PLUGIN_API_VERSION = 1
PAUSE_SAFE = True
_lock = threading.Lock()


def _literal(text):
    return '"' + "".join(f"\\{b:03d}" for b in text.encode("utf-8")) + '"'


def _probe(host, config, ending="return observation"):
    parameters = ",".join(
        f"[{_literal(k)}]={_literal(v)}"
        for k, v in config.items()
        if isinstance(v, str)
    )
    code = (
        "local config={"
        + parameters
        + "}\n"
        + (host.root / "probe.lua").read_text(encoding="utf-8")
    )
    result = host.call("lua", "eval", {"code": code + "\n" + ending})["result"]
    if ending == "return observation" and not result["reserve"].get("found"):
        # Some mission states expose dormant flights only through the group's roster.
        try:
            roster = host.call(
                "grpc",
                "call",
                {
                    "service": "dcs.group.v0.GroupService",
                    "method": "GetUnits",
                    "request": {"group_name": config["reserve"], "active": False},
                },
            )
        except Exception as exc:  # noqa: BLE001 - retain partial observation without inferring a flight.
            result["reserve"]["roster_error"] = type(exc).__name__
            return result
        units = roster.get("units", [])
        if len(units) == 1:
            u = units[0]
            side = {"COALITION_RED": 1, "COALITION_BLUE": 2}.get(u.get("coalition"))
            if (
                u.get("name") == config["reserve_unit"]
                and u.get("type") == config["reserve_type"]
                and u.get("group", {}).get("name") == config["reserve"]
                and side
                and u.get("id")
            ):
                result["reserve"] = {
                    "found": True,
                    "id": u["id"],
                    "side": side,
                    "active": False,
                    "occupied": bool(u.get("player_name")),
                    "source": "GroupService.GetUnits inactive",
                }
    return result


def _save(path, record):
    temp = path.with_suffix("." + uuid.uuid4().hex)
    with temp.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, allow_nan=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def _state(host):
    if not host.epoch:
        host.fail("STALE_SESSION", "Attach to the currently loaded mission first.")
    path = host.workspace / (
        "run-" + hashlib.sha256(str(host.epoch).encode()).hexdigest() + ".json"
    )
    if path.exists():
        return path, json.loads(path.read_text(encoding="utf-8"))
    return path, {
        "epoch": host.epoch,
        "probes": 0,
        "requests": [],
        "actions": {},
        "samples": [],
        "closed": False,
        "menu": False,
    }


def _inputs(host):
    return host.call(
        "f10",
        "recent",
        {"interaction_id": "intent", "pending_only": True, "limit": 100},
    )["inputs"]


def _choice(row):
    return row["choice_id"].rsplit(":", 1)[-1]


def _live_invite(host, run, row, ttl, generation):
    # Convert wall age once. Only this host may spend the remaining time.
    boundary = host.input_boundary
    if boundary is None and run.get("menu_generation") == generation:
        boundary = run.get("live_after_id")
    event = row.get("event_id")
    if (
        host.paused
        or generation != host.generation
        or type(boundary) is not int
        or type(run.get("live_after_id")) is not int
        or type(event) is not int
        or event <= max(boundary, run["live_after_id"])
        or row["input_id"] != f"{host.epoch}:{event}"
        or str(row.get("session_id")) != str(host.epoch)
    ):
        return None
    try:
        received = datetime.fromisoformat(row["received_at"])
        age = (datetime.now(UTC) - received).total_seconds()
    except (KeyError, ValueError, TypeError, OverflowError):
        return None
    if not 0 <= age < ttl:
        return None
    return (row["input_id"], generation, time.monotonic() + ttl - age)


def _record_inputs(host, path, run, ttl):
    generation = host.generation
    rows = _inputs(host)
    host.require_active()
    known = {row["input_id"] for row in run["requests"]}
    for row in reversed(rows):
        if row["input_id"] not in known:
            host.state = (
                _live_invite(host, run, row, ttl, generation)
                if _choice(row) == "invite"
                else None
            )
            run["requests"].append(
                {
                    "input_id": row["input_id"],
                    "intent": _choice(row),
                    "mission_time": row["mission_time"],
                    "received_at": row.get("received_at"),
                    "control_generation": generation,
                    "eligible_at_observation": host.state is not None,
                }
            )
        if _choice(row) == "handoff":
            run["closed"] = True
            run["reason"] = "F10 handoff"
    run["requests"] = run["requests"][-100:]
    _save(path, run)
    if rows:
        host.call("f10", "ack", {"input_ids": [r["input_id"] for r in rows]})


def _stop(host, path, run):
    run["closed"] = True
    run.setdefault("reason", "operator stop")
    _save(path, run)
    if run["menu"]:
        host.call("f10", "remove", {"item_id": "liaison"})
        run["menu"] = False
        _save(path, run)
    return {
        "file": path.name,
        "reason": run["reason"],
        "actions": run["actions"],
        "residual": "A dispatched aircraft remains under DCS control."
        if run["actions"]
        else None,
    }


def cleanup(host):
    if host.epoch:
        path, run = _state(host)
        if path.exists():
            return _stop(host, path, run)


def _player_ok(observation, run):
    player = observation["player"]
    return (
        player.get("active")
        and player.get("alive")
        and player.get("occupied")
        and player.get("id") == run.get("player_id", player.get("id"))
    )


def _summarize(host, config, path, run):
    samples = run["samples"]
    first = run["actions"].get("start", {}).get("precondition")
    latest = samples[-1] if samples else None
    displacement = None
    if first and latest:
        u, v = first["reserve"], latest["reserve"]
        if u["id"] == v.get("id") and v.get("active") and latest["t"] > first["t"]:
            displacement = math.hypot(v["x"] - u["x"], v["z"] - u["z"])
    summary = {
        "actions": run["actions"],
        "displacement_m": displacement,
        "movement": "observed" if displacement and displacement > 20 else "unknown",
        "intent": run["requests"][-1:] or None,
        "samples": samples[-3:],
        "file": path.name,
        "attribution": "unknown",
        "closed": run["closed"],
    }
    if latest:
        lo = max(0, latest["t"] - config["evidence_window_seconds"])
        try:
            rows = host.call(
                "events",
                "query",
                {
                    "group": config["reserve"],
                    "since": lo,
                    "until": latest["t"],
                    "limit": 20,
                },
            )["events"]
            summary["window"] = [lo, latest["t"]]
            summary["events"] = [
                {k: row.get(k) for k in ("id", "mission_time", "event_type", "source")}
                for row in rows
                if str(row.get("session_id")) == str(host.epoch)
            ]
        except Exception as exc:  # noqa: BLE001 - Keep mission observations if the log layer is unavailable.
            summary["events_unavailable"] = type(exc).__name__
    return summary


def _menu(host, config, run, path):
    if run["menu"]:
        return {"already_installed": True}
    boundary = host.call("events", "boundary", {})
    if (
        str(boundary.get("session_id")) != str(host.epoch)
        or type(boundary.get("after_id")) is not int
        or boundary["after_id"] < 0
    ):
        host.fail(
            "STALE_SESSION",
            "Wait for the current event ledger before opening the menu.",
        )
    run["live_after_id"] = boundary["after_id"]
    run["menu_generation"] = host.generation
    host.call(
        "f10",
        "init",
        {"scope": "group", "group_name": config["player"], "player_ping": False},
    )
    host.call(
        "f10",
        "add-menu",
        {
            "parent_id": "root",
            "item_id": "liaison",
            "name": "Flight liaison" if run.get("roles") else "Harbor liaison",
        },
    )
    run["menu"] = True
    _save(path, run)
    try:
        for choice, label in [
            ("invite", "Invite courier"),
            ("hold", "Keep quiet"),
            ("handoff", "End assistance"),
        ]:
            host.call(
                "f10",
                "add-command",
                {
                    "parent_id": "liaison",
                    "item_id": choice,
                    "name": label,
                    "interaction_id": "intent",
                    "choice_id": choice,
                    "action": choice,
                },
            )
    except Exception:
        _stop(host, path, run)
        raise
    return {
        "menu": "Flight liaison" if run.get("roles") else "Harbor liaison",
        "handoff": "End assistance",
    }


def _act(host, command, args, config, path, run, sample):
    player, reserve = sample["player"], sample["reserve"]
    latest = run["requests"][-1] if run["requests"] else {}
    if (
        not run["menu"]
        or host.paused
        or not host.state
        or host.state[:2] != (latest.get("input_id"), host.generation)
        or time.monotonic() >= host.state[2]
        or latest.get("intent") != "invite"
        or latest["input_id"] != args.get("input_id")
        or not 0
        <= sample["t"] - latest["mission_time"]
        <= config["request_ttl_seconds"]
    ):
        host.fail("WRITE_REVOKED", "Re-observe and obtain a fresh invite.")
    actions = run["actions"]
    if command in actions or len(actions) >= config["max_interventions"]:
        host.fail(
            "RESOURCE_BUSY",
            "Intervention spent or outcome unknown. Inspect the existing flight.",
        )
    if (
        not reserve.get("found")
        or reserve.get("mismatch")
        or reserve.get("occupied")
        or reserve["side"] != player["side"]
        or run.get("reserve_id") != reserve["id"]
    ):
        host.fail(
            "WRITE_REVOKED", "Reserve unavailable, changed, occupied or ambiguous."
        )
    if command == "activate" and reserve["active"]:
        host.fail("RESOURCE_BUSY", "The reserve was already activated.")
    if command == "start" and (
        "activate" not in actions
        or not reserve.get("alive")
        or not reserve["active"]
        or reserve["airborne"]
        or reserve["speed"] >= 1
    ):
        host.fail(
            "WRITE_REVOKED",
            "Verify activation and the stationary aircraft before startup.",
        )
    if (
        _inputs(host)
        or host.paused
        or host.generation != host.state[1]
        or time.monotonic() >= host.state[2]
    ):
        host.fail("WRITE_REVOKED", "New player input arrived. Observe again.")
    actions[command] = {"precondition": sample, "intent": latest, "result": "unknown"}
    _save(
        path, run
    )  # Reserve the intervention before dispatch, including a lost reply.
    if command == "activate":
        host.call(
            "grpc",
            "call",
            {
                "service": "dcs.group.v0.GroupService",
                "method": "Activate",
                "request": {"group_name": config["reserve"]},
            },
        )
    else:
        ids = f"local playerId, reserveId = {int(player['id'])}, {int(reserve['id'])}\n"
        result = _probe(
            host,
            config,
            ids
            + """
if not player.occupied or player.id~=playerId or not player.alive or not reserve.active
  or not reserve.alive or reserve.id~=reserveId or reserve.speed>=1 or reserve.airborne
  or reserve.occupied or reserve.side~=player.side then return {issued=false} end
local group=Group.getByName(config.reserve)
if not group or group:getID()~=reserve.group_id then return {issued=false} end
group:getController():setCommand({id="Start",params={}})
return {issued=true}
""",
        )
        if not result.get("issued"):
            actions[command]["result"] = "precondition_changed"
            _save(path, run)
            host.fail(
                "WRITE_REVOKED", "A live precondition changed before the command."
            )
    actions[command]["result"] = "submitted"
    _save(path, run)
    return {
        "action": command,
        "effect": "unverified",
        "next": "observe, then report",
        "record": path.name,
    }


def invoke(host, command, args):
    config = json.loads((host.root / "scenario.json").read_text(encoding="utf-8"))
    if command == "brief":
        return config
    if command not in ("open", "observe", "activate", "start", "report", "stop"):
        host.fail(
            "COMMAND_NOT_FOUND",
            "Use brief, open, observe, activate, start, report or stop.",
        )
    if not _lock.acquire(blocking=False):
        host.fail(
            "RESOURCE_BUSY",
            "Wait for the pending director operation or take over from the host.",
        )
    try:
        path, run = _state(host)
        if "roles" in args:
            roles = args["roles"]
            required = {
                "player",
                "player_unit",
                "reserve",
                "reserve_unit",
                "player_type",
                "reserve_type",
            }
            if (
                command != "open"
                or run["menu"]
                or not isinstance(roles, dict)
                or set(roles) != required
                or not all(
                    isinstance(v, str) and v.strip() and len(v) <= 128
                    for v in roles.values()
                )
                or roles["player"] == roles["reserve"]
                or roles["player_unit"] == roles["reserve_unit"]
            ):
                host.fail(
                    "INVALID_ARGUMENT",
                    "Bind distinct player and reserve groups, units and types at first open.",
                )
            run["roles"] = dict(roles)
        config.update(run.get("roles", {}))
        if command != "report":
            host.require_active()
        if command == "stop":
            return _stop(host, path, run)
        if command == "report":
            summary = _summarize(host, config, path, run)
            _save(path.with_suffix(".report.json"), summary)
            return summary
        if run["closed"]:
            host.fail("WRITE_REVOKED", "This instance was handed off.")
        if not run["menu"]:
            if run["probes"] >= config["max_preflight_probes"]:
                host.fail(
                    "RESOURCE_BUSY",
                    "Preparation budget spent. Review the mission and hand off.",
                )
            run["probes"] += 1
            _save(path, run)
        else:
            _record_inputs(host, path, run, config["request_ttl_seconds"])
            if run["closed"]:
                return _stop(host, path, run)
        sample = _probe(host, config)
        run["samples"] = (run["samples"] + [sample])[-64:]
        _save(path, run)
        if command == "observe":
            return {
                "observation": sample,
                "last_request": run["requests"][-1:],
                "actions": run["actions"],
            }
        if not _player_ok(sample, run):
            host.fail("WRITE_REVOKED", "Check player slot and identity.")
        if command == "open":
            host.reserve("group:" + config["reserve"])
            if run["menu"]:
                return {"already_installed": True, "observation": sample}
            run["player_id"] = sample["player"]["id"]
            run["reserve_id"] = sample["reserve"].get("id")
            _save(path, run)
            return {"observation": sample, **_menu(host, config, run, path)}
        return _act(host, command, args, config, path, run, sample)
    finally:
        _lock.release()
