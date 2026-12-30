"""Build outer Amsterdam blocks with simplified BGT geometry and AHN relief."""

import numpy as np, shapely as sh, trimesh as tm, json
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from shapely.geometry import box
from pathlib import Path
from PIL import Image
from build import parts, Field, D


def terrain():
    grid = np.load("cache/grade.npy")
    valid = np.isfinite(grid) & (grid > -12) & (grid < 50)
    if not valid.any():
        raise ValueError("Missing survey")
    grid = gaussian_filter(
        grid[
            tuple(
                distance_transform_edt(
                    ~valid, return_distances=False, return_indices=True
                )
            )
        ],
        2,
    )
    field = Field(D)

    def sample(p):
        p = np.asarray(p)
        height = (
            map_coordinates(
                grid, (p[:, ::-1] * [-1, 1] / 2 + 624.5).T, order=1, mode="nearest"
            )
            - field.datum
        )
        mix = np.clip((np.max(abs(p), axis=1) - 250) / 20, 0, 1)
        return field.sample(p) * (1 - mix) + height * mix

    return sample


def make():
    sample = terrain()
    buildings = sh.get_parts(sh.from_geojson(Path("cache/outer.json").read_text()))
    tree = sh.STRtree(buildings)
    out = Path("district")
    out.mkdir(exist_ok=True)
    for i in range(-2, 3):
        for j in range(-2, 3):
            if i == j == 0:
                continue
            origin = np.array([i, j]) * 500
            region = box(*(origin - 250), *(origin + 250))
            scene = tm.Scene()

            def mesh(name, v, f, texture=None, uv=None, color=None):
                m = tm.Trimesh(
                    np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]), f, process=False
                )
                if texture:
                    m.visual = tm.visual.TextureVisuals(
                        uv=uv,
                        material=tm.visual.material.PBRMaterial(
                            baseColorTexture=texture,
                            roughnessFactor=1,
                            metallicFactor=0,
                            doubleSided=True,
                        ),
                    )
                else:
                    m.visual.face_colors = color
                scene.add_geometry(m, node_name=name, geom_name=name)

            z = np.linspace(-250, 250, 101)
            p = np.stack(np.meshgrid(z, z), axis=-1).reshape(-1, 2) + origin
            k = np.arange(len(p)).reshape(101, 101)[:-1, :-1].ravel()
            f = np.vstack(
                [
                    np.stack([k, k + 1, k + 101], 1),
                    np.stack([k + 1, k + 102, k + 101], 1),
                ]
            )
            mesh(
                "Aerial",
                np.c_[p, sample(p)],
                f,
                Image.open(f"cache/air{i}_{j}.jpg"),
                (p - origin) / 500 + 0.5,
            )
            vs = []
            fs = []
            colors = []
            count = 0
            for idx in tree.query(region):
                for poly in parts(buildings[idx].buffer(0).intersection(region)):
                    if poly.area < 5:
                        continue
                    v, f = tm.creation.triangulate_polygon(poly, engine="earcut")
                    h = np.median(sample(v)) + (3 if poly.area < 30 else 6 + idx % 5)
                    offset = count
                    vs.append(np.c_[v, np.full(len(v), h)])
                    fs.append(f + offset)
                    colors.extend([[130, 85, 66, 255]] * len(f))
                    count += len(v)
                    a = sh.get_coordinates(poly.exterior)
                    n = len(a)
                    vs.extend([np.c_[a, sample(a) - 1], np.c_[a, np.full(n, h)]])
                    k = np.arange(n - 1) + count
                    fs.extend(
                        [
                            np.stack([k, k + 1, k + n], 1),
                            np.stack([k + 1, k + n + 1, k + n], 1),
                        ]
                    )
                    colors.extend(
                        [[155 + int(idx) % 38, 132, 110, 255]] * (2 * (n - 1))
                    )
                    count += 2 * n
            if vs:
                mesh("Blocks", np.vstack(vs), np.vstack(fs), color=colors)
            scene.export(out / f"{i}_{j}.glb")


if __name__ == "__main__":
    make()
