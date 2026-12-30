/**
 * VlogCraft Motion Engine v2 — Unified 1080x1920 Canvas 2D Overlay Templates.
 * Supports 11 overlay job types across 5 distinct themes with ROI cropping & static-hold dedup.
 */

import { getMotionCoreBrowserCode } from './motion_core.mjs';
import { getSketchCinemaBrowserCode } from './sketch_cinema_fx.mjs';
import { getIllustrationsBrowserCode } from './illustrations.mjs';
import { resolveTheme } from './themes.mjs';

export const OVERLAY_TYPES = [
  'intro',
  'checkin',
  'itemTag',
  'speed',
  'sticker',
  'outro',
  'doodleCallout',
  'statCounter',
  'vsCompare',
  'keywordHighlight',
  'chapterBanner',
  'flavorRadar',
  'roastMeter',
  'brewRecipeCard',
  'tastingVerdict',
  'vlogTimelineStrip',
  'bh1Viewfinder',
  'reactionIsland',
];

function evenFloor(v) {
  return Math.max(0, Math.floor(v / 2) * 2);
}

function clampRoi(roi) {
  if (!roi) return null;
  const x = Math.min(1078, evenFloor(Math.max(0, roi.x)));
  const y = Math.min(1918, evenFloor(Math.max(0, roi.y)));
  const width = Math.max(2, Math.min(1080 - x, evenFloor(roi.width)));
  const height = Math.max(2, Math.min(1920 - y, evenFloor(roi.height)));
  return { x, y, width, height };
}

export function getOverlayRoi(job) {
  switch (job.type) {
    case 'intro':
      return null;
    case 'checkin':
      return clampRoi({ x: 0, y: 90, width: 880, height: 228 });
    case 'itemTag':
      return clampRoi({ x: 240, y: 500, width: 840, height: 270 });
    case 'speed':
      return clampRoi({ x: 480, y: 100, width: 600, height: 130 });
    case 'sticker':
      return clampRoi({ x: 0, y: 146, width: 1080, height: 276 });
    case 'outro':
      return clampRoi({ x: 0, y: 1060, width: 1080, height: 860 });
    case 'doodleCallout':
      return clampRoi({ x: 0, y: 118, width: 1080, height: 350 });
    case 'statCounter':
      return clampRoi({ x: 0, y: 108, width: 1080, height: 332 });
    case 'vsCompare':
      return clampRoi({ x: 0, y: 108, width: 1080, height: 352 });
    case 'keywordHighlight':
      return clampRoi({ x: 0, y: 150, width: 1080, height: 318 });
    case 'chapterBanner':
      return clampRoi({ x: 0, y: 84, width: 1080, height: 248 });
    case 'flavorRadar':
      return clampRoi({ x: 0, y: 94, width: 1080, height: 384 });
    case 'roastMeter':
      return clampRoi({ x: 0, y: 104, width: 1080, height: 304 });
    case 'brewRecipeCard':
      return clampRoi({ x: 0, y: 98, width: 1080, height: 296 });
    case 'tastingVerdict':
      return clampRoi({ x: 0, y: 104, width: 1080, height: 324 });
    case 'vlogTimelineStrip':
      return clampRoi({ x: 0, y: 94, width: 1080, height: 260 });
    case 'bh1Viewfinder':
      return null;
    case 'reactionIsland':
      return clampRoi({ x: 0, y: 106, width: 1080, height: 244 });
    default:
      return null;
  }
}

export function getFrameKey(job, t) {
  const dur = Math.max(0.4, Number(job.dur || job.duration || 3.4));
  const theme = resolveTheme(job.theme);
  // Animated icons, sheen sweeps, or radar pulses keep frames lively;
  // only deduplicate static holds on editorial/minimal types when no continuous FX runs.
  if (job.type === 'speed') {
    if (t >= 0.30 && t <= dur - 0.32) return 'hold';
    return 'f_' + t.toFixed(4);
  }
  if (job.type === 'intro') {
    if (theme.style === 'editorial' && t >= 1.45 && t <= dur - 0.56 && Math.abs(t - 2.28) > 0.12) {
      return 'hold_intro';
    }
    return 'f_' + t.toFixed(4);
  }
  // Keep 30fps smooth animation for living illustrations/sheens on new engine types;
  // cap unique frame rate to 15fps during calm mid-hold (>1.0s) for faster Turbo rendering.
  const inHold = t >= 1.05 && t <= dur - 0.45;
  if (inHold && (job.type === 'outro' || job.type === 'sticker' || job.type === 'chapterBanner' || job.type === 'flavorRadar' || job.type === 'roastMeter' || job.type === 'brewRecipeCard' || job.type === 'tastingVerdict' || job.type === 'vlogTimelineStrip')) {
    return 'mid_' + Math.floor(t * 15);
  }
  return 'f_' + t.toFixed(4);
}

/**
 * Generates self-contained 1080x1920 HTML + Canvas 2D renderer page for Puppeteer.
 */
