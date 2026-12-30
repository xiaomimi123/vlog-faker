import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { renderJobsParallel, streamDedupedFramesToMov } from '../../vlogcraft/edit/render/turbo_overlay_lib.mjs';

const require = createRequire(import.meta.url);
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../..');
const puppeteer = require(path.join(REPO_ROOT, 'refs/overlay-studio/motion-playground/node_modules/puppeteer'));

const FONT_MAP = {
  WawaSC: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/37618f984b05fb22375ca0987912653aba363389.asset/AssetData/WawaSC-Regular.otf', 'opentype', 'font/otf'],
  WeibeiSC: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c745f84f5eb15b1f594d3769dc86146fccee61ff.asset/AssetData/WeibeiSC-Bold.otf', 'opentype', 'font/otf'],
};

const DEFAULT_GOLD_KWS = [
  '摩可纳', 'UCC', '114', 'Buendia', '伯恩', '雀巢', '金牌', '星屋', 'StarHouse',
  '冻干', '深烘', '中浅烘', '巧克力香', '苦味', '涩感', '第一口', '第一感觉',
  '尊严局', '奶茶', '前三', '三分', '两分', '最高', '90度', '350毫升', '两克',
  '0.48', '0.55', '0.58', '0.59', '0.68', '68元', '100克', '官网', '价格',
  '盲喝', '盲测', '打乱', '全中', '十几年', '十年', '意式', '经典', '优选',
];

const DEFAULT_CORAL_KWS = [
  '【哔—】', '生姜味', '生姜', '彩椒味', '彩椒', '鸡胸肉', '鸡腿肉', '牛肉丸',
  '中药', '思维便秘', '便秘', '味觉不过夜', '不过夜', '凌晨刷新', '乱七八糟',
  '喝不出来', '倒数第一', '大鸭蛋', '零分', '画唬烂', '又菜又爱说', '最菜',
  '全错', '完蛋了', '真怂', '误导', '不刷牙', '没漱口', '怀疑',
];

function startFontServer() {
  const bufs = {};
  for (const [name, [fpath, , mime]] of Object.entries(FONT_MAP)) {
    if (!fs.existsSync(fpath)) throw new Error(`Missing font ${name}: ${fpath}`);
    bufs[name] = { buf: fs.readFileSync(fpath), mime };
  }
  const server = http.createServer((req, res) => {
    const key = req.url?.replace(/^\/fonts\//, '');
    if (!key || !bufs[key]) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    res.writeHead(200, {
      'Content-Type': bufs[key].mime,
      'Access-Control-Allow-Origin': '*',
      'Cache-Control': 'public, max-age=3600',
      'Connection': 'close',
    });
    res.end(bufs[key].buf);
  });
  return new Promise((resolve) => {
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      const urls = {};
      for (const [name, [, fmt]] of Object.entries(FONT_MAP)) {
        urls[name] = { url: `http://127.0.0.1:${port}/fonts/${name}`, fmt };
      }
      resolve({ server, urls });
    });
  });
}

