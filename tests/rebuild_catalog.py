"""Build the distribution index without importing Core or executing package code."""

import argparse
import hashlib
import json
from pathlib import Path

tree = Path(__file__).resolve().parents[1]


def index(file):
    m = json.loads(file.read_bytes())
    if m["id"] != file.parent.name:
        raise ValueError("Manifest directory must match id")
    names = {
        "addon.json",
        *m.get("files", []),
        *m.get("examples", []),
        *m.get("skills", []),
    }
    hashes = {}
    for name in sorted(names):
        path = file.parent / name
        if not path.resolve().is_relative_to(file.parent) or path.is_symlink():
            raise ValueError(name)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return dict(
        m,
        source="DCS-Harness-Addons/" + m["id"],
        path=m["id"],
        digest=digest,
        hashes=hashes,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", help="Compatibility argument, no longer needed")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    path = tree / "catalog.json"
    old = json.loads(path.read_bytes())
    expected = dict(
        old,
        version="1.1.0rc1",
        packages=[index(f) for f in sorted(tree.glob("*/addon.json"))],
    )
    if options.check:
        if expected != old:
            raise SystemExit("Catalog is stale")
    else:
        path.write_text(
            json.dumps(expected, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
