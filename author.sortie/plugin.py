"""Strict offline weather edit in a single isolated MCP stdio session."""

import asyncio
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

PLUGIN_NAME = "author.sortie"
PLUGIN_API_VERSION = 1
PIN = "22f195caf020a28fa6877ba3a92470a9178f3e64"
TOOLS = {
    "dcs_miz_open": ["path"],
    "dcs_miz_set_weather": ["sessionId", "temperatureCelsius"],
    "dcs_miz_validate": ["sessionId", "response_format"],
    "dcs_miz_save_as": ["sessionId", "outPath"],
}
TEMP = "/mission/weather/season/temperature"


def decode(result):
    if result.isError:
        raise ValueError("MCP_TOOL_ERROR")
    data = result.structuredContent
    if data is None:
        if len(result.content) != 1 or result.content[0].type != "text":
            raise ValueError("MCP_UNSTRUCTURED_RESULT")
        data = json.loads(result.content[0].text)
    if not isinstance(data, dict):
        raise ValueError("MCP_BAD_JSON")
    return data


async def edit(client, cwd, temperature):
    from jsonschema import validate

    await client.initialize()
    offered = {
        tool.name: tool.inputSchema for tool in (await client.list_tools()).tools
    }
    for tool, fields in TOOLS.items():
        if not set(fields) <= set(offered.get(tool, {}).get("properties", {})):
            return {"error": "MISSING_TOOL_OR_SCHEMA", "tool": tool}
    if temperature is None:
        return {"schemas": {k: offered[k] for k in TOOLS}}

    async def call(name, **args):
        validate(args, offered[name])
        return decode(await client.call_tool(name, args))

    source = cwd / "copy.miz"
    output = cwd / "result.miz"
    opened = await call("dcs_miz_open", path=str(source))
    sid = opened["sessionId"]
    if (
        not sid
        or opened["sourceDigest"] != hashlib.sha256(source.read_bytes()).hexdigest()
    ):
        return {"error": "INPUT_DIGEST_MISMATCH"}
    changed = await call(
        "dcs_miz_set_weather", sessionId=sid, temperatureCelsius=temperature
    )
    check = await call("dcs_miz_validate", sessionId=sid, response_format="json")
    if changed.get("ok") is False or check.get("ok") is not True or check.get("errors"):
        return {"error": "VALIDATION_BLOCKED", "validation": check}
    saved = await call("dcs_miz_save_as", sessionId=sid, outPath=str(output))
    if (
        saved.get("saved") is not True
        or saved.get("validation", {}).get("ok") is not True
    ):
        return {"error": "NOT_SAVED", "validation": saved.get("validation")}
    if Path(saved["outPath"]) != output or output.is_symlink() or not output.is_file():
        return {"error": "OUTPUT_PATH_MISMATCH"}
    if saved["digest"] != hashlib.sha256(output.read_bytes()).hexdigest():
        return {"error": "OUTPUT_DIGEST_MISMATCH"}
    return {
        "saved": True,
        "digest": saved["digest"],
        "source_digest": opened["sourceDigest"],
        "validation": check,
        "temperature": temperature,
    }


async def worker():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    cwd = Path.cwd()
    params = StdioServerParameters(
        command=sys.argv[1],
        args=[sys.argv[2], "--tools", ",".join(TOOLS)],
        cwd=str(cwd),
        env={
            "DCS_MISSION_OUTPUT_DIR": str(cwd),
            "DCS_MCP_UPDATE_CHECK": "off",
            "DCS_MCP_STATE_DIR": "off",
        },
    )
    async with asyncio.timeout(40):
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as client:
                return await edit(client, cwd, json.loads(sys.argv[3]))


