"""Conforming ground partitions: overlay mapped classes onto a common grid."""

import shapely as sh
import numpy as np
from shapely.geometry import shape, box


def surface_mesh(g, field, step=5):
    half = field.size / 2
    grid = np.arange(-half, half, step)
    x, y = np.meshgrid(grid, grid)
    cells = sh.box(x.ravel(), y.ravel(), x.ravel() + step, y.ravel() + step)
    polygons = sh.get_parts(g)
    i, j = sh.STRtree(polygons).query(cells, predicate="intersects")
    fragments = sh.intersection(cells[i], polygons[j], grid_size=0.001)
    tris = sh.get_parts(sh.constrained_delaunay_triangles(fragments))
    if not len(tris):
        return None
    xy = (
        sh.get_coordinates(sh.orient_polygons(tris))
        .reshape(-1, 4, 2)[:, :3]
        .reshape(-1, 2)
    )
    v, f = np.unique(xy, axis=0, return_inverse=True)
    f = f.reshape(-1, 3)
    return np.column_stack([v, field.sample(v)]), f


def layers(d, site):
    def union(name, classes=None):
        return sh.set_precision(
            sh.union_all(
                [
                    shape(g)
                    for k, g in d.get(name, [])
                    if classes is None or k in classes
                ]
            ),
            0.001,
        ).simplify(0.015)

    s = d["size"] / 2
    remaining = sh.set_precision(box(-s, -s, s, s), 0.001)
    for name, g in [
        ("Road", union("wegdeel", [site["road_class"]])),
        ("Walk", union("wegdeel", ["voetpad", "parkeervlak", "inrit", "fietspad"])),
        ("Grass", union("begroeidterreindeel")),
        ("Water", union("waterdeel")),
    ]:
        part = sh.union_all(
            [p for p in sh.get_parts(remaining.intersection(g)) if p.area > 0]
        )
        remaining = remaining.difference(g)
        if part.area > 0:
            yield name, part
    yield "Ground", remaining