export function buildOverlayPageHtml(job, fontUrls = {}, clipRoi = null) {
  const theme = resolveTheme(job.theme);
  const rx = clipRoi ? clipRoi.x : 0;
  const ry = clipRoi ? clipRoi.y : 0;
  const rw = clipRoi ? clipRoi.width : 1080;
  const rh = clipRoi ? clipRoi.height : 1920;

  const fontCss = Object.entries(fontUrls)
    .map(([name, meta]) => `@font-face{font-family:'${name}';src:url('${meta.url}') format('${meta.fmt}');font-display:block;}`)
    .join('\n');

  const payload = JSON.stringify({
    job: { ...job, dur: Math.max(0.4, Number(job.dur || job.duration || 3.4)) },
    theme,
    fontFamilies: Object.keys(fontUrls),
    roi: { x: rx, y: ry, width: rw, height: rh },
  }).replace(/<\//g, '<\\/');

  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>
${fontCss}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;background:transparent;overflow:hidden}
canvas{display:block}
</style>
</head>
<body>
<canvas id="out"></canvas>
<script>
const CFG = ${payload};
const J = CFG.job;
const TH = CFG.theme;
const D = CFG.job.dur;

const fullCv = document.createElement('canvas');
fullCv.width = 1080;
fullCv.height = 1920;
const ctx = fullCv.getContext('2d');

const outCv = document.getElementById('out');
outCv.width = CFG.roi.width;
outCv.height = CFG.roi.height;
outCv.style.width = CFG.roi.width + 'px';
outCv.style.height = CFG.roi.height + 'px';
const outCtx = outCv.getContext('2d');

${getMotionCoreBrowserCode()}
${getSketchCinemaBrowserCode()}
${getIllustrationsBrowserCode()}

function drawStaggeredText(text, cx, cy, tStart, t, opts = {}) {
  const chars = Array.from(String(text || ''));
  if (!chars.length) return { x0: cx, y0: cy, x1: cx, y1: cy };
  const fontSize = opts.fontSize || 76;
  const font = opts.font || ('900 ' + fontSize + 'px ' + TH.displayFont);
  ctx.save();
  ctx.font = font;
  const tracking = opts.tracking || 0;
  const widths = chars.map((ch) => ctx.measureText(ch).width);
  const totalW = widths.reduce((a, b) => a + b, 0) + Math.max(0, chars.length - 1) * tracking;
  let curX = opts.align === 'left' ? cx : (opts.align === 'right' ? cx - totalW : cx - totalW / 2);
  const x0 = curX;
  const stStep = opts.stagger !== undefined ? opts.stagger : 0.042;
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';
  ctx.lineJoin = 'round';

  for (let i = 0; i < chars.length; i++) {
    const dt = t - tStart - i * stStep;
    const p = clamp(dt / 0.34);
    const sp = spring(Math.max(0, dt), TH.springIn);
    const chCx = curX + widths[i] / 2;
    const yOff = (1 - sp) * (opts.rise !== undefined ? opts.rise : 44);
    const wobble = TH.style === 'variety' ? Math.sin(t * 7 + i * 1.1) * 0.045 * clamp(dt / 0.25) : 0;
    const sc = lerp(0.55, 1.0, sp);

    if (p > 0.005) {
      ctx.save();
      ctx.translate(chCx, cy + yOff);
      ctx.rotate(wobble);
      ctx.scale(sc, sc);
      ctx.globalAlpha *= clamp(dt / 0.14);
      if (opts.extrude) {
        for (let d = opts.extrudeDepth || 5; d >= 1; d--) {
          ctx.fillStyle = opts.extrude;
          ctx.fillText(chars[i], d * 1.3, d * 1.5);
        }
      }
      if (opts.stroke && opts.strokeW) {
        ctx.strokeStyle = opts.stroke;
        ctx.lineWidth = opts.strokeW;
        ctx.strokeText(chars[i], 0, 0);
      }
      ctx.fillStyle = opts.color || '#FFFFFF';
      ctx.fillText(chars[i], 0, 0);
      ctx.restore();
    }
    curX += widths[i] + tracking;
  }
  ctx.restore();
  if (opts.checkLabel) {
    registerReadcheckBox(opts.checkLabel, x0, cy - fontSize * 0.58, x0 + totalW, cy + fontSize * 0.58);
  }
  return { x0, y0: cy - fontSize * 0.58, x1: x0 + totalW, y1: cy + fontSize * 0.58, width: totalW };
}

function fitFontSize(text, maxW, startSize, fontFamily, weight = '900', minSize = 24) {
  let sz = startSize;
  ctx.save();
  while (sz > minSize) {
    ctx.font = weight + ' ' + sz + 'px ' + fontFamily;
    if (ctx.measureText(text).width <= maxW) break;
    sz -= 2;
  }
  ctx.restore();
  return sz;
}

const isLuxe = () => TH.style === 'luxe_glass';
const isReceipt = () => TH.style === 'editorial_receipt';
const isPremium = () => isLuxe() || isReceipt();

function drawLuxeGlassSurface(x, y, w, h, r, t, opts = {}) {
  ctx.save();
  ctx.shadowColor = opts.shadow || 'rgba(0, 0, 0, 0.36)';
  ctx.shadowBlur = opts.blur !== undefined ? opts.blur : 28;
  ctx.shadowOffsetY = opts.offY !== undefined ? opts.offY : 12;
  roundRectPath(ctx, x, y, w, h, r);
  const bg = ctx.createLinearGradient(x, y, x, y + h);
  bg.addColorStop(0, opts.topBg || 'rgba(20, 22, 30, 0.78)');
  bg.addColorStop(1, opts.botBg || 'rgba(10, 12, 18, 0.66)');
  ctx.fillStyle = bg;
  ctx.fill();
  ctx.restore();

  // Top inner specular highlight wash
  ctx.save();
  roundRectPath(ctx, x, y, w, h, r);
  ctx.clip();
  const topWash = ctx.createLinearGradient(x, y, x, y + h * 0.45);
  topWash.addColorStop(0, 'rgba(255, 255, 255, 0.14)');
  topWash.addColorStop(1, 'rgba(255, 255, 255, 0.0)');
  ctx.fillStyle = topWash;
  ctx.fillRect(x, y, w, h * 0.45);

  // Subtle single diagonal specular sheen sweep
  const sheenPhase = (t - 0.18) / 0.85;
  if (sheenPhase > 0 && sheenPhase < 1) {
    const sx = x - w * 0.3 + sheenPhase * w * 1.6;
    const sg = ctx.createLinearGradient(sx - 90, y, sx + 90, y + h);
    sg.addColorStop(0, 'rgba(255,255,255,0)');
    sg.addColorStop(0.5, 'rgba(255,255,255,0.16)');
    sg.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = sg;
    ctx.fillRect(x, y, w, h);
  }
  ctx.restore();

  // Hairline lit rim border
  ctx.save();
  roundRectPath(ctx, x, y, w, h, r);
  const rim = ctx.createLinearGradient(x, y, x, y + h);
  rim.addColorStop(0, 'rgba(255, 255, 255, 0.38)');
  rim.addColorStop(0.5, 'rgba(255, 255, 255, 0.14)');
  rim.addColorStop(1, 'rgba(246, 200, 122, 0.22)');
  ctx.strokeStyle = rim;
  ctx.lineWidth = 1.6;
  ctx.stroke();
  ctx.restore();
}

function drawReceiptPaperSurface(x, y, w, h, metaLeft = '', metaRight = '', opts = {}) {
  const tooth = opts.serrated === false ? 0 : 7;
  const toothW = 14;
  ctx.save();
  ctx.shadowColor = 'rgba(30, 18, 11, 0.24)';
  ctx.shadowBlur = 22;
  ctx.shadowOffsetY = 9;
  ctx.beginPath();
  if (tooth > 0) {
    ctx.moveTo(x, y + tooth);
    for (let px = x; px < x + w; px += toothW) {
      const mid = Math.min(x + w, px + toothW / 2);
      const end = Math.min(x + w, px + toothW);
      ctx.lineTo(mid, y);
      ctx.lineTo(end, y + tooth);
    }
    ctx.lineTo(x + w, y + h - tooth);
    for (let px = x + w; px > x; px -= toothW) {
      const mid = Math.max(x, px - toothW / 2);
      const end = Math.max(x, px - toothW);
      ctx.lineTo(mid, y + h);
      ctx.lineTo(end, y + h - tooth);
    }
    ctx.closePath();
  } else {
    roundRectPath(ctx, x, y, w, h, opts.radius || 8);
  }
  const pg = ctx.createLinearGradient(x, y, x, y + h);
  pg.addColorStop(0, '#FFFDF7');
  pg.addColorStop(1, '#F5EBDA');
  ctx.fillStyle = pg;
  ctx.fill();
  ctx.strokeStyle = 'rgba(30, 18, 11, 0.14)';
  ctx.lineWidth = 1.2;
  ctx.stroke();
  ctx.restore();

  if (metaLeft || metaRight) {
    ctx.save();
    ctx.font = '700 18px ' + TH.monoFont;
    ctx.fillStyle = 'rgba(30, 18, 11, 0.56)';
    ctx.textBaseline = 'middle';
    if (metaLeft) {
      ctx.textAlign = 'left';
      ctx.fillText(metaLeft, x + 28, y + tooth + 20);
    }
    if (metaRight) {
      ctx.textAlign = 'right';
      ctx.fillText(metaRight, x + w - 28, y + tooth + 20);
    }
    ctx.strokeStyle = 'rgba(30, 18, 11, 0.18)';
    ctx.setLineDash([5, 5]);
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(x + 26, y + tooth + 36);
    ctx.lineTo(x + w - 26, y + tooth + 36);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.restore();
  }
}

function drawMicroBarcode(x, y, w, h) {
  ctx.save();
  ctx.fillStyle = 'rgba(30, 18, 11, 0.72)';
  let cx = x;
  let i = 0;
  while (cx < x + w - 2) {
    const bw = ((i * 7 + 3) % 3 === 0) ? 4 : 2;
    const gap = ((i * 5 + 1) % 2 === 0) ? 3 : 5;
    if (cx + bw <= x + w) ctx.fillRect(cx, y, bw, h);
    cx += bw + gap;
    i++;
  }
  ctx.restore();
}

function renderIntro(t) {
  const fadeOut = t > D - 0.52 ? clamp((D - t) / 0.52) : 1;
  ctx.save();
  ctx.globalAlpha = fadeOut;

  // Theme backdrop atmosphere (transparent center, keeps real footage hero!)
  const vigA = Easing.easeOutCubic(t / 0.42);
  const vg = ctx.createRadialGradient(540, 880, 180, 540, 960, 1060);
  vg.addColorStop(0, 'rgba(0,0,0,' + (0.08 * vigA) + ')');
  vg.addColorStop(1, 'rgba(0,0,0,' + (0.48 * vigA) + ')');
  ctx.fillStyle = vg;
  ctx.fillRect(0, 0, 1080, 1920);

  if (TH.style === 'variety') {
    drawSpeedLines(ctx, 540, 910, 340, 760, 26, t, TH.highlight, 0.24 * vigA);
  } else if (TH.style === 'cinematic') {
    // Minimal 35mm letterbox hairlines
    ctx.fillStyle = 'rgba(10,10,12,' + (0.55 * vigA) + ')';
    ctx.fillRect(0, 0, 1080, 88);
    ctx.fillRect(0, 1832, 1080, 88);
    ctx.strokeStyle = hexToRgba(TH.accent, 0.45 * vigA);
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(60, 98); ctx.lineTo(1020, 98); ctx.moveTo(60, 1822); ctx.lineTo(1020, 1822); ctx.stroke();
  } else if (TH.style === 'glass') {
    ctx.strokeStyle = hexToRgba(TH.accent, 0.16 * vigA);
    ctx.lineWidth = 1.5;
    for (let gx = 90; gx < 1080; gx += 180) {
      ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, 1920); ctx.stroke();
    }
    ctx.beginPath(); ctx.moveTo(90, 960); ctx.lineTo(990, 960); ctx.stroke();
  }

  if (isLuxe()) {
    const fadeOutL = t > D - 0.50 ? clamp((D - t) / 0.50) : 1;
    ctx.save();
    ctx.globalAlpha = fadeOutL;
    const vA = Easing.easeOutCubic(t / 0.40);
    const vgl = ctx.createRadialGradient(540, 900, 180, 540, 960, 1080);
    vgl.addColorStop(0, 'rgba(0,0,0,' + (0.12 * vA) + ')');
    vgl.addColorStop(1, 'rgba(8,10,16,' + (0.56 * vA) + ')');
    ctx.fillStyle = vgl;
    ctx.fillRect(0, 0, 1080, 1920);

    const bTxt = String(J.badge || 'OFFICE FOOD TEST').slice(0, 22);
    const bp = spring(Math.max(0, t - 0.08), TH.springIn);
    ctx.save();
    ctx.font = '700 22px ' + TH.monoFont;
    const bwL = Math.min(720, ctx.measureText(bTxt).width + 64);
    const bxL = 540 - bwL / 2;
    const byL = 796 + (1 - bp) * 20;
    drawLuxeGlassSurface(bxL, byL, bwL, 46, 23, t, { blur: 18, offY: 6 });
    ctx.fillStyle = '#F6C87A';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(bTxt, 540, byL + 24);
    registerReadcheckBox('intro_badge', bxL, byL, bxL + bwL, byL + 46);
    ctx.restore();

    const tStr = String(J.title || '日常 Vlog').slice(0, 18);
    const tSzL = fitFontSize(tStr, 920, 78, TH.bodyFont, '800', 42);
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,0.45)';
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 6;
    drawStaggeredText(tStr, 540, 916, 0.20, t, {
      fontSize: tSzL,
      font: '800 ' + tSzL + 'px ' + TH.bodyFont,
      color: '#FFFFFF',
      stagger: 0.032,
      rise: 28,
      tracking: 2,
      checkLabel: 'intro_title',
    });
    ctx.restore();

    const lpL = Easing.easeOutQuart(clamp((t - 0.56) / 0.40));
    if (lpL > 0.01) {
      const lwL = 260 * lpL;
      const gr = ctx.createLinearGradient(540 - lwL / 2, 0, 540 + lwL / 2, 0);
      gr.addColorStop(0, 'rgba(246,200,122,0.15)');
      gr.addColorStop(0.5, '#F6C87A');
      gr.addColorStop(1, 'rgba(255,107,107,0.25)');
      roundRectPath(ctx, 540 - lwL / 2, 986, lwL, 3.5, 2);
      ctx.fillStyle = gr; ctx.fill();
    }

    const sStr = String(J.subtitle || '').slice(0, 26);
    if (sStr) {
      const spS = spring(Math.max(0, t - 0.72), TH.springIn);
      if (spS > 0.01) {
        ctx.save();
        const sSzL = fitFontSize(sStr, 840, 32, TH.bodyFont, '600', 22);
        ctx.font = '600 ' + sSzL + 'px ' + TH.bodyFont;
        const swL = Math.min(920, ctx.measureText(sStr).width + 76);
        const sxL = 540 - swL / 2;
        const syL = 1020 + (1 - spS) * 20;
        drawLuxeGlassSurface(sxL, syL, swL, 68, 34, t, { blur: 20, offY: 8 });
        ctx.fillStyle = 'rgba(255,255,255,0.94)';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(sStr, 540, syL + 35);
        registerReadcheckBox('intro_sub', sxL, syL, sxL + swL, syL + 68);
        ctx.restore();
      }
    }
    ctx.restore();
    return;
  }

  // Optional themed mini illustration above title
  const iconKind = J.icon || (TH.style === 'handdrawn' ? 'idea_bulb' : (TH.style === 'variety' ? 'fire_hype' : (TH.style === 'cinematic' ? 'camera_frame' : '')));
  if (iconKind) {
    drawIllustration(ctx, iconKind, 540, 680, 118, Math.max(0, t - 0.08), D, TH);
  }

  // Badge pill
  const bText = String(J.badge || 'DAILY VLOG').slice(0, 22);
  const bP = spring(Math.max(0, t - 0.12), TH.springIn);
  if (bP > 0.01) {
    ctx.save();
    ctx.font = '800 28px ' + TH.monoFont;
    const bw = Math.min(820, ctx.measureText(bText).width + 88);
    const bx = 540 - bw / 2;
    const by = 774 + (1 - bP) * 28;
    ctx.globalAlpha *= clamp(t / 0.25);
    if (TH.style === 'handdrawn') {
      drawWashiTape(ctx, 540, by + 26, bw + 26, 56, -1.6, TH.badgeBg);
    } else if (TH.style === 'variety') {
      roundRectPath(ctx, bx + 5, by + 5, bw, 52, 26);
      ctx.fillStyle = '#261308'; ctx.fill();
      roundRectPath(ctx, bx, by, bw, 52, 26);
      ctx.fillStyle = TH.badgeBg; ctx.fill();
      ctx.lineWidth = 3.5; ctx.strokeStyle = '#261308'; ctx.stroke();
    } else {
      roundRectPath(ctx, bx, by, bw, 52, 26);
      ctx.fillStyle = TH.badgeBg; ctx.fill();
      ctx.strokeStyle = TH.border; ctx.lineWidth = 2; ctx.stroke();
    }
    ctx.fillStyle = TH.badgeInk;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(bText, 540, by + 27);
    registerReadcheckBox('intro_badge', bx, by, bx + bw, by + 52);
    ctx.restore();
  }

  // Main title (staggered)
  const titleStr = String(J.title || '日常 Vlog').slice(0, 18);
  const tSz = fitFontSize(titleStr, 900, 84, TH.displayFont, '900', 44);
  const titleY = 918;
  if (TH.style === 'handdrawn') {
    drawHighlighterWipe(ctx, 540 - Math.min(440, titleStr.length * tSz * 0.52), titleY + 12, Math.min(880, titleStr.length * tSz * 1.04), 38, (t - 0.52) / 0.34, 'rgba(254,240,138,0.88)', 33);
  }
  drawStaggeredText(titleStr, 540, titleY, 0.24, t, {
    fontSize: tSz,
    font: '900 ' + tSz + 'px ' + TH.displayFont,
    color: TH.style === 'variety' ? '#FFE135' : '#FFFFFF',
    stroke: TH.style === 'variety' ? '#261308' : (TH.style === 'handdrawn' ? '#1F160E' : 'rgba(16,16,20,0.82)'),
    strokeW: TH.style === 'variety' ? 12 : (TH.style === 'handdrawn' ? 10 : 8),
    extrude: TH.style === 'variety' ? '#261308' : (TH.style === 'editorial' ? '#3B2314' : null),
    extrudeDepth: TH.style === 'variety' ? 7 : 4,
    tracking: TH.style === 'cinematic' ? 8 : 3,
    checkLabel: 'intro_title',
  });

  // Accent divider / hand-drawn underline
  const lP = Easing.easeOutQuart(clamp((t - 0.62) / 0.44));
  if (lP > 0.01) {
    if (TH.style === 'handdrawn') {
      drawSketchPolyline(ctx, [[300, 996], [540, 1002], [780, 992]], lP, { color: '#DC2626', width: 7, seed: 51 });
    } else {
      const lw = 380 * lP;
      const g = ctx.createLinearGradient(540 - lw / 2, 0, 540 + lw / 2, 0);
      g.addColorStop(0, TH.accent); g.addColorStop(1, TH.accent2);
      roundRectPath(ctx, 540 - lw / 2, 992, lw, 9, 4.5);
      ctx.fillStyle = g; ctx.fill();
    }
  }

  // Subtitle pill
  const subStr = String(J.subtitle || '').slice(0, 26);
  if (subStr) {
    const sP = spring(Math.max(0, t - 0.78), TH.springIn);
    if (sP > 0.01) {
      ctx.save();
      const sSz = fitFontSize(subStr, 820, 38, TH.bodyFont, '700', 24);
      ctx.font = '700 ' + sSz + 'px ' + TH.bodyFont;
      const sw = Math.min(920, ctx.measureText(subStr).width + 72);
      const sx = 540 - sw / 2;
      const sy = 1034 + (1 - sP) * 28;
      ctx.globalAlpha *= clamp((t - 0.76) / 0.24);
      drawThemeCard(ctx, sx, sy, sw, 78, t, TH, { radius: 20, tape: false, altBg: true, seed: 23 });
      ctx.fillStyle = (TH.style === 'handdrawn' || TH.style === 'variety') ? TH.inkDark : '#FFFBEB';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(subStr, 540, sy + 40);
      registerReadcheckBox('intro_sub', sx, sy, sx + sw, sy + 78);
      ctx.restore();
    }
  }

  // Peak sparkle burst & subtle shutter flashes
  drawStarBurst(ctx, 540, 890, t - 0.56, 20, TH.particles, 701);
  if (TH.style === 'variety') drawConfetti(ctx, 540, 850, t - 0.62, 18, TH.particles, 809);

  let fl = 0;
  if (Math.abs(t - 1.14) < 0.08) fl = 0.42 * (1 - Math.abs(t - 1.14) / 0.08);
  if (Math.abs(t - 2.28) < 0.08) fl = 0.36 * (1 - Math.abs(t - 2.28) / 0.08);
  if (fl > 0.005) {
    ctx.fillStyle = 'rgba(255,255,255,' + fl + ')';
    ctx.fillRect(0, 0, 1080, 1920);
  }
  ctx.restore();
}

