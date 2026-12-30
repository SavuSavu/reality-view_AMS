import json, math, random
from pathlib import Path

site = json.load(open("site.json"))
import numpy as np, trimesh as tm, requests
from PIL import Image, ImageEnhance
from shapely.geometry import shape, Point
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
import shapely
from elevation import Field
from surfaces import partition
from finishes import finishes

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
    solid(
        tm.creation.cylinder(r, h, sections=7).apply_translation(
            [x, y, h / 2 + field.at(x, y)]
        ),
        c,
    )


def ball(x, y, z, r, c):
    solid(
        tm.creation.icosphere(subdivisions=1)
        .apply_scale(r)
        .apply_translation([x, y, z + field.at(x, y)]),
        c,
    )


if __name__ == "__main__":
    if site.get("landmark") and not Path("wall.jpg").exists():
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
            *(([("Brick", "wall.jpg")] if site.get("landmark") else [])),
        ]
    }
    s = S / 2
    field = Field(D)
    buildings = []
    facades = (
        json.loads(Path("facades.json").read_text(encoding="utf-8"))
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
    mat.update(finishes())
    for name, region, v, f in partition(D, site, field):
        if name == "Road":
            Path("roads.geojson").write_text(json.dumps(region.__geo_interface__))
            mesh("RoadCollision", v, f, color=[95, 92, 82, 255])
        if name not in mat:
            mat[name] = tm.visual.material.PBRMaterial(
                name=name,
                baseColorTexture=Image.open("ortho.jpg"),
                roughnessFactor=1,
                metallicFactor=0,
            )
        scale = {"Water": 14, "Road": 4, "Walk": 2.8, "Grass": 4}.get(name, S)
        mesh(name, v, f, v[:, :2] / scale + 0.5)
        if name == "Walk":
            for poly in parts(region):
                for ring in [poly.exterior, *poly.interiors]:
                    pts = shapely.get_coordinates(shapely.segmentize(ring, 3))
                    z = field.sample(pts)
                    # Visible curb strips only along the road-facing edge.
                    for i, (p, q) in enumerate(zip(pts, pts[1:])):
                        if roads.distance(Point((p + q) / 2)) < 0.035:
                            quad(
                                "Curbs",
                                [
                                    (*p, z[i] - 0.04),
                                    (*q, z[i + 1] - 0.04),
                                    (*q, z[i + 1] + 0.09),
                                    (*p, z[i] + 0.09),
                                ],
                                color=[150, 146, 136, 255],
                            )
        if name == "Road":
            roads = region
    for _, g in D["pand"]:
        for p in parts(shape(g).simplify(0.12)):
            hero = bool(site.get("landmark")) and p.contains(Point(*site["landmark"]))
            h = 7 if hero else (3 if p.area < 32 else random.choice([5.7, 6.6, 8.5]))
            base, low, high = field.building(p)
            if low is not None and not hero:
                h = low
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
                # The photo crop starts at camera ground level. On a dike the
                # rear of the footprint can be metres below the entrance.
                entrance = float(
                    np.median(
                        [
                            field.at(*record.get('projectionReference', record['camera'])[:2])
                            for a, b in zip(ring, ring[1:])
                            if wall_key(a, b) in facades
                            for record in [facades[wall_key(a, b)]]
                        ]
                    )
                )
                if high is not None:
                    high += base - entrance
                base = entrance
            buildings.append(
                dict(
                    centroid=list(p.centroid.coords[0]),
                    base=base,
                    eave=h,
                    low=low,
                    high=high,
                )
            )
            rise = 2.7 if hero else (min(4.5, max(0, high - h)) if high else 0)
            if rise < 0.65:
                rise = 0
            h += base
            cx, cy = p.representative_point().coords[0]
            pitched = rise > 0 and all(
                p.buffer(0.01).covers(shapely.LineString([(cx, cy), a])) for a in ring
            )
            for a, b in zip(ring, ring[1:]):
                length = math.dist(a, b)
                vertices = [(*a, base), (*b, base), (*b, h), (*a, h)]
                quad(
                    "Details",
                    [(*a, base - 3), (*b, base - 3), (*b, base), (*a, base)],
                    color=[98, 84, 75, 255],
                )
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
                    quad("Masonry", vertices, length / 2, (h - base) / 2)
                if pitched:
                    axis = (np.array(b) - a) / length
                    along = (np.array([cx, cy]) - a) @ axis
                    across = math.sqrt(
                        max(0, math.dist(a, (cx, cy)) ** 2 - along**2) + rise**2
                    )
                    mesh(
                        "Roof",
                        [(*a, h), (*b, h), (cx, cy, h + rise)],
                        [[0, 1, 2]],
                        np.array([[0, 0], [length, 0], [along, across]]) / 2,
                    )
            if not pitched:
                mat["FlatRoof"] = mat["Ground"]
                flat("FlatRoof", p, h, lambda v: v / S + 0.5)
    for _, g in D["vegetatieobject_punt"]:
        x, y = g["coordinates"]
        h = random.uniform(6, 10)
        pole(x, y, h, 0.23, [76, 63, 46, 255])
        z = field.at(x, y) + h
        size = random.uniform(3.9, 5.4)
        yaw = random.random() * math.pi
        for i in range(3):
            a = yaw + i * math.pi / 3
            dx, dy = size * math.cos(a), size * math.sin(a)
            quad(
                "Crown",
                [
                    (x - dx, y - dy, z - size),
                    (x + dx, y + dy, z - size),
                    (x + dx, y + dy, z + size),
                    (x - dx, y - dy, z + size),
                ],
            )
    for _, g in D["paal"]:
        x, y = g["coordinates"]
        pole(x, y, 5, 0.075, [65, 70, 69, 255])
        ball(x, y, 5, [0.28, 0.28, 0.16], [229, 225, 199, 255])
    Path("survey.json").write_text(
        json.dumps(dict(datum=field.datum, buildings=buildings), indent=2)
    )
    for name, ms in groups.items():
        m = tm.util.concatenate(ms)
        # Concatenation can drop the PIL source format and inflate JPEGs to PNG.
        if (
            m.visual.kind == "texture"
            and m.visual.material.baseColorTexture.mode == "RGB"
        ):
            m.visual.material.baseColorTexture.format = "JPEG"
        m.apply_transform(tm.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
        print(name, len(m.faces))
        if name == "RoadCollision":
            m.export("collision.glb")
        else:
            scene.add_geometry(m, node_name=name, geom_name=name)
    scene.export("tile.glb")
