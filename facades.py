"""Select visible street walls, project panorama pixels and prepare a review sheet."""

import json, math, hashlib, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import shape, Point, LineString
from PIL import Image, ImageDraw
from build import D, site, parts, photo, wall_key as key


def project(image, a, b, camera, h, eye, yaw):
    # ENU coordinates, clockwise from grid north, columns wrap around the seam.
    x = np.linspace(*[v[0] for v in (a, b)], 384) - camera[0]
    y = np.linspace(*[v[1] for v in (a, b)], 384) - camera[1]
    z = np.linspace(h, 0, 384)[:, None] - eye
    u = (0.5 + (np.arctan2(x, y) - math.radians(yaw)) / (2 * np.pi)) % 1
    v = 0.5 - np.arctan2(z, np.hypot(x, y)) / np.pi
    return Image.fromarray(
        np.asarray(image)[(v * image.height).astype(int), (u * image.width).astype(int)]
    )


def candidates(cfg):
    footprints = [p for _, g in D["pand"] for p in parts(shape(g).simplify(0.12))]
    tree = sh.STRtree(footprints)
    cams = [
        c
        for c in D["cameras"]
        if c[3].startswith(cfg["year"]) and cfg["provider"] in c[4]
    ]
    rows = []
    for p in footprints:
        ring = list(p.exterior.coords)
        for a, b in zip(ring, ring[1:]):
            length = math.dist(a, b)
            mid = Point(np.mean([a, b], axis=0))
            if (
                length < 3
                or length > 22
                or mid.distance(LineString(cfg["street"])) > cfg["radius"]
            ):
                continue
            normal = np.array([b[1] - a[1], a[0] - b[0]]) / length
            opts = []
            for c in cams:
                vec = np.array(c[:2]) - mid.coords[0]
                r = np.linalg.norm(vec)
                if not 4 < r < 24 or normal @ vec < 0.72 * r:
                    continue
                if any(
                    len(
                        tree.query(
                            LineString(
                                [
                                    c[:2],
                                    np.array(a) * t
                                    + np.array(b) * (1 - t)
                                    + normal * 0.15,
                                ]
                            ),
                            predicate="intersects",
                        )
                    )
                    for t in [0.1, 0.5, 0.9]
                ):
                    continue
                opts.append((float(normal @ vec / r - 0.015 * abs(r - 9)), c))
            if opts:
                rows.append((a, b, max(opts)[1]))
    return rows


def main():
    cfg = site["projection"]
    rows = candidates(cfg)
    urls = sorted(set(c[4] for a, b, c in rows))
    print(len(rows), len(urls), flush=True)

    def load(url):
        return photo(hashlib.sha256(url.encode()).hexdigest()[:20], url)

    with ThreadPoolExecutor(4) as pool:
        images = dict(zip(urls, pool.map(load, urls)))
    sheet = Image.new("RGB", (800, 130 * math.ceil(len(rows) / 5)))
    draw = ImageDraw.Draw(sheet)
    accepted = cfg.get("accepted", {})
    atlas = Image.new("RGB", (2048, 2048))
    metadata = {}
    for i, (a, b, c) in enumerate(rows):
        tag = key(a, b)
        h = accepted.get(tag, cfg["height"])
        crop = project(images[c[4]], a, b, c, h, cfg["eye"], cfg["yaw"])
        x = i % 5 * 160
        y = i // 5 * 130
        sheet.paste(crop.resize((160, 110)), (x, y))
        draw.text(
            (x, y + 110), str(i) + " " + str(tuple(round(t) for t in a)), fill="white"
        )
        if tag in accepted:
            idx = len(metadata)
            assert idx < 25
            x, y = idx % 5 * 408 + 12, idx // 5 * 408 + 12
            atlas.paste(
                Image.fromarray(
                    np.pad(np.array(crop), ((10, 10), (10, 10), (0, 0)), mode="edge")
                ),
                (x - 10, y - 10),
            )
            metadata[tag] = dict(rect=[x, y, 384, 384], height=h, camera=c)
    sheet.save("cache/review.jpg", quality=92)
    Path("cache/keys.json").write_text(json.dumps([key(a, b) for a, b, c in rows]))
    if accepted:
        if set(metadata) != set(accepted):
            raise ValueError("Selected wall missing; re-review candidates")
        atlas.save("facades.jpg", quality=93)
        Path("facades.json").write_text(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