function renderCheckin(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.38 ? clamp((D - t) / 0.38) : 1;
  const mainText = String(J.mainText || '章节打卡').slice(0, 18);
  const subText = String(J.subText || '现场实拍').slice(0, 20);
  const iconKind = J.icon || (TH.style === 'cinematic' ? 'camera_frame' : 'location_radar');

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const x = 44 - (1 - spIn) * 60;
  const y = 132;
  const mSz = fitFontSize(mainText, 580, 36, TH.displayFont, '900', 24);
  ctx.font = '900 ' + mSz + 'px ' + TH.displayFont;
  const mw = ctx.measureText(mainText).width;
  ctx.font = '700 24px ' + TH.bodyFont;
  const sw = ctx.measureText(subText).width;
  const w = Math.min(780, Math.max(320, Math.max(mw, sw) + 168));
  const h = 122;

  ctx.translate(x + w / 2, y + h / 2);
  ctx.rotate((TH.tiltDeg * 0.45) * Math.PI / 180);
  ctx.translate(-(x + w / 2), -(y + h / 2));

  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 13 });
  drawIllustration(ctx, iconKind, x + 68, y + h / 2, 74, t, D, TH);

  drawMeasuredTextWithBox(ctx, mainText, x + 126, y + 46, {
    font: '900 ' + mSz + 'px ' + TH.displayFont,
    fontSize: mSz,
    color: TH.ink,
    align: 'left',
    checkLabel: 'checkin_main',
  });
  drawMeasuredTextWithBox(ctx, subText, x + 126, y + 86, {
    font: '700 24px ' + TH.bodyFont,
    fontSize: 24,
    color: TH.subInk,
    align: 'left',
    checkLabel: 'checkin_sub',
  });
  ctx.restore();
}

function renderItemTag(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.34 ? clamp((D - t) / 0.34) : 1;
  const t1 = String(J.title || '画面亮点').slice(0, 14);
  const t2 = String(J.sub || '现场细节').slice(0, 18);
  const iconKind = J.icon || 'idea_bulb';

  if (isPremium()) {
    ctx.save();
    ctx.globalAlpha = clamp(t / 0.14) * pOut;
    const mSz = fitFontSize(t1, 420, 32, TH.displayFont, '800', 22);
    ctx.font = '800 ' + mSz + 'px ' + TH.displayFont;
    const tw1 = ctx.measureText(t1).width;
    ctx.font = '500 22px ' + TH.bodyFont;
    const tw2 = ctx.measureText(t2).width;
    const w = Math.min(600, Math.max(300, Math.max(tw1, tw2) + 84));
    const h = 104;
    const x = 1032 - w + (1 - spIn) * 48;
    const y = 594;

    // Sleek leader dot + hairline
    const lp = Easing.easeOutCubic(clamp((t - 0.08) / 0.24));
    if (lp > 0.01) {
      ctx.save();
      ctx.strokeStyle = isLuxe() ? 'rgba(246, 200, 122, 0.78)' : '#B91C1C';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x, y + h / 2);
      ctx.lineTo(x - 44 * lp, y + h / 2);
      ctx.stroke();
      if (lp > 0.85) {
        ctx.fillStyle = isLuxe() ? '#F6C87A' : '#B91C1C';
        ctx.beginPath(); ctx.arc(x - 44, y + h / 2, 5.5, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2; ctx.stroke();
      }
      ctx.restore();
    }

    if (isLuxe()) {
      drawLuxeGlassSurface(x, y, w, h, 22, t);
      // Thin vertical gold accent bar
      roundRectPath(ctx, x + 20, y + 24, 4, h - 48, 2);
      ctx.fillStyle = '#F6C87A'; ctx.fill();
      drawMeasuredTextWithBox(ctx, t1, x + 40, y + 38, {
        font: '700 ' + mSz + 'px ' + TH.bodyFont,
        fontSize: mSz,
        color: '#FFFFFF',
        align: 'left',
        checkLabel: 'item_title',
      });
      drawMeasuredTextWithBox(ctx, t2, x + 40, y + 73, {
        font: '500 22px ' + TH.bodyFont,
        fontSize: 22,
        color: 'rgba(246, 200, 122, 0.92)',
        align: 'left',
        checkLabel: 'item_sub',
      });
    } else {
      drawReceiptPaperSurface(x, y, w, h, '', '', { serrated: false, radius: 6 });
      // Subtle top amber tape strip
      ctx.save();
      ctx.fillStyle = 'rgba(200, 90, 23, 0.78)';
      ctx.fillRect(x + 26, y - 5, 58, 10);
      ctx.restore();
      drawMeasuredTextWithBox(ctx, t1, x + 28, y + 37, {
        font: '700 ' + mSz + 'px ' + TH.displayFont,
        fontSize: mSz,
        color: '#1E120B',
        align: 'left',
        checkLabel: 'item_title',
      });
      drawMeasuredTextWithBox(ctx, t2, x + 28, y + 73, {
        font: '600 22px ' + TH.bodyFont,
        fontSize: 22,
        color: '#C85A17',
        align: 'left',
        checkLabel: 'item_sub',
      });
      ctx.fillStyle = '#B91C1C';
      ctx.beginPath(); ctx.arc(x + w - 26, y + 37, 5, 0, TAU); ctx.fill();
    }
    ctx.restore();
    return;
  }

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const mSz = fitFontSize(t1, 470, 34, TH.displayFont, '900', 22);
  ctx.font = '900 ' + mSz + 'px ' + TH.displayFont;
  const tw1 = ctx.measureText(t1).width;
  ctx.font = '600 23px ' + TH.bodyFont;
  const tw2 = ctx.measureText(t2).width;
  const w = Math.min(700, Math.max(320, Math.max(tw1, tw2) + 168));
  const h = 128;
  const x = 1036 - w + (1 - spIn) * 64;
  const y = 588;

  // Animated pointer line leading from card edge
  const lineP = Easing.easeOutCubic(clamp((t - 0.08) / 0.25));
  if (lineP > 0.01) {
    drawSketchPolyline(ctx, [[x, y + h / 2], [x - 52 * lineP, y + h / 2 + 12 * lineP]], 1, {
      color: TH.accent, width: 4.5, roughness: TH.style === 'handdrawn' ? 1.8 : 0, passes: 1,
    });
    if (lineP > 0.85) {
      const pulse = 8 + Math.sin(t * 8) * 3;
      ctx.fillStyle = TH.accent;
      ctx.beginPath(); ctx.arc(x - 52, y + h / 2 + 12, pulse, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.5; ctx.stroke();
    }
  }

  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 37, altBg: TH.style === 'variety' });
  drawIllustration(ctx, iconKind, x + 68, y + h / 2, 76, t, D, TH);

  drawMeasuredTextWithBox(ctx, t1, x + 124, y + 48, {
    font: '900 ' + mSz + 'px ' + TH.displayFont,
    fontSize: mSz,
    color: (TH.style === 'handdrawn' || TH.style === 'variety') ? TH.inkDark : TH.highlight,
    align: 'left',
    checkLabel: 'item_title',
  });
  drawMeasuredTextWithBox(ctx, t2, x + 124, y + 90, {
    font: '600 23px ' + TH.bodyFont,
    fontSize: 23,
    color: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#451A03' : 'rgba(255,255,255,0.92)',
    align: 'left',
    checkLabel: 'item_sub',
  });
  ctx.restore();
}

function renderSpeed(t) {
  const label = String(J.label || '2.0x').slice(0, 16);
  const pIn = Easing.easeOutCubic(t / 0.22);
  const pOut = t > D - 0.30 ? clamp((D - t) / 0.30) : 1;
  ctx.save();
  ctx.globalAlpha = pIn * pOut;
  ctx.font = '800 28px ' + TH.bodyFont;
  const w = Math.min(480, ctx.measureText(label).width + 58);
  const x = 1032 - w + (1 - pIn) * 32;
  const y = 128;
  roundRectPath(ctx, x, y, w, 58, 29);
  ctx.fillStyle = 'rgba(18,18,24,0.74)'; ctx.fill();
  ctx.strokeStyle = TH.border; ctx.lineWidth = 2; ctx.stroke();
  ctx.fillStyle = '#FFFFFF'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(label, x + w / 2, y + 30);
  ctx.restore();
}

function renderSticker(t) {
  const text = String(J.text || '真实记录').slice(0, 18);
  const align = J.align === 'right' ? 'right' : 'left';
  const sp = spring(t, TH.springIn);
  const sq = squashStretch(t, { amp: TH.style === 'variety' ? 0.22 : 0.12 });
  const pOut = t > D - 0.32 ? clamp((D - t) / 0.32) : 1;
  const sz = fitFontSize(text, 760, 44, TH.handFont, '900', 26);

  ctx.save();
  ctx.font = '900 ' + sz + 'px ' + TH.handFont;
  const tw = ctx.measureText(text).width;
  const w = Math.min(920, tw + 86);
  const h = 104;
  const baseX = align === 'right' ? 1026 - w : 54;
  const baseY = 232;
  const cx = baseX + w / 2, cy = baseY + h / 2;
  const rot = (align === 'right' ? 2.2 : -2.2) + Math.sin(t * 9) * 1.1 * Math.max(0, 1 - t * 1.3);

  ctx.globalAlpha = clamp(t / 0.12) * pOut;
  ctx.translate(cx, cy);
  ctx.rotate(rot * Math.PI / 180);
  ctx.scale(sp * sq.sx, sp * sq.sy);
  ctx.translate(-cx, -cy);

  if (TH.style === 'variety') {
    drawComicBurst(ctx, cx, cy, w * 0.48, w * 0.57, 16, Math.sin(t * 3) * 0.04, J.themeColor === 'blue' ? '#BAE6FD' : '#FFE135', '#261308', 6);
  } else {
    drawThemeCard(ctx, baseX, baseY, w, h, t, TH, { seed: 47 });
  }

  if (TH.style === 'handdrawn') {
    drawHighlighterWipe(ctx, baseX + 34, baseY + 58, tw + 18, 28, (t - 0.12) / 0.28, J.themeColor === 'blue' ? 'rgba(186,230,253,0.9)' : 'rgba(254,240,138,0.95)', 61);
  }

  drawMeasuredTextWithBox(ctx, text, cx, cy + 2, {
    font: '900 ' + sz + 'px ' + TH.handFont,
    fontSize: sz,
    color: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#1F160E' : '#FFFFFF',
    stroke: (TH.style === 'editorial' || TH.style === 'glass') ? 'rgba(0,0,0,0.45)' : null,
    strokeW: 4,
    align: 'center',
    checkLabel: 'sticker_text',
  });

  drawStarBurst(ctx, cx, cy, t - 0.10, 12, TH.particles, 313);
  ctx.restore();
}

