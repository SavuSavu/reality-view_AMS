"""Convert AHN WCS grids to a portable north-up elevation input in metres."""

from pathlib import Path
import json, requests
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
import shapely as sh


def acquire(d):
    x, y = d["origin"]
    s = d["size"] / 2
    n = int(4 * s)
    bounds = ",".join(f"{v:.2f}" for v in [x - s, y - s, x + s, y + s])
    layers = {}
    Path("cache").mkdir(exist_ok=True)
    for kind in ["dtm", "dsm"]:
        path = Path(f"cache/{kind}.tif")
        if not path.exists():
            r = requests.get(
                "https://service.pdok.nl/rws/actueel-hoogtebestand-nederland/wcs/v1_0",
                params=dict(
                    SERVICE="WCS",
                    REQUEST="GetCoverage",
                    VERSION="1.0.0",
                    COVERAGE=kind + "_05m",
                    CRS="EPSG:28992",
                    BBOX=bounds,
                    WIDTH=n,
                    HEIGHT=n,
                    FORMAT="GEOTIFF",
                ),
                timeout=90,
            )
            r.raise_for_status()
            path.write_bytes(r.content)
        with Image.open(path) as im:
            if (
                im.size != (n, n)
                or im.mode != "F"
                or not np.allclose(
                    im.tag_v2[33922][3:5], [x - s, y + s], atol=0.02, rtol=0
                )
            ):
                raise ValueError("Check WCS raster extent or clear cache")
            a = np.array(im)
            a[~np.isfinite(a) | (abs(a) > 1e4)] = np.nan
            layers[kind] = a
    np.savez_compressed("height.npz", origin=d["origin"], size=d["size"], **layers)


class Field:
    def __init__(self, d):
        self.size = d["size"]
        self.datum = 0
        self.roof = None
        self.grid = np.zeros((2, 2))
        if not Path("height.npz").exists():
            return
        with np.load("height.npz") as data:
            if (
                not np.allclose(data["origin"], d["origin"], rtol=0, atol=0.01)
                or data["size"] != self.size
            ):
                raise ValueError("Height field belongs to another tile")
            a = data["dtm"]
            self.roof = data["dsm"]
            valid = np.isfinite(a)
            if (
                not valid.any()
                or a.shape != self.roof.shape
                or a.shape[0] != a.shape[1]
            ):
                raise ValueError("Invalid elevation data")
            idx = distance_transform_edt(
                ~valid, return_distances=False, return_indices=True
            )
            filled = a[tuple(idx)]
            self.grid = gaussian_filter(filled, len(a) / self.size * 1.6)
            self.datum = float(self.sample([[0, 0]])[0])

    def sample(self, xy):
        ij = (np.asarray(xy)[:, ::-1] * [-1, 1] / self.size + 0.5) * len(
            self.grid
        ) - 0.5
        return map_coordinates(self.grid, ij.T, order=1, mode="nearest") - self.datum

    def at(self, x, y):
        return float(self.sample([[x, y]])[0])

    def building(self, p):
        base = float(np.median(self.sample(sh.get_coordinates(p.exterior))))
        if self.roof is None:
            return base, None, None
        n = len(self.roof)
        step = self.size / n
        l, b, r, t = p.bounds
        cols = np.arange(
            max(0, int((l + self.size / 2) / step)),
            min(n, int((r + self.size / 2) / step) + 1),
        )
        rows = np.arange(
            max(0, int((self.size / 2 - t) / step)),
            min(n, int((self.size / 2 - b) / step) + 1),
        )
        x, y = np.meshgrid(cols, rows)
        mask = sh.contains_xy(
            p.buffer(-0.25),
            (x + 0.5) * step - self.size / 2,
            self.size / 2 - (y + 0.5) * step,
        )
        z = self.roof[y[mask], x[mask]] - self.datum - base
        z = z[np.isfinite(z) & (z > 1.8) & (z < 60)]
        if len(z) < 8:
            return base, None, None
        low, high = np.percentile(z, [20, 90])
        return base, float(low), float(high)


if __name__ == "__main__":
    acquire(json.load(open("tile.json")))
