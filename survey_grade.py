import json, requests, numpy as np
from pathlib import Path
from PIL import Image
from io import BytesIO

x, y = json.load(open("tile.json"))["origin"]
bounds = ",".join(f"{v:.2f}" for v in [x - 1250, y - 1250, x + 1250, y + 1250])
r = requests.get(
    "https://service.pdok.nl/rws/actueel-hoogtebestand-nederland/wcs/v1_0",
    params=dict(
        SERVICE="WCS",
        REQUEST="GetCoverage",
        VERSION="1.0.0",
        COVERAGE="dtm_05m",
        CRS="EPSG:28992",
        BBOX=bounds,
        WIDTH=1250,
        HEIGHT=1250,
        FORMAT="GEOTIFF",
    ),
    timeout=120,
)
r.raise_for_status()
im = Image.open(BytesIO(r.content))
print(im.size, im.mode)
np.save("cache/grade.npy", np.array(im))
