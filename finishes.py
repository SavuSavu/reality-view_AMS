"""Seeded repeatable maps. All generated offline, no runtime shader dependency."""

import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image, ImageDraw
from trimesh.visual.material import PBRMaterial


def finishes():
    rng = np.random.default_rng(42)
    n = 512
    y, x = np.indices((n, n))
    result = {}

    def noise(scale=0):
        a = gaussian_filter(rng.normal(size=x.shape), scale, mode="wrap")
        return a / a.std()

    def add(name, rgb, rough=0.88):
        im = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))
        im.save(name + ".jpg", quality=90)
        result[name] = PBRMaterial(
            name=name,
            baseColorTexture=Image.open(name + ".jpg"),
            roughnessFactor=rough,
            metallicFactor=0,
            doubleSided=True,
        )

    def shade(color, a):
        return np.array(color) + a[:, :, None]

    add("Road", shade([77, 75, 72], noise() * 17 + noise(2) * 6 + noise(13) * 3))
    for name, col, w, h in [
        ("Walk", [150, 132, 111], 64, 32),
        ("Masonry", [133, 73, 53], 48, 16),
        ("Roof", [147, 69, 39], 32, 48),
    ]:
        if name == "Masonry":
            w = 64
        if name == "Roof":
            h = 64
        xx = (x + (y // h % 2) * (0 if name == "Roof" else w // 2)) % n
        value = rng.normal(0, 9, (n // h, n // w))[y // h, xx // w] + noise() * 8
        if name == "Roof":
            value += 18 * np.cos(xx * 2 * np.pi / w) - 24 * np.exp(-(y % h) / 6)
        value[(xx % w < 2) | (y % h < 2)] = 26 if name == "Masonry" else -36
        add(name, shade(col, value))
    ripple = noise((0.9, 6)) * 7 + noise((3, 18)) * 4
    add("Water", shade([46, 85, 91], ripple), 0.21)
    leaves = Image.new("RGBA", (n, n))
    d = ImageDraw.Draw(leaves)
    for i in range(145):
        a = rng.uniform(0, 2 * np.pi)
        r = np.sqrt(rng.random()) * 188
        cx = 256 + r * np.cos(a)
        cy = 256 + r * np.sin(a)
        c = 0.75 + 0.42 * (1 - cy / 512) + rng.uniform(-0.25, 0.25)
        d.line((256, 410, cx, cy), fill=(59, 46, 26, 255), width=3)
        for _ in range(150):
            u, v = rng.normal([cx, cy], [18, 17])
            f = c * rng.uniform(0.68, 1.34)
            d.ellipse(
                (u, v, u + 7, v + 5), fill=(int(68 * f), int(104 * f), int(35 * f), 255)
            )
    leaves.save("Crown.png")
    result["Crown"] = PBRMaterial(
        name="Crown",
        baseColorTexture=leaves,
        alphaMode="MASK",
        alphaCutoff=0.45,
        roughnessFactor=1,
        metallicFactor=0,
        doubleSided=True,
    )
    return result
