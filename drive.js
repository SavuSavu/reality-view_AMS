import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { makeStream } from "./streaming.js";
import { Sprint } from "./simulation.js";
const el = (id) => document.getElementById(id);
async function start() {
  const renderer = new T.WebGLRenderer({
    antialias: true,
    powerPreference: "high-performance",
  });
  document.body.prepend(renderer.domElement);
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(73, 1, 0.08, 480);
  function resize() {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  }
  resize();
  addEventListener("resize", resize);
  scene.background = new T.Color(0xb6d5e7);
  scene.fog = new T.FogExp2(0xc8ddea, 0.006);
  const sun = new T.DirectionalLight(0xffedcc, 2.1);
  sun.position.set(-65, 110, 40);
  scene.add(sun, new T.HemisphereLight(0xe4f6ff, 0xb7af99, 1.9));
  const course = await fetch("course.json").then((r) => r.json());
  const sim = new Sprint(course);
  let stream = null;
  if (new URLSearchParams(location.search).has("stream")) {
    stream = await makeStream(scene);
    await stream.update(sim.points[0]);
    scene.fog.density = 0.012;
  } else scene.add((await new GLTFLoader().loadAsync("tile.glb")).scene);
  let lastStream = -Infinity;
  el("name").textContent = course.name;
  const keys = new Set(),
    pointers = new Map();
  const held = (k) => keys.has(k) || [...pointers.values()].includes(k);
  const clear = () => {
    keys.clear();
    pointers.clear();
    document.querySelectorAll(".on").forEach((b) => b.classList.remove("on"));
  };
  const reset = () => {
    clear();
    sim.reset();
  };
  el("restart").onclick = reset;
  addEventListener("keydown", (e) => {
    if (e.code.startsWith("Arrow")) {
      e.preventDefault();
      keys.add(e.code);
    }
    if (e.code === "KeyR" && !e.repeat) reset();
  });
  addEventListener("keyup", (e) => keys.delete(e.code));
  addEventListener("blur", clear);
  for (const b of document.querySelectorAll("[data-key]")) {
    b.onpointerdown = (e) => {
      b.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, b.dataset.key);
      b.classList.add("on");
    };
    b.onlostpointercapture = (e) => {
      pointers.delete(e.pointerId);
      b.classList.remove("on");
    };
  }
  const flag = new T.Group(),
    finish = sim.sample(sim.length);
  flag.position.copy(finish.pos);
  flag.rotation.y = Math.atan2(finish.dir.x, finish.dir.z);
  for (const x of [-2, 2]) {
    let post = new T.Mesh(
      new T.BoxGeometry(0.09, 3.7, 0.09),
      new T.MeshStandardMaterial({ color: 0x174234 }),
    );
    post.position.set(x, 1.85, 0);
    flag.add(post);
  }
  const bitmap = document.createElement("canvas");
  bitmap.width = 512;
  bitmap.height = 64;
  const ctx = bitmap.getContext("2d");
  for (let i = 0; i < 32; i++)
    for (let j = 0; j < 4; j++) {
      ctx.fillStyle = (i + j) % 2 ? "#fff" : "#10292d";
      ctx.fillRect(i * 16, j * 16, 16, 16);
    }
  const banner = new T.Mesh(
    new T.PlaneGeometry(4, 0.5),
    new T.MeshBasicMaterial({
      map: new T.CanvasTexture(bitmap),
      side: T.DoubleSide,
    }),
  );
  banner.position.y = 3.45;
  flag.add(banner);
  scene.add(flag);
  let last = performance.now(),
    acc = 0,
    frames = 0,
    stamp = last;
  function frame(now) {
    acc += Math.min(0.1, (now - last) / 1000);
    last = now;
    while (acc >= 1 / 120) {
      sim.tick(
        1 / 120,
        held("ArrowUp"),
        held("ArrowDown"),
        Number(held("ArrowRight")) - Number(held("ArrowLeft")),
      );
      acc -= 1 / 120;
    }
    const { pos, dir } = sim.sample(sim.s, sim.offset);
    pos.y += 1.24;
    camera.position.copy(pos);
    const target = sim.sample(sim.s + 9, sim.offset).pos;
    target.y += 1.16;
    target.addScaledVector(dir, Math.max(0, sim.s + 9 - sim.length));
    camera.lookAt(target);
    if (stream && Math.abs(sim.s - lastStream) > 5) {
      lastStream = sim.s;
      stream.update(pos).catch((err) => {
        el("stats").textContent = err.message;
        console.error(err);
      });
    }
    renderer.render(scene, camera);
    frames++;
    if (now - stamp > 750) {
      el("stats").textContent =
        `${Math.round((frames * 1000) / (now - stamp))} fps · ${renderer.info.render.calls} calls`;
      frames = 0;
      stamp = now;
    }
    el("cue").hidden = sim.state === "driving";
    el("cue").textContent =
      sim.state === "finished"
        ? `Finish · ${sim.time.toFixed(3)} s · R to restart`
        : "Hold Go or ↑ · ← → steer · ↓ brake";
    el("bar").style.width = (100 * sim.s) / sim.length + "%";
    el("remaining").textContent = Math.ceil(sim.length - sim.s) + " m left";
    el("time").textContent = sim.time.toFixed(3) + " s";
    el("speed").textContent = Math.round(sim.speed * 3.6);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}
start().catch((e) => {
  el("cue").textContent = `Can't start: ${e.message}`;
  console.error(e);
});
