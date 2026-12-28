# Aigle independent archive layer

Use Python 3.12 in a fresh environment. Install with that Python and `-m pip install -r requirements.txt`. Keep its executable separate from the Core environment. Use probe with python only, then

```sh
python tools/src/py/dcs_harness.py --args-json '{"id":"author.aigle","command":"inspect","args":{"python":"/opt/aigle/bin/python","path":"/tmp/candidate.miz"}}' addons run
```

Replace paths with your own. The worker runs [inspect_miz](https://github.com/Aigle-2/dcs-mission-harness/blob/3521489d4bc687b1d3432e3a9cc5772ee4f870ea/src/dcs_harness/archives.py) on an isolated copy. Native invocation from a clean folder containing copy.miz is `/opt/aigle/bin/python -I -c 'from pathlib import Path; from dcs_harness.archives import inspect_miz; print(inspect_miz(Path("copy.miz")))' `. Avoid the colliding console script. Members over 8 MiB or total expansion over 64 MiB block this layer. Keep the original and report the block. The object, contract and runtime layers require their own checks.

## Local lifecycle

From Core use `addons import` with a path to this folder, then `addons plan` with id `author.aigle`. Review the listed source and effects and pass that id and the exact digest as trust to `addons enable`. Use `addons disable` and then `addons remove` with the same id to unregister. For updates disable, import with replace set to true and review the new plan. Keep private outputs and independent installations under player control.