function renderOutro(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.45 ? clamp((D - t) / 0.45) : 1;
  const main = String(J.text || '今日记录完成 · 下期见').slice(0, 24);
  const sub = String(J.subText || '感谢观看 · 点赞关注不迷路').slice(0, 28);

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.35) * pOut;
  const gg = ctx.createLinearGradient(0, 1120, 0, 1920);
  gg.addColorStop(0, 'rgba(0,0,0,0)');
  gg.addColorStop(1, 'rgba(10,10,14,0.62)');
  ctx.fillStyle = gg;
  ctx.fillRect(0, 1120, 1080, 800);

  const w = 920;
  const h = isLuxe() ? 226 : 264;
  const x = 540 - w / 2;
  const y = (isLuxe() ? 1474 : 1430) + (1 - spIn) * 48;

  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 79, tape: TH.style === 'handdrawn', radius: isLuxe() ? 28 : undefined });
  if (!isLuxe()) {
    drawIllustration(ctx, J.icon || 'heart_bloom', 540, y - 6, 102, Math.max(0, t - 0.14), D, TH);
  }

  drawMeasuredTextWithBox(ctx, 'END OF EPISODE', 540, y + (isLuxe() ? 54 : 66), {
    font: '800 22px ' + TH.monoFont,
    fontSize: 22,
    color: TH.subInk,
    align: 'center',
    checkLabel: 'outro_kicker',
  });
  const mSz = fitFontSize(main, 820, isLuxe() ? 46 : 48, TH.displayFont, '800', 28);
  drawStaggeredText(main, 540, y + (isLuxe() ? 116 : 132), 0.14, t, {
    fontSize: mSz,
    font: '800 ' + mSz + 'px ' + TH.displayFont,
    color: TH.ink,
    stagger: 0.025,
    rise: 20,
    checkLabel: 'outro_main',
  });
  drawMeasuredTextWithBox(ctx, sub, 540, y + (isLuxe() ? 174 : 206), {
    font: '500 24px ' + TH.bodyFont,
    fontSize: 24,
    color: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#451A03' : 'rgba(255,255,255,0.78)',
    align: 'center',
    checkLabel: 'outro_sub',
  });
  if (!isLuxe()) {
    drawStarBurst(ctx, 540, y + 40, t - 0.30, 18, TH.particles, 919);
  }
  ctx.restore();
}

function renderDoodleCallout(t) {
  const iconKind = J.icon || 'shock_bolt';
  const text = String(J.text || '这也太绝了').slice(0, 14);
  const sub = String(J.sub || '').slice(0, 18);
  const align = J.align === 'right' ? 'right' : 'left';
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.34 ? clamp((D - t) / 0.34) : 1;

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const sz = fitFontSize(text, 580, 52, TH.handFont, '900', 30);
  ctx.font = '900 ' + sz + 'px ' + TH.handFont;
  const tw = ctx.measureText(text).width;
  const w = Math.min(920, Math.max(460, tw + 240));
  const h = sub ? 186 : 152;
  const x = align === 'right' ? 1028 - w + (1 - spIn) * 60 : 52 - (1 - spIn) * 60;
  const y = 196;
  const cx = x + w / 2, cy = y + h / 2;

  ctx.translate(cx, cy);
  ctx.rotate((align === 'right' ? TH.tiltDeg * 0.6 : -TH.tiltDeg * 0.6) * Math.PI / 180);
  ctx.translate(-cx, -cy);

  if (TH.style === 'variety') {
    drawSpeedLines(ctx, align === 'right' ? x + w - 98 : x + 98, cy, 62, 118, 12, t, TH.accent2, 0.55);
  }
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 67, serrated: TH.style === 'handdrawn' });

  const iconX = align === 'right' ? x + w - 96 : x + 96;
  drawIllustration(ctx, iconKind, iconX, cy, 128, t, D, TH);

  const tx = align === 'right' ? x + 46 : x + 188;
  const tAlign = 'left';
  if (TH.style === 'handdrawn') {
    drawHighlighterWipe(ctx, tx - 4, sub ? y + 66 : cy + 4, tw + 16, 30, (t - 0.16) / 0.30, 'rgba(254,240,138,0.92)', 77);
  }
  drawStaggeredText(text, tx, sub ? y + 68 : cy + 2, 0.08, t, {
    fontSize: sz,
    font: '900 ' + sz + 'px ' + TH.handFont,
    color: TH.ink,
    align: tAlign,
    stagger: 0.032,
    rise: 26,
    extrude: TH.style === 'variety' ? '#FFFFFF' : null,
    extrudeDepth: 3,
    checkLabel: 'doodle_text',
  });
  if (sub) {
    drawMeasuredTextWithBox(ctx, sub, tx, y + 132, {
      font: '700 28px ' + TH.bodyFont,
      fontSize: 28,
      color: TH.subInk,
      align: tAlign,
      checkLabel: 'doodle_sub',
    });
  }
  drawStarBurst(ctx, iconX, cy, t - 0.18, 14, TH.particles, 443);
  ctx.restore();
}

function renderStatCounter(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;
  const targetVal = Number(J.value !== undefined ? J.value : 68);
  const decimals = Number(J.decimals || 0);
  const prefix = String(J.prefix || '');
  const suffix = String(J.suffix || '');
  const label = String(J.label || '核心数据').slice(0, 16);
  const sublabel = String(J.sublabel || '').slice(0, 22);
  const iconKind = J.icon || (prefix.includes('¥') ? 'money_pop' : 'fire_hype');

  // Odometer roll over 0.68s
  const rollP = Easing.easeOutExpo(clamp((t - 0.06) / 0.56));
  const curVal = targetVal * rollP;
  const numStr = prefix + (decimals > 0 ? curVal.toFixed(decimals) : String(Math.round(curVal))) + suffix;

  if (isPremium()) {
    ctx.save();
    ctx.globalAlpha = clamp(t / 0.14) * pOut;
    const metaL = String(J.metaLeft || 'BATCH 01 // TASTING').slice(0, 26);
    const metaR = String(J.metaRight || 'LIVE LOG').slice(0, 14);
    const w = 910;
    const h = 158;
    const x = 540 - w / 2;
    const y = 138 - (1 - spIn) * 44;

    if (isLuxe()) {
      drawLuxeGlassSurface(x, y, w, h, 26, t);
      // Left metric block
      const nSz = fitFontSize(numStr, 250, 86, TH.numFont, '900', 48);
      drawMeasuredTextWithBox(ctx, numStr, x + 44, y + h / 2 + 4, {
        font: '900 ' + nSz + 'px ' + TH.numFont,
        fontSize: nSz,
        color: '#F6C87A',
        align: 'left',
        checkLabel: 'stat_num',
      });
      // Vertical hairline divider
      ctx.fillStyle = 'rgba(255, 255, 255, 0.22)';
      ctx.fillRect(x + 256, y + 32, 1.5, h - 64);

      // Right structured metadata
      drawMeasuredTextWithBox(ctx, metaL, x + 288, y + 40, {
        font: '700 18px ' + TH.monoFont,
        fontSize: 18,
        color: 'rgba(246, 200, 122, 0.85)',
        align: 'left',
      });
      drawMeasuredTextWithBox(ctx, label, x + 288, y + 80, {
        font: '700 36px ' + TH.bodyFont,
        fontSize: 36,
        color: '#FFFFFF',
        align: 'left',
        checkLabel: 'stat_label',
      });
      if (sublabel) {
        drawMeasuredTextWithBox(ctx, sublabel, x + 288, y + 120, {
          font: '500 22px ' + TH.bodyFont,
          fontSize: 22,
          color: 'rgba(255, 255, 255, 0.72)',
          align: 'left',
          checkLabel: 'stat_sub',
        });
      }
      // Animated bottom champagne progress hairline
      const bp = Easing.easeOutCubic(clamp((t - 0.1) / Math.max(0.5, D - 0.45)));
      roundRectPath(ctx, x + 28, y + h - 6, (w - 56) * bp, 3, 1.5);
      ctx.fillStyle = '#F6C87A'; ctx.fill();
    } else {
      drawReceiptPaperSurface(x, y, w, h, metaL, metaR, { serrated: true });
      const bodyY = y + 52;
      const nSz = fitFontSize(numStr, 230, 82, TH.numFont, '900', 46);
      drawMeasuredTextWithBox(ctx, numStr, x + 36, bodyY + 46, {
        font: '900 ' + nSz + 'px ' + TH.numFont,
        fontSize: nSz,
        color: '#C85A17',
        align: 'left',
        checkLabel: 'stat_num',
      });
      ctx.fillStyle = 'rgba(30, 18, 11, 0.18)';
      ctx.fillRect(x + 240, bodyY + 12, 1.2, 68);
      drawMeasuredTextWithBox(ctx, label, x + 270, bodyY + 28, {
        font: '700 35px ' + TH.displayFont,
        fontSize: 35,
        color: '#1E120B',
        align: 'left',
        checkLabel: 'stat_label',
      });
      if (sublabel) {
        drawMeasuredTextWithBox(ctx, sublabel, x + 270, bodyY + 68, {
          font: '500 22px ' + TH.bodyFont,
          fontSize: 22,
          color: 'rgba(30, 18, 11, 0.72)',
          align: 'left',
          checkLabel: 'stat_sub',
        });
      }
      drawMicroBarcode(x + w - 166, bodyY + 18, 132, 34);
      drawRubberStamp(ctx, x + w - 100, bodyY + 56, '实测', '记录', -0.18, t - 0.35, '#B91C1C', 32);
    }
    ctx.restore();
    return;
  }

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const w = 880;
  const h = 196;
  const x = 540 - w / 2;
  const y = 166 - (1 - spIn) * 64;

  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 89, serrated: TH.style === 'handdrawn' });
  drawIllustration(ctx, iconKind, x + 108, y + h / 2, 126, t, D, TH);

  // Label top
  drawMeasuredTextWithBox(ctx, label, x + 206, y + 44, {
    font: '800 30px ' + TH.bodyFont,
    fontSize: 30,
    color: TH.subInk,
    align: 'left',
    checkLabel: 'stat_label',
  });

  // Big rolling number
  const nSz = fitFontSize(numStr, 460, 92, TH.numFont, '900', 50);
  const landBounce = (t > 0.72 && t < 1.05) ? 1 + 0.08 * Math.sin((t - 0.72) / 0.33 * Math.PI) : 1;
  ctx.save();
  ctx.translate(x + 206, y + 132);
  ctx.scale(landBounce, landBounce);
  drawKinetic3DText(ctx, numStr, 0, 0, {
    font: '900 ' + nSz + 'px ' + TH.numFont,
    fill: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#DC2626' : TH.highlight,
    stroke: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#1F160E' : 'rgba(0,0,0,0.45)',
    extrude: (TH.style === 'variety') ? '#261308' : 'rgba(0,0,0,0.28)',
    depth: TH.style === 'variety' ? 6 : 3,
    strokeW: TH.style === 'variety' ? 9 : 4,
    align: 'left',
    sheenT: t > 0.65 && t < 1.15 ? (t - 0.65) / 0.50 : undefined,
  });
  ctx.restore();

  if (sublabel) {
    drawMeasuredTextWithBox(ctx, sublabel, x + w - 38, y + h - 46, {
      font: '700 24px ' + TH.bodyFont,
      fontSize: 24,
      color: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#451A03' : 'rgba(255,255,255,0.86)',
      align: 'right',
      checkLabel: 'stat_sub',
    });
  }

  if (TH.style === 'handdrawn') {
    drawRubberStamp(ctx, x + w - 82, y + 66, '实测', '记录', -0.22, t - 0.42, '#B91C1C', 42);
  }
  drawStarBurst(ctx, x + 360, y + 112, t - 0.70, 18, TH.particles, 557);
  ctx.restore();
}

