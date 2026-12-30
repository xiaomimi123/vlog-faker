/**
 * Shared Turbo Chrome Overlay Renderer utilities:
 * - Multi-process Puppeteer worker pool (scales linearly across CPU cores)
 * - In-memory unique-frame PNG caching (static holds cost 0ms Chrome work)
 * - Fast lossless ARGB QTRLE streaming via FFmpeg image2pipe (exact frame counts)
 */

import fs from 'node:fs';
import { once } from 'node:events';
import { spawn } from 'node:child_process';

export function detectStaticRuns(keys) {
  const uniqueMap = new Map();
  const uniqueSamples = [];
  const uids = new Array(keys.length);
  for (let i = 0; i < keys.length; i++) {
    const k = keys[i];
    let uid = uniqueMap.get(k);
    if (uid === undefined) {
      uid = uniqueSamples.length;
      uniqueMap.set(k, uid);
      uniqueSamples.push({ uid, sampleIdx: i, key: k });
    }
    uids[i] = uid;
  }
  const runs = [];
  for (let i = 0; i < uids.length; i++) {
    const uid = uids[i];
    if (runs.length > 0 && runs[runs.length - 1].uid === uid) {
      runs[runs.length - 1].count += 1;
    } else {
      runs.push({ uid, count: 1 });
    }
  }
  return { uniqueSamples, uids, runs };
}

export async function streamDedupedFramesToMov({
  totalFrames,
  fps = 30,
  keys,
  renderFrameBuf,
  outMovPath,
  useQtrle = true,
}) {
  const codecArgs = useQtrle
    ? ['-c:v', 'qtrle', '-pix_fmt', 'argb']
    : ['-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le'];

  const ff = spawn(
    'ffmpeg',
    [
      '-y', '-hide_banner', '-loglevel', 'error',
      '-f', 'image2pipe', '-vcodec', 'png', '-framerate', String(fps), '-i', 'pipe:0',
      ...codecArgs,
      outMovPath,
    ],
    { stdio: ['pipe', 'ignore', 'pipe'] },
  );

  let stderr = '';
  ff.stderr.on('data', (d) => { stderr += d.toString(); });
  const closePromise = once(ff, 'close');

  const bufCache = new Map();
  let uniqueDraws = 0;

  try {
    for (let i = 0; i < totalFrames; i++) {
      const k = keys ? keys[i] : String(i);
      let buf = bufCache.get(k);
      if (!buf) {
        buf = await renderFrameBuf(i, i / fps);
        if (keys) bufCache.set(k, buf);
        uniqueDraws += 1;
      }
      if (!ff.stdin.write(buf)) {
        await once(ff.stdin, 'drain');
      }
    }
  } finally {
    ff.stdin.end();
  }

  const [code] = await closePromise;
  if (code !== 0) {
    throw new Error(`FFmpeg overlay encode failed (${code}) for ${outMovPath}: ${stderr}`);
  }
  return { totalFrames, uniqueDraws };
}

export async function renderJobsParallel({
  puppeteer,
  jobs,
  concurrency = 4,
  executablePath = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args = ['--no-sandbox', '--force-color-profile=srgb', '--disable-lcd-text'],
  renderOneJob,
}) {
  if (!jobs || jobs.length === 0) return [];
  const workerCount = Math.max(1, Math.min(concurrency, jobs.length));
  let nextIdx = 0;
  const results = new Array(jobs.length);

  async function runWorker(workerId) {
    const chromeDir = fs.mkdtempSync(`/tmp/vlog_turbo_chrome_w${workerId}_`);
    const browser = await puppeteer.launch({
      headless: true,
      pipe: true,
      protocolTimeout: 180000,
      userDataDir: chromeDir,
      executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || executablePath,
      args,
    });
    try {
      while (true) {
        const idx = nextIdx++;
        if (idx >= jobs.length) break;
        const job = jobs[idx];
        results[idx] = await renderOneJob(job, { browser, workerId, idx, total: jobs.length });
      }
    } finally {
      try {
        await Promise.race([
          browser.close(),
          new Promise((r) => setTimeout(r, 3000)),
        ]);
      } finally {
        try { browser.process()?.kill('SIGKILL'); } catch (_) {}
        fs.rmSync(chromeDir, { recursive: true, force: true });
      }
    }
  }

  await Promise.all(Array.from({ length: workerCount }, (_, w) => runWorker(w)));
  return results;
}
