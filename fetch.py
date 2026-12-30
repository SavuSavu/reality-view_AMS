import requests, json, concurrent.futures as cf
from pathlib import Path
from io import BytesIO
from PIL import Image
from pyproj import Transformer
from shapely.geometry import shape, box, mapping
from shapely.ops import transform
from collections import Counter
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def get(url, path, **params):
    p = Path(path)
    if not p.exists():
        s = requests.Session()
        s.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=4, backoff_factor=1, status_forcelist=[429, 502, 503, 504]
                )
            ),
        )
        r = s.get(url, params=params, timeout=60)
        r.raise_for_status()
        if p.suffix == ".jpg":
            with Image.open(BytesIO(r.content)) as im:
                if im.format != "JPEG" or im.size != (
                    params["width"],
                    params["height"],
                ):
                    raise ValueError("Unexpected WMS image")
                im.load()
        else:
            r.json()
        tmp = p.with_suffix(".part")
        tmp.write_bytes(r.content)
        tmp.replace(p)
    return p


Path("cache").mkdir(exist_ok=True)
api = "https://api.data.amsterdam.nl/panorama/panoramas/"
seed = json.loads(
    get(api + "TMX7315120208-000038_pano_0000_000232/", "seed.json").read_text()
)
lon, lat, _ = seed["geometry"]["coordinates"]
proj = Transformer.from_crs(4326, 28992, always_xy=True).transform
X, Y = proj(lon, lat)
half = 250
bounds = ",".join(
    map(lambda v: format(v, ".2f"), [X - half, Y - half, X + half, Y + half])
)


def local(x, y, *_):
    a, b = proj(float(x), float(y))
    return round(a - X, 3), round(b - Y, 3)


def aerial():
    get(
        "https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0",
        "ortho.jpg",
        service="WMS",
        request="GetMap",
        version="1.1.1",
        layers="2025_orthoHR",
        srs="EPSG:28992",
        bbox=bounds,
        width=2048,
        height=2048,
        format="image/jpeg",
        styles="",
    )


def layer(name):
    url = f"https://api.pdok.nl/kadaster/bgt/ogc/v1/collections/{name}/items?bbox=4.9578,52.3801,4.9655,52.3849&limit=1000&f=json"
    out = []
    i = 0
    while url:
        d = json.loads(get(url, f"cache/{name}{i}.json").read_text())
        i += 1
        for f in d["features"]:
            if f["properties"].get("eind_registratie") or f["properties"].get(
                "termination_date"
            ):
                continue
            p = f["properties"]
            g = (
                transform(local, shape(f["geometry"])).buffer(0)
                if "Polygon" in f["geometry"]["type"]
                else transform(local, shape(f["geometry"]))
            )
            g = g.intersection(box(-half, -half, half, half))
            if not g.is_empty:
                out.append(
                    [
                        p.get("functie") or p.get("plus_type") or p.get("type"),
                        mapping(g),
                    ]
                )
        url = next((l["href"] for l in d["links"] if l["rel"] == "next"), None)
    print(name, len(out), Counter(a for a, b in out))
    return out


def cameras():
    url = api + f"?near={lon},{lat}&radius=355&page_size=1000"
    out = []
    i = 0
    while url:
        d = json.loads(get(url, f"cache/cams{i}.json").read_text())
        i += 1
        for c in d["_embedded"]["panoramas"]:
            x, y = local(*c["geometry"]["coordinates"])
            if max(abs(x), abs(y)) <= half:
                out.append(
                    [
                        x,
                        y,
                        c["heading"],
                        c["timestamp"],
                        c["_links"]["equirectangular_medium"]["href"],
                    ]
                )
        url = d["_links"]["next"]["href"]
    print(Counter(c[3][:4] for c in out))
    return out


with cf.ThreadPoolExecutor(5) as pool:
    a = pool.submit(aerial)
    c = pool.submit(cameras)
    names = [
        "pand",
        "wegdeel",
        "vegetatieobject_punt",
        "waterdeel",
        "paal",
        "begroeidterreindeel",
    ]
    data = dict(zip(names, pool.map(layer, names)))
    data.update(origin=[X, Y], size=500, cameras=c.result())
    a.result()
    Path("tile.json").write_text(json.dumps(data, separators=(",", ":")))
