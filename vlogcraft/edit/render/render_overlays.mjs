import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { renderJobsParallel, streamDedupedFramesToMov } from './turbo_overlay_lib.mjs';
import { startFontServer } from './motion_engine/motion_core.mjs';
import { buildOverlayPageHtml, getFrameKey, getOverlayRoi } from './motion_engine/templates.mjs';
import { resolveTheme } from './motion_engine/themes.mjs';

const ENGINE_VERSION = 'v2_motion_engine';
const require = createRequire(import.meta.url);
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..', '..', '..');

function loadPuppeteer() {
  const candidates = [
    path.join(REPO_ROOT, 'refs/overlay-studio/motion-playground/node_modules/puppeteer'),
    'puppeteer',
  ];
  for (const modPath of candidates) {
    try {
      return require(modPath);
    } catch (_) {
      // try next candidate
    }
  }
  throw new Error('Puppeteer module not found; unable to render transparent QTRLE overlays');
}

async function main() {
  const [,, specArg, outDirArg] = process.argv;
  if (!specArg || !outDirArg) {
    console.error('Usage: node render_overlays.mjs <spec.json> <outDir>');
    process.exit(1);
  }
  const spec = JSON.parse(fs.readFileSync(path.resolve(specArg), 'utf8'));
  const outDir = path.resolve(outDirArg);
  fs.mkdirSync(outDir, { recursive: true });

  const defaultTheme = resolveTheme(spec.theme || 'v1_minimal').id;
  const jobs = Array.isArray(spec.jobs) ? spec.jobs : [];
  const needProgress = Boolean(spec.progressBar);
  const fps = Number(spec.fps || 30);

  const pendingJobs = [];
  for (const rawJob of jobs) {
    const job = { ...rawJob, theme: resolveTheme(rawJob.theme || defaultTheme).id };
    const movPath = path.join(outDir, job.filename);
    const sigPath = `${movPath}.sig`;
    const metaPath = `${movPath}.meta.json`;
    const sig = crypto.createHash('sha1').update(JSON.stringify({ v: ENGINE_VERSION, fps, job })).digest('hex').slice(0, 12);
    if (fs.existsSync(movPath) && fs.existsSync(sigPath) && fs.existsSync(metaPath) && fs.readFileSync(sigPath, 'utf8').trim() === sig) {
      continue;
    }
    pendingJobs.push({ job, movPath, sigPath, metaPath, sig });
  }

  const progressPath = path.join(outDir, 'progress_bar.png');
  const pbSigPath = path.join(outDir, 'progress_bar.png.sig');
  const pbSig = `${ENGINE_VERSION}_${defaultTheme}`;
  const needRenderProgress = needProgress && (
    !fs.existsSync(progressPath)
    || !fs.existsSync(pbSigPath)
    || fs.readFileSync(pbSigPath, 'utf8').trim() !== pbSig
  );

  if (pendingJobs.length === 0 && !needRenderProgress) {
    console.log('All overlays cached, skipping Puppeteer launch.');
    return;
  }

  const puppeteer = loadPuppeteer();
  const chromeArgs = [
    '--no-sandbox',
    '--force-color-profile=srgb',
    '--disable-lcd-text',
    '--run-all-compositor-stages-before-draw',
  ];

  const fontSrv = await startFontServer();
  console.log(`Motion Engine v2 font server ready: [${fontSrv.loadedFamilies.join(', ')}]`);

  try {
    if (needRenderProgress) {
      const th = resolveTheme(defaultTheme);
      const pbProfile = fs.mkdtempSync('/tmp/vlog_chrome_pb_');
      const browser = await puppeteer.launch({
        headless: true,
        pipe: true,
        userDataDir: pbProfile,
        executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
        args: chromeArgs,
      });
      try {
        const pPage = await browser.newPage();
        await pPage.setViewport({ width: 1080, height: 6, deviceScaleFactor: 1 });
        await pPage.setContent(
          `<!DOCTYPE html><html><body style="margin:0;width:1080px;height:6px;background:linear-gradient(90deg,${th.accent},${th.accent2})"></body></html>`
        );
        await pPage.screenshot({ path: progressPath });
        fs.writeFileSync(pbSigPath, pbSig, 'utf8');
        await pPage.close();
      } finally {
        await browser.close();
        fs.rmSync(pbProfile, { recursive: true, force: true });
      }
    }

    await renderJobsParallel({
      puppeteer,
      jobs: pendingJobs,
      concurrency: 4,
      args: chromeArgs,
      renderOneJob: async (item, { browser }) => {
        const { job, movPath, sigPath, metaPath, sig } = item;
        const durSec = Math.max(0.4, Number(job.dur || job.duration || 3.4));
        const totalFrames = Math.max(2, Math.round(durSec * fps));
        const roi = getOverlayRoi({ ...job, dur: durSec });
        const keys = [];
        for (let i = 0; i < totalFrames; i++) {
          keys.push(getFrameKey({ ...job, dur: durSec }, i / fps));
        }

        const viewW = roi ? roi.width : 1080;
        const viewH = roi ? roi.height : 1920;

        const page = await browser.newPage();
        try {
          await page.setViewport({ width: viewW, height: viewH, deviceScaleFactor: 1 });
          const cdp = await page.createCDPSession();
          await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
          const html = buildOverlayPageHtml({ ...job, dur: durSec }, fontSrv.fontUrls, roi);
          await page.setContent(html, { waitUntil: 'load' });
          const fontStatus = await page.evaluate(async () => {
            if (typeof window.__loadMotionFonts === 'function') {
              return await window.__loadMotionFonts();
            }
            await document.fonts.ready;
            return {};
          });

          const peakT = Math.min(durSec * 0.52, Math.max(0.25, durSec - 0.55));
          const readcheck = await page.evaluate((tm) => {
            window.setFrameTime(tm);
            const boxes = Array.isArray(window.__VLOG_READCHECK__) ? window.__VLOG_READCHECK__ : [];
            const clipped = boxes.filter((b) => b.clipped);
            return { total: boxes.length, clipped };
          }, peakT);

          if (readcheck.clipped.length > 0) {
            console.warn(
              `[ReadCheck] ${job.filename} (${job.type}/${job.theme}) clipped boxes:`,
              readcheck.clipped.map((c) => c.label).join(', ')
            );
          }

          const stats = await streamDedupedFramesToMov({
            totalFrames,
            fps,
            keys,
            outMovPath: movPath,
            useQtrle: true,
            renderFrameBuf: async (_idx, tm) => {
              await page.evaluate((t) => window.setFrameTime(t), tm);
              return await page.screenshot({
                omitBackground: true,
                clip: { x: 0, y: 0, width: viewW, height: viewH },
              });
            },
          });

          const meta = {
            x: roi ? roi.x : 0,
            y: roi ? roi.y : 0,
            width: viewW,
            height: viewH,
            fps,
            engine: ENGINE_VERSION,
            theme: job.theme,
            type: job.type,
            fonts: fontStatus,
            readcheck: { total: readcheck.total, clipped_count: readcheck.clipped.length },
          };
          fs.writeFileSync(metaPath, JSON.stringify(meta), 'utf8');
          fs.writeFileSync(sigPath, sig, 'utf8');
          console.log(`Rendered ${job.filename} [${job.type}/${job.theme}] (${stats.totalFrames}f, ${stats.uniqueDraws} unique)`);
        } finally {
          await page.close();
        }
      },
    });
  } finally {
    await fontSrv.close();
  }
}

main()
  .then(() => {
    process.exit(0);
  })
  .catch((err) => {
    console.error(err);
    process.exit(1);
  });
