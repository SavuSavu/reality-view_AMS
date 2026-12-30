"""Derive a narrow assisted sprint from consecutive road cross sections."""

import json, numpy as np, shapely as sh, trimesh as tm
from shapely.geometry import LineString, shape
from scipy.ndimage import gaussian_filter1d
from pathlib import Path


def course(cfg):
    roads = shape(json.load(open("roads.geojson")))
    a, b = np.array(cfg["axis"], float)
    direction = (b - a) / np.linalg.norm(b - a)
    left = np.array([-direction[1], direction[0]])
    rows = []
    prev = 0
    for d in np.arange(*cfg["range"], 0.5):
        p = a + d * direction
        line = LineString([p - left * 16, p + left * 16])
        parts = [
            part for part in sh.get_parts(roads.intersection(line)) if part.length > 2
        ]
        if not parts:
            raise ValueError(f"No road at {d}")
        piece = min(
            parts, key=lambda g: abs((np.array(g.centroid.coords[0]) - p) @ left - prev)
        )
        prev = (np.array(piece.centroid.coords[0]) - p) @ left
        rows.append(p + left * prev)
    xy = gaussian_filter1d(np.array(rows), 4, axis=0, mode="nearest")[::2]
    line = LineString(xy)
    if not roads.covers(line.buffer(cfg["halfWidth"], cap_style="flat")):
        raise ValueError("Route leaves mapped road")
    m = tm.load_scene("collision.glb", process=False).to_geometry()
    tri = m.triangles
    polys = sh.polygons(tri[:, :, [0, 2]] * [1, -1])
    tree = sh.STRtree(polys)

    def y(p):
        ids = tree.query(sh.Point(p), predicate="intersects")
        if not len(ids):
            raise ValueError("Route outside collider")
        t = tri[ids[0]]
        q = np.column_stack([t[:, 0], -t[:, 2], np.ones(3)])
        return np.r_[p, 1] @ np.linalg.solve(q, t[:, 1])

    out = np.array([[x, y([x, n]), -n] for x, n in xy])
    length = np.linalg.norm(np.diff(out, axis=0), axis=1).sum()
    print(len(out), length, np.max(abs(np.diff(out[:, 1]))))
    assert np.max(abs(np.diff(out[:, 1]))) < 0.1
    Path("course.json").write_text(
        json.dumps(
            dict(
                points=out.round(5).tolist(),
                halfWidth=cfg["halfWidth"],
                name=cfg["name"],
                district=cfg.get("district", False),
            )
        )
    )


if __name__ == "__main__":
    course(json.load(open("site.json"))["course"])
