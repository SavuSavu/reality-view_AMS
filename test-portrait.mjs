import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { execFileSync } from "node:child_process";
const browser = await chromium.launch({
  executablePath:
    process.env.CHROMIUM ||
    execFileSync("which", ["chromium"], { encoding: "utf8" }).trim(),
  args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 390, height: 844 },
    hasTouch: true,
    isMobile: true,
    deviceScaleFactor: 3,
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.route("http://game.test/**", async (route) => {
    const url = new URL(route.request().url());
    const p = resolve(
      "." + (url.pathname === "/" ? "/index.html" : url.pathname),
    );
    if (!p.startsWith(process.cwd() + "/")) return route.abort();
    return route.fulfill({ path: p });
  });
  const compat = process.argv.includes("--compat");
  await page.goto(
    "http://game.test/?bench" +
      (compat ? "&compat" : "") +
      (process.argv.includes("--full") ? "&full" : ""),
  );
  await page.waitForFunction(() =>
    document.querySelector("#stats").textContent.includes("p95"),
  );
  console.log(await page.locator("#stats").innerText());
  if (compat) {
    await page.evaluate(() => {
      const canvas = document.querySelector("canvas");
      const { data } = canvas
        .getContext("2d")
        .getImageData(0, 0, canvas.width, canvas.height);
      const colors = new Set(new Uint32Array(data.buffer));
      if (colors.size < 100) throw Error("Missing rendered scene");
    });
  }
  for (const width of [320, 360, 390, 430]) {
    await page.setViewportSize({ width, height: 740 });
    await page.evaluate(() => {
      const buttons = [...document.querySelectorAll("button")];
      for (const b of buttons) {
        let r = b.getBoundingClientRect();
        if (
          r.bottom >
            document.querySelector("aside").getBoundingClientRect().top ||
          r.width < 44 ||
          r.height < 44 ||
          r.left < 0 ||
          r.right > innerWidth ||
          r.bottom > innerHeight ||
          document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) !== b
        )
          throw Error("Control clipped " + b.textContent);
      }
    });
  }
  await page.locator("#restart").tap();
  await page.waitForFunction(
    () => document.querySelector("#time").textContent === "0.000 s",
  );
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