function renderVsCompare(t) {
  const spL = spring(t, TH.springIn);
  const spR = spring(Math.max(0, t - 0.14), TH.springIn);
  const spVs = spring(Math.max(0, t - 0.28), { stiffness: 360, damping: 12 });
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;

  const lTitle = String(J.leftTitle || '方案 A').slice(0, 10);
  const lVal = String(J.leftValue || '¥32').slice(0, 10);
  const rTitle = String(J.rightTitle || '方案 B').slice(0, 10);
  const rVal = String(J.rightValue || '¥5').slice(0, 10);
  const badge = String(J.badge || 'VS').slice(0, 6);

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const cardW = 438, cardH = 196, y = 178;
  const lx = 56 - (1 - spL) * 260;
  const rx = 586 + (1 - spR) * 260;

  // Left card
  drawThemeCard(ctx, lx, y, cardW, cardH, t, TH, { seed: 31, tape: false });
  drawMeasuredTextWithBox(ctx, lTitle, lx + cardW / 2, y + 58, {
    font: '800 30px ' + TH.bodyFont,
    fontSize: 30,
    color: (TH.style === 'handdrawn' || TH.style === 'variety') ? '#451A03' : 'rgba(255,255,255,0.86)',
    align: 'center',
    checkLabel: 'vs_left_title',
  });
  const lvSz = fitFontSize(lVal, cardW - 60, 74, TH.numFont, '900', 38);
  drawMeasuredTextWithBox(ctx, lVal, lx + cardW / 2, y + 130, {
    font: '900 ' + lvSz + 'px ' + TH.numFont,
    fontSize: lvSz,
    color: TH.ink,
    align: 'center',
    checkLabel: 'vs_left_val',
  });

  // Right card (highlighted winner)
  drawThemeCard(ctx, rx, y, cardW, cardH, t, TH, { seed: 43, altBg: true, tape: false });
  drawMeasuredTextWithBox(ctx, rTitle, rx + cardW / 2, y + 58, {
    font: '800 30px ' + TH.bodyFont,
    fontSize: 30,
    color: TH.subInk,
    align: 'center',
    checkLabel: 'vs_right_title',
  });
  const rvSz = fitFontSize(rVal, cardW - 60, 74, TH.numFont, '900', 38);
  drawMeasuredTextWithBox(ctx, rVal, rx + cardW / 2, y + 130, {
    font: '900 ' + rvSz + 'px ' + TH.numFont,
    fontSize: rvSz,
    color: TH.style === 'handdrawn' ? '#DC2626' : TH.accent,
    align: 'center',
    checkLabel: 'vs_right_val',
  });

  // Center VS emblem (sleek gold medallion for luxe_glass, starburst for variety)
  if (spVs > 0.01) {
    const sq = squashStretch(Math.max(0, t - 0.28), { amp: isLuxe() ? 0.10 : 0.22 });
    ctx.save();
    ctx.translate(540, y + cardH / 2);
    ctx.scale(spVs * sq.sx, spVs * sq.sy);
    if (isLuxe()) {
      ctx.fillStyle = '#0F1118';
      ctx.beginPath(); ctx.arc(0, 0, 42, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#F6C87A'; ctx.lineWidth = 3; ctx.stroke();
      ctx.fillStyle = '#F6C87A';
      ctx.font = '900 32px ' + TH.numFont;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(badge, 0, 2);
    } else {
      drawComicBurst(ctx, 0, 0, 44, 62, 12, t * 0.6, TH.danger, '#FFFFFF', 4.5);
      ctx.fillStyle = '#FFFFFF';
      ctx.font = '900 38px ' + TH.numFont;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(badge, 0, 2);
    }
    ctx.restore();
    if (!isLuxe()) {
      drawStarBurst(ctx, 540, y + cardH / 2, t - 0.30, 18, TH.particles, 617);
    }
  }
  ctx.restore();
}

function renderKeywordHighlight(t) {
  const text = String(J.text || '太香了').slice(0, 10);
  const sub = String(J.sub || '').slice(0, 16);
  const sp = spring(t, { stiffness: 330, damping: 13 });
  const sq = squashStretch(t, { amp: 0.20 });
  const pOut = t > D - 0.32 ? clamp((D - t) / 0.32) : 1;

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.08) * pOut;
  const cx = 540, cy = 286;
  const sz = fitFontSize(text, 820, 104, TH.displayFont, '900', 54);

  if (TH.style === 'variety') {
    drawSpeedLines(ctx, cx, cy, 190, 460, 22, t, TH.highlight, 0.55);
  }

  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate((TH.tiltDeg * 1.1) * Math.PI / 180);
  ctx.scale(sp * sq.sx, sp * sq.sy);
  const metrics = drawKinetic3DText(ctx, text, 0, 0, {
    font: '900 ' + sz + 'px ' + TH.displayFont,
    fill: TH.style === 'handdrawn' ? '#DC2626' : (TH.style === 'glass' ? '#7DD3FC' : '#FFE135'),
    stroke: TH.style === 'cinematic' ? '#121214' : '#261308',
    extrude: TH.style === 'glass' ? '#0C4A6E' : '#261308',
    depth: TH.style === 'cinematic' ? 4 : 7,
    strokeW: TH.style === 'cinematic' ? 8 : 13,
    sheenT: t > 0.14 && t < 0.72 ? (t - 0.14) / 0.58 : undefined,
  });
  ctx.restore();

  const hw = Math.min(460, metrics.width * 0.58 + 56);
  // Hand-drawn red/gold emphasis circle wrapping the keyword
  drawHandCircle(ctx, cx, cy, hw, sz * 0.78, (t - 0.12) / 0.38, {
    color: TH.style === 'glass' ? '#38BDF8' : (TH.style === 'cinematic' ? '#E2C285' : '#FF2E5B'),
    width: TH.style === 'cinematic' ? 4.5 : 8,
    seed: 91,
  });

  if (sub) {
    const sP = spring(Math.max(0, t - 0.24), TH.springIn);
    if (sP > 0.01) {
      ctx.save();
      ctx.globalAlpha *= clamp((t - 0.24) / 0.20);
      drawMeasuredTextWithBox(ctx, sub, cx, cy + sz * 0.92 + (1 - sP) * 20, {
        font: '800 32px ' + TH.bodyFont,
        fontSize: 32,
        color: '#FFFFFF',
        stroke: 'rgba(0,0,0,0.75)',
        strokeW: 7,
        align: 'center',
        checkLabel: 'kw_sub',
      });
      ctx.restore();
    }
  }

  registerReadcheckBox('kw_main', cx - metrics.width / 2, cy - sz * 0.6, cx + metrics.width / 2, cy + sz * 0.6);
  drawStarBurst(ctx, cx, cy, t - 0.12, 22, TH.particles, 881);
  if (TH.style === 'variety') drawConfetti(ctx, cx, cy, t - 0.14, 18, TH.particles, 991);
  ctx.restore();
}

function renderChapterBanner(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.36 ? clamp((D - t) / 0.36) : 1;
  const num = String(J.num || '01').slice(0, 4);
  const title = String(J.title || '新章节').slice(0, 16);
  const sub = String(J.sub || '').slice(0, 20);

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const w = 960, h = 152, x = 60, y = 126 - (1 - spIn) * 60;
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 53, tape: TH.style === 'handdrawn' });

  // Big chapter index box
  roundRectPath(ctx, x + 28, y + 26, 108, 100, 18);
  ctx.fillStyle = TH.accent; ctx.fill();
  ctx.fillStyle = (TH.style === 'variety' || TH.style === 'handdrawn') ? '#FFFFFF' : '#16161A';
  ctx.font = '900 58px ' + TH.numFont;
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(num, x + 82, y + 80);

  const mSz = fitFontSize(title, 630, 44, TH.displayFont, '900', 26);
  drawStaggeredText(title, x + 166, sub ? y + 58 : y + h / 2, 0.08, t, {
    fontSize: mSz,
    font: '900 ' + mSz + 'px ' + TH.displayFont,
    color: TH.ink,
    align: 'left',
    stagger: 0.03,
    rise: 24,
    checkLabel: 'chapter_title',
  });
  if (sub) {
    drawMeasuredTextWithBox(ctx, sub, x + 166, y + 108, {
      font: '700 26px ' + TH.bodyFont,
      fontSize: 26,
      color: TH.subInk,
      align: 'left',
      checkLabel: 'chapter_sub',
    });
  }
  drawIllustration(ctx, J.icon || 'camera_frame', x + w - 82, y + h / 2, 80, t, D, TH);
  ctx.restore();
}

