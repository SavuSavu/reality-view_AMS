import json, shapely as sh, numpy as np
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import shape

proj = Transformer.from_crs(4326, 28992, always_xy=True)
origin = json.load(open("tile.json"))["origin"]
p = np.array(json.load(open("district/course.json"))["points"])
line = sh.LineString(p[:, [0, 2]] * [1, -1])
by = {}
for path in Path("cache").glob("wide*.json"):
    if path.name == "wideroads.json":
        continue
    for f in json.loads(path.read_bytes())["features"]:
        a = f["properties"]
        k = a.get("functie", "") or ""
        if (
            a.get("eind_registratie")
            or a.get("termination_date")
            or not k.startswith("rijbaan")
        ):
            continue
        g = sh.transform(
            shape(f["geometry"]), lambda xy: np.stack(proj.transform(*xy.T), 1) - origin
        )
        cut = line.intersection(g)
        if cut.length > 0.01:
            by.setdefault((k, a.get("relatieve_hoogteligging")), []).append(cut)
for k, v in by.items():
    g = sh.union_all(v)
    print(k, g.length, g.bounds)
