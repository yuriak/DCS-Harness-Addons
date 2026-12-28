"""Refresh the local distribution index from reviewed files. Pass --core explicitly."""

import argparse, json, sys, tempfile
from pathlib import Path

tree = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--core", required=True, type=Path)
parser.add_argument("--check", action="store_true")
options = parser.parse_args()
sys.path.insert(0, str(options.core.resolve() / "tools/src/py"))
from dcs_harness_runtime.packages import read_tree, pack

path = tree / "catalog.json"
catalog = json.loads(path.read_text(encoding="utf8"))
packages = []
with tempfile.TemporaryDirectory() as tmp:
    for manifest in sorted(tree.glob("*/addon.json")):
        folder = manifest.parent
        record = read_tree(folder)[0]
        assert record["manifest"]["id"] == folder.name
        archive = Path(tmp) / (folder.name + ".zip")
        assert pack(folder, archive) == record == read_tree(archive)[0]
        packages.append(
            dict(
                record["manifest"],
                source=catalog["distribution"] + "/" + folder.name,
                path=folder.name,
                digest=record["digest"],
                hashes=record["hashes"],
            )
        )
        print(folder.name, record["digest"])
new = dict(catalog, packages=packages)
if options.check:
    if new != catalog:
        raise SystemExit("Catalog does not match the reviewed files")
else:
    path.write_text(
        json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