function renderFlavorRadar(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;
  const title = String(J.title || '埃塞 · 水洗浅烘').slice(0, 14);
  const subtitle = String(J.subtitle || '风味轮廓拆解').slice(0, 16);
  const dims = (Array.isArray(J.dims) && J.dims.length === 5) ? J.dims : [
    { label: '酸度', score: 85 },
    { label: '香气', score: 90 },
    { label: '甜感', score: 78 },
    { label: '醇厚', score: 52 },
    { label: '苦度', score: 28 },
  ];
  const tags = Array.isArray(J.tags) ? J.tags.slice(0, 3) : ['柑橘果酸', '白花香', '清甜回甘'];
  const iconKind = J.icon || 'citrus_berry';
  const darkText = (TH.style === 'handdrawn' || TH.style === 'variety');

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const x = 44, y = 114 - (1 - spIn) * 52, w = 992, h = 342;
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 97, serrated: TH.style === 'handdrawn' });

  // Left: Animated 5-axis radar chart
  const rcx = x + 196, rcy = y + 178, rMax = 96;
  const angles = dims.map((_, i) => -Math.PI * 0.5 + (i / 5) * TAU);

  // Concentric pentagon web rings
  for (const frac of [0.34, 0.67, 1.0]) {
    ctx.beginPath();
    angles.forEach((a, i) => {
      const px = rcx + Math.cos(a) * rMax * frac;
      const py = rcy + Math.sin(a) * rMax * frac;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.closePath();
    ctx.strokeStyle = darkText ? 'rgba(31,22,14,0.20)' : 'rgba(255,255,255,0.22)';
    ctx.lineWidth = frac === 1.0 ? 2.2 : 1.4;
    ctx.stroke();
  }
  // Axis spokes + labels
  angles.forEach((a, i) => {
    ctx.beginPath();
    ctx.moveTo(rcx, rcy);
    ctx.lineTo(rcx + Math.cos(a) * rMax, rcy + Math.sin(a) * rMax);
    ctx.strokeStyle = darkText ? 'rgba(31,22,14,0.16)' : 'rgba(255,255,255,0.16)';
    ctx.lineWidth = 1.4;
    ctx.stroke();

    const lx = rcx + Math.cos(a) * (rMax + 34);
    const ly = rcy + Math.sin(a) * (rMax + 28);
    drawMeasuredTextWithBox(ctx, String(dims[i].label || '').slice(0, 3), lx, ly, {
      font: '800 22px ' + TH.bodyFont,
      fontSize: 22,
      color: darkText ? '#3B2314' : '#F8FAFC',
      align: 'center',
      checkLabel: 'radar_lbl_' + i,
    });
  });

  // Expanding spring polygon
  const grow = spring(Math.max(0, t - 0.14), { stiffness: 210, damping: 14 });
  ctx.beginPath();
  dims.forEach((d, i) => {
    const sc = clamp(Number(d.score || 60) / 100, 0.12, 1.0) * grow;
    const px = rcx + Math.cos(angles[i]) * rMax * sc;
    const py = rcy + Math.sin(angles[i]) * rMax * sc;
    if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
  });
  ctx.closePath();
  ctx.fillStyle = hexToRgba(TH.accent, darkText ? 0.38 : 0.42);
  ctx.fill();
  ctx.strokeStyle = darkText ? '#B45309' : TH.highlight;
  ctx.lineWidth = 3.5;
  ctx.stroke();

  // Vertex glowing dots
  dims.forEach((d, i) => {
    const sc = clamp(Number(d.score || 60) / 100, 0.12, 1.0) * grow;
    const px = rcx + Math.cos(angles[i]) * rMax * sc;
    const py = rcy + Math.sin(angles[i]) * rMax * sc;
    ctx.fillStyle = darkText ? '#DC2626' : TH.highlight;
    ctx.beginPath(); ctx.arc(px, py, 6, 0, TAU); ctx.fill();
    ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2; ctx.stroke();
  });

  // Divider line
  ctx.strokeStyle = darkText ? 'rgba(31,22,14,0.16)' : 'rgba(255,255,255,0.16)';
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(x + 382, y + 36); ctx.lineTo(x + 382, y + h - 36); ctx.stroke();

  // Right column: title, subtitle, staggered flavor pills, living illustration
  drawMeasuredTextWithBox(ctx, subtitle, x + 414, y + 66, {
    font: '800 24px ' + TH.bodyFont,
    fontSize: 24,
    color: TH.subInk,
    align: 'left',
    checkLabel: 'radar_sub',
  });
  const tSz = fitFontSize(title, 390, 44, TH.displayFont, '900', 28);
  drawStaggeredText(title, x + 414, y + 122, 0.08, t, {
    fontSize: tSz,
    font: '900 ' + tSz + 'px ' + TH.displayFont,
    color: TH.ink,
    align: 'left',
    stagger: 0.025,
    rise: 22,
    checkLabel: 'radar_title',
  });

  // Staggered flavor tag pills (max 3)
  let pxCur = x + 414;
  const pyTag = y + 206;
  tags.forEach((tg, i) => {
    const label = String(tg || '').slice(0, 6);
    const tp = spring(Math.max(0, t - 0.24 - i * 0.08), TH.springIn);
    if (tp <= 0.01) return;
    ctx.save();
    ctx.font = '800 24px ' + TH.bodyFont;
    const tw = ctx.measureText(label).width + 36;
    const ty = pyTag + (1 - tp) * 20;
    roundRectPath(ctx, pxCur, ty, tw, 48, 24);
    ctx.fillStyle = i === 0 ? TH.accent : (darkText ? '#FFFFFF' : 'rgba(255,255,255,0.14)');
    ctx.fill();
    ctx.strokeStyle = darkText ? '#1F160E' : TH.border;
    ctx.lineWidth = 2.4; ctx.stroke();
    ctx.fillStyle = i === 0 ? (darkText ? '#FFFFFF' : '#16161A') : TH.ink;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(label, pxCur + tw / 2, ty + 25);
    registerReadcheckBox('radar_tag_' + i, pxCur, ty, pxCur + tw, ty + 48);
    ctx.restore();
    pxCur += tw + 14;
  });

  // Bottom mini legend
  drawMeasuredTextWithBox(ctx, '实测风味感官轮廓', x + 414, y + 292, {
    font: '600 22px ' + TH.bodyFont,
    fontSize: 22,
    color: darkText ? '#57534E' : 'rgba(255,255,255,0.70)',
    align: 'left',
  });

  drawIllustration(ctx, iconKind, x + w - 92, y + 116, 118, Math.max(0, t - 0.12), D, TH);
  drawStarBurst(ctx, x + w - 92, y + 116, t - 0.34, 12, TH.particles, 733);
  ctx.restore();
}

function renderRoastMeter(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;
  const title = String(J.title || '烘焙度实测定位').slice(0, 14);
  const rawLvl = J.level !== undefined ? J.level : 2.0;
  let lvl = 2.0;
  if (typeof rawLvl === 'string') {
    if (rawLvl === 'light') lvl = 1.6;
    else if (rawLvl === 'medium') lvl = 3.0;
    else if (rawLvl === 'dark') lvl = 4.6;
    else lvl = Number(rawLvl) || 2.0;
  } else {
    lvl = Number(rawLvl) || 2.0;
  }
  lvl = clamp(lvl, 1.0, 5.0);
  const lvlLabel = String(J.levelLabel || '浅中烘 · 花果香').slice(0, 16);
  const note = String(J.note || '酸质明亮 · 无焦苦').slice(0, 20);
  const iconKind = J.icon || 'coffee_beans_trio';
  const darkText = (TH.style === 'handdrawn' || TH.style === 'variety');

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const x = 44, y = 128 - (1 - spIn) * 52, w = 992, h = 252;
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 61, serrated: TH.style === 'handdrawn' });

  drawIllustration(ctx, iconKind, x + 98, y + h / 2, 114, t, D, TH);

  drawMeasuredTextWithBox(ctx, title, x + 186, y + 54, {
    font: '800 32px ' + TH.displayFont,
    fontSize: 32,
    color: TH.ink,
    align: 'left',
    checkLabel: 'roast_title',
  });

  // Highlighted level pill on top-right
  const pillSp = spring(Math.max(0, t - 0.56), TH.springIn);
  if (pillSp > 0.01) {
    ctx.save();
    ctx.font = '800 24px ' + TH.bodyFont;
    const pw = Math.min(340, ctx.measureText(lvlLabel).width + 40);
    const px = x + w - 34 - pw, py = y + 32;
    ctx.globalAlpha *= clamp((t - 0.52) / 0.20);
    roundRectPath(ctx, px, py, pw, 44, 22);
    ctx.fillStyle = TH.accent; ctx.fill();
    ctx.fillStyle = darkText ? '#FFFFFF' : '#16161A';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(lvlLabel, px + pw / 2, py + 23);
    registerReadcheckBox('roast_pill', px, py, px + pw, py + 44);
    ctx.restore();
  }

  // 5-stage horizontal roast gradient track
  const tx = x + 186, ty = y + 124, tw = 746, thBar = 28;
  roundRectPath(ctx, tx, ty, tw, thBar, 14);
  const grad = ctx.createLinearGradient(tx, 0, tx + tw, 0);
  grad.addColorStop(0.0, '#D4A373');
  grad.addColorStop(0.28, '#B07D4F');
  grad.addColorStop(0.55, '#7F4F24');
  grad.addColorStop(0.80, '#4E2A14');
  grad.addColorStop(1.0, '#241108');
  ctx.fillStyle = grad; ctx.fill();
  ctx.strokeStyle = darkText ? '#1F160E' : 'rgba(255,255,255,0.55)';
  ctx.lineWidth = 2.6; ctx.stroke();

  const stages = ['极浅', '浅烘', '中烘', '中深', '深烘'];
  stages.forEach((st, i) => {
    const sx = tx + (i / 4) * tw;
    ctx.fillStyle = 'rgba(255,255,255,0.68)';
    ctx.beginPath(); ctx.arc(sx, ty + thBar / 2, 4.5, 0, TAU); ctx.fill();
    drawMeasuredTextWithBox(ctx, st, sx, ty + 54, {
      font: '700 22px ' + TH.bodyFont,
      fontSize: 22,
      color: darkText ? '#451A03' : 'rgba(255,255,255,0.85)',
      align: i === 0 ? 'left' : (i === 4 ? 'right' : 'center'),
      checkLabel: 'roast_stage_' + i,
    });
  });

  // Spring-sliding bean needle indicator
  const targetFrac = (lvl - 1.0) / 4.0;
  const slide = spring(Math.max(0, t - 0.14), { stiffness: 165, damping: 14 });
  const nx = tx + targetFrac * tw * clamp(slide, 0, 1.08);
  const clampedNx = clamp(nx, tx + 16, tx + tw - 16);
  ctx.save();
  ctx.translate(clampedNx, ty + thBar / 2);
  ctx.fillStyle = '#FFFFFF'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(0, 0, 22, 0, TAU); ctx.fill(); ctx.stroke();
  // Mini coffee bean core
  ctx.fillStyle = '#6F3B1B';
  ctx.beginPath(); ctx.ellipse(0, 0, 9, 13, 0.25, 0, TAU); ctx.fill();
  ctx.strokeStyle = '#FDE68A'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(-2, -10); ctx.bezierCurveTo(4, -3, -4, 3, 2, 10); ctx.stroke();
  ctx.restore();

  if (note) {
    drawMeasuredTextWithBox(ctx, note, x + w - 36, y + h - 34, {
      font: '700 22px ' + TH.bodyFont,
      fontSize: 22,
      color: TH.subInk,
      align: 'right',
    });
  }
  drawStarBurst(ctx, clampedNx, ty + 8, t - 0.56, 12, TH.particles, 823);
  ctx.restore();
}

function renderBrewRecipeCard(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;
  const title = String(J.title || '手冲黄金参数').slice(0, 14);
  const method = String(J.method || 'V60 滴滤').slice(0, 12);
  const params = (Array.isArray(J.params) && J.params.length) ? J.params.slice(0, 4) : [
    { k: '粉量', v: '15g' },
    { k: '水温', v: '92°C' },
    { k: '粉水比', v: '1:15' },
    { k: '时长', v: '2:10' },
  ];
  const iconKind = J.icon || 'pour_over_v60';
  const darkText = (TH.style === 'handdrawn' || TH.style === 'variety');

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const x = 44, y = 122 - (1 - spIn) * 52, w = 992, h = 244;
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 41, serrated: TH.style === 'handdrawn' });

  drawIllustration(ctx, iconKind, x + 98, y + h / 2, 122, t, D, TH);

  drawMeasuredTextWithBox(ctx, title, x + 188, y + 52, {
    font: '900 34px ' + TH.displayFont,
    fontSize: 34,
    color: TH.ink,
    align: 'left',
    checkLabel: 'brew_title',
  });

  // Method badge
  ctx.save();
  ctx.font = '800 22px ' + TH.monoFont;
  const mw = Math.min(260, ctx.measureText(method).width + 36);
  roundRectPath(ctx, x + w - 34 - mw, y + 30, mw, 42, 12);
  ctx.fillStyle = hexToRgba(TH.accent, 0.24); ctx.fill();
  ctx.strokeStyle = TH.accent; ctx.lineWidth = 2; ctx.stroke();
  ctx.fillStyle = darkText ? '#92400E' : TH.highlight;
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(method, x + w - 34 - mw / 2, y + 52);
  ctx.restore();

  // 4 staggered metric tiles
  const gridX = x + 188, gridW = 766, gap = 16;
  const tileW = (gridW - gap * (params.length - 1)) / params.length;
  params.forEach((pr, i) => {
    const tp = spring(Math.max(0, t - 0.12 - i * 0.08), TH.springIn);
    if (tp <= 0.01) return;
    const tx = gridX + i * (tileW + gap);
    const ty = y + 92 + (1 - tp) * 28;
    const thTile = 114;
    ctx.save();
    ctx.globalAlpha *= clamp((t - 0.08 - i * 0.08) / 0.16);
    roundRectPath(ctx, tx, ty, tileW, thTile, 16);
    ctx.fillStyle = darkText ? 'rgba(255,255,255,0.88)' : 'rgba(255,255,255,0.10)';
    ctx.fill();
    ctx.strokeStyle = darkText ? '#1F160E' : 'rgba(255,255,255,0.22)';
    ctx.lineWidth = 2.2; ctx.stroke();

    drawMeasuredTextWithBox(ctx, String(pr.k || '').slice(0, 6), tx + tileW / 2, ty + 34, {
      font: '700 22px ' + TH.bodyFont,
      fontSize: 22,
      color: TH.subInk,
      align: 'center',
      checkLabel: 'brew_k_' + i,
    });
    const vStr = String(pr.v || '').slice(0, 8);
    const vSz = fitFontSize(vStr, tileW - 22, 46, TH.numFont, '900', 26);
    drawMeasuredTextWithBox(ctx, vStr, tx + tileW / 2, ty + 78, {
      font: '900 ' + vSz + 'px ' + TH.numFont,
      fontSize: vSz,
      color: darkText ? '#1F160E' : '#FFFFFF',
      align: 'center',
      checkLabel: 'brew_v_' + i,
    });
    ctx.restore();
  });
  ctx.restore();
}

