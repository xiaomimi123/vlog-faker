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
  WeibeiSC: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c745f84f5eb15b1f594d3769dc86146fccee61ff.asset/AssetData/WeibeiSC-Bold.otf', 'opentype', 'font/otf'],
  LiSongPro: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/6372627020b45393e500bb1661c460d4a93aff49.asset/AssetData/LiSongPro.ttf', 'truetype', 'font/ttf'],
  DINCond: ['/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf', 'truetype', 'font/ttf'],
  CourierB: ['/System/Library/Fonts/Supplemental/Courier New Bold.ttf', 'truetype', 'font/ttf'],
};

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

function evenFloor(v) {
  return Math.max(2, Math.floor(v / 2) * 2);
}

function getLogicalRoi(job) {
  switch (job.type) {
    case 'hookOpen':
    case 'bh1Viewfinder':
      return null;
    case 'fivePriceCards':
      return { x: 0, y: 10, width: 720, height: 242 };
    case 'stepSeriesBadge':
      return { x: 0, y: 24, width: 560, height: 146 };
    case 'varietySticker': {
      const cy = Math.max(128, Number(job.y || 148) + 22);
      const ly = evenFloor(Math.max(0, cy - 134));
      return { x: 0, y: ly, width: 720, height: 268 };
    }
    case 'revealMethodCard':
      return { x: 0, y: 28, width: 720, height: 214 };
    case 'methodCheatSheet':
      return job.cta ? { x: 0, y: 10, width: 720, height: 940 } : { x: 0, y: 10, width: 720, height: 364 };
    default:
      return null;
  }
}

function toPhysicalRoi(logicalRoi, scale) {
  if (!logicalRoi) return null;
  const maxW = Math.round(720 * scale);
  const maxH = Math.round(1280 * scale);
  const x = evenFloor(logicalRoi.x * scale);
  const y = evenFloor(logicalRoi.y * scale);
  const w = Math.min(maxW - x, evenFloor(logicalRoi.width * scale));
  const h = Math.min(maxH - y, evenFloor(logicalRoi.height * scale));
  return { x, y, width: w, height: h };
}

function frameKeyForJob(job, t) {
  const dur = Math.max(0.2, Number(job.dur || 3.4));
  const type = job.type;
  if (type === 'hookOpen') {
    if (t >= 1.25 && t <= dur - 0.30) return 'hold_mid';
    return 'f_' + t.toFixed(4);
  }
  if (type === 'fivePriceCards') {
    const exitT = Number(job.exitT || dur - 0.42);
    if (t >= exitT - 0.02 || t < 0.72) return 'f_' + t.toFixed(4);
    const tIns = job.tIns || [0.5, 4.0, 9.0, 15.0, 22.0];
    let stage = 'init';
    for (let i = 0; i < tIns.length; i++) {
      const tin = Number(tIns[i]);
      if (t >= tin - 0.02 && t <= tin + 1.35) return 'f_' + t.toFixed(4);
      if (t > tin + 1.35) stage = 'c' + i;
    }
    return 'hold_' + stage;
  }
  if (type === 'stepSeriesBadge') {
    if (t >= 0.72 && t <= dur - 0.26) return 'hold';
    return 'f_' + t.toFixed(4);
  }
  if (type === 'varietySticker') {
    if (t >= 1.35 && t <= dur - 0.28) return 'hold_stk';
    return 'f_' + t.toFixed(4);
  }
  if (type === 'revealMethodCard') {
    if (t >= 1.15 && t <= dur - 0.26) return 'hold';
    return 'f_' + t.toFixed(4);
  }
  if (type === 'methodCheatSheet') {
    if (t >= 1.15 && t <= dur - 0.28) return 'hold';
    return 'f_' + t.toFixed(4);
  }
  return 'f_' + t.toFixed(4);
}

