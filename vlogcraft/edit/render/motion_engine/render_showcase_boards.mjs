/**
 * Renders two visual QA boards for Motion Engine v2:
 * 1. motion_v2_illustrations_sheet.jpg — 4x4 gallery of all 16 procedural vector illustrations
 * 2. motion_v2_themes_board.jpg — 5 themes x 4 overlay types composited over a real video frame
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { getMotionCoreBrowserCode, startFontServer } from './motion_core.mjs';
import { getSketchCinemaBrowserCode } from './sketch_cinema_fx.mjs';
import { getIllustrationsBrowserCode, ILLUSTRATION_KINDS, ILLUSTRATION_LABELS } from './illustrations.mjs';
import { buildOverlayPageHtml } from './templates.mjs';
import { THEMES, THEME_IDS } from './themes.mjs';

const require = createRequire(import.meta.url);
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..', '..', '..', '..');
const puppeteer = require(path.join(REPO_ROOT, 'refs/overlay-studio/motion-playground/node_modules/puppeteer'));

async function main() {
  const [,, bgFramePath, outDirArg] = process.argv;
  if (!bgFramePath || !outDirArg) {
    console.error('Usage: node render_showcase_boards.mjs <bgFrame.jpg> <outDir>');
    process.exit(1);
  }
  const outDir = path.resolve(outDirArg);
  fs.mkdirSync(outDir, { recursive: true });
  const bgDataUrl = 'data:image/jpeg;base64,' + fs.readFileSync(path.resolve(bgFramePath)).toString('base64');

  const fontSrv = await startFontServer();
  const chromeDir = fs.mkdtempSync('/tmp/vlog_boards_');
  const browser = await puppeteer.launch({
    headless: true,
    pipe: true,
    userDataDir: chromeDir,
    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args: ['--no-sandbox', '--force-color-profile=srgb', '--disable-lcd-text'],
  });

  try {
    // 1. 4x4 Illustrations Gallery Sheet
    const fontCss = Object.entries(fontSrv.fontUrls)
      .map(([name, meta]) => `@font-face{font-family:'${name}';src:url('${meta.url}') format('${meta.fmt}');font-display:block;}`)
      .join('\n');

    const iconPage = await browser.newPage();
    await iconPage.setViewport({ width: 1440, height: 1440, deviceScaleFactor: 1 });
    const iconHtml = `<!doctype html><html><head><meta charset="utf-8"><style>
      ${fontCss}
      *{margin:0;padding:0;box-sizing:border-box}
      body{width:1440px;height:1440px;background:#111319;font-family:"PingFang SC",sans-serif}
    </style></head><body><canvas id="c" width="1440" height="1440"></canvas><script>
      const cv = document.getElementById('c');
      const ctx = cv.getContext('2d');
      const KINDS = ${JSON.stringify(ILLUSTRATION_KINDS)};
      const LABELS = ${JSON.stringify(ILLUSTRATION_LABELS)};
      ${getMotionCoreBrowserCode()}
      ${getSketchCinemaBrowserCode()}
      ${getIllustrationsBrowserCode()}
      window.__draw = async () => {
        for (const f of ${JSON.stringify(Object.keys(fontSrv.fontUrls))}) {
          try { await document.fonts.load('700 32px "' + f + '"'); } catch (_) {}
        }
        await document.fonts.ready;
        const g = ctx.createLinearGradient(0, 0, 0, 1440);
        g.addColorStop(0, '#141722'); g.addColorStop(1, '#0D0F16');
        ctx.fillStyle = g; ctx.fillRect(0, 0, 1440, 1440);
        ctx.fillStyle = '#FFFFFF'; ctx.font = '900 44px "WeibeiSC","PingFang SC",sans-serif';
        ctx.textAlign = 'left'; ctx.fillText('VlogCraft Motion v2 · 16 类程序化动态矢量插画库', 52, 74);
        ctx.fillStyle = '#F59E0B'; ctx.font = '700 22px "CourierB",monospace';
        ctx.fillText('PURE CANVAS 2D · DETERMINISTIC render(t) · 1080P VECTOR SHARP', 52, 112);

        const padX = 52, topY = 148, gap = 22;
        const cw = (1440 - padX * 2 - gap * 3) / 4;
        const ch = (1440 - topY - 48 - gap * 3) / 4;
        const sampleTh = { style: 'editorial', accent: '#F59E0B', accent2: '#F97316', highlight: '#FFE135', danger: '#EF4444' };

        KINDS.forEach((kind, idx) => {
          const col = idx % 4, row = Math.floor(idx / 4);
          const x = padX + col * (cw + gap);
          const y = topY + row * (ch + gap);
          roundRectPath(ctx, x, y, cw, ch, 22);
          ctx.fillStyle = 'rgba(255,255,255,0.06)'; ctx.fill();
          ctx.strokeStyle = 'rgba(255,255,255,0.14)'; ctx.lineWidth = 2; ctx.stroke();

          ctx.fillStyle = 'rgba(245,158,11,0.22)';
          roundRectPath(ctx, x + 16, y + 16, 46, 30, 8); ctx.fill();
          ctx.fillStyle = '#FDE68A'; ctx.font = '800 18px "CourierB",monospace';
          ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
          ctx.fillText(String(idx + 1).padStart(2, '0'), x + 39, y + 32);

          drawIllustration(ctx, kind, x + cw / 2, y + ch * 0.44, 152, 0.85, 3.0, sampleTh);

          ctx.fillStyle = '#FFFFFF'; ctx.font = '800 26px "YuppySC","PingFang SC",sans-serif';
          ctx.textAlign = 'center'; ctx.fillText(LABELS[kind] || kind, x + cw / 2, y + ch - 52);
          ctx.fillStyle = 'rgba(255,255,255,0.52)'; ctx.font = '600 16px "CourierB",monospace';
          ctx.fillText(kind, x + cw / 2, y + ch - 24);
        });
      };
    </script></body></html>`;
    await iconPage.setContent(iconHtml, { waitUntil: 'load' });
    await iconPage.evaluate(async () => await window.__draw());
    const iconPath = path.join(outDir, 'motion_v2_illustrations_sheet.jpg');
    await iconPage.screenshot({ path: iconPath, type: 'jpeg', quality: 92 });
    await iconPage.close();
    console.log('Saved', iconPath);

    // 2. 5 Themes x 4 Overlay Types real-footage board
    const sampleJobs = [
      { type: 'intro', dur: 3.6, badge: 'REAL FOOTAGE TEST', title: '开箱实测 5 款', subtitle: '到底哪款最值得买？', peakT: 1.55, colLabel: 'Intro 开场标题' },
      { type: 'doodleCallout', dur: 3.0, icon: 'shock_bolt', text: '这也太绝了吧', sub: '实测超出预期', align: 'left', peakT: 0.90, colLabel: 'Doodle 插画吐槽' },
      { type: 'statCounter', dur: 3.2, value: 68, prefix: '¥', suffix: '', label: '单人实付总额', sublabel: '性价比拉满', icon: 'money_pop', peakT: 1.10, colLabel: 'StatCounter 滚轮数字' },
      { type: 'keywordHighlight', dur: 2.6, text: '直接封神', sub: '闭眼入不踩雷', peakT: 0.72, colLabel: 'Keyword 3D红圈金句' },
    ];

    const cellImgs = [];
    for (const tid of THEME_IDS) {
      const rowImgs = [];
      for (const sjob of sampleJobs) {
        const job = { ...sjob, theme: tid };
        const p = await browser.newPage();
        await p.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 0.35 });
        const cdp = await p.createCDPSession();
        await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
        const html = buildOverlayPageHtml(job, fontSrv.fontUrls, null);
        await p.setContent(html, { waitUntil: 'load' });
        await p.evaluate(async (tm) => {
          if (typeof window.__loadMotionFonts === 'function') await window.__loadMotionFonts();
          window.setFrameTime(tm);
        }, sjob.peakT);
        const buf = await p.screenshot({ omitBackground: true, type: 'png' });
        rowImgs.push('data:image/png;base64,' + buf.toString('base64'));
        await p.close();
      }
      cellImgs.push({ id: tid, name: THEMES[tid].name, accent: THEMES[tid].accent, imgs: rowImgs });
    }

    const boardW = 1600, boardH = 3040;
    const bp = await browser.newPage();
    await bp.setViewport({ width: boardW, height: boardH, deviceScaleFactor: 1 });
    const colsHtml = sampleJobs.map((j) => `<div class="col-h">${j.colLabel}</div>`).join('');
    const rowsHtml = cellImgs.map((row) => `
      <div class="row-wrap">
        <div class="row-lbl"><span class="dot" style="background:${row.accent}"></span>${row.name} <span class="code">${row.id}</span></div>
        <div class="grid4">
          ${row.imgs.map((ovUrl) => `
            <div class="cell">
              <img class="bg" src="${bgDataUrl}" />
              <img class="ov" src="${ovUrl}" />
            </div>
          `).join('')}
        </div>
      </div>
    `).join('');

    await bp.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>
      ${fontCss}
      *{margin:0;padding:0;box-sizing:border-box}
      body{width:${boardW}px;height:${boardH}px;background:#101218;color:#fff;font-family:"PingFang SC",sans-serif;padding:34px 40px}
      .hdr{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:18px}
      .hdr h1{font-size:38px;font-weight:900;font-family:"WeibeiSC","PingFang SC",sans-serif}
      .hdr .tag{font-size:18px;color:#F59E0B;font-family:"CourierB",monospace;font-weight:700}
      .col-hdrs{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:10px}
      .col-h{text-align:center;font-size:19px;font-weight:700;color:#CBD5E1;padding:6px 0;background:rgba(255,255,255,0.06);border-radius:8px}
      .row-wrap{margin-bottom:22px}
      .row-lbl{font-size:21px;font-weight:800;margin-bottom:8px;display:flex;align-items:center;gap:10px}
      .dot{width:14px;height:14px;border-radius:50%;display:inline-block}
      .code{font-size:15px;color:#94A3B8;font-family:"CourierB",monospace;font-weight:600}
      .grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
      .cell{position:relative;width:100%;aspect-ratio:9/16;height:520px;overflow:hidden;border-radius:14px;border:1.5px solid rgba(255,255,255,0.16);background:#000}
      .cell img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;object-position:center top}
    </style></head><body>
      <div class="hdr"><h1>Motion Engine v2 · 5 套视觉主题实拍横向对比展板</h1><span class="tag">1080×1920 NATIVE CANVAS 2D</span></div>
      <div class="col-hdrs">${colsHtml}</div>
      ${rowsHtml}
    </body></html>`, { waitUntil: 'load' });
    await bp.evaluate(() => document.fonts.ready);
    const boardPath = path.join(outDir, 'motion_v2_themes_board.jpg');
    await bp.screenshot({ path: boardPath, type: 'jpeg', quality: 92 });
    await bp.close();
    console.log('Saved', boardPath);
  } finally {
    try { await browser.close(); } catch (_) {}
    fs.rmSync(chromeDir, { recursive: true, force: true });
    await fontSrv.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
