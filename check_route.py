import json, shapely as sh, numpy as np
from pathlib import Path

p = np.array(json.load(open("district/course.json"))["points"])
line = sh.LineString(p[:, [0, 2]] * [1, -1])
r = sh.from_geojson(Path("cache/wideroads.json").read_text())
region = (
    r.intersection(line.buffer(15)).buffer(0.12, quad_segs=2).buffer(-0.12, quad_segs=2)
)
buildings = sh.get_parts(sh.from_geojson(Path("cache/outer.json").read_text()))
print(line.length, line.is_simple, line.distance(region.boundary))
assert line.is_simple and region.covers(line.buffer(1.35))
assert not sh.intersects(buildings, line.buffer(1.35)).any()
assert np.max(np.abs(np.diff(p[:, 1]))) <= 0.05501
