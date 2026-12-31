# Agentic strict compiler

Install Python 3.12 in an independent environment and run its Python with `-m pip install -r requirements.txt` from this folder. Only the base compiler and its dependencies are needed. Use Core with authoring installed for independent readback.

From Core 2.1, check `addons source` and run `sh start.sh use author.agentic` after reviewing the package. Use `.\start.bat` on Windows and pass JSON via `--args-json "@request.json"` when needed.

```sh
sh start.sh --args-json '{"id":"author.agentic","command":"compile","args":{"python":"/opt/agentic/bin/python","output":"/tmp/agentic-new.miz","aircraft":"J-11A","markers":true}}' addons run
```

Adjust absolute paths to the selected environment. Use probe with just python for versions, schema for MissionSpec JSON schema and examples without parameters for all four inputs. To use mission.json directly, pass its JSON object as spec instead of aircraft. A schema index is included. Speeds use km/h and altitudes use metres. A null modulation keeps the numeric pydcs default. Explicit FM is blocked pending a verified cross-tool mapping. Unknown fields are returned for review. Only provide trusted source specifications. External script file references require native use.

The normal worker calls [MissionAssembler](https://github.com/Gesso64/DCS-Agentic-Mission-Editor/blob/fea296ab99698ff5ab0461cce3b13296d09fe7a4/src/dcs_agentic/pipeline/assembler.py) with strict and validate enabled, then save once. With markers it calls assemble once and attaches two inert resources via pydcs before saving. For a native run in a fresh directory with mission.json and no candidate.miz, use

```python
import json
from pathlib import Path
from dcs_agentic.schemas import MissionSpec
from dcs_agentic.pipeline.assembler import MissionAssembler
builder = MissionAssembler(MissionSpec.model_validate(json.loads(Path("mission.json").read_text())), strict=True, validate=True)
builder.save("candidate.miz")
print(builder.report.issues)
```

Keep the original Spec and report. If compilation fails, resolve each schema or builder error, or choose Core mission create explicitly for a baseline. A candidate never establishes live readiness.

## Update or remove

Use `addons disable` and then `addons remove` with `{"id":"author.agentic"}` to unregister. For upgrades, disable and clean up the previous version, import with `replace=true` and review the new plan. Keep the external installation and private outputs separate.
