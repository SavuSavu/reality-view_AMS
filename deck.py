import numpy as np, shapely as sh, json, trimesh as tm
from district import terrain, Path, Image
from scipy.ndimage import gaussian_filter1d, maximum_filter1d


def deck(xy):
    sample = terrain()
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    t = np.arange(0, s[-1], 1.0)
    xy = np.stack([np.interp(t, s, c) for c in xy.T], 1)
    tangent = np.gradient(xy, axis=0)
    normal = tangent[:, ::-1] * [-1, 1] / np.linalg.norm(tangent, axis=1)[:, None]
    left = xy + normal * 1.72
    right = xy - normal * 1.72
    h = np.maximum.reduce([sample(xy + normal * i) for i in [-2, -1, 0, 1, 2]]) + 0.12
    for a in (h, h[::-1]):
        for i in range(1, len(a)):
            a[i] = max(a[i], a[i - 1] - 0.055)
    h = gaussian_filter1d(h, 4, mode="nearest") + 0.18

    def vertices(p):
        return np.c_[p[:, 0], h, -p[:, 1]]

    v = np.stack([vertices(left), vertices(right)], axis=1).reshape(-1, 3)
    k = np.arange(len(t) - 1) * 2
    f = np.vstack([np.stack([k, k + 1, k + 2], 1), np.stack([k + 1, k + 3, k + 2], 1)])
    m = tm.Trimesh(v, f, process=False)
    if np.min(m.face_normals[:, 1]) < 0.9:
        raise ValueError("Folded or steep deck")
    uv = np.c_[np.tile([0, 1], len(t)), np.repeat(t / 4, 2)]
    m.visual = tm.visual.TextureVisuals(
        uv=uv,
        material=tm.visual.material.PBRMaterial(
            baseColorTexture=Image.open("Road.jpg"),
            roughnessFactor=1,
            metallicFactor=0,
            doubleSided=True,
        ),
    )
    out = Path("district")
    out.mkdir(exist_ok=True)
    scene = tm.Scene()
    scene.add_geometry(m, geom_name="Deck", node_name="Deck")
    for i in [0, 1]:
        rim = v[i::2]
        side = np.stack([rim, rim - [0, 4, 0]], axis=1).reshape(-1, 3)
        skirt = tm.Trimesh(side, f if i else f[:, ::-1], process=False)
        skirt.visual.face_colors = [91, 85, 77, 255]
        scene.add_geometry(skirt)
    scene.export(out / "deck.glb")
    (out / "course.json").write_text(
        json.dumps(
            dict(name="Dike run", points=vertices(xy).round(5).tolist(), halfWidth=1.35)
        )
    )
    print(len(t), max(abs(np.diff(h))), xy[0], xy[-1])