function buildHtml(cues, fontUrls, scale, goldKws, coralKws) {
  const cw = Math.round(720 * scale);
  const ch = Math.round(240 * scale);
  const fontCss = Object.entries(fontUrls)
    .map(([name, { url, fmt }]) => `@font-face{font-family:'${name}';src:url('${url}') format('${fmt}');font-display:block;}`)
    .join('\n');

  const payload = JSON.stringify({
    cues, scale, cw, ch, goldKws, coralKws,
  });

  return `<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
${fontCss}
html,body{margin:0;padding:0;width:${cw}px;height:${ch}px;background:transparent;overflow:hidden}
canvas{display:block;width:${cw}px;height:${ch}px}
</style>
</head>
<body>
<canvas id="c" width="${cw}" height="${ch}"></canvas>
<script>
const CFG = ${payload};
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const easeOutCubic = (p) => { const x = 1 - clamp(p); return 1 - x * x * x; };

function classifyChars(text) {
  const tags = new Array(text.length).fill('normal');
  for (const kw of CFG.coralKws) {
    let idx = 0;
    while ((idx = text.indexOf(kw, idx)) !== -1) {
      for (let k = idx; k < idx + kw.length; k++) tags[k] = 'coral';
      idx += kw.length;
    }
  }
  for (const kw of CFG.goldKws) {
    let idx = 0;
    while ((idx = text.indexOf(kw, idx)) !== -1) {
      for (let k = idx; k < idx + kw.length; k++) {
        if (tags[k] === 'normal') tags[k] = 'gold';
      }
      idx += kw.length;
    }
  }
  return tags;
}

function drawStar4(x, y, r, rot, alpha, color, strokeCol) {
  if (alpha <= 0.01 || r <= 0.5) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.globalAlpha = clamp(alpha);
  ctx.fillStyle = color;
  ctx.beginPath();
  for (let i = 0; i < 8; i++) {
    const rad = i % 2 === 0 ? r : r * 0.28;
    const ang = (i * Math.PI) / 4;
    if (i === 0) ctx.moveTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
    else ctx.lineTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
  }
  ctx.closePath();
  ctx.fill();
  if (strokeCol) { ctx.strokeStyle = strokeCol; ctx.lineWidth = 2; ctx.stroke(); }
  ctx.restore();
}

let prepared = [];
window.initLayout = () => {
  ctx.setTransform(CFG.scale, 0, 0, CFG.scale, 0, 0);
  prepared = CFG.cues.map((c) => {
    const charsList = c.chars ? c.chars.map((x) => x.ch) : Array.from(c.text);
    const tags = c.chars ? c.chars.map((x) => x.tag || 'normal') : classifyChars(c.text);
    const cueDur = Math.max(0.15, c.end - c.start);
    const revealSpan = Math.min(cueDur * 0.72, Math.max(0.14, charsList.length * 0.075));
    const charStep = charsList.length > 0 ? revealSpan / charsList.length : 0.05;
    const charT0s = c.chars
      ? c.chars.map((x) => Number(x.t0))
      : charsList.map((_, i) => c.start + i * charStep);
    const maxCharT0 = charT0s.length ? Math.max(...charT0s) : c.start;

    let normSize = 44, kwSize = 50, spacing = 3;
    const measure = (ns, ks, sp) => {
      const ws = charsList.map((ch, i) => {
        ctx.font = tags[i] === 'normal' ? ('700 ' + ns + 'px "WawaSC"') : ('700 ' + ks + 'px "WeibeiSC"');
        return ctx.measureText(ch).width;
      });
      const tot = ws.reduce((a, b) => a + b, 0) + Math.max(0, ws.length - 1) * sp;
      return { ws, tot };
    };
    let { ws, tot } = measure(normSize, kwSize, spacing);
    if (tot > 650) {
      const ratio = 650 / tot;
      normSize = Math.floor(normSize * ratio);
      kwSize = Math.floor(kwSize * ratio);
      spacing = Math.max(1.5, spacing * ratio);
      ({ ws, tot } = measure(normSize, kwSize, spacing));
    }
    const startX = (720 - tot) * 0.5;
    const xs = [];
    let cur = startX;
    for (let i = 0; i < ws.length; i++) {
      xs.push(cur + ws[i] * 0.5);
      cur += ws[i] + spacing;
    }
    return {
      ...c,
      charsList, tags, charT0s, maxCharT0, xs, ws, normSize, kwSize,
      normFont: '700 ' + normSize + 'px "WawaSC"',
      kwFont: '700 ' + kwSize + 'px "WeibeiSC"',
      animEndT: maxCharT0 + 0.48,
    };
  });
};

window.renderStateKey = (t) => {
  let active = null;
  for (const c of prepared) {
    if (t >= c.start - 0.002 && t <= c.end + 0.002) { active = c; break; }
  }
  if (!active) return 'empty';
  if (t > active.animEndT && (active.end - t) > 0.14) {
    return 'hold_' + active.start.toFixed(3);
  }
  return 'f_' + t.toFixed(4);
};

window.getAllKeys = (totalFrames, fps) => {
  const keys = new Array(totalFrames);
  for (let i = 0; i < totalFrames; i++) keys[i] = window.renderStateKey(i / fps);
  return keys;
};

window.renderFrame = (t) => {
  ctx.setTransform(CFG.scale, 0, 0, CFG.scale, 0, 0);
  ctx.clearRect(0, 0, 720, 240);
  let c = null;
  for (const item of prepared) {
    if (t >= item.start - 0.002 && t <= item.end + 0.002) { c = item; break; }
  }
  if (!c) return;

  const baseY = 108;
  const exitA = (c.end - t) < 0.12 ? clamp((c.end - t) / 0.12) : 1;
  ctx.save();
  ctx.globalAlpha = exitA;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';

  for (let i = 0; i < c.charsList.length; i++) {
    const ch = c.charsList[i];
    const tag = c.tags[i];
    const isKw = tag !== 'normal';
    const dt = t - c.charT0s[i];
    const spoken = dt >= 0;
    const bounce = spoken ? Math.sin(clamp(dt / 0.24) * Math.PI) * (isKw ? -16 : -10) : 0;
    const pop = spoken ? lerp(1.18, 1.0, easeOutCubic(clamp(dt / 0.22))) : 0.96;

    ctx.save();
    ctx.translate(c.xs[i], baseY + bounce);
    ctx.scale(pop, pop);
    ctx.font = isKw ? c.kwFont : c.normFont;

    // Warm chocolate depth drop shadow + thick round outline
    ctx.fillStyle = '#2B1409';
    ctx.fillText(ch, 3, 5);
    ctx.lineWidth = isKw ? 9.5 : 8.5;
    ctx.strokeStyle = '#2B1409';
    ctx.strokeText(ch, 0, 0);

    if (isKw && spoken) {
      const g = ctx.createLinearGradient(0, -25, 0, 25);
      if (tag === 'gold') {
        g.addColorStop(0, '#FFF89A'); g.addColorStop(0.55, '#FFE135'); g.addColorStop(1, '#F59E0B');
      } else {
        g.addColorStop(0, '#FF9EC4'); g.addColorStop(0.5, '#FF3B7B'); g.addColorStop(1, '#E11D48');
      }
      ctx.fillStyle = g;
    } else {
      ctx.fillStyle = spoken ? '#FFFDF5' : '#E8DCC8';
    }
    ctx.fillText(ch, 0, 0);
    ctx.restore();

    if (isKw && dt >= 0 && dt < 0.45 && (i === 0 || c.tags[i - 1] !== tag)) {
      const spA = Math.sin(clamp(dt / 0.45) * Math.PI);
      drawStar4(c.xs[i] - 6, baseY - 40 - dt * 26, 12, t * 4, spA, tag === 'gold' ? '#FFE135' : '#FF2E5B', '#2B1409');
    }
  }
  ctx.restore();
};

window.renderBatchPngs = (tms) => {
  return tms.map((tm) => {
    window.renderFrame(tm);
    return cv.toDataURL('image/png').slice(22);
  });
};
</script>
</body>
</html>`;
}

