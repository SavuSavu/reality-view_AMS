import json, numpy as np, trimesh as tm
from pathlib import Path
from shapely.geometry import shape, Point

scene = tm.load_scene("tile.glb", process=False)
if Path("facades.json").exists():
    recs = json.loads(Path("facades.json").read_text(encoding="utf-8"))
    projected = scene.geometry["Facades"]
    assert len(projected.faces) == len(recs) * 2
    assert ((projected.visual.uv >= 0) & (projected.visual.uv <= 1)).all()
    assert len({tuple(r["rect"]) for r in recs.values()}) == len(recs)
    for tag, rec in recs.items():
        if 'sources' in rec:
            assert rec['camera'] == rec['sources'][0] and len(rec['sources']) >= 2
        x, y, w, h = rec["rect"]
        width, height = projected.visual.material.baseColorTexture.size
        uv = projected.visual.uv * [width, -height] + [0, height]
        points = projected.vertices[
            ((uv >= [x - 0.01, y - 0.01]) & (uv <= [x + w + 0.01, y + h + 0.01])).all(
                axis=1
            )
        ]
        assert len(points) == 4 and np.isclose(np.ptp(points[:, 1]), rec["height"]), tag
        for endpoint in np.fromstring(tag, sep=",").reshape(2, 2):
            assert (
                np.linalg.norm(points[:, [0, 2]] * [1, -1] - endpoint, axis=1) < 0.001
            ).sum() == 2
    print(
        len(recs),
        "photo walls from",
        len({c[4] for r in recs.values() for c in r.get('sources', [r['camera']])}),
        "views",
    )
road = tm.load_scene("collision.glb", process=False)
for m in road.geometry.values():
    visual = scene.geometry["Road"]
    assert np.array_equal(m.vertices, visual.vertices) and np.array_equal(
        m.faces, visual.faces
    )
    print(
        "Road elevation", m.bounds[:, 1], "minimum normal Y", m.face_normals[:, 1].min()
    )
    assert (m.area_faces > 1e-8).all() and (m.face_normals[:, 1] > 0).all()
for model in [scene, road]:
    for m in model.geometry.values():
        assert np.isfinite(m.vertices).all() and len(m.faces) > 0
        assert m.faces.max() < len(m.vertices)
        if m.visual.kind == "texture":
            assert (
                np.isfinite(m.visual.uv).all()
                and m.visual.material.baseColorTexture is not None
            )
assert np.allclose(
    np.ptp(
        np.vstack(
            [
                scene.geometry[k].vertices
                for k in ["Road", "Walk", "Grass", "Water", "Ground"]
                if k in scene.geometry
            ]
        ),
        axis=0,
    )[[0, 2]],
    json.load(open("tile.json"))["size"],
)
g = shape(json.load(open("roads.geojson")))
assert g.contains(Point(*json.load(open("site.json"))["trail"]))
assert np.isclose(
    sum(m.area_faces @ m.face_normals[:, 1] for m in road.geometry.values()),
    g.area,
    rtol=0.0001,
)
print(
    len(scene.geometry),
    sum(len(m.faces) for m in scene.geometry.values()),
    round(g.area, 2),
)

# Exact 3-D matching after float32 export, including inter-material edges.
from collections import Counter

edges = Counter()
half = json.load(open("tile.json"))["size"] / 2
for name in ["Road", "Walk", "Grass", "Water", "Ground"]:
    if name not in scene.geometry:
        continue
    m = scene.geometry[name]
    for a, b in m.vertices[m.edges]:
        edges[tuple(sorted((tuple(a), tuple(b))))] += 1
bad = [
    (a, b, n)
    for (a, b), n in edges.items()
    if n != (1 if any(a[i] == b[i] and abs(a[i]) == half for i in (0, 2)) else 2)
]
print("Surface edges", len(edges), "mismatches", len(bad))
assert not bad, bad[:3]
area = sum(
    m.area_faces @ m.face_normals[:, 1]
    for k, m in scene.geometry.items()
    if k in ["Road", "Walk", "Grass", "Water", "Ground"]
)
assert abs(area - 4 * half**2) < 0.01, area
if "Crown" in scene.geometry:
    crown = scene.geometry["Crown"]
    assert crown.visual.material.alphaMode == "MASK"
    assert len(crown.faces) == 6 * len(
        json.load(open("tile.json"))["vegetatieobject_punt"]
    )
if "Water" in scene.geometry and "water_level" in json.load(open("site.json")):
    water = scene.geometry["Water"]
    level = (
        json.load(open("site.json"))["water_level"]
        - json.load(open("survey.json"))["datum"]
    )
    edges, count = np.unique(water.edges_sorted, axis=0, return_counts=True)
    inside = np.ones(len(water.vertices), bool)
    inside[edges[count == 1].ravel()] = False
    assert np.allclose(water.vertices[inside, 1], level)
