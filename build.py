import json, math, random
from pathlib import Path

site = json.load(open("site.json"))
import numpy as np, trimesh as tm, requests
from PIL import Image, ImageEnhance
from shapely.geometry import shape, Point
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
import shapely

D = json.load(open("tile.json"))
S = D["size"]
random.seed(17)
scene = tm.Scene()
groups = {}


def wall_key(a, b):
    return ",".join(f"{v:.3f}" for v in (*a, *b))


def photo(name, url):
    p = Path("cache") / (name + ".jpg")
    p.parent.mkdir(exist_ok=True)
    if not p.exists():
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        p.write_bytes(r.content)
    return Image.open(p)


def materials():
    seed = json.load(open("seed.json"))
    house = photo("seed", seed["_links"]["equirectangular_full"]["href"])
    # Rectify the facade from manually selected pixel controls, sampled on the sphere.
    y, x = np.mgrid[0:960, 0:1152]
    u = x / 1151
    v = y / 959
    a, b = np.radians(np.array([2608, 3730]) * 360 / 8000 - 180)
    t = np.arctan2(
        (1 - u) * np.sin(a) + u * np.sin(b) * 1.12,
        (1 - u) * np.cos(a) + u * np.cos(b) * 1.12,
    )
    col = (t / 2 / np.pi + 0.5) * 8000
    depth = np.sqrt(
        (1 - u) ** 2 + (1.12 * u) ** 2 + 2 * u * (1 - u) * 1.12 * np.cos(b - a)
    )
    row = 2000 + np.arctan((v * 0.81 - 0.38) / depth) * 8000 / (2 * np.pi)
    wall = Image.fromarray(np.asarray(house)[row.astype(int), col.astype(int)])
    url = next(c[4] for c in D["cameras"] if c[4].endswith(site["track_source"]))
    track = photo("track", url).transform(
        (512, 512),
        Image.Transform.QUAD,
        (2359, 1088, 2300, 1190, 2530, 1190, 2467, 1088),
        Image.Resampling.BICUBIC,
    )
    track = Image.fromarray(np.vstack([np.asarray(track), np.asarray(track)[::-1]]))
    wall.save("wall.jpg", quality=93)
    track.save("track.jpg", quality=92)
    return {
        "Ground": Image.open("ortho.jpg"),
        "Brick": Image.open("wall.jpg"),
        "Trail": Image.open("track.jpg"),
    }


def mesh(name, verts, faces, uv=None, color=None):
    m = tm.Trimesh(verts, faces, process=False)
    if uv is not None:
        m.visual = tm.visual.TextureVisuals(uv=uv, material=mat[name])
    else:
        m.visual.vertex_colors = color
    groups.setdefault(name, []).append(m)


def quad(name, v, u=1, h=1, color=None):
    mesh(
        name,
        v,
        [[0, 1, 2], [0, 2, 3]],
        None if color else [[0, 0], [u, 0], [u, h], [0, h]],
        color,
    )


def parts(g):
    if g.geom_type == "Polygon" and g.area > 0.05:
        yield orient(g)
    elif hasattr(g, "geoms"):
        for p in g.geoms:
            yield from parts(p)


def flat(name, p, z, uv=None, color=None):
    v, f = tm.creation.triangulate_polygon(p, engine="earcut")
    mesh(
        name, np.column_stack([v, np.full(len(v), z)]), f, uv(v) if uv else None, color
    )


def solid(m, c):
    m.visual.vertex_colors = c
    groups.setdefault("Details", []).append(m)


def pole(x, y, h, r, c):
    solid(tm.creation.cylinder(r, h, sections=7).apply_translation([x, y, h / 2]), c)


def ball(x, y, z, r, c):
    solid(
        tm.creation.icosphere(subdivisions=1)
        .apply_scale(r)
        .apply_translation([x, y, z]),
        c,
    )


