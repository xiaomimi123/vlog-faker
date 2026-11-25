import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const puppeteer = require('../../../refs/overlay-studio/motion-playground/node_modules/puppeteer');

const [,, htmlFile, outMov, durationArg = '4.0', fpsArg = '30'] = process.argv;
if (!htmlFile || !outMov) {
  console.error('Usage: node motion_html.mjs <template.html> <out.mov> [durationSec] [fps]');
  process.exit(1);
}

const duration = parseFloat(durationArg);
const fps = parseInt(fpsArg, 10);
const totalFrames = Math.max(1, Math.round(duration * fps));
const frameMs = 1000 / fps;

const tmpDir = fs.mkdtempSync('/tmp/vlog_motion_');
const htmlUrl = 'file://' + path.resolve(htmlFile);

const browser = await puppeteer.launch({
  headless: true,
  executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--force-color-profile=srgb', '--disable-lcd-text', '--run-all-compositor-stages-before-draw']
});

try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
  const cdp = await page.createCDPSession();
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await page.goto(htmlUrl, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);

  for (let i = 0; i < totalFrames; i++) {
    const tSec = i / fps;
    await page.evaluate((t) => {
      if (typeof window.setFrameTime === 'function') window.setFrameTime(t);
    }, tSec);
    const framePath = path.join(tmpDir, `f_${String(i).padStart(5, '0')}.png`);
    await page.screenshot({ path: framePath, omitBackground: true });
  }
} finally {
  await browser.close();
}

const res = spawnSync('ffmpeg', [
  '-y', '-hide_banner', '-loglevel', 'error',
  '-framerate', String(fps),
  '-i', path.join(tmpDir, 'f_%05d.png'),
  '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le',
  path.resolve(outMov)
], { encoding: 'utf8' });

fs.rmSync(tmpDir, { recursive: true, force: true });
if (res.status !== 0) {
  console.error('FFmpeg failed:', res.stderr);
  process.exit(1);
}
console.log(`Rendered ${totalFrames} transparent frames -> ${outMov}`);
