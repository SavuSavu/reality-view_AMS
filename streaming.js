import * as T from "three";
export function decode(buffer, cell, materials) {
  let cursor = 0;
  const group = new T.Group();
  function take(type, n) {
    const view = new type(buffer, cursor, n);
    cursor += view.byteLength;
    return view;
  }
  for (const [name, mat, n, k] of cell.parts) {
    const g = new T.BufferGeometry();
    g.setAttribute(
      "position",
      new T.BufferAttribute(take(Float32Array, 3 * n), 3),
    );
    const vertex = mat === "vertex";
    g.setAttribute(
      vertex ? "color" : "uv",
      new T.BufferAttribute(
        take(Float32Array, (vertex ? 3 : 2) * n),
        vertex ? 3 : 2,
      ),
    );
    g.setIndex(new T.BufferAttribute(take(Uint32Array, k), 1));
    g.computeVertexNormals();
    const obj = new T.Mesh(g, materials[mat]);
    obj.name = name;
    group.add(obj);
  }
  if (cursor !== buffer.byteLength)
    throw new Error("Invalid map section " + cell.file);
  return group;
}
async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response;
}
export async function makeStream(scene, base = "stream/") {
  const doc = await (await get(base + "map.json")).json();
  const textures = new T.TextureLoader();
  const materials = {
    vertex: new T.MeshStandardMaterial({
      vertexColors: true,
      side: T.DoubleSide,
    }),
  };
  await Promise.all(
    Object.entries(doc.materials).map(async ([name, m]) => {
      const map = await textures.loadAsync(base + m.file);
      map.colorSpace = T.SRGBColorSpace;
      map.wrapS = map.wrapT = T.RepeatWrapping;
      map.anisotropy = 4;
      materials[name] = new T.MeshStandardMaterial({
        map,
        roughness: m.roughness,
        alphaTest: m.alpha,
        side: T.DoubleSide,
      });
    }),
  );
  for (const c of doc.cells)
    c.box = new T.Box3(...c.bounds.map((v) => new T.Vector3(...v)));
  function update(position) {
    const pending = [];
    for (const c of doc.cells) {
      const d = c.box.distanceToPoint(position);
      c.wanted = d <= 210;
      if (!c.wanted) {
        if (c.group) {
          scene.remove(c.group);
          c.group.children.forEach((o) => o.geometry.dispose());
          c.group = null;
        }
        continue;
      }
      if (c.group) continue;
      if (!c.request)
        c.request = get(base + c.file)
          .then((r) => r.arrayBuffer())
          .then((buf) => {
            if (c.wanted) {
              c.group = decode(buf, c, materials);
              scene.add(c.group);
            }
          })
          .finally(() => {
            c.request = null;
          });
      pending.push(c.request);
    }
    return Promise.all(pending);
  }
  return { update, doc };
}
