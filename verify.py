import json, numpy as np, trimesh as tm
from pathlib import Path
from shapely.geometry import shape, Point

scene = tm.load_scene("tile.glb")
if Path("facades.json").exists():
    recs = json.loads(Path("facades.json").read_text())
    projected = scene.geometry["Facades"]
    assert len(projected.faces) == len(recs) * 2
    assert ((projected.visual.uv >= 0) & (projected.visual.uv <= 1)).all()
    assert len({tuple(r["rect"]) for r in recs.values()}) == len(recs)
    print(
        len(recs),
        "photo walls from",
        len({r["camera"][4] for r in recs.values()}),
        "views",
    )
road = tm.load_scene("collision.glb", process=False)
for m in road.geometry.values():
    assert (m.area_faces > 1e-8).all() and (m.face_normals[:, 1] > 0.99).all()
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
    scene.geometry["Ground"].extents[[0, 2]], json.load(open("tile.json"))["size"]
)
g = shape(json.load(open("roads.geojson")))
assert g.contains(Point(*json.load(open("site.json"))["trail"]))
assert np.isclose(sum(m.area for m in road.geometry.values()), g.area, rtol=0.0001)
print(
    len(scene.geometry),
    sum(len(m.faces) for m in scene.geometry.values()),
    round(g.area, 2),
)
