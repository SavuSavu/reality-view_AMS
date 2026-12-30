"""Check road against actual GLB terrain triangles at wheel and camera positions."""

import numpy as np, trimesh as tm, shapely as sh, json
from pathlib import Path

p = np.array(json.load(open("district/course.json"))["points"])
t = np.gradient(p[:, [0, 2]], axis=0)
n = t[:, ::-1] * [1, -1]
q = np.vstack(
    [p + np.c_[n[:, 0] * w, np.zeros(len(n)), n[:, 1] * w] for w in (-1.55, 0, 1.55)]
)
cells = np.floor((q[:, [0, 2]] * [1, -1] + 250) / 500).astype(int)
worst = np.full(len(q), -np.inf)
for i, j in np.unique(cells, axis=0):
    ids = np.flatnonzero((cells == [i, j]).all(1))
    m = tm.load_scene(f"district/{i}_{j}.glb" if i or j else "tile.glb", process=False)
    for name, g in m.geometry.items():
        if name not in ("Aerial", "Road", "Walk", "Grass", "Water", "Ground"):
            continue
        tri = g.triangles
        tree = sh.STRtree(sh.polygons(tri[:, :, [0, 2]]))
        a, b = tree.query(sh.points(q[ids][:, [0, 2]]), predicate="intersects")
        v = tri[b]
        normal = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
        delta = np.sum((v[:, 0] - q[ids[a]]) * normal, axis=1) / normal[:, 1]
        np.maximum.at(worst, ids[a], delta)
print(
    "Maximum terrain above deck",
    worst.max(),
    "at",
    q[worst.argmax()],
    "misses",
    sum(~np.isfinite(worst)),
    "intrusions",
    sum(worst >= 0),
)
assert np.isfinite(worst).all() and worst.max() < 0
