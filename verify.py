import json, numpy as np, trimesh as tm
from pathlib import Path
from shapely.geometry import shape, Point

scene = tm.load_scene("tile.glb", process=False)
if Path("facades.json").exists():
    recs = json.loads(Path("facades.json").read_text())
    projected = scene.geometry["Facades"]
    assert len(projected.faces) == len(recs) * 2
    assert ((projected.visual.uv >= 0) & (projected.visual.uv <= 1)).all()
    assert len({tuple(r["rect"]) for r in recs.values()}) == len(recs)
    for tag, rec in recs.items():
        x, y, w, h = rec["rect"]
        uv = projected.visual.uv * [2048, -2048] + [0, 2048]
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
        len({r["camera"][4] for r in recs.values()}),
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
