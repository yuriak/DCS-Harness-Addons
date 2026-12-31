"""Build a private regression fixture for training.timer in an empty output path."""

import json
import math
import sys
import tempfile
from pathlib import Path

from dcs.mapping import Point
from dcs.mission import Mission
from dcs.planes import plane_map
from dcs.task import Nothing


def build(output):
    output = Path(output)
    if output.suffix.lower() != ".miz" or output.exists():
        raise ValueError("Choose a new .miz candidate.")
    config = json.loads(
        (Path(__file__).resolve().parents[2] / "training.timer" / "course.json").read_text(encoding="utf-8")
    )
    m = Mission()
    s = config["start"]
    group = m.flight_group_inflight(
        m.country("Russia"),
        config["group"],
        plane_map[config["aircraft"]],
        Point(s["x"], s["z"], m.terrain),
        s["altitude"],
        s["speed_kmh"],
        Nothing,
    )
    player = group.units[0]
    player.name = config["unit"]
    player.set_player()
    first = config["gates"][0]
    player.psi = -math.atan2(first["z"] - s["z"], first["x"] - s["x"])
    player.heading = -math.degrees(player.psi)
    for i, gate in enumerate(config["gates"], 1):
        group.add_waypoint(
            Point(gate["x"], gate["z"], m.terrain),
            (gate["low"] + gate["high"]) / 2,
            s["speed_kmh"],
            f"Gate {i}",
        )
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        path = Path(temp) / "course.miz"
        m.save(str(path))
        warnings = Mission().load_file(str(path))
        print("Read-back diagnostics", *warnings)
        with output.open("xb") as stream:
            stream.write(path.read_bytes())


if __name__ == "__main__":
    build(sys.argv[1])
