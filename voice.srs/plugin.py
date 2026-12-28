"""Bounded same-frequency serialization. No audio generation or credentials here."""

import threading
import time
from collections import deque
from contextlib import contextmanager
from xml.sax.saxutils import escape

PLUGIN_NAME = "voice.srs"
PLUGIN_API_VERSION = 1
PAUSE_SAFE = True
SERVICE = "dcs.srs.v0.SrsService"
_condition = threading.Condition()
_queues = {}
_cancelled = {}


def _rpc(host, method, request):
    return host.call(
        "grpc",
        "call",
        {"service": SERVICE, "method": method, "request": request, "timeout": 5},
    )


def _clients(host):
    clients = _rpc(host, "GetClients", {}).get("clients", [])
    return [
        {
            "unit": row.get("unit", {}).get("name"),
            "group_id": row.get("unit", {}).get("group", {}).get("id"),
            "coalition": row.get("unit", {}).get("coalition"),
            "frequencies": [int(hz) for hz in row.get("frequencies", [])],
        }
        for row in clients
    ]


def cleanup(host):
    with _condition:
        for queue in _queues.values():
            for key, owner in queue:
                if owner == host.owner:
                    _cancelled[key] = True
        _condition.notify_all()


def _check(host, epoch, generation, key, deadline):
    if epoch is None or host.epoch != epoch:
        host.fail("STALE_SESSION", "Session changed. Recheck the listener.")
    if key in _cancelled or host.muted or host.paused or host.generation != generation:
        host.fail("WRITE_REVOKED", "Voice is muted or this instance was revoked.")
    if time.monotonic() >= deadline:
        host.fail("EXPIRED", "Queued transmission expired.")


@contextmanager
def _lane(host, hz):
    epoch, key, deadline = host.epoch, object(), time.monotonic() + 12
    generation = host.generation
    lane = epoch, hz
    with _condition:
        if sum(map(len, _queues.values())) >= 32:
            host.fail("RESOURCE_BUSY", "Radio queue full.")
        queue = _queues.setdefault(lane, deque())
        queue.append((key, host.owner))
    try:
        with _condition:
            while queue[0][0] is not key:
                _check(host, epoch, generation, key, deadline)
                _condition.wait(0.1)
        _check(host, epoch, generation, key, deadline)
        yield lambda: _check(host, epoch, generation, key, deadline)
    finally:
        with _condition:
            queue.remove((key, host.owner))
            _cancelled.pop(key, None)
            if not queue:
                del _queues[lane]
            _condition.notify_all()


def _code(exc):
    code = getattr(exc, "code", None)
    return getattr(code, "value", code) or type(exc).__name__


def invoke(host, command, args):
    if command == "probe":
        return host.call("grpc", "describe", {"service": SERVICE, "method": "Transmit"})
    if command == "clients":
        return {"clients": _clients(host)}
    if command != "say":
        host.fail("COMMAND_NOT_FOUND", "Use probe, clients or say.")
    text, side, hz = args.get("text"), args.get("coalition"), args.get("frequency")
    group = args.get("group_id")
    if (
        side not in ("red", "blue")
        or type(hz) is not int
        or not 1_000_000 <= hz <= 1_000_000_000
        or type(group) is not int
        or group <= 0
        or not isinstance(text, str)
        or not 1 <= len(text.strip()) <= 160
        or not text.isprintable()
        or len(text) > 160
    ):
        host.fail(
            "INVALID_ARGUMENT",
            "Provide a group_id, red or blue, Hz and up to 160 printable characters.",
        )
    coalition = "COALITION_" + side.upper()
    payload = {
        "frequency": hz,
        "ssml": escape(text),
        "plaintext": text,
        "async": False,
        "coalition": coalition,
        "srs_client_name": "Harness-" + host.owner[-32:],
    }
    if "provider" in args:
        if args["provider"] not in ("win", "azure", "aws", "gcloud"):
            host.fail(
                "INVALID_ARGUMENT", "Select a configured provider or omit provider."
            )
        payload[args["provider"]] = {}
    if "position" in args:
        pos = args["position"]
        if (
            not isinstance(pos, dict)
            or set(pos) != {"lat", "lon", "alt"}
            or any(
                type(pos[k]) not in (int, float) or not -limit <= pos[k] <= limit
                for k, limit in (("lat", 90), ("lon", 180), ("alt", 100000))
            )
        ):
            host.fail(
                "INVALID_ARGUMENT", "Position requires decimal degrees and MSL metres."
            )
        payload["position"] = pos
    record = {
        "frequency": hz,
        "group_id": group,
        "heard": "unverified",
        "text_visible": "unverified",
        "voice_accepted": False,
        "text_accepted": False,
        "epoch": host.epoch,
    }
    with _lane(host, hz) as check:
        try:
            clients = _clients(host)
        except Exception as exc:
            if _code(exc) not in (
                "CAPABILITY_UNAVAILABLE",
                "GRPC_CALL_FAILED",
                "GRPC_CONNECTION_FAILED",
            ):
                raise
            reason = _code(exc)
        else:
            matching = [
                c
                for c in clients
                if c["group_id"] == group and c["coalition"] == coalition
            ]
            reason = (
                "no_clients"
                if not clients
                else "no_group_listener"
                if not matching
                else "not_tuned"
            )
            if any(hz in c["frequencies"] for c in matching):
                check()
                try:
                    result = _rpc(host, "Transmit", payload)
                except Exception as exc:
                    if _code(exc) in ("WRITE_REVOKED", "STALE_SESSION", "EXPIRED"):
                        raise
                    if _code(exc) != "CAPABILITY_UNAVAILABLE":
                        host.fail(
                            "EFFECT_UNKNOWN",
                            "Check radio, events and logs. Do not resend automatically.",
                            sent="unknown",
                            retry_safe=False,
                            reason=_code(exc),
                        )
                    reason = _code(exc)
                else:
                    return dict(
                        record,
                        voice_accepted=True,
                        duration_ms=result.get("duration_ms"),
                        transport="SRS",
                        effect="unverified",
                    )
        check()
        host.call("f10", "send", {"group_id": group, "scope": "group", "text": text})
        return dict(
            record,
            transport="F10",
            text_accepted=True,
            reason=reason,
            effect="unverified",
        )
