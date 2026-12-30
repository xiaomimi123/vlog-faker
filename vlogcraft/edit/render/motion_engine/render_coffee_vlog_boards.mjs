/**
 * Renders Coffee Review x Daily Vlog Pack visual QA boards:
 * 1. coffee_vlog_illustrations_16.jpg — 4x4 gallery of the 16 new exclusive illustrations
 * 2. coffee_vlog_components_board.jpg — 5 new animated components composited over real coffee-review footage
 */

import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { getMotionCoreBrowserCode, startFontServer } from './motion_core.mjs';
import { getSketchCinemaBrowserCode } from './sketch_cinema_fx.mjs';
import {
  COFFEE_VLOG_ILLUSTRATIONS,
  getIllustrationsBrowserCode,
  ILLUSTRATION_LABELS,
} from './illustrations.mjs';
import { buildOverlayPageHtml } from './templates.mjs';

const require = createRequire(import.meta.url);
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..', '..', '..', '..');
const puppeteer = require(path.join(REPO_ROOT, 'refs/overlay-studio/motion-playground/node_modules/puppeteer'));

async function main() {
  const [,, bgFramePath, outDirArg] = process.argv;
  if (!bgFramePath || !outDirArg) {
    console.error('Usage: node render_coffee_vlog_boards.mjs <bgFrame.jpg> <outDir>');
    process.exit(1);
  }
  const outDir = path.resolve(outDirArg);
  fs.mkdirSync(outDir, { recursive: true });
  const bgDataUrl = 'data:image/jpeg;base64,' + fs.readFileSync(path.resolve(bgFramePath)).toString('base64');

  const fontSrv = await startFontServer();
  const chromeDir = fs.mkdtempSync('/tmp/vlog_cv_boards_');
  const browser = await puppeteer.launch({
    headless: true,
    pipe: true,
    userDataDir: chromeDir,
    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args: ['--no-sandbox', '--force-color-profile=srgb', '--disable-lcd-text'],
  });

  try {
    const fontCss = Object.entries(fontSrv.fontUrls)
      .map(([name, meta]) => `@font-face{font-family:'${name}';src:url('${meta.url}') format('${meta.fmt}');font-display:block;}`)
      .join('\n');

    // 1. 4x4 Exclusive Coffee x Vlog Illustrations Gallery
    const iconPage = await browser.newPage();
    await iconPage.setViewport({ width: 1440, height: 1440, deviceScaleFactor: 1 });
    const iconHtml = `<!doctype html><html><head><meta charset="utf-8"><style>
      ${fontCss}
      *{margin:0;padding:0;box-sizing:border-box}
      body{width:1440px;height:1440px;background:#111319;font-family:"PingFang SC",sans-serif}
    </style></head><body><canvas id="c" width="1440" height="1440"></canvas><script>
      const cv = document.getElementById('c');
      const ctx = cv.getContext('2d');
      const KINDS = ${JSON.stringify(COFFEE_VLOG_ILLUSTRATIONS)};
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
        g.addColorStop(0, '#1B1612'); g.addColorStop(1, '#100E0C');
        ctx.fillStyle = g; ctx.fillRect(0, 0, 1440, 1440);
        ctx.fillStyle = '#FFF7ED'; ctx.font = '900 42px "WeibeiSC","PingFang SC",sans-serif';
        ctx.textAlign = 'left'; ctx.fillText('咖啡测评 × 日常 Vlog 专属插画库（新增 16 类）', 52, 74);
        ctx.fillStyle = '#F59E0B'; ctx.font = '700 21px "CourierB",monospace';
        ctx.fillText('10 COFFEE REVIEW + 6 DAILY VLOG · PURE CANVAS 2D · TOTAL 32 ICONS', 52, 112);

        const padX = 52, topY = 148, gap = 22;
        const cw = (1440 - padX * 2 - gap * 3) / 4;
        const ch = (1440 - topY - 48 - gap * 3) / 4;
        const sampleTh = { style: 'editorial', accent: '#F59E0B', accent2: '#F97316', highlight: '#FFE135', danger: '#EF4444' };

        KINDS.forEach((kind, idx) => {
          const col = idx % 4, row = Math.floor(idx / 4);
          const x = padX + col * (cw + gap);
          const y = topY + row * (ch + gap);
          const isVlog = idx >= 10;
          roundRectPath(ctx, x, y, cw, ch, 22);
          ctx.fillStyle = isVlog ? 'rgba(56,189,248,0.08)' : 'rgba(245,158,11,0.08)';
          ctx.fill();
          ctx.strokeStyle = isVlog ? 'rgba(56,189,248,0.28)' : 'rgba(245,158,11,0.28)';
          ctx.lineWidth = 2; ctx.stroke();

          ctx.fillStyle = isVlog ? 'rgba(56,189,248,0.24)' : 'rgba(245,158,11,0.24)';
          roundRectPath(ctx, x + 16, y + 16, 74, 28, 8); ctx.fill();
          ctx.fillStyle = isVlog ? '#BAE6FD' : '#FDE68A';
          ctx.font = '800 15px "CourierB",monospace';
          ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
          ctx.fillText(isVlog ? 'VLOG' : 'COFFEE', x + 53, y + 30);

          drawIllustration(ctx, kind, x + cw / 2, y + ch * 0.44, 154, 0.90, 3.0, sampleTh);

          ctx.fillStyle = '#FFFFFF'; ctx.font = '800 25px "YuppySC","PingFang SC",sans-serif';
          ctx.textAlign = 'center'; ctx.fillText(LABELS[kind] || kind, x + cw / 2, y + ch - 52);
          ctx.fillStyle = 'rgba(255,255,255,0.52)'; ctx.font = '600 15px "CourierB",monospace';
          ctx.fillText(kind, x + cw / 2, y + ch - 24);
        });
      };
    </script></body></html>`;
    await iconPage.setContent(iconHtml, { waitUntil: 'load' });
    await iconPage.evaluate(async () => await window.__draw());
    const iconPath = path.join(outDir, 'coffee_vlog_illustrations_16.jpg');
    await iconPage.screenshot({ path: iconPath, type: 'jpeg', quality: 92 });
    await iconPage.close();
    console.log('Saved', iconPath);

    // 2. 5 New Bespoke Components Real-Footage Showcase Board
    const compJobs = [
      {
        colLabel: '01 · 烘焙度指针尺 (roastMeter)',
        themeTag: 'P1 手绘纸感',
        peakT: 1.05,
        job: {
          type: 'roastMeter', theme: 'p1_handdrawn', dur: 3.4,
          title: '烘焙度实测定位', level: 1.9,
          levelLabel: '浅中烘 · 花果香', note: '酸质明亮 · 几乎无焦苦',
          icon: 'coffee_beans_trio',
        },
      },
      {
        colLabel: '02 · 五维风味雷达 (flavorRadar)',
        themeTag: 'P3 液态玻璃',
        peakT: 1.25,
        job: {
          type: 'flavorRadar', theme: 'p3_glass3d', dur: 3.6,
          title: '埃塞 · 水洗浅烘', subtitle: '感官维度拆解',
          dims: [
            { label: '酸度', score: 88 },
            { label: '香气', score: 92 },
            { label: '甜感', score: 80 },
            { label: '醇厚', score: 52 },
            { label: '苦度', score: 26 },
          ],
          tags: ['柑橘果酸', '白花香', '清甜'],
          icon: 'citrus_berry',
        },
      },
      {
        colLabel: '03 · 手冲参数卡 (brewRecipeCard)',
        themeTag: 'V1 现代编辑',
        peakT: 1.20,
        job: {
          type: 'brewRecipeCard', theme: 'v1_minimal', dur: 3.4,
          title: '手冲黄金参数', method: 'V60 滴滤',
          params: [
            { k: '粉量', v: '15g' },
            { k: '水温', v: '92°C' },
            { k: '粉水比', v: '1:15' },
            { k: '时长', v: '2:10' },
          ],
          icon: 'pour_over_v60',
        },
      },
      {
        colLabel: '04 · 盲测结论章 (tastingVerdict)',
        themeTag: 'P2 活力综艺',
        peakT: 1.15,
        job: {
          type: 'tastingVerdict', theme: 'p2_fluid', dur: 3.4,
          title: '盲测 2 号杯结论', summary: '果酸干净顺口，冰喝更绝',
          audience: '适合：爱清爽果香黑咖党', stamp: '闭眼入', stampSub: '实测',
          icon: 'iced_americano',
        },
      },
      {
        colLabel: '05 · Vlog 一日行程轴 (vlogTimelineStrip)',
        themeTag: 'P4 35mm 电影',
        peakT: 1.20,
        job: {
          type: 'vlogTimelineStrip', theme: 'p4_cinematic', dur: 3.4,
          kicker: 'TODAY ROUTE',
          stops: [
            { time: '10:00', label: '出发', icon: 'car_ride' },
            { time: '12:30', label: '探店咖啡', icon: 'store_awning' },
            { time: '15:00', label: '盲测现场', icon: 'pour_over_v60' },
            { time: '19:30', label: '演唱会', icon: 'concert_glowstick' },
          ],
          activeIdx: 2,
        },
      },
    ];

    const rendered = [];
    for (const item of compJobs) {
      const p = await browser.newPage();
      await p.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 0.40 });
      const cdp = await p.createCDPSession();
      await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
      const html = buildOverlayPageHtml(item.job, fontSrv.fontUrls, null);
      await p.setContent(html, { waitUntil: 'load' });
      await p.evaluate(async (tm) => {
        if (typeof window.__loadMotionFonts === 'function') await window.__loadMotionFonts();
        window.setFrameTime(tm);
      }, item.peakT);
      const buf = await p.screenshot({ omitBackground: true, type: 'png' });
      rendered.push({ ...item, ovUrl: 'data:image/png;base64,' + buf.toString('base64') });
      await p.close();
    }

    const boardW = 1920, boardH = 820;
    const bp = await browser.newPage();
    await bp.setViewport({ width: boardW, height: boardH, deviceScaleFactor: 1 });
    const cellsHtml = rendered.map((r) => `
      <div class="col">
        <div class="cap"><div class="ct">${r.colLabel}</div><div class="tg">${r.themeTag}</div></div>
        <div class="cell">
          <img src="${bgDataUrl}" />
          <img src="${r.ovUrl}" />
        </div>
      </div>
    `).join('');

    await bp.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>
      ${fontCss}
      *{margin:0;padding:0;box-sizing:border-box}
      body{width:${boardW}px;height:${boardH}px;background:#120F0D;color:#fff;font-family:"PingFang SC",sans-serif;padding:28px 34px}
      .hdr{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:18px}
      .hdr h1{font-size:34px;font-weight:900;font-family:"WeibeiSC","PingFang SC",sans-serif;color:#FFF7ED}
      .hdr .tag{font-size:16px;color:#F59E0B;font-family:"CourierB",monospace;font-weight:700}
      .row{display:grid;grid-template-columns:repeat(5,1fr);gap:18px}
      .cap{margin-bottom:8px;display:flex;flex-direction:column;gap:4px}
      .ct{font-size:15px;font-weight:800;color:#FDE68A;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      .tg{font-size:12px;color:#94A3B8;font-family:"CourierB",monospace}
      .cell{position:relative;width:100%;height:630px;overflow:hidden;border-radius:14px;border:1.5px solid rgba(245,158,11,0.28);background:#000}
      .cell img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;object-position:center top}
    </style></head><body>
      <div class="hdr"><h1>咖啡测评 × 日常 Vlog 专属 5 大动态组件实拍效果</h1><span class="tag">SAFE ZONE y: 94..478 · ZERO FACE OCCLUSION</span></div>
      <div class="row">${cellsHtml}</div>
    </body></html>`, { waitUntil: 'load' });
    await bp.evaluate(() => document.fonts.ready);
    const boardPath = path.join(outDir, 'coffee_vlog_components_board.jpg');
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
