import json, requests, concurrent.futures as cf
from pathlib import Path
from PIL import Image
from io import BytesIO

x, y = json.load(open("tile.json"))["origin"]


def fetch(ij):
    i, j = ij
    p = Path(f"cache/air{i}_{j}.jpg")
    if not p.exists():
        a = x + i * 500 - 250
        b = y + j * 500 - 250
        r = requests.get(
            "https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0",
            params=dict(
                service="WMS",
                request="GetMap",
                version="1.1.1",
                layers="2025_orthoHR",
                srs="EPSG:28992",
                bbox=f"{a},{b},{a+500},{b+500}",
                width=1024,
                height=1024,
                format="image/jpeg",
                styles="",
            ),
            timeout=90,
        )
        r.raise_for_status()
        Image.open(BytesIO(r.content)).verify()
        p.write_bytes(r.content)
    return p


with cf.ThreadPoolExecutor(3) as pool:
    list(
        pool.map(fetch, [(i, j) for i in range(-2, 3) for j in range(-2, 3) if i or j])
    )
