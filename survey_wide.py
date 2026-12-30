import json, requests, shapely as s, numpy as np
from pathlib import Path
from pyproj import Transformer
from PIL import Image, ImageDraw
from shapely.geometry import shape

proj = Transformer.from_crs(4326, 28992, always_xy=True)
origin = json.load(open("tile.json"))["origin"]
im = Image.new("RGB", (1250, 1250))
d = ImageDraw.Draw(im)
roads = []
url = "https://api.pdok.nl/kadaster/bgt/ogc/v1/collections/wegdeel/items?bbox=4.941,52.372,4.982,52.394&limit=1000&f=json"
for i in range(20):
    p = Path("cache/wide" + (str(i) if i else "") + ".json")
    if not p.exists():
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        p.write_bytes(r.content)
    data = json.loads(p.read_bytes())
    print(i, len(data["features"]), flush=True)
    for f in data["features"]:
        a = f["properties"]
        k = a.get("functie", "") or ""
        if (
            a.get("eind_registratie")
            or a.get("termination_date")
            or not k.startswith("rijbaan")
        ):
            continue
        g = s.transform(
            shape(f["geometry"]), lambda xy: np.stack(proj.transform(*xy.T), 1) - origin
        )
        roads.append(g)
        for part in s.get_parts(g):
            d.polygon(
                [(625 + x * 0.5, 625 - y * 0.5) for x, y in part.exterior.coords],
                fill="white" if "lokale" in k else "orange",
            )
    url = next((l["href"] for l in data["links"] if l["rel"] == "next"), None)
    if not url:
        break
for i in range(25, 1250, 100):
    d.text((i, 625), str(2 * i - 1250), "red")
    d.text((625, i), str(1250 - 2 * i), "red")
im.save("cache/wide.png")
Path("cache/wideroads.json").write_text(
    s.to_geojson(s.union_all(roads, grid_size=0.01))
)
