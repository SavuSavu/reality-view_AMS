"""Whole-tile survey. Preserve calibrated patches and blend agreeing secondary observations."""

import json, hashlib, math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import shape
from PIL import Image
from facades import D, site, parts, key, photo, project
from elevation import Field
from functools import lru_cache
from scipy.ndimage import gaussian_filter


def select():
    cfg = site["projection"]
    cams = [
        c
        for c in D["cameras"]
        if c[3].startswith(cfg["year"]) and cfg["provider"] in c[4]
    ]
    field = Field(D)
    polys = [p for _, g in D["pand"] for p in parts(shape(g).simplify(0.12))]
    tree = sh.STRtree(polys)
    for p in polys:
        ring = list(p.exterior.coords)
        edges = list(zip(ring, ring[1:]))
        base, low, _ = field.building(p)
        h = next(
            (
                cfg["accepted"][key(a, b)]
                for a, b in edges
                if key(a, b) in cfg["accepted"]
            ),
            low or cfg["height"],
        )
        for a, b in edges:
            length = math.dist(a, b)
            if length < 2.5 or key(a, b) in cfg["accepted"]:
                continue
            mid = np.mean([a, b], axis=0)
            normal = np.array([b[1] - a[1], a[0] - b[0]]) / length
            opts = []
            for c in cams:
                vec = np.array(c[:2]) - mid
                r = np.linalg.norm(vec)
                if not max(4, length * 0.42) < r < 33 or normal @ vec < 0.69 * r:
                    continue
                rays = sh.linestrings(
                    [
                        [c[:2], np.array(a) * t + np.array(b) * (1 - t) + normal * 0.08]
                        for t in np.linspace(0.03, 0.97, 11)
                    ]
                )
                if tree.query(rays, predicate="intersects").size:
                    continue
                opts.append((normal @ vec / r - 0.014 * abs(r - 10), c))
            views = []
            for _, c in sorted(opts, reverse=True):
                if all(math.dist(c[:2], v[:2]) > 1.5 for v in views):
                    views.append(c)
                if len(views) == 3:
                    break
            if views:
                yield a, b, h, views


def blend(crops):
    stack = np.array(crops, dtype=np.float32)
    median = np.median(stack, axis=0)
    error = np.abs(stack - median).mean(axis=-1)
    weights = np.exp(-((error / 28) ** 2))
    weights[0] *= 3
    if len(stack) == 2:
        weights[1] *= np.exp(-((error[1] / 13) ** 2))
    weights = gaussian_filter(weights, (0, 1, 1))
    weights[0] += 0.001
    return Image.fromarray(
        np.average(
            stack, axis=0, weights=np.broadcast_to(weights[..., None], stack.shape)
        ).astype("uint8")
    )


def visible(crop):
    # Require long straight edges at several heights. A roofline above a
    # hedge, or matching foliage in two views, is insufficient evidence.
    rgb = np.asarray(crop.resize((96, 96)), dtype=float)
    r, g, b = rgb.transpose(2, 0, 1)
    vegetation = (g > r * 1.02) & (g > b * 1.06) & (g > 25)
    if vegetation.mean() > 0.15 or vegetation[48:].mean() > 0.24:
        return False
    dx = np.diff(rgb.mean(2), axis=1).reshape(6, 16, 95)
    lines = (np.abs(dx.mean(1)) > 12) & ((np.abs(dx) > 9).sum(1) >= 10)
    return (lines.sum(1) >= 2).sum() >= 3 and lines[3:].any()


def quality(crops):
    ids = [i for i, crop in enumerate(crops) if visible(crop)]
    if len(ids) < 2:
        return []
    return [ids[i] for i in agreeing([crops[i] for i in ids])]


