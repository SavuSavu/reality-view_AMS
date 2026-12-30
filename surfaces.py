"""Conforming ground partitions: overlay mapped classes onto a common grid."""

import shapely as sh
import numpy as np
from shapely.geometry import shape, box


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


def partition(d, site, field, step=5):
    """Node all class boundaries AND grid lines together before triangulating."""
    regions = dict(layers(d, site))
    half = d["size"] / 2
    lines = [box(-half, -half, half, half).boundary] + [
        g.boundary for g in regions.values() if g.boundary is not None
    ]
    for t in np.arange(-half, half, step)[1:]:
        lines.extend(
            [
                sh.LineString([(-half, t), (half, t)]),
                sh.LineString([(t, -half), (t, half)]),
            ]
        )
    network = sh.union_all(lines, grid_size=0.001)
    cells = sh.get_parts(sh.polygonize(sh.get_parts(network)))
    points = sh.point_on_surface(cells)
    free = np.ones(len(cells), dtype=bool)
    for name, g in regions.items():
        sh.prepare(g)
        selection = free if name == "Ground" else free & sh.covers(g, points)
        tris = sh.get_parts(sh.constrained_delaunay_triangles(cells[selection]))
        free = free & ~selection
        if len(tris):
            xy = (
                sh.get_coordinates(sh.orient_polygons(tris))
                .reshape(-1, 4, 2)[:, :3]
                .reshape(-1, 2)
            )
            v, f = np.unique(xy, axis=0, return_inverse=True)
            yield name, g, np.column_stack([v, field.sample(v)]), f.reshape(-1, 3)
