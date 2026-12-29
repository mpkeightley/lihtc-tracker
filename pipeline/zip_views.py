"""Build local navigation extents. This index contains no HUD designations."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import pyogrio

ROOT = Path(__file__).resolve().parents[1]


def build(postal_file):
    census = "zip://" + (ROOT / "pipeline/data/dda/tl_2020_us_zcta520.zip").as_posix()
    ids, boxes = pyogrio.read_bounds(census)
    attributes = pyogrio.read_dataframe(census, read_geometry=False, fid_as_index=True)
    views = {}
    for fid, (west, south, east, north) in zip(ids, boxes.T):
        row = attributes.loc[fid]
        coords = [south, west, north, east]
        if east - west > 180:  # Aleutian Islands crossing the date line
            coords = [float(row.INTPTLAT20), float(row.INTPTLON20)]
        views[row.ZCTA5CE20] = [round(float(c), 5) for c in coords]
    assert len(views) == len(ids) and len(ids) > 33000
    print(len(views), "Census areas")
    with ZipFile(postal_file) as archive:
        for line in archive.read("US.txt").decode().splitlines():
            fields = line.split("\t")
            code, city, state = fields[1], fields[2], fields[4]
            if not state or not code.isdigit() or len(code) != 5:
                continue
            if code not in views:
                if not fields[9] or not fields[10]:
                    continue
                lat, lon = map(float, fields[9:11])
                if not (15 < lat < 73 and -180 <= lon <= 180):
                    continue
                views[code] = [lat, lon]
            if len(views[code]) in (2, 4):
                views[code].append(city + ", " + state)
    for view in views.values():
        if len(view) in (2, 4):
            view.append("")
    print(len(views), "total ZIP views", views["22039"])
    (ROOT / "web/data/zip-views.json").write_text(
        json.dumps(views, sort_keys=True, separators=(",", ":"), allow_nan=False), encoding="utf8")


if __name__ == "__main__":
    build(sys.argv[1])
