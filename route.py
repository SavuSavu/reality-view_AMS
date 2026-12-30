"""Clearance-weighted routing over BGT carriageways in half-metre cells."""

from pathlib import Path
import shapely as sh, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from deck import deck


def route():
    r = sh.from_geojson(Path("cache/wideroads.json").read_text())
    r = r.buffer(0.12, quad_segs=2).buffer(-0.12, quad_segs=2)
    sh.prepare(r)
    axis = np.arange(-1240, 1241, 0.5)
    mask = sh.contains_xy(r, axis[None, :], axis[:, None])
    dist = distance_transform_edt(mask) * 0.5
    dist[[0, -1], :] = 0
    dist[:, [0, -1]] = 0
    iy, ix = np.where(dist >= 1.25)
    pts = np.stack([axis[ix], axis[iy]], 1)
    idx = np.full(mask.shape, -1, dtype=np.int32)
    idx[iy, ix] = np.arange(len(ix))
    edges = []
    for dx, dy in [(1, 0), (0, 1), (1, 1), (1, -1)]:
        j = idx[iy + dy, ix + dx]
        i = np.flatnonzero(j >= 0)
        edges.append((i, j[i], np.full(len(i), 0.5 * np.hypot(dx, dy))))
    a, b, w = map(np.concatenate, zip(*edges))
    cost = 1 + 3 / np.maximum(1, dist[iy, ix] ** 2)
    g = coo_matrix((w * (cost[a] + cost[b]) / 2, (a, b)), shape=(len(ix),) * 2).tocsr()

    def near(p):
        return np.argmin(np.linalg.norm(pts - p, axis=1))

    def trace(start, target):
        d, prev = dijkstra(
            g, directed=False, indices=near(start), return_predecessors=True
        )
        reachable = np.flatnonzero(np.isfinite(d))
        end = reachable[np.argmin(np.linalg.norm(pts[reachable] - target, axis=1))]
        path = []
        while end >= 0:
            path.append(pts[end])
            end = prev[end]
        return np.array(path[::-1])

    center = [180, 80]
    xy = np.vstack([trace(center, [-1050, 400])[:0:-1], trace(center, [1200, -820])])
    print("ends", xy[0], xy[-1], len(xy))
    xy = gaussian_filter1d(xy, 3, axis=0, mode="nearest")
    # Push corner cuts back inside the eroded carriageway, then smooth the offsets.
    safe = r.intersection(sh.LineString(xy).buffer(12)).buffer(-1.68)
    sh.prepare(safe)
    for _ in range(6):
        outside = ~sh.contains_xy(safe, xy[:, 0], xy[:, 1])
        if not outside.any():
            break
        correction = np.zeros_like(xy)
        for i in np.flatnonzero(outside):
            correction[i] = (
                sh.get_coordinates(sh.shortest_line(sh.Point(xy[i]), safe))[-1] - xy[i]
            )
        xy += 1.15 * gaussian_filter1d(correction, 2, axis=0, mode="nearest")
    line = sh.LineString(xy)
    print(
        "length",
        line.length,
        "off road",
        line.difference(r).length,
        "clearance",
        line.distance(r.boundary),
    )
    print(line.difference(r).wkt[:300])
    assert line.is_simple and line.length >= 2000 and r.covers(line.buffer(1.35))
    deck(xy)


if __name__ == "__main__":
    route()
