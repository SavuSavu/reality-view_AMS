"""Build static spatial batches from a single local Y-up game GLB."""

from pathlib import Path
import json, struct
import trimesh as tm
import numpy as np


def pack(cell=100):
    out = Path("stream")
    out.mkdir(exist_ok=True)
    with open("tile.glb", "rb") as src:
        src.seek(12)
        size, _ = struct.unpack("<II", src.read(8))
        doc = json.loads(src.read(size))
        src.read(8)
        raw = src.read()
    mats = {}
    for m in doc["materials"]:
        p = m["pbrMetallicRoughness"]
        im = doc["images"][doc["textures"][p["baseColorTexture"]["index"]]["source"]]
        v = doc["bufferViews"][im["bufferView"]]
        start = v.get("byteOffset", 0)
        fn = m["name"] + (".png" if im["mimeType"] == "image/png" else ".jpg")
        (out / fn).write_bytes(raw[start : start + v["byteLength"]])
        mats[m["name"]] = dict(
            file=fn, roughness=p["roughnessFactor"], alpha=m.get("alphaCutoff", 0)
        )
    scene = tm.load_scene("tile.glb", process=False)
    buckets = {}
    count = 0
    for name, m in scene.geometry.items():
        groups = np.floor(m.triangles_center[:, [0, 2]] / cell).astype(int)
        count += len(groups)
        for x, z in np.unique(groups, axis=0):
            ids = np.flatnonzero((groups == [x, z]).all(axis=1))
            indices, faces = np.unique(m.faces[ids], return_inverse=True)
            material = (
                m.visual.material.name if m.visual.kind == "texture" else "vertex"
            )
            attrs = (
                m.visual.uv
                if material != "vertex"
                else m.visual.vertex_colors[:, :3] / 255
            )
            key = f"{x}_{z}"
            batch = buckets.setdefault(key, [])
            batch.append(
                (name, material, m.vertices[indices], attrs[indices], faces.ravel())
            )
    cells = []
    for key, batches in sorted(buckets.items()):
        fn = key + ".bin"
        parts = []
        points = []
        with (out / fn).open("wb") as fp:
            for name, material, verts, attr, faces in batches:
                parts.append([name, material, len(verts), len(faces)])
                points.append(verts)
                fp.write(verts.astype("<f4").tobytes())
                fp.write(attr.astype("<f4").tobytes())
                fp.write(faces.astype("<u4").tobytes())
        v = np.vstack(points)
        cells.append(
            dict(file=fn, bounds=[v.min(0).tolist(), v.max(0).tolist()], parts=parts)
        )
    manifest = dict(materials=mats, cells=cells, triangles=count)
    (out / "map.json").write_text(json.dumps(manifest, separators=(",", ":")))
    print(len(cells), "cells", count, "triangles")


if __name__ == "__main__":
    pack()