function buildHtml(job, fontUrls, scale, clipRoi) {
  const pw = Math.round(720 * scale);
  const ph = Math.round(1280 * scale);
  const rw = clipRoi ? clipRoi.width : pw;
  const rh = clipRoi ? clipRoi.height : ph;
  const rx = clipRoi ? clipRoi.x : 0;
  const ry = clipRoi ? clipRoi.y : 0;

  const fontCss = Object.entries(fontUrls)
    .map(([name, { url, fmt }]) => `@font-face{font-family:'${name}';src:url('${url}') format('${fmt}');font-display:block;}`)
    .join('\n');

  const payload = JSON.stringify({ job, scale, pw, ph, rx, ry, rw, rh });

  return `<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
${fontCss}
html,body{margin:0;padding:0;width:${pw}px;height:${ph}px;background:transparent;overflow:hidden}
</style>
</head>
<body>
<script>
const CFG = ${payload};
const cv = document.createElement('canvas');
cv.width = CFG.pw;
cv.height = CFG.ph;
const ctx = cv.getContext('2d');

const roiCv = document.createElement('canvas');
roiCv.width = CFG.rw;
roiCv.height = CFG.rh;
const roiCtx = roiCv.getContext('2d');

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const easeOutCubic = (p) => { const x = 1 - clamp(p); return 1 - x * x * x; };
const easeOutBack = (p, c1 = 1.70158) => { const t = clamp(p); const c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };

function spring(t, stiffness = 260, damping = 15) {
  if (t <= 0) return 0;
  const w0 = Math.sqrt(stiffness), zeta = damping / (2 * w0);
  if (zeta < 1) {
    const wd = w0 * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * t));
  }
  return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
}

function roundRectPath(x, y, w, h, r) {
  const rr = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.lineTo(x + w - rr, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
  ctx.lineTo(x + w, y + h - rr);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  ctx.lineTo(x + rr, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
  ctx.lineTo(x, y + rr);
  ctx.quadraticCurveTo(x, y, x + rr, y);
  ctx.closePath();
}

function serratedReceiptPath(x, y, w, h, teeth = 44, toothH = 8) {
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(x + w, y);
  ctx.lineTo(x + w, y + h - toothH);
  const tw = w / teeth;
  for (let k = teeth - 1; k >= 0; k--) {
    const tx = x + k * tw;
    ctx.lineTo(tx + tw * 0.5, y + h);
    ctx.lineTo(tx, y + h - toothH);
  }
  ctx.closePath();
}

function fillPaperGrain(x, y, w, h, seed = 1) {
  ctx.fillStyle = 'rgba(130, 90, 50, 0.055)';
  for (let gx = x + 10; gx < x + w; gx += 18) {
    for (let gy = y + 12; gy < y + h - 8; gy += 16) {
      if (((gx * 7 + gy * 13 + seed * 31) % 5) === 0) ctx.fillRect(gx, gy, 2, 2);
    }
  }
}

function drawCoffeeRing(cx, cy, r) {
  ctx.save();
  ctx.strokeStyle = 'rgba(148, 88, 42, 0.14)';
  ctx.lineWidth = 4.5;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(cx + 3, cy + 3, r - 4, 0.25, Math.PI * 1.45); ctx.stroke();
  ctx.restore();
}

function drawRubberStamp(cx, cy, topTxt, botTxt, rot, localT, outA, color = '#B91C1C', r = 34) {
  if (localT <= 0) return;
  const sp = spring(localT, 340, 14);
  const sc = lerp(2.05, 1.0, sp);
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.scale(sc, sc);
  ctx.globalAlpha = outA * clamp(localT / 0.08) * 0.88;
  ctx.strokeStyle = color;
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();
  ctx.lineWidth = 1.2;
  ctx.beginPath(); ctx.arc(0, 0, r - 6, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = color;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  if (botTxt) {
    ctx.font = '700 15px "LiSongPro"';
    ctx.fillText(topTxt, 0, -8);
    ctx.fillText(botTxt, 0, 10);
  } else {
    ctx.font = '700 14px "LiSongPro"';
    ctx.fillText(topTxt, 0, 0);
  }
  ctx.restore();
}

function fitFontText(txt, maxW, fontFace, maxSize, minSize = 20) {
  let sz = maxSize;
  while (sz > minSize) {
    ctx.font = '700 ' + sz + 'px "' + fontFace + '"';
    if (ctx.measureText(txt).width <= maxW) break;
    sz -= 2;
  }
  return '700 ' + sz + 'px "' + fontFace + '"';
}

function drawBarcode(x, y, bars = 18, h = 20) {
  ctx.fillStyle = '#1E120B';
  for (let i = 0; i < bars; i++) {
    const bw = (i % 3 === 0) ? 3.5 : (i % 2 === 0 ? 1.8 : 2.6);
    ctx.fillRect(x + i * 6.5, y, bw, h);
  }
}

function drawStar4(x, y, r, rot, alpha, color) {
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
  ctx.restore();
}

/* ---------- 1. hookOpen: Thermal Crema Receipt Masthead ---------- */
function renderHookOpen(t, job) {
  const D = Number(job.dur || 10.0);
  const outA = t > D - 0.26 ? clamp((D - t) / 0.26) : 1;
  if (t < 0.16) {
    ctx.fillStyle = 'rgba(255, 250, 238, ' + (0.42 * (1 - t / 0.16)).toFixed(3) + ')';
    ctx.fillRect(0, 0, 720, 1280);
  }
  const vis = clamp(t / 0.14) * outA;
  if (vis > 0.01) {
    const mask = ctx.createRadialGradient(360, 440, 200, 360, 440, 540);
    mask.addColorStop(0.0, 'rgba(18, 10, 4, 0)');
    mask.addColorStop(0.65, 'rgba(18, 10, 4, ' + (0.14 * vis).toFixed(3) + ')');
    mask.addColorStop(1.0, 'rgba(18, 10, 4, ' + (0.40 * vis).toFixed(3) + ')');
    ctx.fillStyle = mask;
    ctx.fillRect(0, 0, 720, 1280);
  }

  const rx = 44, ry = 26, rw = 632, rh = 166;
  const feedP = easeOutCubic(clamp(t / 0.36));
  const curH = Math.max(26, rh * feedP);
  ctx.save();
  ctx.globalAlpha = outA * clamp(t / 0.08);
  ctx.save();
  ctx.shadowColor = 'rgba(20, 10, 4, 0.36)';
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 8;
  serratedReceiptPath(rx, ry, rw, curH, 42, 7);
  ctx.fillStyle = '#FAF3E6';
  ctx.fill();
  ctx.restore();

  ctx.save();
  serratedReceiptPath(rx, ry, rw, curH, 42, 7);
  ctx.clip();
  ctx.fillStyle = '#C85A17';
  ctx.fillRect(rx, ry, rw, 6);
  fillPaperGrain(rx, ry, rw, curH, 3);

  ctx.fillStyle = '#7A5A46';
  ctx.font = '700 15px "CourierB"';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'top';
  ctx.fillText('BLIND CUPPING LAB // 2026-12-18', rx + 22, ry + 14);
  ctx.textAlign = 'right';
  ctx.fillText('NO SPOILERS', rx + rw - 22, ry + 14);

  // Main headline
  ctx.textAlign = 'center';
  ctx.fillStyle = '#1E120B';
  ctx.font = fitFontText(job.title || '5款冻干黑咖全员盲喝', rw - 44, 'WeibeiSC', 42, 26);
  ctx.fillText(job.title || '5款冻干黑咖全员盲喝', 360, ry + 44);

  // Tilted highlight ribbon bar inside receipt
  const hlT = clamp((t - 0.24) / 0.24);
  if (hlT > 0.01) {
    ctx.save();
    ctx.translate(360, ry + 120);
    ctx.rotate(-0.014);
    const subTxt = job.subtitle || '卖咖啡10年喝出鸡胸肉味?!';
    ctx.font = fitFontText(subTxt, rw - 90, 'LiSongPro', 26, 18);
    const sw = Math.min(rw - 56, ctx.measureText(subTxt).width + 44) * easeOutCubic(hlT);
    roundRectPath(-sw / 2, -20, sw, 40, 6);
    ctx.fillStyle = '#B91C1C';
    ctx.fill();
    if (hlT > 0.35) {
      ctx.globalAlpha *= clamp((hlT - 0.35) / 0.35);
      ctx.fillStyle = '#FAF3E6';
      ctx.textBaseline = 'middle';
      ctx.fillText(subTxt, 0, 1);
    }
    ctx.restore();
  }
  ctx.restore();
  ctx.restore();
}

/* ---------- 2. fivePriceCards: Live Thermal Tally Receipt ---------- */
function renderFivePriceCards(t, job) {
  const D = Number(job.dur || 62.0);
  const exitT = Number(job.exitT || D - 0.42);
  const outA = t > exitT ? clamp((D - t) / Math.max(0.18, D - exitT)) : 1;
  const cards = job.cards || [
    { cn: '摩可纳8号', spec: '¥68 · 100g', unit: 0.68, short: '摩可纳' },
    { cn: '雀巢金牌',  spec: '¥58 · 100g', unit: 0.58, short: '雀巢' },
    { cn: 'UCC 114',   spec: '¥49.9 · 90g', unit: 0.55, short: 'UCC114' },
    { cn: 'Buendia伯恩', spec: '¥49.9 · 85g', unit: 0.59, short: '伯恩' },
    { cn: '星屋StarHouse', spec: '¥33.9 · 70g', unit: 0.48, short: '星屋' },
  ];
  const tIns = job.tIns || [0.6, 12.0, 26.0, 38.0, 50.0];

  let activeIdx = 0;
  for (let i = 0; i < tIns.length; i++) {
    if (t >= Number(tIns[i]) - 0.05) activeIdx = i;
  }
  const activeCard = cards[activeIdx] || cards[0];
  const localSwitch = Math.max(0, t - Number(tIns[activeIdx] || 0));

  const rx = 30, ry = 18, rw = 660, rh = 204;
  const feedP = easeOutCubic(clamp(t / 0.45));
  const curH = Math.max(28, rh * feedP);

  ctx.save();
  ctx.globalAlpha = outA * clamp(t / 0.08);
  ctx.save();
  ctx.shadowColor = 'rgba(20, 10, 4, 0.34)';
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 8;
  serratedReceiptPath(rx, ry, rw, curH, 46, 8);
  ctx.fillStyle = '#FAF3E6';
  ctx.fill();
  ctx.restore();

  ctx.save();
  serratedReceiptPath(rx, ry, rw, curH, 46, 8);
  ctx.clip();
  ctx.fillStyle = '#C85A17';
  ctx.fillRect(rx, ry, rw, 6);
  fillPaperGrain(rx, ry, rw, curH, 7);

  // Header
  ctx.fillStyle = '#6B4E3D';
  ctx.font = '700 15px "CourierB"';
  ctx.textBaseline = 'top';
  ctx.textAlign = 'left';
  ctx.fillText('PRICE CHECK #0' + (activeIdx + 1) + ' // ' + (job.heading || '5款冻干单克价拆解'), rx + 20, ry + 14);
  ctx.textAlign = 'right';
  ctx.fillText((activeIdx + 1) + ' / ' + cards.length, rx + rw - 20, ry + 14);

  ctx.strokeStyle = 'rgba(65, 42, 28, 0.32)';
  ctx.lineWidth = 1.4;
  ctx.setLineDash([5, 5]);
  ctx.beginPath(); ctx.moveTo(rx + 20, ry + 36); ctx.lineTo(rx + rw - 20, ry + 36); ctx.stroke();
  ctx.setLineDash([]);

  // Active brand detail
  ctx.textAlign = 'left';
  ctx.fillStyle = '#1E120B';
  ctx.font = fitFontText(activeCard.cn, 340, 'LiSongPro', 36, 24);
  ctx.fillText(activeCard.cn, rx + 20, ry + 48);

  ctx.fillStyle = '#5C4030';
  ctx.font = '700 20px "CourierB"';
  ctx.fillText('SPEC: ' + activeCard.spec + '  ·  天猫/官网实价', rx + 20, ry + 95);

  // Animated rolling odometer unit price
  const rollP = easeOutCubic(clamp(localSwitch / 0.65));
  const shownPrice = (Number(activeCard.unit) * rollP).toFixed(2);
  ctx.textAlign = 'right';
  ctx.fillStyle = '#C85A17';
  ctx.font = '700 62px "DINCond"';
  ctx.fillText('¥' + shownPrice, rx + rw - 52, ry + 48);
  ctx.fillStyle = '#4A3122';
  ctx.font = '700 23px "DINCond"';
  ctx.fillText('/g', rx + rw - 22, ry + 80);

  // Stamp on brand reveal
  drawRubberStamp(rx + 420, ry + 90, '官旗', '实测', -0.18, localSwitch - 0.18, outA, '#B91C1C', 28);

  // Bottom 5-item tally row
  ctx.strokeStyle = 'rgba(65, 42, 28, 0.25)';
  ctx.lineWidth = 1.2;
  ctx.setLineDash([4, 4]);
  ctx.beginPath(); ctx.moveTo(rx + 20, ry + 132); ctx.lineTo(rx + rw - 20, ry + 132); ctx.stroke();
  ctx.setLineDash([]);

  const slotW = (rw - 40) / cards.length;
  for (let i = 0; i < cards.length; i++) {
    const sx = rx + 20 + i * slotW;
    const revealed = t >= Number(tIns[i]) - 0.05;
    const isCur = i === activeIdx;
    if (isCur) {
      roundRectPath(sx + 2, ry + 138, slotW - 4, 46, 6);
      ctx.fillStyle = 'rgba(200, 90, 23, 0.16)';
      ctx.fill();
      ctx.strokeStyle = '#C85A17';
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }
    ctx.textAlign = 'center';
    ctx.fillStyle = revealed ? (isCur ? '#C85A17' : '#1E120B') : '#A89482';
    ctx.font = '700 15px "LiSongPro"';
    ctx.fillText(cards[i].short || cards[i].cn, sx + slotW / 2, ry + 143);
    ctx.font = '700 19px "DINCond"';
    ctx.fillText(revealed ? ('¥' + Number(cards[i].unit).toFixed(2) + '/g') : '¥-.--/g', sx + slotW / 2, ry + 162);
  }

  ctx.restore();
  ctx.restore();
}

/* ---------- 3. stepSeriesBadge: Brew Step Ticket Stub ---------- */
function renderStepSeriesBadge(t, job) {
  const D = Number(job.dur || 2.5);
  const outA = t > D - 0.24 ? clamp((D - t) / 0.24) : 1;
  const sp = spring(t, 280, 15);
  const slideX = (1 - sp) * -60;
  const stepNum = String(job.stepNum || 1).padStart(2, '0');
  const totalSteps = String(job.totalSteps || 3).padStart(2, '0');

  const bx = 28 + slideX, by = 46, bw = 472, bh = 94;
  ctx.save();
  ctx.globalAlpha = clamp(t / 0.08) * outA;

  ctx.save();
  ctx.shadowColor = 'rgba(20, 10, 4, 0.34)';
  ctx.shadowBlur = 16;
  ctx.shadowOffsetY = 6;
  serratedReceiptPath(bx, by, bw, bh, 32, 6);
  ctx.fillStyle = '#FAF3E6';
  ctx.fill();
  ctx.restore();

  ctx.save();
  serratedReceiptPath(bx, by, bw, bh, 32, 6);
  ctx.clip();
  fillPaperGrain(bx, by, bw, bh, 11);

  // Left caramel step block
  ctx.fillStyle = '#C85A17';
  ctx.fillRect(bx, by, 108, bh);
  ctx.fillStyle = '#FAF3E6';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'top';
  ctx.font = '700 13px "CourierB"';
  ctx.fillText('BREW STEP', bx + 54, by + 13);
  ctx.font = '700 36px "DINCond"';
  ctx.fillText(stepNum + '/' + totalSteps, bx + 54, by + 33);

  // Right text
  ctx.textAlign = 'left';
  ctx.fillStyle = '#7A5A46';
  ctx.font = '700 14px "CourierB"';
  ctx.fillText('LAB PROTOCOL // PREP LOG', bx + 126, by + 15);
  ctx.fillStyle = '#1E120B';
  ctx.font = fitFontText(job.title || '', bw - 144, 'LiSongPro', 27, 18);
  ctx.fillText(job.title || '', bx + 126, by + 40);

  ctx.restore();
  ctx.restore();
}

/* ---------- 4. varietySticker: S1 Washi-Tape Cupping Note ---------- */
function renderVarietySticker(t, job) {
  const D = Number(job.dur || 3.0);
  const outA = t > D - 0.25 ? clamp((D - t) / 0.25) : 1;
  const sp = spring(t, 200, 11);
  const dropY = lerp(-96, 0, easeOutCubic(clamp(t / 0.34)));
  const isRed = (job.theme === 'red_slam' || job.theme === 'coral');
  const swing = lerp(-0.14, isRed ? -0.025 : 0.018, sp) + Math.sin(t * 2.2) * 0.006;

  const cx = 360;
  const cy = Math.max(128, Number(job.y || 148) + 22);
  const cw = 520, ch = 182;

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.12) * outA;
  ctx.translate(cx, cy + dropY);
  ctx.rotate(swing);

  ctx.save();
  ctx.shadowColor = 'rgba(20, 12, 6, 0.32)';
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 9;
  roundRectPath(-cw / 2, -ch / 2, cw, ch, 8);
  ctx.fillStyle = '#FBF5E9';
  ctx.fill();
  ctx.restore();

  ctx.save();
  roundRectPath(-cw / 2, -ch / 2, cw, ch, 8);
  ctx.clip();
  ctx.strokeStyle = 'rgba(180, 145, 105, 0.22)';
  ctx.lineWidth = 1;
  for (let ly = -ch / 2 + 42; ly < ch / 2; ly += 30) {
    ctx.beginPath(); ctx.moveTo(-cw / 2 + 22, ly); ctx.lineTo(cw / 2 - 22, ly); ctx.stroke();
  }
  drawCoffeeRing(cw / 2 - 44, ch / 2 - 20, 40);
  ctx.restore();

  // Translucent amber washi tape strip
  ctx.save();
  ctx.translate(0, -ch / 2);
  ctx.rotate(0.03);
  ctx.fillStyle = 'rgba(229, 169, 75, 0.74)';
  ctx.fillRect(-70, -13, 140, 26);
  ctx.strokeStyle = 'rgba(180, 120, 30, 0.35)';
  ctx.lineWidth = 1;
  ctx.strokeRect(-70, -13, 140, 26);
  ctx.restore();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = isRed ? '#B91C1C' : '#8C5230';
  ctx.font = '700 19px "CourierB"';
  ctx.fillText('CUPPING LOG // ' + (job.badge || (isRed ? '味觉暴击' : '名场面实录')), 0, -50);

  const mainTxt = job.text || '';
  const mainFont = fitFontText(mainTxt, cw - 72, 'WeibeiSC', 52, 26);
  ctx.font = mainFont;
  const txtW = ctx.measureText(mainTxt).width;

  if (!isRed) {
    // Warm caramel highlighter behind gold theme headline
    const sweep = easeOutCubic(clamp((t - 0.18) / 0.42));
    if (sweep > 0.01) {
      ctx.save();
      ctx.fillStyle = 'rgba(217, 119, 6, 0.24)';
      roundRectPath(-txtW / 2 - 12, -14, (txtW + 24) * sweep, 46, 6);
      ctx.fill();
      ctx.restore();
    }
  }

  ctx.fillStyle = '#1E120B';
  ctx.fillText(mainTxt, 0, 10);

  ctx.fillStyle = '#6B4E3D';
  ctx.font = fitFontText(job.sub || '', cw - 60, 'LiSongPro', 20, 15);
  ctx.fillText(job.sub || '', 0, 64);

  if (isRed) {
    // Animated crimson hand-drawn pen oval circling headline
    const ovalP = clamp((t - 0.26) / 0.50);
    if (ovalP > 0) {
      const rxO = Math.min(cw * 0.44, txtW * 0.56 + 24);
      ctx.save();
      ctx.strokeStyle = '#C81E1E';
      ctx.lineWidth = 4.2;
      ctx.lineCap = 'round';
      ctx.beginPath();
      const steps = Math.floor(ovalP * 56);
      for (let k = 0; k <= steps; k++) {
        const ang = -0.3 + (k / 56) * Math.PI * 2.15;
        const ox = Math.cos(ang) * rxO;
        const oy = 10 + Math.sin(ang) * 40;
        if (k === 0) ctx.moveTo(ox, oy); else ctx.lineTo(ox, oy);
      }
      ctx.stroke();
      ctx.restore();
    }
  } else {
    drawRubberStamp(cw / 2 - 48, -36, '高能', '实录', 0.16, t - 0.30, outA, '#C85A17', 24);
  }
  ctx.restore();
}

/* ---------- 5. revealMethodCard: Score Verification Receipt ---------- */
function renderRevealMethodCard(t, job) {
  const D = Number(job.dur || 3.2);
  const outA = t > D - 0.25 ? clamp((D - t) / 0.25) : 1;
  const sp = spring(t, 260, 15);
  const yOff = (1 - sp) * -32;
  const isGreen = (job.accent || '').toLowerCase().includes('22c55e');
  const accentCol = isGreen ? '#15803D' : '#C85A17';

  const rx = 34, ry = 48 + yOff, rw = 652, rh = 166;
  ctx.save();
  ctx.globalAlpha = clamp(t / 0.10) * outA;

  ctx.save();
  ctx.shadowColor = 'rgba(20, 10, 4, 0.34)';
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 8;
  serratedReceiptPath(rx, ry, rw, rh, 44, 7);
  ctx.fillStyle = '#FAF3E6';
  ctx.fill();
  ctx.restore();

  ctx.save();
  serratedReceiptPath(rx, ry, rw, rh, 44, 7);
  ctx.clip();
  ctx.fillStyle = accentCol;
  ctx.fillRect(rx, ry, rw, 6);
  fillPaperGrain(rx, ry, rw, rh, 19);

  // Left Tally Column
  ctx.textAlign = 'left';
  ctx.textBaseline = 'top';
  ctx.fillStyle = '#7A5A46';
  ctx.font = '700 15px "CourierB"';
  ctx.fillText('SCORE TALLY // ' + (job.clueTag || '盲测战绩'), rx + 22, ry + 16);
  ctx.fillStyle = '#1E120B';
  ctx.font = fitFontText(job.clueTitle || '', 235, 'WeibeiSC', 34, 22);
  ctx.fillText(job.clueTitle || '', rx + 22, ry + 44);
  ctx.fillStyle = '#5C4030';
  ctx.font = '700 18px "LiSongPro"';
  ctx.fillText(job.clueDetail || '', rx + 22, ry + 94);
  drawBarcode(rx + 22, ry + 122, 16, 16);

  // Center dotted arrow
  ctx.strokeStyle = 'rgba(65, 42, 28, 0.35)';
  ctx.lineWidth = 1.5;
  ctx.setLineDash([4, 4]);
  ctx.beginPath(); ctx.moveTo(rx + 286, ry + 20); ctx.lineTo(rx + 286, ry + rh - 22); ctx.stroke();
  ctx.setLineDash([]);

  // Right Reveal Column
  const rhsA = clamp((t - 0.16) / 0.18);
  ctx.save();
  ctx.globalAlpha *= rhsA;
  ctx.fillStyle = accentCol;
  ctx.font = '700 15px "CourierB"';
  ctx.fillText('RESULT // ' + (job.badgeText || ''), rx + 310, ry + 16);
  ctx.fillStyle = accentCol;
  ctx.font = fitFontText(job.answerTitle || '', 260, 'WeibeiSC', 36, 24);
  ctx.fillText(job.answerTitle || '', rx + 310, ry + 44);
  ctx.fillStyle = '#4A3122';
  ctx.font = fitFontText(job.answerSub || '', 260, 'LiSongPro', 19, 14);
  ctx.fillText(job.answerSub || '', rx + 310, ry + 96);
  ctx.restore();

  const btxt = job.badgeText || '实测';
  drawRubberStamp(rx + rw - 52, ry + 110, btxt.slice(0, 2), btxt.slice(2, 5), -0.15, t - 0.35, outA, accentCol, 31);

  ctx.restore();
  ctx.restore();
}

/* ---------- 6. bh1Viewfinder: Preserved AF LOCK + S1 Cupping Label ---------- */
function renderBh1Viewfinder(t, job) {
  const D = Number(job.dur || 3.0);
  const outF = t > D - 0.18 ? clamp((D - t) / 0.18) : 1;
  const CX = Number(job.cx || 336), CY = Number(job.cy || 615);
  const BW = Number(job.bw || 320), BH = Number(job.bh || 380);
  const bracketCol = '#FACC15';

  const pSnap = clamp(t / 0.18);
  const spZoom = spring(t - 0.16, 260, 15);
  const curW = t < 0.18 ? BW * (1.28 - 0.36 * pSnap) : BW * (0.92 + 0.08 * spZoom);
  const curH = t < 0.18 ? BH * (1.28 - 0.36 * pSnap) : BH * (0.92 + 0.08 * spZoom);
  const x0 = CX - curW / 2, x1 = CX + curW / 2, y0 = CY - curH / 2, y1 = CY + curH / 2;
  const arm = 44;

  const dimA = clamp((t - 0.12) / 0.16) * 0.24 * outF;
  if (dimA > 0.01) {
    ctx.save();
    ctx.fillStyle = 'rgba(10, 12, 18, ' + dimA.toFixed(3) + ')';
    ctx.beginPath(); ctx.rect(0, 0, 720, 1280); ctx.rect(x0, y0, curW, curH); ctx.fill('evenodd');
    ctx.restore();
  }

  ctx.save();
  ctx.strokeStyle = t < 0.20 ? '#FFFFFF' : bracketCol;
  ctx.lineWidth = 6; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.globalAlpha = clamp(t / 0.06) * outF;
  ctx.shadowColor = 'rgba(0,0,0,0.6)'; ctx.shadowBlur = 10;
  const corners = [
    [[x0, y0 + arm], [x0, y0], [x0 + arm, y0]],
    [[x1 - arm, y0], [x1, y0], [x1, y0 + arm]],
    [[x0, y1 - arm], [x0, y1], [x0 + arm, y1]],
    [[x1 - arm, y1], [x1, y1], [x1, y1 - arm]],
  ];
  for (const [p1, p2, p3] of corners) {
    ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.lineTo(p3[0], p3[1]); ctx.stroke();
  }
  ctx.restore();

  // Expression lines (grimace or sparkle)
  if ((job.clipKind || 'grimace') === 'grimace') {
    ctx.save();
    ctx.strokeStyle = 'rgba(24,24,32,' + (0.88 * outF).toFixed(3) + ')';
    ctx.lineWidth = 6; ctx.lineCap = 'round';
    for (let i = 0; i < 4; i++) {
      const lx = (x0 - 44) + i * 14, jig = Math.sin(t * 32 + i) * 3;
      const lp = clamp((t - 0.12 - i * 0.04) / 0.15);
      if (lp > 0) {
        ctx.beginPath(); ctx.moveTo(lx + jig, y0 - 8); ctx.lineTo(lx + jig, (y0 - 8) + 84 * lp); ctx.stroke();
      }
    }
    ctx.restore();
  } else {
    const spA = clamp((t - 0.12) / 0.18) * outF;
    drawStar4(Math.max(60, x0 - 32), y0 + 62 + Math.sin(t * 4) * 8, 13, t * 1.8, spA, '#FDE047');
    drawStar4(Math.min(660, x1 + 24), y0 + 52 + Math.cos(t * 4) * 8, 12, -t * 1.8, spA, '#FFFFFF');
  }

  // AF LOCK badge
  const afA = clamp((t - 0.16) / 0.08) * outF;
  if (afA > 0.01) {
    const ax = Math.max(40, CX - 56), ay = Math.max(48, CY - BH * 0.5 - 38);
    ctx.save();
    ctx.globalAlpha = afA;
    roundRectPath(ax, ay, 118, 28, 7);
    ctx.fillStyle = 'rgba(30, 18, 11, 0.88)';
    ctx.fill();
    ctx.lineWidth = 1.5; ctx.strokeStyle = bracketCol; ctx.stroke();
    ctx.fillStyle = bracketCol;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = '700 15px "CourierB"';
    ctx.fillText('◉ AF LOCK', ax + 59, ay + 15);
    ctx.restore();
  }

  // Stamp reaction label pill aligned with S1 palette
  if (job.label) {
    const tgA = clamp((t - 0.18) / 0.08) * outF;
    const st = spring(t - 0.18, 280, 14);
    const sc = 0.78 + 0.22 * st;
    ctx.save();
    ctx.globalAlpha = tgA;
    ctx.translate(360, 855);
    ctx.rotate(-0.025);
    ctx.scale(sc, sc);
    ctx.font = '700 32px "WeibeiSC"';
    const lw = Math.max(190, ctx.measureText(job.label).width + 54);
    roundRectPath(-lw / 2 + 4, -26 + 5, lw, 52, 8);
    ctx.fillStyle = '#1E120B'; ctx.fill();
    roundRectPath(-lw / 2, -26, lw, 52, 8);
    ctx.fillStyle = '#FAF3E6'; ctx.fill();
    ctx.lineWidth = 3.5; ctx.strokeStyle = '#B91C1C'; ctx.stroke();
    ctx.fillStyle = '#B91C1C';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(job.label, 0, 1);
    ctx.restore();
  }
}

/* ---------- 7. methodCheatSheet: S1 Summary Receipt (Top Band Only) ---------- */
function renderMethodCheatSheet(t, job) {
  const D = Number(job.dur || 6.0);
  const outA = t > D - 0.25 ? clamp((D - t) / 0.25) : 1;
  const rows = job.rows || [];
  const rowH = 48;
  const rx = 32, ry = 18, rw = 656, rh = 72 + rows.length * rowH + 14;
  const feedP = easeOutCubic(clamp(t / 0.48));
  const curH = Math.max(32, rh * feedP);

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.10) * outA;
  ctx.save();
  ctx.shadowColor = 'rgba(20, 10, 4, 0.36)';
  ctx.shadowBlur = 20;
  ctx.shadowOffsetY = 9;
  serratedReceiptPath(rx, ry, rw, curH, 46, 8);
  ctx.fillStyle = '#FAF3E6';
  ctx.fill();
  ctx.restore();

  ctx.save();
  serratedReceiptPath(rx, ry, rw, curH, 46, 8);
  ctx.clip();
  ctx.fillStyle = '#C85A17';
  ctx.fillRect(rx, ry, rw, 6);
  fillPaperGrain(rx, ry, rw, curH, 23);
  drawCoffeeRing(rx + rw - 42, ry + rh - 24, 38);

  // Header
  ctx.textBaseline = 'top';
  ctx.textAlign = 'left';
  ctx.fillStyle = '#7A5A46';
  ctx.font = '700 14px "CourierB"';
  ctx.fillText('FINAL SUMMARY RECEIPT // 2026-12-18', rx + 20, ry + 13);
  ctx.fillStyle = '#1E120B';
  ctx.font = fitFontText(job.heading || '5款冻干黑咖风味辨识速查', rw - 44, 'WeibeiSC', 28, 20);
  ctx.fillText(job.heading || '5款冻干黑咖风味辨识速查', rx + 20, ry + 32);

  // Rows
  for (let i = 0; i < rows.length; i++) {
    const [brand, meta, desc, bg] = rows[i];
    const dt = t - 0.12 - i * 0.065;
    const sr = spring(dt, 270, 15);
    const rowY = ry + 70 + i * rowH;
    ctx.save();
    ctx.globalAlpha *= clamp(dt / 0.08);
    ctx.translate((1 - sr) * 26, 0);

    ctx.strokeStyle = 'rgba(65, 42, 28, 0.22)';
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(rx + 20, rowY); ctx.lineTo(rx + rw - 20, rowY); ctx.stroke();
    ctx.setLineDash([]);

    // Brand badge
    roundRectPath(rx + 20, rowY + 8, 134, 32, 6);
    ctx.fillStyle = bg || '#C85A17';
    ctx.fill();
    ctx.fillStyle = (bg === '#EAB308' || bg === '#38BDF8' || bg === '#22C55E') ? '#18181B' : '#FFFFFF';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = fitFontText(brand, 122, 'LiSongPro', 17, 13);
    ctx.fillText(brand, rx + 87, rowY + 25);

    // Price/profile
    ctx.textAlign = 'left';
    ctx.fillStyle = '#C85A17';
    ctx.font = '700 18px "DINCond"';
    ctx.fillText(meta, rx + 168, rowY + 25);

    // Tasting note
    ctx.textAlign = 'right';
    ctx.fillStyle = '#3B2314';
    ctx.font = fitFontText(desc, 260, 'LiSongPro', 17, 13);
    ctx.fillText(desc, rx + rw - 20, rowY + 25);
    ctx.restore();
  }
  ctx.restore();
  ctx.restore();
}

window.renderRoiPng = (t) => {
  ctx.setTransform(CFG.scale, 0, 0, CFG.scale, 0, 0);
  ctx.clearRect(0, 0, 720, 1280);
  const job = CFG.job;
  switch (job.type) {
    case 'hookOpen': renderHookOpen(t, job); break;
    case 'fivePriceCards': renderFivePriceCards(t, job); break;
    case 'stepSeriesBadge': renderStepSeriesBadge(t, job); break;
    case 'varietySticker': renderVarietySticker(t, job); break;
    case 'revealMethodCard': renderRevealMethodCard(t, job); break;
    case 'bh1Viewfinder': renderBh1Viewfinder(t, job); break;
    case 'methodCheatSheet': renderMethodCheatSheet(t, job); break;
    default: break;
  }
  roiCtx.clearRect(0, 0, CFG.rw, CFG.rh);
  roiCtx.drawImage(cv, CFG.rx, CFG.ry, CFG.rw, CFG.rh, 0, 0, CFG.rw, CFG.rh);
  return roiCv.toDataURL('image/png').slice(22);
};

window.renderBatchPngs = (tms) => tms.map((tm) => window.renderRoiPng(tm));
</script>
</body>
</html>`;
}