def agreeing(crops):
    # Prefer repeatable architectural edges over vegetation and moving objects.
    stack = np.array([c.resize((96, 96)) for c in crops], dtype=float)
    red, green, blue = stack.transpose(3, 0, 1, 2)
    foliage = ((green > red * 1.04) & (green > blue * 1.07) & (green > 30)).mean((1, 2))
    gray = stack.mean(3)
    edge = np.abs(np.diff(gray, axis=2)) > 14
    vertical = (edge.reshape(len(stack), 12, 8, 95).sum(2) >= 6).sum((1, 2))
    stable = []
    for i, img in enumerate(gray):
        if foliage[i] > 0.28 or vertical[i] < 6 or img.std() < 18:
            continue
        for j in range(i + 1, len(gray)):
            if foliage[j] > 0.34 or gray[j].std() < 15:
                continue
            corr = np.corrcoef(
                gaussian_filter(img, 2).ravel(), gaussian_filter(gray[j], 2).ravel()
            )[0, 1]
            if corr > 0.46:
                stable.append((corr, i, j))
    if not stable:
        return []
    _, i, j = max(stable)
    return [i, j] + [
        k
        for k in range(len(gray))
        if k not in (i, j)
        and foliage[k] < 0.28
        and np.corrcoef(gray[i].ravel(), gray[k].ravel())[0, 1] > 0.4
    ]


def run():
    cfg = site["projection"]
    rows = [row for row in select() if len(row[-1]) >= 2]
    urls = sorted({c[4] for *_, cs in rows for c in cs})
    print(len(rows), len(urls), flush=True)

    @lru_cache(5)
    def load(url):
        return photo(hashlib.sha256(url.encode()).hexdigest()[:20], url).convert("RGB")

    def fetch(url):
        try:
            with photo(hashlib.sha256(url.encode()).hexdigest()[:20], url) as im:
                im.verify()
            return True
        except Exception as e:
            print(str(e)[:90])
            return False

    with ThreadPoolExecutor(4) as pool:
        available = dict(zip(urls, pool.map(fetch, urls)))
    old = json.loads(Path("reviewed.json").read_text())
    atlas = Image.new("RGB", (4096, 4096))
    atlas.paste(Image.open("reviewed.jpg"))
    slots = [
        (x + 8, y + 8)
        for y in range(0, 4032, 224)
        for x in range(0, 4032, 224)
        if x >= 2048 or y >= 2048
    ]
    field = Field(D)
    if len(rows) > len(slots):
        raise ValueError(
            "Too many walls for the current atlas; increase atlas capacity"
        )
    for a, b, h, cs in rows:
        cs = [c for c in cs if available[c[4]]]
        if len(cs) < 2:
            continue
        eye = field.at(*cs[0][:2])
        crops = [
            project(
                load(c[4]), a, b, c, h, cfg["eye"] + field.at(*c[:2]) - eye, cfg["yaw"]
            ).resize((208, 208))
            for c in cs
        ]
        keep = quality(crops)
        if not keep:
            continue
        crop = blend([crops[k] for k in keep])
        if not visible(crop):
            continue
        sources = [cs[k] for k in keep]
        x, y = slots.pop(0)
        atlas.paste(
            Image.fromarray(
                np.pad(np.array(crop), ((8, 8), (8, 8), (0, 0)), mode="edge")
            ),
            (x - 8, y - 8),
        )
        old[key(a, b)] = dict(
            rect=[x, y, 208, 208],
            height=h,
            camera=sources[0],
            sources=sources,
            projectionReference=cs[0],
        )
    if len(old) == len(cfg["accepted"]):
        raise RuntimeError(
            "No new multi-view observations; preserving the existing atlas"
        )
    print(len(old), "total walls")
    if all(r["rect"][1] + r["rect"][3] + 8 <= 2048 for r in old.values()):
        atlas = atlas.crop((0, 0, 4096, 2048))
    atlas.save("facades.jpg", quality=94)
    Path("facades.json").write_text(json.dumps(old, indent=2))


if __name__ == "__main__":
    run()
