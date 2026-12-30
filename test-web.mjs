import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
const browser = await chromium.launch({
  executablePath:
    process.env.CHROMIUM ||
    execFileSync("which", ["chromium"], { encoding: "utf8" }).trim(),
  args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
});
try {
  const page = await browser.newPage({ viewport: { width: 800, height: 450 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.route("http://game.test/**", async (route) => {
    const url = new URL(route.request().url());
    const p = resolve(
      "." + (url.pathname === "/" ? "/index.html" : url.pathname),
    );
    if (!p.startsWith(process.cwd() + "/")) return route.abort();
    return route.fulfill({ path: p });
  });

  await page.goto(
    "http://game.test/?" +
      ["stream", "full"]
        .filter((k) => process.argv.includes("--" + k))
        .join("&"),
  );
  await page.waitForFunction(
    () =>
      document.querySelector("#cue").textContent.startsWith("Hold") ||
      document.querySelector("#cue").textContent.startsWith("Can"),
  );
  assert.deepEqual(errors, []);
  mkdirSync("cache", { recursive: true });
  await page.screenshot({ path: "cache/game.png" });
  await page.keyboard.down("ArrowUp");
  await page.waitForFunction(
    () => Number(document.querySelector("#speed").textContent) > 10,
  );
  await page.keyboard.up("ArrowUp");
  await page.keyboard.down("ArrowDown");
  await page.waitForFunction(
    () => document.querySelector("#speed").textContent === "0",
  );
  await page.keyboard.up("ArrowDown");
  await page.keyboard.press("r");
  await page.waitForFunction(
    () => document.querySelector("#time").textContent === "0.000 s",
  );
  const start = performance.now();
  await page.evaluate(() => {
    window.framesMs = [];
    let last = performance.now();
    function frame(now) {
      window.framesMs.push(now - last);
      last = now;
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  });
  page.on("pageerror", (e) => console.error(e));
  await page.keyboard.down("ArrowUp");
  await page.waitForFunction(
    () => document.querySelector("#cue").textContent.startsWith("Finish"),
    null,
    { timeout: process.argv.includes("--full") ? 480000 : 90000 },
  );
  await page.keyboard.up("ArrowUp");
  console.log(
    "Mean render fps",
    await page.evaluate(
      () =>
        (1000 * window.framesMs.length) /
        window.framesMs.reduce((a, b) => a + b, 0),
    ),
  );
  console.log(
    "800x450 SwiftShader",
    await page.locator("#stats").innerText(),
    await page.locator("#time").innerText(),
    "wall ms",
    performance.now() - start,
  );
  await page.locator("#restart").click();
  await page.waitForFunction(
    () => document.querySelector("#time").textContent === "0.000 s",
  );
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