async function renderOneSubTrack(browser, { cues, totalFrames, fps, scale, cw, ch, fontUrls, outMovPath, goldKws, coralKws }) {
  const page = await browser.newPage();
  try {
    await page.setViewport({ width: cw, height: ch, deviceScaleFactor: 1 });
    const cdp = await page.createCDPSession();
    await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
    await page.setContent(buildHtml(cues, fontUrls, scale, goldKws, coralKws), { waitUntil: 'load' });
    await page.evaluate(async (names) => {
      for (const n of names) {
        const res = await document.fonts.load('40px "' + n + '"', '摩可纳雀巢星屋伯恩冻干画唬烂哔鸡胸肉');
        if (!res.length || res[0].status !== 'loaded') {
          throw new Error('Subtitle font failed to load: ' + n + ' (' + (res.length ? res[0].status : 'empty') + ')');
        }
      }
      await document.fonts.ready;
      window.initLayout();
    }, Object.keys(fontUrls));

    const keys = await page.evaluate((tf, fr) => window.getAllKeys(tf, fr), totalFrames, fps);
    const seen = new Map();
    const uniqueToRender = [];
    for (let i = 0; i < totalFrames; i++) {
      if (!seen.has(keys[i])) {
        seen.set(keys[i], true);
        uniqueToRender.push({ key: keys[i], tm: i / fps });
      }
    }

    const preRendered = new Map();
    const BATCH = 16;
    for (let off = 0; off < uniqueToRender.length; off += BATCH) {
      const slice = uniqueToRender.slice(off, off + BATCH);
      const b64s = await page.evaluate((tms) => window.renderBatchPngs(tms), slice.map((s) => s.tm));
      for (let j = 0; j < slice.length; j++) {
        preRendered.set(slice[j].key, Buffer.from(b64s[j], 'base64'));
      }
    }

    await streamDedupedFramesToMov({
      totalFrames,
      fps,
      keys,
      outMovPath,
      useQtrle: true,
      renderFrameBuf: async (i) => preRendered.get(keys[i]),
    });
    return { totalFrames, uniqueCount: uniqueToRender.length };
  } finally {
    await page.close();
  }
}