const args = process.argv.slice(2);
let specPath = null, outDir = null, scale = 1.0, concurrency = 3;
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--scale') scale = Number(args[++i] || 1.0);
  else if (args[i] === '--concurrency') concurrency = Number(args[++i] || 3);
  else if (!specPath) specPath = args[i];
  else if (!outDir) outDir = args[i];
}
if (!specPath || !outDir) {
  console.error('Usage: node s1_receipt_cards.mjs <spec.json> <outDir> [--scale 1.0|1.5] [--concurrency 3]');
  process.exit(1);
}

const spec = JSON.parse(fs.readFileSync(path.resolve(specPath), 'utf8'));
fs.mkdirSync(outDir, { recursive: true });
const fps = 30;
const scaleTag = scale === 1.0 ? '720p' : `${Math.round(720 * scale)}p`;

const pending = [];
for (const job of spec.jobs) {
  const movPath = path.join(outDir, job.filename);
  const sigPath = `${movPath}.sig`;
  const metaPath = `${movPath}.meta.json`;
  const sig = crypto.createHash('sha1').update(JSON.stringify({ v: `s1_receipt_${scaleTag}_v1`, job })).digest('hex').slice(0, 12);
  if (fs.existsSync(movPath) && fs.existsSync(sigPath) && fs.existsSync(metaPath) && fs.readFileSync(sigPath, 'utf8').trim() === sig) {
    continue;
  }
  pending.push({ job, movPath, sigPath, metaPath, sig });
}

