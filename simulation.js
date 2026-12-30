import { Vector3, MathUtils } from "three";
export class Sprint {
  constructor(course) {
    this.points = course.points.map((p) => new Vector3(...p));
    this.limit = course.halfWidth - 0.83;
    this.dist = [0];
    for (let i = 1; i < this.points.length; i++)
      this.dist.push(
        this.dist.at(-1) + this.points[i].distanceTo(this.points[i - 1]),
      );
    this.length = this.dist.at(-1);
    this.reset();
  }
  reset() {
    this.speed = this.s = this.offset = this.time = this.lateral = 0;
    this.state = "ready";
  }
  sample(s, offset = 0) {
    const d = MathUtils.clamp(s, 0, this.length);
    let i = 1;
    let hi = this.dist.length - 1;
    while (i < hi) {
      const mid = (i + hi) >>> 1;
      if (this.dist[mid] < d) i = mid + 1;
      else hi = mid;
    }
    const a = this.points[i - 1],
      b = this.points[i],
      t = (d - this.dist[i - 1]) / (this.dist[i] - this.dist[i - 1]);
    const pos = a.clone().lerp(b, t),
      dir = b.clone().sub(a).normalize();
    pos.x -= dir.z * offset;
    pos.z += dir.x * offset;
    return { pos, dir };
  }
  tick(dt, gas, brake, steer) {
    if (
      this.state === "finished" ||
      (this.state === "ready" && (!gas || brake))
    )
      return;
    this.state = "driving";
    const accel = brake ? -11 : gas ? 5.8 : -1.6;
    this.speed = MathUtils.clamp(
      this.speed + (accel - 0.006 * this.speed ** 2) * dt,
      0,
      31,
    );
    this.lateral = MathUtils.damp(
      this.lateral,
      steer * Math.min(this.speed * 0.3, 3.8),
      9,
      dt,
    );
    this.offset += this.lateral * dt;
    if (Math.abs(this.offset) > this.limit) {
      this.offset = Math.sign(this.offset) * this.limit;
      this.speed *= Math.exp(-1.6 * dt);
      this.lateral = 0;
    }
    this.time += Math.min(
      dt,
      (this.length - this.s) / Math.max(this.speed, 1e-8),
    );
    this.s = Math.min(this.length, this.s + dt * this.speed);
    if (this.s >= this.length) {
      this.state = "finished";
      this.speed = 0;
    }
  }
}
