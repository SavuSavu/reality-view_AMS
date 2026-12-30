import { Sprint } from "./simulation.js";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Raycaster, Vector3 } from "three";
const sim = new Sprint(JSON.parse(readFileSync("course.json")));
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({ width: 1, height: 1 });
async function load(path) {
  let b = readFileSync(path);
  return (
    await new GLTFLoader().parseAsync(
      b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength),
      "",
    )
  ).scene;
}
const world = await load("tile.glb");
const collision = await load("collision.glb");
const road = world.getObjectByName("Road");
assert.ok(road);
world.updateMatrixWorld();
collision.updateMatrixWorld();
const ray = new Raycaster();
let worst = 0;
for (let i = 0; i <= Math.ceil(sim.length * 5); i++)
  for (const offset of [-sim.limit, 0, sim.limit]) {
    const { pos } = sim.sample(i / 5, offset);
    ray.set(pos.clone().add(new Vector3(0, 5, 0)), new Vector3(0, -1, 0));
    const a = ray.intersectObject(road)[0],
      b = ray.intersectObject(collision)[0];
    assert.ok(a && b && Math.abs(a.distance - b.distance) < 1e-5);
    worst = Math.max(worst, Math.abs(a.distance - 5));
  }
assert.ok(worst < 0.1);
console.log("Route m", sim.length, "max height error m", worst);
const dt = 1 / 120;
sim.tick(dt, false, false, 0);
assert.equal(sim.time, 0);
for (let i = 0; i < 120; i++) sim.tick(dt, true, false, 1);
assert.ok(sim.offset > 0 && sim.offset <= sim.limit);
for (let i = 0; i < 120; i++) sim.tick(dt, false, true, -1);
assert.equal(sim.speed, 0);
sim.reset();
assert.equal(sim.offset, 0);
assert.equal(sim.state, "ready");
for (let i = 0; i < 6000 && sim.state !== "finished"; i++)
  sim.tick(dt, true, false, 0);
assert.equal(sim.state, "finished");
assert.equal(sim.s, sim.length);
const time = sim.time;
sim.tick(dt, true, false, 1);
assert.equal(sim.time, time);
console.log("Full throttle seconds", time);
const t = performance.now();
for (let i = 0; i < 100000; i++) {
  if (sim.state === "finished") sim.reset();
  sim.tick(dt, true, false, 0);
  sim.sample(sim.s);
}
console.log("100k physics + position steps ms", performance.now() - t);
import { decode } from "./streaming.js";
const manifest = JSON.parse(readFileSync("stream/map.json"));
let triangles = 0;
const batches = new Map();
function key(g, i) {
  let pts = [];
  for (let j = i; j < i + 3; j++) {
    const v = g.index.getX(j);
    pts.push(
      ...new Vector3().fromBufferAttribute(g.attributes.position, v).toArray(),
    );
  }
  return pts.join(",");
}
world.traverse((o) => {
  if (o.isMesh) {
    const g = o.geometry;
    let faces = new Map();
    for (let i = 0; i < g.index.count; i += 3) {
      let k = key(g, i);
      faces.set(k, (faces.get(k) || 0) + 1);
    }
    batches.set(o.name, faces);
  }
});
for (const c of manifest.cells) {
  let b = readFileSync("stream/" + c.file);
  const group = decode(
    b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength),
    c,
    {},
  );
  for (const mesh of group.children) {
    let g = mesh.geometry;
    let faces = batches.get(mesh.name);
    for (let i = 0; i < g.index.count; i += 3) {
      let k = key(g, i);
      assert.ok(faces.get(k) > 0);
      faces.set(k, faces.get(k) - 1);
      triangles++;
    }
  }
}
assert.equal(triangles, manifest.triangles);
for (const faces of batches.values())
  assert.ok([...faces.values()].every((n) => n === 0));
console.log(
  "Stream parity:",
  triangles,
  "faces",
  manifest.cells.length,
  "cells",
);
