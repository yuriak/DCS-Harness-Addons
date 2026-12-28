"""Invoke an explicitly configured dcsctl. Never install hooks or own DCS."""

import hashlib
import json
import re
import time
from pathlib import Path, PureWindowsPath

PLUGIN_NAME = "sim.dcsctl"
PLUGIN_API_VERSION = 1
PAUSE_SAFE = True
VERSION = "0.3.2"
RISK = [
    "process launch",
    "existing mission interruption",
    "possible forced restart",
    "possible serverSettings.lua write and backup",
]
WRITES = {"start", "load", "screenshot"}


def _config(host):
    path = host.workspace / "dcsctl.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        host.fail(
            "CAPABILITY_UNAVAILABLE",
            "Create a private dcsctl.json or load manually and use session attach.",
        )
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
        exe = Path(cfg["exe"])
        if (
            not exe.is_absolute()
            or not exe.is_file()
            or exe.name.lower() != "dcsctl.exe"
        ):
            raise ValueError
        if not PureWindowsPath(cfg["config"]).is_absolute():
            raise ValueError
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", cfg["profile"]):
            raise ValueError
        return cfg
    except (ValueError, KeyError, TypeError, OSError):
        host.fail(
            "INVALID_ARGUMENT",
            "Check exe, Windows config path and explicit profile in dcsctl.json.",
        )


def _target(host, cfg, args, load):
    name = args.get("copy" if load else "png", "")
    if (
        not isinstance(name, str)
        or not re.fullmatch(r"[\w][\w. -]{0,115}", name)
        or not name.lower().endswith(".miz" if load else ".png")
        or PureWindowsPath(name).is_reserved()
    ):
        host.fail(
            "INVALID_ARGUMENT",
            "Use a single .miz copy or a new .png name without folders.",
        )
    folder = Path(cfg.get("local_share", ""))
    remote = PureWindowsPath(cfg.get("windows_share", ""))
    if not folder.is_absolute() or not folder.is_dir() or not remote.is_absolute():
        host.fail(
            "CAPABILITY_UNAVAILABLE", "Configure both sides of the shared test folder."
        )
    path = folder / name
    if path.is_symlink() or path.resolve().parent != folder.resolve():
        host.fail("INVALID_ARGUMENT", "Refusing a link or escaped path.")
    if load:
        if not path.is_file():
            host.fail("INVALID_ARGUMENT", "Test copy is not visible locally.")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != args.get("sha256"):
            host.fail(
                "INVALID_ARGUMENT",
                "Confirm the current test copy digest.",
                sha256=digest,
            )
    elif path.exists():
        host.fail("RESOURCE_BUSY", "Use a new PNG filename.")
    return str(remote / name), path


def _safe(value):
    if isinstance(value, dict):
        return {
            k: _safe(v)
            for k, v in value.items()
            if not re.search(
                r"token|secret|password|header|auth|cookie|key|path|writedir",
                k,
                re.IGNORECASE,
            )
        }
    if isinstance(value, list):
        return [_safe(v) for v in value[:64]]
    if isinstance(value, str):
        return (
            "[redacted]"
            if re.search(r"(?i)token|secret|password|bearer|api.key", value)
            else value[:512]
        )
    return value


