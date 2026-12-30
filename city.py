"""Import licensed city data into a fresh, self-contained game directory."""

import html, re
import argparse, json, subprocess, sys, shutil, tempfile
from pathlib import Path
from shapely.geometry import shape, box, mapping
from shapely.ops import transform
from pyproj import CRS, Transformer
from PIL import Image

ROOT = Path(__file__).resolve().parent
KINDS = {
    "building": ("pand", None),
    "road": ("wegdeel", "road"),
    "walk": ("wegdeel", "voetpad"),
    "grass": ("begroeidterreindeel", None),
    "water": ("waterdeel", None),
    "tree": ("vegetatieobject_punt", "boom"),
    "lamp": ("paal", "lichtmast"),
}


def convert(src, target):
    cfg = json.loads((src / "city.json").read_text(encoding="utf-8"))
    size = cfg["size"]
    origin = cfg["origin"]
    bounds = box(-size / 2, -size / 2, size / 2, size / 2)
    if size <= 0 or len(origin) != 2:
        raise ValueError("Invalid tile extent")
    crs = CRS.from_user_input(cfg["crs"])
    if not crs.is_projected or crs.axis_info[0].unit_conversion_factor != 1:
        raise ValueError("Use a projected CRS in metres")
    project = Transformer.from_crs(4326, crs, always_xy=True).transform

    def local(x, y, z=None):
        e, n = project(float(x), float(y))
        return round(e - origin[0], 3), round(n - origin[1], 3)

    data = {k: [] for k, _ in KINDS.values()}
    data.update(origin=origin, size=size, cameras=[], crs=cfg["crs"])
    for feature in json.loads((src / "features.geojson").read_text(encoding="utf-8"))[
        "features"
    ]:
        props = feature["properties"]
        kind = props["kind"]
        geo = transform(local, shape(feature["geometry"])).intersection(bounds)
        if geo.is_empty:
            continue
        if kind == "camera":
            data["cameras"].append(
                [
                    geo.x,
                    geo.y,
                    props.get("heading", 0),
                    props["timestamp"],
                    props["url"],
                ]
            )
            continue
        if kind not in KINDS:
            raise ValueError("Unknown kind: " + kind)
        if kind in ["tree", "lamp"]:
            if geo.geom_type != "Point":
                raise ValueError("Expected point")
        elif geo.area <= 0:
            continue
        key, cls = KINDS[kind]
        data[key].append([cls, mapping(geo)])
    if cfg["course"]["halfWidth"] <= 0.83:
        raise ValueError("Insufficient vehicle clearance")
    site = dict(road_class="road", trail=cfg["spawn"], course=cfg["course"])
    for k in ["projection", "water_level"]:
        if k in cfg:
            site[k] = cfg[k]
    for name, value in [("tile", data), ("site", site)]:
        (target / (name + ".json")).write_text(json.dumps(value), encoding="utf-8")
    if not cfg.get("credit"):
        raise ValueError("Supply source credit")
    (target / "credit.json").write_text(json.dumps(cfg["credit"]), encoding="utf-8")
    with Image.open(src / "ortho.jpg") as im:
        if im.width != im.height:
            raise ValueError("Square orthophoto required")
        im.convert("RGB").save(target / "ortho.jpg", quality=94)
    for file in ["height.npz", "facades.json", "facades.jpg"]:
        if (src / file).exists():
            shutil.copy(src / file, target)


def build(src, dest):
    if dest.exists():
        raise FileExistsError("Choose a new directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        t = Path(tmp)
        convert(src, t)
        if (
            json.loads((t / "site.json").read_text(encoding="utf-8"))
            .get("projection", {})
            .get("accepted")
            and not (t / "facades.json").exists()
        ):
            subprocess.run(
                [sys.executable, str(ROOT / "facades.py")], cwd=t, check=True
            )
        for script in ["build.py", "course.py", "verify.py", "stream.py"]:
            subprocess.run([sys.executable, str(ROOT / script)], cwd=t, check=True)
        for file in [
            "index.html",
            "drive.js",
            "streaming.js",
            "simulation.js",
            "package.json",
            "package-lock.json",
            "test-drive.mjs",
            "test-web.mjs",
        ]:
            shutil.copy(ROOT / file, t)
        page = (
            (t / "index.html")
            .read_text(encoding="utf-8")
            .replace("Amsterdam", "City")
            .replace("AMS 01", "Sprint")
            .replace("Canal sprint", "Street sprint")
        )
        page = re.sub(
            r"<aside>.*?</aside>",
            lambda _: "<aside>"
            + html.escape(json.loads((t / "credit.json").read_text(encoding="utf-8")))
            + "</aside>",
            page,
            flags=re.S,
        )
        (t / "index.html").write_text(page, encoding="utf-8")
        t.rename(dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    build(args.source, args.destination)