if __name__ == "__main__":
    if not Path("wall.jpg").exists() or not Path("track.jpg").exists():
        materials()
    mat = {
        n: tm.visual.material.PBRMaterial(
            name=n,
            baseColorTexture=Image.open(p),
            roughnessFactor=1,
            metallicFactor=0,
            doubleSided=True,
        )
        for n, p in [
            ("Ground", "ortho.jpg"),
            ("Brick", "wall.jpg"),
            ("Trail", "track.jpg"),
        ]
    }
    s = S / 2
    facades = (
        json.loads(Path("facades.json").read_text())
        if Path("facades.json").exists()
        else {}
    )
    if facades:
        mat["Facades"] = tm.visual.material.PBRMaterial(
            name="Facades",
            baseColorTexture=Image.open("facades.jpg"),
            roughnessFactor=1,
            metallicFactor=0,
            doubleSided=True,
        )
    quad("Ground", [[-s, -s, 0], [s, -s, 0], [s, s, 0], [-s, s, 0]])
    rng = np.random.default_rng(42)
    if not Path("grass.jpg").exists():
        noise = sum(
            np.array(
                Image.fromarray(rng.normal(0, sd, (n, n)).astype("float32")).resize(
                    (512, 512), Image.Resampling.BICUBIC
                )
            )
            for n, sd in [(8, 8), (60, 10), (512, 28)]
        )
        Image.fromarray(
            np.clip(noise[:, :, None] + [91, 119, 53], 0, 255).astype("uint8")
        ).save("grass.jpg", quality=90)
    mat["Grass"] = tm.visual.material.PBRMaterial(
        name="Grass",
        baseColorTexture=Image.open("grass.jpg"),
        roughnessFactor=1,
        metallicFactor=0,
        doubleSided=True,
    )
    for _, g in D.get("begroeidterreindeel", []):
        for p in parts(shape(g).simplify(0.12)):
            flat("Grass", p, 0.012, lambda v: v / 4)
    for _, g in D["pand"]:
        for p in parts(shape(g).simplify(0.12)):
            hero = p.contains(Point(*site["landmark"]))
            h = 7 if hero else (3 if p.area < 32 else random.choice([5.7, 6.6, 8.5]))
            ring = list(p.exterior.coords)
            heights = [
                facades[wall_key(a, b)]["height"]
                for a, b in zip(ring, ring[1:])
                if wall_key(a, b) in facades
            ]
            if heights:
                if len(set(heights)) != 1:
                    raise ValueError("Set one common projection height per footprint")
                h = heights[0]
            cx, cy = p.representative_point().coords[0]
            for a, b in zip(ring, ring[1:]):
                length = math.dist(a, b)
                vertices = [(*a, 0), (*b, 0), (*b, h), (*a, h)]
                rec = facades.get(wall_key(a, b))
                if rec:
                    x, y, w, t = rec["rect"]
                    uv = (
                        np.array(
                            [[x, y + t], [x + w, y + t], [x + w, y], [x, y]], float
                        )
                        / mat["Facades"].baseColorTexture.size
                    )
                    uv[:, 1] = 1 - uv[:, 1]
                    mesh("Facades", vertices, [[0, 1, 2], [0, 2, 3]], uv)
                elif hero:
                    quad("Brick", vertices, max(1, round(length / 9)))
                else:
                    quad(
                        "Details",
                        vertices,
                        color=random.Random(str(p.centroid)).choice(
                            [
                                [151, 92, 68, 255],
                                [139, 83, 60, 255],
                                [176, 154, 124, 255],
                                [186, 174, 156, 255],
                            ]
                        ),
                    )
                if hero:
                    mesh(
                        "Details",
                        [(*a, h), (*b, h), (cx, cy, h + 2.7)],
                        [[0, 1, 2]],
                        color=[170, 79, 44, 255],
                    )
            if not hero:
                flat("Ground", p, h, lambda v: v / S + 0.5)
    for _, g in D["vegetatieobject_punt"]:
        x, y = g["coordinates"]
        h = random.uniform(6, 10)
        pole(x, y, h, 0.23, [76, 63, 46, 255])
        for i in range(7):
            a = i * 2.4
            r = 2 if i else 0
            ball(
                x + r * math.cos(a),
                y + r * math.sin(a),
                h + random.uniform(-1, 2),
                [2.3, 2.3, 3.2],
                random.choice(
                    [[66, 102, 44, 255], [86, 122, 53, 255], [48, 86, 40, 255]]
                ),
            )
    for _, g in D["paal"]:
        x, y = g["coordinates"]
        pole(x, y, 5, 0.075, [65, 70, 69, 255])
        ball(x, y, 5, [0.28, 0.28, 0.16], [229, 225, 199, 255])
    roads = unary_union([shape(g) for k, g in D["wegdeel"] if k == site["road_class"]])
    # Remove sub-millimetre overlay slivers before float32 GLB serialization.
    roads = shapely.set_precision(roads, 0.001).simplify(0.003)
    Path("roads.geojson").write_text(json.dumps(roads.__geo_interface__))
    triangles = shapely.get_parts(shapely.constrained_delaunay_triangles(roads))
    coords = (
        shapely.get_coordinates(shapely.orient_polygons(triangles))
        .reshape(-1, 4, 2)[:, :3]
        .reshape(-1, 2)
    )
    mesh(
        "RoadCollision",
        np.column_stack([coords, np.full(len(coords), 0.008)]),
        np.arange(len(coords)).reshape(-1, 3),
        color=[95, 92, 82, 255],
    )
    angle = math.radians(site["bearing"])
    co, si = math.cos(angle), math.sin(angle)
    for k, g in D["wegdeel"]:
        if k == site["road_class"] and shape(g).distance(Point(*site["trail"])) < 1:
            for p in parts(shape(g)):
                flat(
                    "Trail",
                    p,
                    0.025,
                    lambda v: v @ np.array([[co, si], [-si, co]]) / [3.2, 7] + [0.5, 0],
                )
    for name, ms in groups.items():
        m = tm.util.concatenate(ms)
        m.apply_transform(tm.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        print(name, len(m.faces))
        if name == "RoadCollision":
            m.export("collision.glb")
        else:
            scene.add_geometry(m, node_name=name, geom_name=name)
    scene.export("tile.glb")