def invoke(host, command, args):
    if command not in ("probe", "weather"):
        host.fail("COMMAND_NOT_FOUND", "Use probe or weather.")
    for name in ("python", "node", "server"):
        path = Path(args.get(name, ""))
        if not path.is_absolute() or not path.is_file():
            host.fail("CAPABILITY_UNAVAILABLE", "Supply an absolute path for " + name)
    temperature = None
    with tempfile.TemporaryDirectory(dir=host.workspace) as tmp:
        cwd = Path(tmp)
        if command == "weather":
            source = Path(args["path"])
            output = Path(args["output"])
            if (
                not source.is_absolute()
                or not output.is_absolute()
                or output.suffix.lower() != ".miz"
                or output.exists()
                or output.is_symlink()
            ):
                host.fail("RESOURCE_BUSY", "Use absolute paths and a new .miz output.")
            temperature = args["temperature"]
            if type(temperature) not in (float, int) or not -60 <= temperature <= 60:
                host.fail("INVALID_ARGUMENT", "Temperature must be -60 to +60 Celsius.")
            before = host.call(
                "mission", "inspect", {"path": str(source), "readback": False}
            )
            if (
                before["checks"]["archive"] != "pass"
                or before["checks"]["lua"] != "pass"
            ):
                host.fail(
                    "INVALID_ARGUMENT",
                    "Source archive or data table unavailable.",
                    checks=before["checks"],
                )
            raw = source.read_bytes()
            if hashlib.sha256(raw).hexdigest() != before["output_digest"]:
                host.fail("RESOURCE_BUSY", "Source changed.")
            (cwd / "copy.miz").write_bytes(raw)
        result = host.run(
            [
                args["python"],
                "-I",
                str(host.root / "plugin.py"),
                args["node"],
                args["server"],
                json.dumps(temperature),
            ],
            cwd,
            timeout=55,
        )
        if result["returncode"]:
            host.fail(
                "CAPABILITY_UNAVAILABLE",
                "Sortie worker failed.",
                exit=result["returncode"],
                reason=result["stderr"][-160:],
            )
        try:
            report = json.loads(result["stdout"])
        except ValueError:
            host.fail(
                "CAPABILITY_UNAVAILABLE", "MCP protocol or worker stdout was invalid."
            )
        if report.get("error"):
            host.fail("CAPABILITY_UNAVAILABLE", "Offline edit blocked.", report=report)
        if command == "probe":
            return report
        query = {
            "base": str(source),
            "parent_digest": before["output_digest"],
            "output_digest": report["digest"],
            "expect": {TEMP: temperature},
            "allow": [TEMP],
            "derived_members": ["theatre"],
            "contract": args.get("contract"),
        }
        candidate = cwd / "result.miz"
        if report.get("source_digest") != before["output_digest"]:
            host.fail("RESOURCE_BUSY", "MCP opened a different source.")

        def require_valid(checked, phase):
            rows = [d for d in checked["differences"] if d["category"] == "semantic"]
            if (
                any(
                    checked["checks"][k] != "pass"
                    for k in ("archive", "lua", "pydcs", "contract")
                )
                or checked["parent_digest"] != query["parent_digest"]
                or checked["output_digest"] != report["digest"]
                or checked["unexpected"]
                or checked["violations"]
                or checked["changes_requested"] != [TEMP]
                or len(rows) != 1
                or rows[0]["path"] != TEMP
                or type(rows[0]["old"]) not in (float, int)
                or rows[0]["old"] == temperature
                or rows[0]["new"] != temperature
            ):
                host.fail(
                    "INVALID_ARGUMENT",
                    "Expected one verified temperature change.",
                    phase=phase,
                    checks=checked["checks"],
                    differences=checked["differences"][:12],
                    violations=checked["violations"],
                    objects=checked["objects"],
                )

        checked = host.call("mission", "verify", {"path": str(candidate), **query})
        require_valid(checked, "verify")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as stage:
            file = Path(stage) / "result.miz"
            file.write_bytes(candidate.read_bytes())
            if (
                source.read_bytes() != raw
                or hashlib.sha256(file.read_bytes()).hexdigest() != report["digest"]
            ):
                host.fail("RESOURCE_BUSY", "File changed before publication.")
            try:
                os.link(file, output)
            except FileExistsError:
                host.fail("RESOURCE_BUSY", "Another writer claimed the output.")
        try:
            receipt = host.call(
                "mission",
                "record",
                {
                    "path": str(output),
                    **query,
                    "tool": PLUGIN_NAME,
                    "version": PIN,
                    "evidence": [report],
                },
            )
            require_valid(receipt, "record")
            if (
                any(
                    receipt[k] != checked[k]
                    for k in (
                        "differences",
                        "derived_changes",
                        "invariants",
                        "members",
                        "checks",
                    )
                )
                or json.loads(output.with_name(receipt["sidecar"]).read_bytes())
                != receipt
                or receipt["evidence"] != [report]
                or source.read_bytes() != raw
                or hashlib.sha256(output.read_bytes()).hexdigest() != report["digest"]
            ):
                raise ValueError("Preflight, receipt, evidence or file bytes disagree")
        except Exception as exc:
            host.fail(
                "INVALID_ARGUMENT",
                "Output published but unverified. Preserve it for review.",
                phase="record",
                output=str(output),
                reason=str(exc)[:320],
            )
        return {"artifact": receipt, "edit": report}


if __name__ == "__main__":
    try:
        response = asyncio.run(worker())
    except Exception as exc:
        while isinstance(exc, BaseExceptionGroup):
            exc = exc.exceptions[0]
        response = {"error": type(exc).__name__, "reason": str(exc)[:200]}
    print(json.dumps(response))