function renderTastingVerdict(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;
  const title = String(J.title || '盲测杯结论').slice(0, 14);
  const summary = String(J.summary || '果酸干净顺口，冰喝更惊艳').slice(0, 18);
  const audience = String(J.audience || '适合：爱清爽果香党').slice(0, 18);
  const stamp = String(J.stamp || '闭眼入').slice(0, 4);
  const stampSub = String(J.stampSub || '实测').slice(0, 4);
  const iconKind = J.icon || 'iced_americano';
  const darkText = (TH.style === 'handdrawn' || TH.style === 'variety');

  if (isLuxe()) {
    ctx.save();
    ctx.globalAlpha = clamp(t / 0.14) * pOut;
    const x = 56, y = 132 - (1 - spIn) * 40, w = 968, h = 198;
    drawLuxeGlassSurface(x, y, w, h, 26, t);
    drawMeasuredTextWithBox(ctx, title, x + 46, y + 48, {
      font: '700 22px ' + TH.monoFont,
      fontSize: 22,
      color: '#F6C87A',
      align: 'left',
      checkLabel: 'verdict_title',
    });
    const sSzL = fitFontSize(summary, 660, 40, TH.bodyFont, '800', 26);
    drawStaggeredText(summary, x + 46, y + 100, 0.08, t, {
      fontSize: sSzL,
      font: '800 ' + sSzL + 'px ' + TH.bodyFont,
      color: '#FFFFFF',
      align: 'left',
      stagger: 0.02,
      rise: 16,
      checkLabel: 'verdict_sum',
    });
    drawMeasuredTextWithBox(ctx, audience, x + 46, y + 152, {
      font: '500 23px ' + TH.bodyFont,
      fontSize: 23,
      color: 'rgba(255,255,255,0.78)',
      align: 'left',
      checkLabel: 'verdict_aud',
    });
    // Refined gold seal badge
    const sxC = x + w - 112, syC = y + h / 2;
    const spSeal = spring(Math.max(0, t - 0.24), { stiffness: 280, damping: 16 });
    ctx.save();
    ctx.translate(sxC, syC);
    ctx.scale(lerp(1.45, 1.0, spSeal), lerp(1.45, 1.0, spSeal));
    ctx.fillStyle = 'rgba(246,200,122,0.16)';
    ctx.beginPath(); ctx.arc(0, 0, 62, 0, TAU); ctx.fill();
    ctx.strokeStyle = '#F6C87A'; ctx.lineWidth = 3; ctx.stroke();
    ctx.strokeStyle = 'rgba(246,200,122,0.45)'; ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.arc(0, 0, 52, 0, TAU); ctx.stroke();
    ctx.fillStyle = '#F6C87A';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = '800 28px ' + TH.bodyFont;
    ctx.fillText(stamp, 0, -10);
    ctx.font = '700 18px ' + TH.monoFont;
    ctx.fillStyle = 'rgba(255,255,255,0.88)';
    ctx.fillText(stampSub, 0, 22);
    ctx.restore();
    ctx.restore();
    return;
  }

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const x = 44, y = 132 - (1 - spIn) * 52, w = 992, h = 256;
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 71, serrated: TH.style === 'handdrawn' });

  drawIllustration(ctx, iconKind, x + 98, y + h / 2, 126, t, D, TH);

  drawMeasuredTextWithBox(ctx, title, x + 190, y + 60, {
    font: '800 28px ' + TH.bodyFont,
    fontSize: 28,
    color: TH.subInk,
    align: 'left',
    checkLabel: 'verdict_title',
  });
  const sSz = fitFontSize(summary, 580, 42, TH.displayFont, '900', 26);
  drawStaggeredText(summary, x + 190, y + 124, 0.10, t, {
    fontSize: sSz,
    font: '900 ' + sSz + 'px ' + TH.displayFont,
    color: TH.ink,
    align: 'left',
    stagger: 0.022,
    rise: 20,
    checkLabel: 'verdict_sum',
  });

  // Audience pill (non-score!)
  ctx.save();
  ctx.font = '700 24px ' + TH.bodyFont;
  const aw = Math.min(540, ctx.measureText(audience).width + 44);
  roundRectPath(ctx, x + 190, y + 172, aw, 46, 23);
  ctx.fillStyle = hexToRgba(TH.accent, 0.22); ctx.fill();
  ctx.strokeStyle = TH.accent; ctx.lineWidth = 2; ctx.stroke();
  ctx.fillStyle = darkText ? '#78350F' : '#FDE68A';
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(audience, x + 190 + aw / 2, y + 196);
  registerReadcheckBox('verdict_aud', x + 190, y + 172, x + 190 + aw, y + 218);
  ctx.restore();

  // High-impact spring-slammed circular rubber stamp
  drawRubberStamp(ctx, x + w - 112, y + h / 2, stamp, stampSub, -0.20, t - 0.34, '#DC2626', 68);
  drawStarBurst(ctx, x + w - 112, y + h / 2, t - 0.42, 16, TH.particles, 937);
  ctx.restore();
}

