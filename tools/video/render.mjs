// Render every <stem>.html in a folder to <stem>.png at 1280x720 (device scale 1), waiting for web fonts.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright"); // resolved through NODE_PATH (a global install) or a local one
import { readFileSync } from "node:fs";
import { join } from "node:path";
const dir = process.argv[2];
const frames = JSON.parse(readFileSync(join(dir, "frames.json"), "utf8"));
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
for (const f of frames) {
  await page.goto("file://" + join(dir, f.stem + ".html"), { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: join(dir, f.stem + ".png") });
}
await browser.close();
