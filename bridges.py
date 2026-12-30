"""Model raised carriageways over the route from BGT levels and AHN surface samples."""

from pathlib import Path
import json, shapely as sh, numpy as np, trimesh as tm, requests
from shapely.geometry import shape
from pyproj import Transformer
from PIL import Image
from build import Field, D, parts

proj = Transformer.from_crs(4326, 28992, always_xy=True)
origin = D["origin"]
p = np.array(json.load(open("district/course.json"))["points"])
line = sh.LineString(p[:, [0, 2]] * [1, -1])
by = {}
for path in sorted(Path("cache").glob("wide*.json")):
    if path.name == "wideroads.json":
        continue
    for f in json.loads(path.read_bytes())["features"]:
        a = f["properties"]
        k = a.get("functie", "") or ""
        if (
            a.get("eind_registratie")
            or a.get("termination_date")
            or not k.startswith("rijbaan")
            or a.get("relatieve_hoogteligging") != 1
        ):
            continue
        g = sh.transform(
            shape(f["geometry"]), lambda xy: np.stack(proj.transform(*xy.T), 1) - origin
        )
        cut = line.intersection(g)
        if cut.length > 0.01:
            by.setdefault(k, []).append(g)
scene = tm.Scene()
datum = Field(D).datum
for k, gs in by.items():
    g = sh.union_all(gs).intersection(line.buffer(65))
    cross = line.intersection(g)
    center = cross.centroid
    cx, cy = center.coords[0]
    print(k, cross.length, cx, cy, flush=True)
    x, y = (
        origin + [cx, cy]
        if isinstance(origin, np.ndarray)
        else np.array(origin) + [cx, cy]
    )
    file = Path("cache/" + k + ".tif")
    if not file.exists():
        r = requests.get(
            "https://service.pdok.nl/rws/actueel-hoogtebestand-nederland/wcs/v1_0",
            params=dict(
                SERVICE="WCS",
                REQUEST="GetCoverage",
                VERSION="1.0.0",
                COVERAGE="dsm_05m",
                CRS="EPSG:28992",
                BBOX=f"{x-80},{y-80},{x+80},{y+80}",
                WIDTH=320,
                HEIGHT=320,
                FORMAT="GEOTIFF",
            ),
            timeout=90,
        )
        r.raise_for_status()
        file.write_bytes(r.content)
    z = np.array(Image.open(file)) - datum
    j, i = np.indices(z.shape)
    mask = (
        sh.contains_xy(g, cx + (i - 159.5) * 0.5, cy - (j - 159.5) * 0.5)
        & np.isfinite(z)
        & (abs(z) < 30)
    )
    height = float(np.median(z[mask]))
    road = p[
        np.linalg.norm(p[:, [0, 2]] - [cx, -cy], axis=1) < cross.length / 2 + 3, 1
    ].max()
    print("surface", height, "road", road, "clearance", height - road, flush=True)
    if height - road < 3:
        continue
    for poly in parts(g):
        v, f = tm.creation.triangulate_polygon(poly, engine="earcut")
        n = len(v)
        faces = [f, f[:, ::-1] + n]
        a = sh.get_coordinates(poly.exterior)
        m = len(a)
        q = np.arange(m - 1) + 2 * n
        faces.extend(
            [np.stack([q, q + 1, q + m], 1), np.stack([q + 1, q + m + 1, q + m], 1)]
        )
        verts = np.vstack(
            [
                np.c_[b, np.full(len(b), h)]
                for b, h in [
                    (v, height),
                    (v, height - 0.7),
                    (a, height),
                    (a, height - 0.7),
                ]
            ]
        )
        mesh = tm.Trimesh(
            verts[:, [0, 2, 1]] * [1, 1, -1], np.vstack(faces), process=False
        )
        mesh.visual.face_colors = [144, 140, 132, 255]
        scene.add_geometry(mesh)
if scene.geometry:
    scene.export("district/bridges.glb")
