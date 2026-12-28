# Sortie offline edit

Use a fresh Python 3.12 environment with `python -m pip install -r requirements.txt`. In a separate [Sortie checkout](https://github.com/sharRahul/dcs-sortie-mcp/tree/22f195caf020a28fa6877ba3a92470a9178f3e64) at the pinned revision use Node 24, run `npm ci --ignore-scripts --no-audit --no-fund` then `./node_modules/.bin/tsc` (on Windows use tsc.cmd). Use absolute paths visible to the resident. Start with a fresh 20°C Core or strict Agentic source.

```sh
python tools/src/py/dcs_harness.py --args-json '{"id":"author.sortie","command":"weather","args":{"python":"/opt/mcp/bin/python","node":"/opt/node/bin/node","server":"/opt/sortie/dist/index.js","path":"/tmp/first.miz","output":"/tmp/cold.miz","temperature":13}}' addons run
```

Probe takes only python, node and server. It discovers schemas through the [official Python SDK](https://github.com/modelcontextprotocol/python-sdk/tree/v1.19.0). The weather worker uses one stdio session, a temporary checked copy and a new output. It verifies input and output hashes and retains validation details. Only the exact temperature field is allowed. The default Core diff reports a new root `theatre` file. Weather explicitly asks Core to account for this single addition when its raw bytes exactly match both internal map names in UTF-8. The original byte change and ID remain in the report. Any edited map, changed script, unexpected slot, or missing object readback blocks publication. Inspect a separate diagnostic copy if the editor normalizes other fields. No live hook, forced save or overwrite is requested.

For native use edit mcp.json locally and point output at an empty private folder. In one session call dcs_miz_open with the absolute copy path, dcs_miz_set_weather with its sessionId and temperatureCelsius=13, dcs_miz_validate with sessionId and response_format=json, then dcs_miz_save_as with sessionId and a fresh outPath. Compare the actual returned file in Core. Unfinished work may remain even after saved=true. Exit the MCP client to release its child.

For missing difficulty, isPilotControlVehicles or unit speed, inspect which creation path produced the file. Avoid simplified new-group generation for this edit. INVALID_FUEL can reflect a numeric string. Preserve its raw form. RADIO_MODULATION_INVALID can reflect textual AM. Use null modulation during initial authoring only for default AM. Keep explicitly requested FM for manual review.

## Independent readback

Use the input and output from the example. Add the same aircraft and startup contract to the weather request and to verification if your mission requires them.

```sh
python tools/src/py/dcs_harness.py --backend direct --args-json '{"base":"/tmp/first.miz","path":"/tmp/cold.miz","derived_members":["theatre"],"allow":["/mission/weather/season/temperature"],"expect":{"/mission/weather/season/temperature":13}}' mission verify
```

Compare `parent_digest`, `output_digest`, `differences` and `derived_changes` with the recorded sidecar and the MCP digest. Require archive, Lua, pydcs and contract to pass. Live remains skipped. A failed final registration leaves a review-only copy. Inspect it separately and choose a fresh name for another attempt.

Version 1.0.1 pins Pydantic 2.12.5 because MCP 1.19 imports a helper removed in Pydantic 2.14.4. Rebuild this isolated environment and review the new package digest. On the pinned editor a numeric fuel string may survive unchanged. Inspect Core warnings for the original representation.

## Local lifecycle

From Core use `addons import` with a path to this folder, then `addons plan` with id `author.sortie`. Review the listed source and effects and pass that id and the exact digest as trust to `addons enable`. Use `addons disable` and then `addons remove` with the same id to unregister. For updates disable, import with replace set to true and review the new plan. Keep private outputs and independent installations under player control.
