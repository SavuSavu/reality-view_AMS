import { Sprint } from "./simulation.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Vector3, Raycaster } from "three";
import { readFileSync, statSync } from "node:fs";
import assert from "node:assert/strict";
const sim = new Sprint(JSON.parse(readFileSync("district/course.json")));
assert.ok(sim.length >= 2000 && sim.length <= 5000);
for (let i = -2; i <= 2; i++)
  for (let j = -2; j <= 2; j++)
    if (i || j) assert.ok(statSync(`district/${i}_${j}.glb`).size > 1000);
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({ width: 1, height: 1 });
const bytes = readFileSync("district/deck.glb");
const { scene } = await new GLTFLoader().parseAsync(
  bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
  "",
);
scene.updateMatrixWorld();
const ray = new Raycaster();
let worst = 0;
for (let s = 0.25; s < sim.length - 0.25; s += 2)
  for (const offset of [-sim.limit, 0, sim.limit]) {
    const { pos } = sim.sample(s, offset);
    pos.y += 5;
    ray.set(pos, new Vector3(0, -1, 0));
    const hit = ray.intersectObject(scene)[0];
    assert.ok(hit, `miss ${s}`);
    worst = Math.max(worst, Math.abs(hit.distance - 5));
  }
assert.ok(worst < 0.1);
for (let i = 0; i < 30000 && sim.state !== "finished"; i++)
  sim.tick(1 / 120, true, false, 0);
assert.equal(sim.state, "finished");
console.log(
  "District metres, max error, finish seconds",
  sim.length,
  worst,
  sim.time,
);
const bridgeBytes = readFileSync("district/bridges.glb");
const bridges = (
  await new GLTFLoader().parseAsync(
    bridgeBytes.buffer.slice(
      bridgeBytes.byteOffset,
      bridgeBytes.byteOffset + bridgeBytes.byteLength,
    ),
    "",
  )
).scene;
bridges.updateMatrixWorld();
const up = new Vector3(0, 1, 0);
const crossings = [475, 800].map((x) => ({
  x,
  lowest: Infinity,
  lanes: new Set(),
}));
let lowest = Infinity,
  hits = 0;
for (let s = 0; s < sim.length; s += 0.5)
  for (const offset of [-1.35, -sim.limit, 0, sim.limit, 1.35]) {
    ray.set(sim.sample(s, offset).pos, up);
    const hit = ray.intersectObject(bridges)[0];
    if (hit) {
      const crossing = crossings.find((c) => Math.abs(c.x - hit.point.x) < 30);
      assert.ok(crossing);
      crossing.lanes.add(offset);
      crossing.lowest = Math.min(crossing.lowest, hit.distance);
      hits++;
      lowest = Math.min(lowest, hit.distance);
    }
  }
console.log("Overhead hits, minimum modeled underside clearance", hits, lowest);
for (const c of crossings) {
  assert.equal(c.lanes.size, 5);
  assert.ok(c.lowest > 2.75, `Low clearance at ${c.x}: ${c.lowest}`);
}
