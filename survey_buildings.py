import json, requests, shapely as s, numpy as np
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import shape

proj = Transformer.from_crs(4326, 28992, always_xy=True)
origin = json.load(open("tile.json"))["origin"]
buildings = []
url = "https://api.pdok.nl/kadaster/bgt/ogc/v1/collections/pand/items?bbox=4.941,52.372,4.982,52.394&limit=1000&f=json"
for i in range(30):
    p = Path(f"cache/outer{i}.json")
    if not p.exists():
        r = requests.get(url, timeout=90)
        r.raise_for_status()
        p.write_bytes(r.content)
    data = json.loads(p.read_bytes())
    print(i, len(data["features"]), flush=True)
    for f in data["features"]:
        a = f["properties"]
        if a.get("eind_registratie") or a.get("termination_date"):
            continue
        g = s.transform(
            shape(f["geometry"]), lambda xy: np.stack(proj.transform(*xy.T), 1) - origin
        )
        buildings.append(g.simplify(0.25))
    url = next((l["href"] for l in data["links"] if l["rel"] == "next"), None)
    if not url:
        break
Path("cache/outer.json").write_text(s.to_geojson(s.GeometryCollection(buildings)))
