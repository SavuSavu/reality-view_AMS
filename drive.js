import * as T from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { makeStream } from "./streaming.js";
import { Sprint } from "./simulation.js";
const el = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
async function start() {
  const mobile = matchMedia("(pointer:coarse)").matches;
  const bench = query.has("bench");
  let elapsed = 0,
    samples = [],
    result = "",
    warm = 0;

  const renderer = new T.WebGLRenderer({
    antialias: !mobile && !query.has("full"),
    powerPreference: "high-performance",
  });
  // Some Android emulators render WebGL correctly but present a blank canvas.
  // Read back only on request, since this forces GPU synchronization.
  const compat = query.has("compat");
  const target = compat ? new T.WebGLRenderTarget(1, 1) : null;
  let pixels, frameImage, display;
  if (compat) {
    target.texture.colorSpace = T.SRGBColorSpace;
    display = document
      .createElement("canvas")
      .getContext("2d", { willReadFrequently: true });
    display.canvas.style.transform = "scaleY(-1)";
  }
  document.body.prepend(compat ? display.canvas : renderer.domElement);

  const scene = new T.Scene(),
    camera = new T.PerspectiveCamera(73, 1, 0.08, 480);
  function resize() {
    renderer.setPixelRatio(Math.min(devicePixelRatio, mobile ? 1 : 1.5));
    camera.aspect = innerWidth / innerHeight;
    camera.fov = camera.aspect < 0.8 ? 92 : 73;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
    if (compat) {
      const { width, height } = renderer.domElement;
      target.setSize(width, height);
      display.canvas.width = width;
      display.canvas.height = height;
      display.canvas.style.width = innerWidth + "px";
      display.canvas.style.height = innerHeight + "px";
      frameImage = display.createImageData(width, height);
      pixels = new Uint8Array(frameImage.data.buffer);
      renderer.setRenderTarget(target);
    }
  }
  resize();
  addEventListener("resize", resize);
  scene.background = new T.Color(0xb6d5e7);
  scene.fog = new T.FogExp2(0xc8ddea, 0.006);
  const sun = new T.DirectionalLight(0xffedcc, 2.1);
  sun.position.set(-65, 110, 40);
  scene.add(sun, new T.HemisphereLight(0xe4f6ff, 0xb7af99, 1.9));
  const full = query.has("full");
  const course = await fetch(
    full ? "district/course.json" : "course.json",
  ).then((r) => r.json());
  const sim = new Sprint(course);
  const startDistance = bench && full && query.has("canal") ? 1350 : 0;
  sim.s = startDistance;
  const spawn = sim.sample(startDistance).pos;
  let stream = null;
  if (new URLSearchParams(location.search).has("stream")) {
    stream = await makeStream(scene);
    await stream.update(spawn);
    scene.fog.density = 0.012;
  } else scene.add((await new GLTFLoader().loadAsync("tile.glb")).scene);
  if (full) {
    camera.far = 165;
    camera.updateProjectionMatrix();
    const { district, subdivide } = await import("./district.js");
    const update = district(scene);
    const central = stream;
    stream = { update: (p) => Promise.all([update(p), central?.update(p)]) };
    scene.fog.density = 0.014;
    const [deck, bridges] = await Promise.all([
      new GLTFLoader().loadAsync("district/deck.glb"),
      new GLTFLoader().loadAsync("district/bridges.glb"),
      stream.update(spawn),
    ]);
    scene.add(bridges.scene);
    deck.scene.traverse((o) => {
      if (o.isMesh)
        o.material = new T.MeshBasicMaterial({
          map: o.material.map,
          vertexColors: !!o.geometry.attributes.color,
          side: T.DoubleSide,
        });
    });
    scene.add(subdivide(deck.scene));
  }
  let lastStream = -Infinity;
  el("name").textContent = course.name;
  if (course.district || full) {
    const link = document.createElement("a");
    link.textContent = full ? "Canal sprint ↗" : "Full map ↗";
    link.href = full ? "./" : "?full";
    if (compat) link.search += link.search ? "&compat" : "?compat";
    el("name").parentElement.append(link);
    link.style.cssText = "display:block;font-size:12px;padding:4px 0";
  }
  const keys = new Set(),
    pointers = new Map();
  const held = (k) => {
    if (keys.has(k)) return true;
    for (const value of pointers.values()) if (value === k) return true;
    return false;
  };
  const clear = () => {
    keys.clear();
    pointers.clear();
    document.querySelectorAll(".on").forEach((b) => b.classList.remove("on"));
  };
  const reset = () => {
    clear();
    sim.reset();
    sim.s = startDistance;
    elapsed = 0;
    samples = [];
    result = "";
    warm = 0;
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
    b.oncontextmenu = (e) => e.preventDefault();
    b.onpointerup =
      b.onpointercancel =
      b.onlostpointercapture =
        (e) => {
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
    if (bench && !result && warm++ > 10) {
      samples.push(now - last);
      elapsed += now - last;
      if (elapsed >= 6000 || sim.state === "finished") {
        const sorted = [...samples].sort((a, b) => a - b);
        result = `${renderer.domElement.width}×${renderer.domElement.height} · ${((1000 * samples.length) / elapsed).toFixed(1)} fps · p95 ${Math.round(sorted[Math.ceil(0.95 * sorted.length) - 1])} ms · ${samples.length} frames`;
        el("stats").textContent = result;
      }
    }
    acc += Math.min(0.1, (now - last) / 1000);
    last = now;
    while (acc >= 1 / 120) {
      sim.tick(
        1 / 120,
        held("ArrowUp") || (bench && warm > 10 && !result),
        held("ArrowDown"),
        Number(held("ArrowRight")) - Number(held("ArrowLeft")),
      );
      acc -= 1 / 120;
    }
    const { pos, dir } = sim.sample(sim.s, sim.offset);
    pos.y += 1.24;
    camera.position.copy(pos);
    const lookAhead = sim.sample(sim.s + 9, sim.offset).pos;
    lookAhead.y += 1.16;
    lookAhead.addScaledVector(dir, Math.max(0, sim.s + 9 - sim.length));
    camera.lookAt(lookAhead);
    if (stream && Math.abs(sim.s - lastStream) > 5) {
      lastStream = sim.s;
      stream.update(pos).catch((err) => {
        el("stats").textContent = err.message;
        console.error(err);
      });
    }
    renderer.render(scene, camera);
    if (compat) {
      renderer.readRenderTargetPixels(
        target,
        0,
        0,
        target.width,
        target.height,
        pixels,
      );
      display.putImageData(frameImage, 0, 0);
    }
    frames++;
    if (!result && now - stamp > 750) {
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
    el("bar").style.transform = `scaleX(${sim.s / sim.length})`;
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