def invoke(host, command, args):
    if command == "manual":
        return {
            "next": "Load the approved copy in DCS, then run session attach.",
            "verify": [
                "new session",
                "model time",
                "paused",
                "key objects",
                "required symbols",
            ],
        }
    if command not in {"probe", "profiles", "status", "wait-log", "plan", *WRITES}:
        host.fail(
            "COMMAND_NOT_FOUND",
            "Use probe, profiles, status, wait-log, plan, start, load, screenshot or manual.",
        )
    generation = host.generation
    cfg = _config(host)
    profile = cfg["profile"]
    if command == "plan":
        return {
            "profile": profile,
            "side_effects": RISK,
            "test_profile": cfg.get("test_profile") is True,
            "next": "Use manual unless the player authorizes this profile and exact action.",
        }
    if command in WRITES:
        if args.get("profile") != profile or cfg.get("test_profile") is not True:
            host.fail("WRITE_REVOKED", "Select the configured test profile explicitly.")
        if (
            command != "screenshot"
            and args.get("allow_restart_and_config_write") is not True
        ):
            host.fail(
                "WRITE_REVOKED",
                "Explicit process and configuration consent required.",
                risks=RISK,
            )
    version = host.run([cfg["exe"], "--version"], cwd=host.workspace, timeout=5)
    if version["returncode"] or not re.fullmatch(
        r"dcsctl 0\.3\.2", version["stdout"].strip()
    ):
        host.fail(
            "ADDON_INCOMPATIBLE",
            "Expected dcsctl 0.3.2. Use manual attach or review this adapter.",
        )
    if command == "probe":
        return {
            "version": VERSION,
            "profile": profile,
            "hook": "unchecked",
            "live": "unchecked",
        }
    argv = [cfg["exe"], "-p", profile, "-c", cfg["config"], "--json"]
    timeout = 55
    if command == "load":
        target, _ = _target(host, cfg, args, True)
        argv.extend(["mission", "load", target])
    elif command == "screenshot":
        target, path = _target(host, cfg, args, False)
        argv.extend(["screenshot", target, "--method", "wgc"])
    elif command == "wait-log":
        pattern, seconds = args.get("pattern"), args.get("seconds", 10)
        if (
            not isinstance(pattern, str)
            or not 0 < len(pattern) <= 160
            or pattern.startswith("-")
            or type(seconds) is not int
            or not 1 <= seconds <= 45
        ):
            host.fail("INVALID_ARGUMENT", "Use a bounded pattern and 1–45 seconds.")
        argv.extend(["wait-log", pattern, "--from-end", "--timeout", str(seconds)])
        timeout = seconds + 5
    else:
        argv.append(command)
    began = time.time()
    evidence = None
    if command in WRITES:
        operation = args.get("operation_id", "")
        if not isinstance(operation, str) or not re.fullmatch(
            r"[a-zA-Z0-9][A-Za-z0-9_.-]{0,80}", operation
        ):
            host.fail(
                "INVALID_ARGUMENT",
                "Choose a unique operation_id for this process or file action.",
            )
        if host.paused or host.generation != generation:
            host.fail(
                "WRITE_REVOKED",
                "Control changed. Verify the profile before a new action.",
            )
        host.require_active()
        host.reserve("dcsctl:" + profile.casefold())
        evidence = host.workspace / ("operation-" + operation + ".json")
        try:
            with evidence.open("x", encoding="utf-8") as stream:
                json.dump(
                    {
                        "profile": profile,
                        "operation": command,
                        "checked_at": began,
                        "effect": "unknown",
                    },
                    stream,
                )
        except FileExistsError:
            host.fail(
                "RESOURCE_BUSY",
                "Check the original operation and profile before any new request.",
            )
    try:
        output = host.run(
            argv, cwd=host.workspace, timeout=timeout, managed=command in WRITES
        )
        data = json.loads(output["stdout"])
    except Exception as exc:
        if getattr(getattr(exc, "code", None), "value", None) in {
            "WRITE_REVOKED",
            "STALE_SESSION",
        }:
            raise
        host.fail(
            "EFFECT_UNKNOWN" if command in WRITES else "CAPABILITY_UNAVAILABLE",
            "No verified reply. Check the profile and hook before another request.",
            reason=type(exc).__name__,
            sent="unknown",
            retry_safe=False,
        )
    if command == "load" and (not data or isinstance(data, str) and not data.strip()):
        host.fail(
            "EFFECT_UNKNOWN",
            "Empty load reply. Inspect status and attach manually before any further action.",
            sent="unknown",
            retry_safe=False,
        )
    timed_out = (
        command == "wait-log"
        and output["returncode"] == 1
        and isinstance(data, dict)
        and data.get("matched") is False
    )
    if output["returncode"] and not timed_out:
        host.fail(
            "EFFECT_UNKNOWN" if command in WRITES else "CAPABILITY_UNAVAILABLE",
            "dcsctl reported failure. Inspect profile state.",
            exit_code=output["returncode"],
            upstream=_safe(output["stderr"]),
            retry_safe=False,
        )
    result = {
        "version": VERSION,
        "profile": profile,
        "exit_code": output["returncode"],
        "time": [began, time.time()],
        "reply": _safe(data),
    }
    if command == "wait-log":
        result.update(offset="from_end", reason="timeout" if timed_out else "match")
    if command in WRITES:
        result.update(
            operation_id=operation,
            accepted=True,
            effect="unverified",
            next="status, then session attach",
            checked_at=began,
            evidence_refs=[evidence.name],
        )
        with evidence.with_suffix(".result.json").open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    k: result[k]
                    for k in (
                        "operation_id",
                        "accepted",
                        "effect",
                        "checked_at",
                        "exit_code",
                    )
                },
                stream,
            )
        if command == "screenshot":
            valid = path.is_file() and not path.is_symlink()
            if valid:
                with path.open("rb") as stream:
                    valid = stream.read(8) == b"\x89PNG\r\n\x1a\n"
            result.update(
                png_header=valid, next="Review the new file on the Windows host."
            )
    return result
