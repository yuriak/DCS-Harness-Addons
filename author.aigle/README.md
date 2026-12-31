# Aigle independent archive layer

Use Python 3.12 in a fresh environment. Install with that Python and `-m pip install -r requirements.txt`. Keep its executable separate from the Core environment.

From Core 2.1, check `addons source` and run `sh start.sh use author.aigle` after reviewing the package. Use `.\start.bat` on Windows and pass JSON via `--args-json "@request.json"` when needed.

```sh
sh start.sh --args-json '{"id":"author.aigle","command":"inspect","args":{"python":"/opt/aigle/bin/python","path":"/tmp/candidate.miz"}}' addons run
```

Replace paths with your own. For a version check, call `probe` with just `python`. The worker runs [inspect_miz](https://github.com/Aigle-2/dcs-mission-harness/blob/3521489d4bc687b1d3432e3a9cc5772ee4f870ea/src/dcs_harness/archives.py) on an isolated copy. Native invocation from a clean folder containing copy.miz is `/opt/aigle/bin/python -I -c 'from pathlib import Path; from dcs_harness.archives import inspect_miz; print(inspect_miz(Path("copy.miz")))' `. Avoid the colliding console script. Members over 8 MiB or total expansion over 64 MiB block this layer. Keep the original and report the block. The object, contract and runtime layers require their own checks.

## Update or remove

Use `addons disable` and then `addons remove` with `{"id":"author.aigle"}` to unregister. For upgrades, disable and clean up the previous version, import with `replace=true` and review the new plan. Keep the external installation and private outputs separate.