function renderVlogTimelineStrip(t) {
  const spIn = spring(t, TH.springIn);
  const pOut = t > D - 0.35 ? clamp((D - t) / 0.35) : 1;
  const kicker = String(J.kicker || 'TODAY ROUTE').slice(0, 18);
  const stops = (Array.isArray(J.stops) && J.stops.length >= 2) ? J.stops.slice(0, 4) : [
    { time: '10:00', label: '出发', icon: 'car_ride' },
    { time: '12:30', label: '探店咖啡', icon: 'store_awning' },
    { time: '15:00', label: '盲测点评', icon: 'pour_over_v60' },
    { time: '19:30', label: '收尾vlog', icon: 'concert_glowstick' },
  ];
  const activeIdx = Math.max(0, Math.min(stops.length - 1, Number(J.activeIdx || 0)));
  const darkText = (TH.style === 'handdrawn' || TH.style === 'variety');

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;
  const x = isLuxe() ? 56 : 44;
  const y = (isLuxe() ? 124 : 112) - (1 - spIn) * 44;
  const w = isLuxe() ? 968 : 992;
  const h = isLuxe() ? 196 : 218;
  drawThemeCard(ctx, x, y, w, h, t, TH, { seed: 29, tape: TH.style === 'handdrawn', radius: isLuxe() ? 26 : undefined });

  drawMeasuredTextWithBox(ctx, kicker, x + 36, y + 36, {
    font: '800 21px ' + TH.monoFont,
    fontSize: 21,
    color: TH.subInk,
    align: 'left',
    checkLabel: 'route_kicker',
  });

  const padL = 116, padR = 116;
  const lineY = y + 108;
  const x0 = x + padL, x1 = x + w - padR;
  const span = x1 - x0;
  const posX = (idx) => stops.length === 1 ? (x0 + x1) / 2 : x0 + (idx / (stops.length - 1)) * span;

  // Base dashed track
  ctx.strokeStyle = darkText ? 'rgba(31,22,14,0.24)' : 'rgba(255,255,255,0.24)';
  ctx.lineWidth = 6; ctx.setLineDash([10, 8]);
  ctx.beginPath(); ctx.moveTo(x0, lineY); ctx.lineTo(x1, lineY); ctx.stroke();
  ctx.setLineDash([]);

  // Progressive glowing track up to activeIdx
  const prog = Easing.easeOutQuart(clamp((t - 0.12) / 0.56));
  const curEndX = lerp(x0, posX(activeIdx), prog);
  const trGrad = ctx.createLinearGradient(x0, 0, Math.max(x0 + 2, curEndX), 0);
  trGrad.addColorStop(0, TH.accent); trGrad.addColorStop(1, TH.accent2);
  ctx.strokeStyle = trGrad; ctx.lineWidth = 7; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(x0, lineY); ctx.lineTo(curEndX, lineY); ctx.stroke();

  stops.forEach((st, i) => {
    const sx = posX(i);
    const isActive = i === activeIdx;
    const isDone = i < activeIdx;
    const spStop = spring(Math.max(0, t - 0.12 - i * 0.08), TH.springIn);

    if (isActive) {
      if (isLuxe()) {
        const pulse = 26 + Math.sin(t * 6) * 4;
        ctx.fillStyle = 'rgba(246,200,122,0.22)';
        ctx.beginPath(); ctx.arc(sx, lineY, pulse, 0, TAU); ctx.fill();
        ctx.fillStyle = '#F6C87A';
        ctx.beginPath(); ctx.arc(sx, lineY, 13, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3; ctx.stroke();
      } else {
        // Radar halo + active mini illustration
        const pulse = 36 + Math.sin(t * 7) * 5;
        ctx.fillStyle = hexToRgba(TH.accent, 0.25);
        ctx.beginPath(); ctx.arc(sx, lineY, pulse, 0, TAU); ctx.fill();
        drawIllustration(ctx, st.icon || 'location_radar', sx, lineY - 4, 72, Math.max(0, t - 0.18), D, TH);
      }
    } else {
      ctx.save();
      ctx.translate(sx, lineY); ctx.scale(spStop, spStop);
      ctx.fillStyle = isDone ? TH.accent : (darkText ? '#FFF7ED' : '#1E293B');
      ctx.strokeStyle = darkText ? '#1F160E' : '#FFFFFF';
      ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(0, 0, isDone ? 13 : 11, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.restore();
    }

    const lbl = String(st.label || '').slice(0, 6);
    const tm = String(st.time || '').slice(0, 6);
    if (isActive) {
      ctx.save();
      ctx.font = '900 24px ' + TH.bodyFont;
      const bw = Math.min(200, ctx.measureText(lbl).width + 32);
      roundRectPath(ctx, sx - bw / 2, lineY + 46, bw, 40, 20);
      ctx.fillStyle = TH.accent; ctx.fill();
      ctx.fillStyle = darkText ? '#FFFFFF' : '#16161A';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(lbl, sx, lineY + 67);
      registerReadcheckBox('route_lbl_' + i, sx - bw / 2, lineY + 46, sx + bw / 2, lineY + 86);
      ctx.restore();
    } else {
      drawMeasuredTextWithBox(ctx, lbl, sx, lineY + 64, {
        font: '700 22px ' + TH.bodyFont,
        fontSize: 22,
        color: darkText ? '#451A03' : 'rgba(255,255,255,0.78)',
        align: 'center',
        checkLabel: 'route_lbl_' + i,
      });
    }
    if (tm && !isActive) {
      drawMeasuredTextWithBox(ctx, tm, sx, lineY - 30, {
        font: '700 18px ' + TH.monoFont,
        fontSize: 18,
        color: TH.subInk,
        align: 'center',
      });
    }
  });
  ctx.restore();
}

function renderReactionIsland(t) {
  const pOut = t > D - 0.32 ? clamp((D - t) / 0.32) : 1;
  const kicker = String(J.kicker || 'LIVE REACTION').slice(0, 20);
  const text = String(J.text || '高能名场面').slice(0, 16);
  const sub = String(J.sub || '').slice(0, 22);

  ctx.save();
  ctx.globalAlpha = clamp(t / 0.14) * pOut;

  if (isReceipt()) {
    const tSz = fitFontSize(text, 760, 48, TH.displayFont, '900', 28);
    ctx.font = '900 ' + tSz + 'px ' + TH.displayFont;
    const tw = ctx.measureText(text).width;
    const w = Math.min(920, Math.max(540, tw + 168));
    const h = sub ? 180 : 148;
    const x = 540 - w / 2;
    const sp = spring(t, TH.springIn);
    const y = 136 - (1 - sp) * 32;
    drawReceiptPaperSurface(x, y, w, h, '', '', { serrated: false, radius: 10 });
    // Washi tape top center
    ctx.fillStyle = 'rgba(200, 90, 23, 0.72)';
    ctx.fillRect(540 - 44, y - 8, 88, 16);

    drawMeasuredTextWithBox(ctx, kicker + ' // NOTE', 540, y + 32, {
      font: '700 18px ' + TH.monoFont,
      fontSize: 18,
      color: 'rgba(30, 18, 11, 0.54)',
      align: 'center',
    });
    const textY = y + (sub ? 96 : 94);
    drawMeasuredTextWithBox(ctx, text, 540, textY, {
      font: '900 ' + tSz + 'px ' + TH.displayFont,
      fontSize: tSz,
      color: '#1E120B',
      align: 'center',
      checkLabel: 'island_text',
    });
    // Animated crimson hand-drawn oval around the punchline!
    drawHandCircle(ctx, 540, textY + 1, tw * 0.56 + 24, tSz * 0.64 + 6, (t - 0.18) / 0.42, {
      color: '#B91C1C', width: 4.5, seed: 73, alpha: 0.92,
    });
    if (sub) {
      drawMeasuredTextWithBox(ctx, sub, 540, y + 154, {
        font: '600 22px ' + TH.bodyFont,
        fontSize: 22,
        color: '#C85A17',
        align: 'center',
        checkLabel: 'island_sub',
      });
    }
    ctx.restore();
    return;
  }

  // Default / luxe_glass: Apple Dynamic Island expanding morph + 7-bar live waveform
  const tSz = fitFontSize(text, 620, 40, TH.bodyFont, '700', 26);
  ctx.font = '700 ' + tSz + 'px ' + TH.bodyFont;
  const tw = ctx.measureText(text).width;
  const targetW = Math.min(920, Math.max(480, tw + 208));
  const spMorph = spring(t, { stiffness: 260, damping: 21 });
  const curW = lerp(186, targetW, clamp(spMorph, 0, 1.04));
  const h = sub ? 132 : 104;
  const x = 540 - curW / 2;
  const y = 138;

  drawLuxeGlassSurface(x, y, curW, h, h / 2, t, {
    topBg: 'rgba(18, 20, 28, 0.86)',
    botBg: 'rgba(10, 12, 18, 0.78)',
  });

  // 7-bar live audio waveform
  const wfX = x + 44;
  const wfY = y + h / 2;
  for (let i = 0; i < 7; i++) {
    const ph = Math.abs(Math.sin(t * 7.5 + i * 0.92));
    const bh = 10 + ph * 34;
    ctx.fillStyle = (i === 2 || i === 4) ? '#FF6B6B' : '#F6C87A';
    roundRectPath(ctx, wfX + i * 11, wfY - bh / 2, 6, bh, 3);
    ctx.fill();
  }

  // Reveal text after island starts expanding
  const txtA = clamp((t - 0.12) / 0.22);
  if (txtA > 0.01) {
    ctx.save();
    ctx.globalAlpha *= txtA;
    const tx = x + 162;
    drawMeasuredTextWithBox(ctx, kicker, tx, y + (sub ? 30 : 28), {
      font: '700 17px ' + TH.monoFont,
      fontSize: 17,
      color: '#FF6B6B',
      align: 'left',
    });
    drawMeasuredTextWithBox(ctx, text, tx, y + (sub ? 66 : 64), {
      font: '700 ' + tSz + 'px ' + TH.bodyFont,
      fontSize: tSz,
      color: '#FFFFFF',
      align: 'left',
      checkLabel: 'island_text',
    });
    if (sub) {
      drawMeasuredTextWithBox(ctx, sub, tx, y + 100, {
        font: '500 20px ' + TH.bodyFont,
        fontSize: 20,
        color: 'rgba(246, 200, 122, 0.88)',
        align: 'left',
      });
    }
    ctx.restore();
  }
  ctx.restore();
}

function renderBh1Viewfinder(t) {
  const pOut = t > D - 0.22 ? clamp((D - t) / 0.22) : 1;
  const CX = Number(J.cx !== undefined ? J.cx : 540);
  const CY = Number(J.cy !== undefined ? J.cy : 780);
  const BW = Number(J.bw !== undefined ? J.bw : 460);
  const BH = Number(J.bh !== undefined ? J.bh : 560);
  const tag = String(J.tag || '高光名场面').slice(0, 16);
  const sub = String(J.sub || '').slice(0, 22);
  const recLabel = String(J.recLabel || 'AF · LOCK').slice(0, 18);

  const bracketCol = isReceipt() ? '#E5A93C' : '#F6C87A';
  const dotCol = isReceipt() ? '#B91C1C' : '#FF6B6B';

  ctx.save();
  ctx.globalAlpha = pOut;

  // Soft edge vignette focusing attention onto the character
  const vigA = Easing.easeOutCubic(clamp(t / 0.24)) * 0.34;
  const vg = ctx.createRadialGradient(CX, CY, Math.min(BW, BH) * 0.42, CX, CY, 920);
  vg.addColorStop(0, 'rgba(0,0,0,0)');
  vg.addColorStop(1, 'rgba(8,8,12,' + vigA + ')');
  ctx.fillStyle = vg;
  ctx.fillRect(0, 0, 1080, 1920);

  // Snap-in AF focus brackets
  const sp = spring(Math.max(0, t - 0.06), { stiffness: 290, damping: 16 });
  const sc = lerp(1.30, 1.0, clamp(sp, 0, 1.06));
  const curW = BW * sc;
  const curH = BH * sc;
  const x0 = CX - curW / 2, x1 = CX + curW / 2;
  const y0 = CY - curH / 2, y1 = CY + curH / 2;
  const arm = 58;

  ctx.save();
  ctx.strokeStyle = bracketCol;
  ctx.lineWidth = 5.5;
  ctx.lineCap = 'round';
  ctx.shadowColor = 'rgba(0,0,0,0.45)';
  ctx.shadowBlur = 10;
  // 4 corners
  const corners = [
    [[x0, y0 + arm], [x0, y0], [x0 + arm, y0]],
    [[x1 - arm, y0], [x1, y0], [x1, y0 + arm]],
    [[x0, y1 - arm], [x0, y1], [x0 + arm, y1]],
    [[x1 - arm, y1], [x1, y1], [x1, y1 - arm]],
  ];
  for (const pts of corners) {
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    ctx.lineTo(pts[1][0], pts[1][1]);
    ctx.lineTo(pts[2][0], pts[2][1]);
    ctx.stroke();
  }
  ctx.restore();

  // Brief shutter lock flash
  if (t >= 0.14 && t <= 0.28) {
    const fl = (1 - Math.abs(t - 0.19) / 0.09) * 0.24;
    if (fl > 0) {
      ctx.fillStyle = 'rgba(255,255,255,' + fl + ')';
      ctx.fillRect(0, 0, 1080, 1920);
    }
  }

  // Top-left metadata pill docked above viewfinder bracket
  const pillY = Math.max(122, y0 - 62);
  ctx.save();
  const dotPulse = 0.65 + 0.35 * Math.sin(t * 10);
  ctx.font = '800 22px ' + TH.monoFont;
  const lw = ctx.measureText(recLabel).width + 68;
  const lx = Math.max(54, x0);
  roundRectPath(ctx, lx, pillY, lw, 44, 22);
  ctx.fillStyle = isReceipt() ? 'rgba(30,18,11,0.82)' : 'rgba(14,16,22,0.78)';
  ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.22)'; ctx.lineWidth = 1.2; ctx.stroke();
  ctx.fillStyle = hexToRgba(dotCol, dotPulse);
  ctx.beginPath(); ctx.arc(lx + 24, pillY + 22, 7, 0, TAU); ctx.fill();
  ctx.fillStyle = '#FFFFFF';
  ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  ctx.fillText(recLabel, lx + 42, pillY + 23);
  ctx.restore();

  // Theme-matched reaction caption card docked cleanly above or below viewfinder
  const preferTop = J.cardPos === 'top' || (J.cardPos !== 'bottom' && (y1 + 36 > 1120));
  const dockTop = preferTop ? Math.max(134, y0 - (sub ? 228 : 196)) : y1 + 36;
  const tagSz = fitFontSize(tag, 700, 44, TH.displayFont, '900', 28);
  ctx.font = '900 ' + tagSz + 'px ' + TH.displayFont;
  const tw = ctx.measureText(tag).width;
  const cw = Math.min(820, Math.max(420, tw + 116));
  const ch = sub ? 124 : 88;
  const cxCard = clamp(CX - cw / 2, 54, 1026 - cw);

  const cSp = spring(Math.max(0, t - 0.14), TH.springIn);
  const cyCard = dockTop + (1 - cSp) * 26;
  if (isReceipt()) {
    drawReceiptPaperSurface(cxCard, cyCard, cw, ch, '', '', { serrated: false, radius: 8 });
    ctx.fillStyle = 'rgba(200, 90, 23, 0.78)';
    ctx.fillRect(cxCard + cw / 2 - 42, cyCard - 7, 84, 14);
    drawMeasuredTextWithBox(ctx, tag, cxCard + cw / 2, cyCard + (sub ? 46 : 44), {
      font: '900 ' + tagSz + 'px ' + TH.displayFont,
      fontSize: tagSz,
      color: '#1E120B',
      align: 'center',
      checkLabel: 'bh1_tag',
    });
    // Animated red marker underline
    const up = Easing.easeOutQuart(clamp((t - 0.28) / 0.34));
    if (up > 0.01) {
      drawSketchPolyline(ctx, [[cxCard + cw / 2 - tw / 2, cyCard + (sub ? 70 : 66)], [cxCard + cw / 2 + tw / 2, cyCard + (sub ? 68 : 64)]], up, {
        color: '#B91C1C', width: 4.5, roughness: 1.0, seed: 19, passes: 1,
      });
    }
    if (sub) {
      drawMeasuredTextWithBox(ctx, sub, cxCard + cw / 2, cyCard + 94, {
        font: '600 22px ' + TH.bodyFont,
        fontSize: 22,
        color: '#C85A17',
        align: 'center',
      });
    }
  } else {
    drawLuxeGlassSurface(cxCard, cyCard, cw, ch, ch / 2, t, {
      topBg: 'rgba(18, 20, 28, 0.84)',
      botBg: 'rgba(10, 12, 18, 0.76)',
    });
    drawMeasuredTextWithBox(ctx, tag, cxCard + cw / 2, cyCard + (sub ? 46 : 45), {
      font: '800 ' + tagSz + 'px ' + TH.bodyFont,
      fontSize: tagSz,
      color: '#F6C87A',
      align: 'center',
      checkLabel: 'bh1_tag',
    });
    if (sub) {
      drawMeasuredTextWithBox(ctx, sub, cxCard + cw / 2, cyCard + 92, {
        font: '500 22px ' + TH.bodyFont,
        fontSize: 22,
        color: 'rgba(255,255,255,0.82)',
        align: 'center',
      });
    }
  }
  ctx.restore();
}

window.setFrameTime = (t) => {
  resetReadcheck();
  ctx.clearRect(0, 0, 1080, 1920);
  switch (J.type) {
    case 'intro': renderIntro(t); break;
    case 'checkin': renderCheckin(t); break;
    case 'itemTag': renderItemTag(t); break;
    case 'speed': renderSpeed(t); break;
    case 'sticker': renderSticker(t); break;
    case 'outro': renderOutro(t); break;
    case 'doodleCallout': renderDoodleCallout(t); break;
    case 'statCounter': renderStatCounter(t); break;
    case 'vsCompare': renderVsCompare(t); break;
    case 'keywordHighlight': renderKeywordHighlight(t); break;
    case 'chapterBanner': renderChapterBanner(t); break;
    case 'flavorRadar': renderFlavorRadar(t); break;
    case 'roastMeter': renderRoastMeter(t); break;
    case 'brewRecipeCard': renderBrewRecipeCard(t); break;
    case 'tastingVerdict': renderTastingVerdict(t); break;
    case 'vlogTimelineStrip': renderVlogTimelineStrip(t); break;
    case 'bh1Viewfinder': renderBh1Viewfinder(t); break;
    case 'reactionIsland': renderReactionIsland(t); break;
    default: renderSticker(t); break;
  }
  outCtx.clearRect(0, 0, CFG.roi.width, CFG.roi.height);
  outCtx.drawImage(fullCv, CFG.roi.x, CFG.roi.y, CFG.roi.width, CFG.roi.height, 0, 0, CFG.roi.width, CFG.roi.height);
};

window.__loadMotionFonts = async () => {
  const results = {};
  for (const fam of CFG.fontFamilies || []) {
    try {
      const loaded = await document.fonts.load('700 48px "' + fam + '"');
      results[fam] = loaded.some((f) => f.status === 'loaded') ? 'loaded' : 'missing';
    } catch (e) {
      results[fam] = 'error:' + e.message;
    }
  }
  await document.fonts.ready;
  window.__FONT_STATUS__ = results;
  return results;
};
</script>
</body>
</html>`;
}