if (pending.length === 0) {
  console.log('All S1 Receipt overlays cached.');
  process.exit(0);
}

pending.sort((a, b) => Number(b.job.dur || 0) - Number(a.job.dur || 0));

const { server, urls } = await startFontServer();
try {
  await renderJobsParallel({
    puppeteer,
    jobs: pending,
    concurrency: Math.min(concurrency, pending.length),
    renderOneJob: async (item, { browser }) => {
      const { job, movPath, sigPath, metaPath, sig } = item;
      const totalFrames = Math.max(2, Math.round(job.dur * fps));
      const logRoi = getLogicalRoi(job);
      const clipRoi = toPhysicalRoi(logRoi, scale);
      const page = await browser.newPage();
      try {
        await page.setViewport({ width: 720, height: 1280, deviceScaleFactor: 1 });
        const cdp = await page.createCDPSession();
        await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
        await page.setContent(buildHtml(job, urls, scale, clipRoi), { waitUntil: 'load' });
        await page.evaluate(async (names) => {
          for (const n of names) {
            const res = await document.fonts.load('40px "' + n + '"', '0168¥摩可纳雀巢星屋伯恩鸡胸肉味?!BLIND');
            if (!res.length || res[0].status !== 'loaded') {
              throw new Error('Font failed to load: ' + n + ' (' + (res.length ? res[0].status : 'empty') + ')');
            }
          }
          await document.fonts.ready;
        }, Object.keys(urls));

        const keys = new Array(totalFrames);
        const uniqueMap = new Map();
        const uniqueList = [];
        for (let i = 0; i < totalFrames; i++) {
          const k = frameKeyForJob(job, i / fps);
          keys[i] = k;
          if (!uniqueMap.has(k)) {
            uniqueMap.set(k, true);
            uniqueList.push({ k, tm: i / fps });
          }
        }

        const preRendered = new Map();
        const BATCH = 14;
        for (let off = 0; off < uniqueList.length; off += BATCH) {
          const slice = uniqueList.slice(off, off + BATCH);
          const b64s = await page.evaluate((arr) => window.renderBatchPngs(arr), slice.map((s) => s.tm));
          for (let j = 0; j < slice.length; j++) {
            preRendered.set(slice[j].k, Buffer.from(b64s[j], 'base64'));
          }
        }

        await streamDedupedFramesToMov({
          totalFrames,
          fps,
          keys,
          outMovPath: movPath,
          useQtrle: true,
          renderFrameBuf: async (i) => preRendered.get(keys[i]),
        });
        const meta = clipRoi || { x: 0, y: 0, width: Math.round(720 * scale), height: Math.round(1280 * scale) };
        fs.writeFileSync(metaPath, JSON.stringify({ ...meta, fps }), 'utf8');
        fs.writeFileSync(sigPath, sig, 'utf8');
        console.log(`S1-Receipt ${job.filename}: ${totalFrames}f -> ${uniqueList.length} unique`);
      } finally {
        await page.close();
      }
    },
  });
} finally {
  server.closeAllConnections?.();
  server.close();
}
process.exit(0);
