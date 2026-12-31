"""Build a private regression fixture for game.director in an empty output path."""

import json
import sys
import tempfile
from pathlib import Path

from dcs.mapping import Point
from dcs.mission import Mission, StartType
from dcs.planes import plane_map
from dcs.task import Nothing


def build(output):
    output = Path(output)
    if output.suffix.lower() != ".miz" or output.exists():
        raise ValueError("Choose a new .miz candidate.")
    cfg = json.loads(
        (Path(__file__).resolve().parents[2] / "game.director" / "scenario.json").read_text(encoding="utf-8")
    )
    m = Mission()
    country = m.country("Russia")
    home = m.terrain.airports[cfg["airfield"]]
    player = m.flight_group_inflight(
        country,
        cfg["player"],
        plane_map[cfg["player_type"]],
        Point(-231000, 480000, m.terrain),
        2800,
        576,
        Nothing,
    )
    player.units[0].name = cfg["player_unit"]
    player.units[0].set_player()
    player.add_waypoint(Point(-210000, 480000, m.terrain), 2800, 576)
    player.land_at(home)
    courier = m.flight_group_from_airport(
        country,
        cfg["reserve"],
        plane_map[cfg["reserve_type"]],
        home,
        Nothing,
        StartType.Cold,
    )
    courier.units[0].name = cfg["reserve_unit"]
    courier.late_activation = True
    courier.uncontrolled = True
    courier.add_waypoint(Point(-210000, 487000, m.terrain), 2200, 450)
    courier.add_waypoint(Point(-230000, 480000, m.terrain), 2200, 450)
    courier.land_at(home)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        path = Path(temp) / "harbor.miz"
        m.save(str(path))
        warnings = Mission().load_file(str(path))
        print("Read-back diagnostics", *warnings)
        with output.open("xb") as stream:
            stream.write(path.read_bytes())


if __name__ == "__main__":
    build(sys.argv[1])