async function main() {
  const args = process.argv.slice(2);
  let cuesPathArg = null, outMovArg = null, scale = 1.5, chunkDirArg = null, chunksJsonArg = null;
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--scale') scale = Number(args[++i] || 1.5);
    else if (args[i] === '--chunk-dir') chunkDirArg = args[++i];
    else if (args[i] === '--chunks-json') chunksJsonArg = args[++i];
    else if (!cuesPathArg) cuesPathArg = args[i];
    else if (!outMovArg && !chunkDirArg) outMovArg = args[i];
  }
  if (!cuesPathArg || (!outMovArg && !(chunkDirArg && chunksJsonArg))) {
    throw new Error('Usage: node s3_variety_subtitles.mjs <cuesJsonPath> [<outMovPath>] [--scale 1.5] [--chunk-dir <dir> --chunks-json <chunks.json>]');
  }

  const cuesPath = path.resolve(cuesPathArg);
  const cw = Math.round(720 * scale);
  const ch = Math.round(240 * scale);
  const fps = 30;
  const data = JSON.parse(fs.readFileSync(cuesPath, 'utf8'));
  const { dur_total, cues } = data;
  const goldKws = data.goldKws || DEFAULT_GOLD_KWS;
  const coralKws = data.coralKws || DEFAULT_CORAL_KWS;

  if (chunkDirArg && chunksJsonArg) {
    const chunkDir = path.resolve(chunkDirArg);
    fs.mkdirSync(chunkDir, { recursive: true });
    const chunkRanges = JSON.parse(fs.readFileSync(path.resolve(chunksJsonArg), 'utf8'));
    const pendingChunks = [];
    for (let k = 0; k < chunkRanges.length; k++) {
      const [f0, f1] = chunkRanges[k];
      const t0 = f0 / fps;
      const t1 = f1 / fps;
      const totalFrames = Math.max(2, f1 - f0);
      const localCues = cues
        .filter((c) => Number(c.end) > t0 - 0.15 && Number(c.start) < t1 + 0.15)
        .map((c) => ({
          ...c,
          start: Number((Number(c.start) - t0).toFixed(4)),
          end: Number((Number(c.end) - t0).toFixed(4)),
          chars: c.chars ? c.chars.map((ch) => ({ ...ch, t0: Number((Number(ch.t0) - t0).toFixed(4)), t1: Number((Number(ch.t1) - t0).toFixed(4)) })) : undefined,
        }));
      const movPath = path.join(chunkDir, `sub1_chunk_${String(k).padStart(3, '0')}.mov`);
      const sigPath = `${movPath}.sig`;
      const sig = crypto.createHash('sha1').update(JSON.stringify({ v: `s3_variety_sub_${cw}x${ch}_v1`, f0, f1, localCues })).digest('hex').slice(0, 12);
      if (fs.existsSync(movPath) && fs.existsSync(sigPath) && fs.readFileSync(sigPath, 'utf8').trim() === sig) {
        continue;
      }
      pendingChunks.push({ k, totalFrames, localCues, movPath, sigPath, sig });
    }
    if (pendingChunks.length === 0) {
      console.log(`S3-VarietySub chunks cached (${chunkRanges.length}/${chunkRanges.length}).`);
      return;
    }
    const { server, urls } = await startFontServer();
    try {
      await renderJobsParallel({
        puppeteer,
        jobs: pendingChunks,
        concurrency: Math.min(3, pendingChunks.length),
        renderOneJob: async (item, { browser }) => {
          const st = await renderOneSubTrack(browser, {
            cues: item.localCues, totalFrames: item.totalFrames, fps, scale, cw, ch, fontUrls: urls,
            outMovPath: item.movPath, goldKws, coralKws,
          });
          fs.writeFileSync(item.sigPath, item.sig, 'utf8');
          console.log(`S3-VarietySub chunk ${item.k}: ${st.totalFrames}f (${st.uniqueCount} unique)`);
        },
      });
    } finally {
      server.closeAllConnections?.();
      server.close();
    }
    return;
  }

  const outMovPath = path.resolve(outMovArg);
  const sigPath = `${outMovPath}.sig`;
  const sig = crypto.createHash('sha1').update(JSON.stringify({ v: `s3_variety_sub_${cw}x${ch}_v1`, dur_total, cues })).digest('hex').slice(0, 12);
  if (fs.existsSync(outMovPath) && fs.existsSync(sigPath) && fs.readFileSync(sigPath, 'utf8').trim() === sig) {
    console.log(`S3-VarietySub cached: ${path.basename(outMovPath)} (${sig})`);
    return;
  }

  const totalFrames = Math.max(2, Math.ceil(dur_total * fps));
  const { server, urls } = await startFontServer();
  const chromeDir = fs.mkdtempSync('/tmp/vlog_s3_sub_');
  const browser = await puppeteer.launch({
    headless: true,
    pipe: true,
    protocolTimeout: 180000,
    userDataDir: chromeDir,
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args: ['--no-sandbox', '--force-color-profile=srgb', '--disable-lcd-text'],
  });
  try {
    const st = await renderOneSubTrack(browser, { cues, totalFrames, fps, scale, cw, ch, fontUrls: urls, outMovPath, goldKws, coralKws });
    console.log(`S3-VarietySub rendered ${st.totalFrames}f (${st.uniqueCount} unique) -> ${path.basename(outMovPath)}`);
    fs.writeFileSync(sigPath, sig, 'utf8');
  } finally {
    try {
      await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 3000))]);
    } finally {
      try { browser.process()?.kill('SIGKILL'); } catch (_) {}
    }
    server.closeAllConnections?.();
    server.close();
    fs.rmSync(chromeDir, { recursive: true, force: true });
  }
}

main().then(() => process.exit(0)).catch((err) => {
  console.error(err);
  process.exit(1);
});
