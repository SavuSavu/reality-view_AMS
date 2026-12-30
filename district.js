import { BufferGeometry, BufferAttribute, Mesh, Group } from "three";
// Keep shared vertex buffers and cull spatially compact index ranges.
export function subdivide(root, size = 100) {
  const meshes = [];
  root.traverse((o) => {
    if (o.isMesh) meshes.push(o);
  });
  for (const o of meshes) {
    const g = o.geometry,
      idx = g.index,
      pos = g.attributes.position,
      parts = new Map();
    if (!idx) continue;
    for (let k = 0; k < idx.count; k += 3) {
      const a = idx.getX(k),
        b = idx.getX(k + 1),
        c = idx.getX(k + 2);
      const key =
        Math.floor(pos.getX(a) / size) + ":" + Math.floor(pos.getZ(a) / size);
      if (!parts.has(key)) parts.set(key, []);
      parts.get(key).push(a, b, c);
    }
    const group = new Group();
    group.position.copy(o.position);
    group.quaternion.copy(o.quaternion);
    group.scale.copy(o.scale);
    for (const ids of parts.values()) {
      const sub = new BufferGeometry();
      for (const [name, attr] of Object.entries(g.attributes))
        sub.setAttribute(name, attr);
      sub.setIndex(ids);
      const bounds = new Box3();
      const v = new Vector3();
      for (const i of ids) bounds.expandByPoint(v.fromBufferAttribute(pos, i));
      sub.boundingSphere = bounds.getBoundingSphere(new Sphere());
      group.add(new Mesh(sub, o.material));
    }
    o.parent.add(group);
    o.removeFromParent();
  }
  return root;
}
import { Box3, Vector3, Sphere } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshBasicMaterial, MeshLambertMaterial, DoubleSide } from "three";
export function district(scene) {
  const loader = new GLTFLoader(),
    tiles = [];
  for (let x = -2; x <= 2; x++)
    for (let y = -2; y <= 2; y++)
      if (x || y)
        tiles.push({ x: x * 500, y: y * 500, path: `district/${x}_${y}.glb` });
  function dispose(group) {
    scene.remove(group);
    group.traverse((o) => {
      if (o.isMesh) {
        o.geometry.dispose();
        o.material.map?.dispose();
        o.material.dispose();
      }
    });
  }
  return async function update(pos) {
    await Promise.all(
      tiles.map(async (t) => {
        const distance = Math.hypot(
          Math.max(0, Math.abs(pos.x - t.x) - 250),
          Math.max(0, Math.abs(-pos.z - t.y) - 250),
        );
        t.wanted = distance < (t.group ? 220 : 175);
        if (!t.wanted) {
          if (t.group) {
            dispose(t.group);
            t.group = null;
          }
          return;
        }
        if (t.group) return;
        if (!t.pending)
          t.pending = loader
            .loadAsync(t.path)
            .then(({ scene: group }) => {
              if (t.wanted) {
                group.traverse((o) => {
                  if (!o.isMesh) return;
                  const old = o.material;
                  if (!old.map && !o.geometry.attributes.normal)
                    o.geometry.computeVertexNormals();
                  o.material = old.map
                    ? new MeshBasicMaterial({ map: old.map })
                    : new MeshLambertMaterial({
                        vertexColors: true,
                        side: DoubleSide,
                      });
                  old.dispose();
                });
                t.group = group;
                scene.add(subdivide(group));
              } else dispose(group);
            })
            .finally(() => (t.pending = null));
        return t.pending;
      }),
    );
  };
}
