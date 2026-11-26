import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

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
  throw new Error('Puppeteer module not found; unable to render transparent ProRes overlays');
}

function escHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function introHtml({ badge = 'DAILY VLOG', title = '日常 Vlog', subtitle = 'VLOG', dur = 3.6 }) {
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  html,body{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:"Hiragino Sans GB","PingFang SC",sans-serif}
  .stage{width:1080px;height:1920px;position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 72px;text-align:center}
  .vignette{position:absolute;inset:0;background:radial-gradient(circle at center,rgba(0,0,0,0.10) 0%,rgba(0,0,0,0.44) 100%);opacity:0}
  .badge{display:inline-flex;align-items:center;gap:10px;padding:12px 28px;border-radius:999px;background:rgba(255,255,255,0.94);color:#18181B;font-size:28px;font-weight:700;letter-spacing:3px;box-shadow:0 12px 32px rgba(0,0,0,0.22);margin-bottom:28px;opacity:0}
  .dot{width:14px;height:14px;border-radius:50%;background:#F59E0B}
  .main-title{font-size:78px;line-height:1.18;font-weight:800;color:#FFF;letter-spacing:3px;text-shadow:0 8px 30px rgba(0,0,0,0.55),0 2px 6px rgba(0,0,0,0.45);max-width:920px;opacity:0}
  .accent-line{width:0;height:8px;border-radius:4px;background:linear-gradient(90deg,#FBBF24,#F97316);margin:26px 0 24px 0;box-shadow:0 4px 16px rgba(249,115,22,0.45);opacity:0}
  .sub-title{font-size:36px;font-weight:600;color:#FFFBEB;background:rgba(20,20,24,0.62);padding:14px 34px;border-radius:16px;border:1.5px solid rgba(255,255,255,0.22);letter-spacing:2px;max-width:900px;opacity:0}
  .flash{position:absolute;inset:0;background:#FFF;opacity:0;pointer-events:none}
  </style></head><body>
  <div class="stage">
    <div class="vignette" id="vig"></div>
    <div class="badge" id="badge"><span class="dot"></span>${escHtml(badge)}</div>
    <div class="main-title" id="title">${escHtml(title)}</div>
    <div class="accent-line" id="line"></div>
    <div class="sub-title" id="sub">${escHtml(subtitle)}</div>
  </div>
  <div class="flash" id="flash"></div>
  <script>
  const D = ${Number(dur)};
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  const easeOut=(t)=>1-Math.pow(1-clamp(t),3);
  window.setFrameTime = (t) => {
    const fadeOut = t > D - 0.5 ? clamp((D - t) / 0.5) : 1;
    document.getElementById('vig').style.opacity = easeOut(t / 0.4) * fadeOut;
    const pB = easeOut((t - 0.15) / 0.45);
    const b = document.getElementById('badge'); b.style.opacity = pB * fadeOut; b.style.transform = 'translateY(' + ((1-pB)*20) + 'px)';
    const pT = easeOut((t - 0.35) / 0.55);
    const ti = document.getElementById('title'); ti.style.opacity = pT * fadeOut; ti.style.transform = 'translateY(' + ((1-pT)*28) + 'px)';
    const pL = easeOut((t - 0.65) / 0.50);
    const ln = document.getElementById('line'); ln.style.width = (360 * pL) + 'px'; ln.style.opacity = pL * fadeOut;
    const pS = easeOut((t - 0.85) / 0.50);
    const sb = document.getElementById('sub'); sb.style.opacity = pS * fadeOut; sb.style.transform = 'translateY(' + ((1-pS)*20) + 'px)';
    let fl = 0;
    if (Math.abs(t - 1.14) < 0.09) fl = 0.50 * (1 - Math.abs(t - 1.14) / 0.09);
    if (Math.abs(t - 2.28) < 0.09) fl = 0.50 * (1 - Math.abs(t - 2.28) / 0.09);
    document.getElementById('flash').style.opacity = fl;
  };
  </script></body></html>`;
}

function checkinHtml({ mainText = '章节打卡', subText = '现场实拍', dur = 3.5 }) {
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  html,body{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:"Hiragino Sans GB","PingFang SC",sans-serif}
  .loc{position:absolute;top:138px;left:48px;max-width:740px;display:flex;align-items:center;gap:14px;padding:14px 26px;border-radius:18px;
    background:rgba(16,16,20,0.68);border:1.5px solid rgba(251,191,36,0.62);box-shadow:0 12px 28px rgba(0,0,0,0.32);opacity:0}
  .dot{width:14px;height:14px;flex-shrink:0;border-radius:50%;background:#EF4444;box-shadow:0 0 12px #EF4444}
  .m{font-size:30px;font-weight:800;color:#FFF;letter-spacing:1px}
  .s{font-size:22px;color:#FDE68A;font-weight:600;margin-top:3px;display:flex;align-items:center;gap:8px}
  .pin{width:10px;height:10px;border-radius:50%;background:#FBBF24;display:inline-block}
  </style></head><body>
  <div class="loc" id="loc"><div class="dot" id="dot"></div><div><div class="m">${escHtml(mainText)}</div><div class="s"><span class="pin"></span>${escHtml(subText)}</div></div></div>
  <script>
  const D = ${Number(dur)};
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  const easeOut=(t)=>1-Math.pow(1-clamp(t),3);
  window.setFrameTime = (t) => {
    const pIn = easeOut(t / 0.30);
    const pOut = t > D - 0.38 ? clamp((D - t) / 0.38) : 1;
    const el = document.getElementById('loc');
    el.style.opacity = pIn * pOut;
    el.style.transform = 'translateX(' + ((1 - pIn) * -36) + 'px)';
    document.getElementById('dot').style.opacity = 0.55 + 0.45 * Math.sin(t * 7.5);
  };
  </script></body></html>`;
}

function itemTagHtml({ title = '画面亮点', sub = '现场记录', dur = 3.4 }) {
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  html,body{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:"Hiragino Sans GB","PingFang SC",sans-serif}
  .prop{position:absolute;right:48px;top:620px;max-width:620px;display:flex;align-items:center;gap:14px;padding:16px 26px;border-radius:18px;
    background:rgba(20,20,26,0.74);border:2px solid #FBBF24;box-shadow:0 14px 30px rgba(0,0,0,0.38);opacity:0}
  .bar{width:6px;height:46px;flex-shrink:0;border-radius:3px;background:linear-gradient(180deg,#FBBF24,#F97316)}
  .t1{font-size:30px;font-weight:800;color:#FBBF24}
  .t2{font-size:22px;color:rgba(255,255,255,0.92);margin-top:3px}
  </style></head><body>
  <div class="prop" id="prop"><div class="bar"></div><div><div class="t1">${escHtml(title)}</div><div class="t2">${escHtml(sub)}</div></div></div>
  <script>
  const D = ${Number(dur)};
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  const easeOut=(t)=>1-Math.pow(1-clamp(t),3);
  window.setFrameTime = (t) => {
    const pIn = easeOut(t / 0.28);
    const pOut = t > D - 0.36 ? clamp((D - t) / 0.36) : 1;
    const el = document.getElementById('prop');
    el.style.opacity = pIn * pOut;
    el.style.transform = 'translateX(' + ((1 - pIn) * 44) + 'px) scale(' + (0.94 + 0.06 * pIn) + ')';
  };
  </script></body></html>`;
}

function speedHtml({ label = '2.0x 快速过场', dur = 2.6 }) {
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  html,body{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:"Hiragino Sans GB","PingFang SC",sans-serif}
  .sp{position:absolute;top:128px;right:48px;padding:10px 24px;border-radius:999px;background:rgba(16,16,20,0.68);
    border:1.5px solid rgba(255,255,255,0.30);color:#FFF;font-size:28px;font-weight:700;letter-spacing:1.5px;box-shadow:0 8px 20px rgba(0,0,0,0.28);opacity:0}
  </style></head><body>
  <div class="sp" id="sp">${escHtml(label)}</div>
  <script>
  const D = ${Number(dur)};
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  const easeOut=(t)=>1-Math.pow(1-clamp(t),3);
  window.setFrameTime = (t) => {
    const pIn = easeOut(t / 0.22);
    const pOut = t > D - 0.30 ? clamp((D - t) / 0.30) : 1;
    const el = document.getElementById('sp');
    el.style.opacity = pIn * pOut;
    el.style.transform = 'translateX(' + ((1 - pIn) * 30) + 'px)';
  };
  </script></body></html>`;
}

function stickerHtml({ text = '真实记录', align = 'left', theme = 'yellow', dur = 3.4 }) {
  const bg = theme === 'blue' ? '#BAE6FD' : '#FEF08A';
  const sh = theme === 'blue' ? '#0284C7' : '#F97316';
  const pos = align === 'right' ? 'right:54px;transform-origin:right center;' : 'left:54px;transform-origin:left center;';
  const baseRot = align === 'right' ? 1.8 : -1.8;
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  html,body{width:1080px;height:1920px;background:transparent;overflow:hidden}
  .co{position:absolute;${pos}top:232px;max-width:860px;font-family:"Hannotate SC","Yuanti SC","PingFang SC",sans-serif;
    background:${bg};color:#1F160E;font-size:40px;font-weight:900;padding:16px 30px;border-radius:20px;border:3.5px solid #1F160E;
    box-shadow:7px 7px 0 ${sh};opacity:0}
  </style></head><body>
  <div class="co" id="co">${escHtml(text)}</div>
  <script>
  const D = ${Number(dur)};
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  function bounce(dt) {
    if (dt < 0.16) { const u=dt/0.16; return 0.5 + 0.60*(1-Math.pow(1-u,2)); }
    if (dt < 0.30) { const u=(dt-0.16)/0.14; return 1.10 - 0.10*u; }
    return 1.0;
  }
  window.setFrameTime = (t) => {
    const el = document.getElementById('co');
    const po = t > D - 0.30 ? clamp((D - t) / 0.30) : 1;
    el.style.opacity = clamp(t / 0.12) * po;
    const wig = Math.sin(t * 10) * 1.2 * Math.max(0, 1 - t * 1.2);
    el.style.transform = 'scale(' + bounce(t).toFixed(3) + ') rotate(' + (${baseRot} + wig).toFixed(2) + 'deg)';
  };
  </script></body></html>`;
}

function outroHtml({ text = '今日记录完成 · 下期见', subText = '感谢观看 · 点赞关注不迷路', dur = 5.0 }) {
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  html,body{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:"Hiragino Sans GB","PingFang SC",sans-serif}
  .wrap{width:1080px;height:1920px;position:relative;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;padding:0 64px 290px 64px;text-align:center}
  .grad{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 48%,rgba(12,12,16,0.58) 100%);opacity:0}
  .card{position:relative;padding:28px 44px;border-radius:24px;background:rgba(18,18,24,0.72);border:1.5px solid rgba(251,191,36,0.55);box-shadow:0 16px 38px rgba(0,0,0,0.42);opacity:0}
  .kicker{display:inline-block;padding:6px 18px;border-radius:999px;background:rgba(251,191,36,0.20);color:#FDE68A;font-size:22px;font-weight:700;letter-spacing:2.5px;margin-bottom:14px}
  .main{font-size:44px;font-weight:800;color:#FFF;letter-spacing:1.5px;line-height:1.25}
  .sub{font-size:26px;color:rgba(255,255,255,0.85);margin-top:10px;font-weight:500}
  </style></head><body>
  <div class="wrap">
    <div class="grad" id="grad"></div>
    <div class="card" id="card">
      <div class="kicker">END OF EPISODE</div>
      <div class="main">${escHtml(text)}</div>
      <div class="sub">${escHtml(subText)}</div>
    </div>
  </div>
  <script>
  const D = ${Number(dur)};
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  const easeOut=(t)=>1-Math.pow(1-clamp(t),3);
  window.setFrameTime = (t) => {
    const pIn = easeOut(t / 0.45);
    const pOut = t > D - 0.45 ? clamp((D - t) / 0.45) : 1;
    document.getElementById('grad').style.opacity = pIn * pOut;
    const card = document.getElementById('card');
    card.style.opacity = pIn * pOut;
    card.style.transform = 'translateY(' + ((1 - pIn) * 24) + 'px)';
  };
  </script></body></html>`;
}

function buildHtmlForJob(job) {
  switch (job.type) {
    case 'intro': return introHtml(job);
    case 'checkin': return checkinHtml(job);
    case 'itemTag': return itemTagHtml(job);
    case 'speed': return speedHtml(job);
    case 'sticker': return stickerHtml(job);
    case 'outro': return outroHtml(job);
    default: throw new Error(`Unknown overlay job type: ${job.type}`);
  }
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

  const jobs = Array.isArray(spec.jobs) ? spec.jobs : [];
  const needProgress = Boolean(spec.progressBar);
  const fps = Number(spec.fps || 30);

  const pendingJobs = [];
  for (const job of jobs) {
    const movPath = path.join(outDir, job.filename);
    const sigPath = `${movPath}.sig`;
    const sig = crypto.createHash('sha1').update(JSON.stringify(job)).digest('hex').slice(0, 12);
    if (fs.existsSync(movPath) && fs.existsSync(sigPath) && fs.readFileSync(sigPath, 'utf8').trim() === sig) {
      continue;
    }
    pendingJobs.push({ job, movPath, sigPath, sig });
  }

  const progressPath = path.join(outDir, 'progress_bar.png');
  const needRenderProgress = needProgress && !fs.existsSync(progressPath);

  if (pendingJobs.length === 0 && !needRenderProgress) {
    console.log('All overlays cached, skipping Puppeteer launch.');
    return;
  }

  const puppeteer = loadPuppeteer();
  const chromeProfileDir = fs.mkdtempSync('/tmp/vlog_chrome_');
  const browser = await puppeteer.launch({
    headless: true,
    pipe: true,
    userDataDir: chromeProfileDir,
    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args: ['--no-sandbox', '--force-color-profile=srgb', '--disable-lcd-text', '--run-all-compositor-stages-before-draw'],
  });

  try {
    if (needRenderProgress) {
      const pPage = await browser.newPage();
      await pPage.setViewport({ width: 1080, height: 6, deviceScaleFactor: 1 });
      await pPage.setContent('<!DOCTYPE html><html><body style="margin:0;width:1080px;height:6px;background:linear-gradient(90deg,#FBBF24,#F97316)"></body></html>');
      await pPage.screenshot({ path: progressPath });
      await pPage.close();
    }

    for (const item of pendingJobs) {
      const { job, movPath, sigPath, sig } = item;
      const durSec = Math.max(0.5, Number(job.dur || job.duration || 3.4));
      const totalFrames = Math.max(2, Math.round(durSec * fps));
      const tmpDir = fs.mkdtempSync('/tmp/vlog_ov_');
      try {
        const page = await browser.newPage();
        await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
        const cdp = await page.createCDPSession();
        await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
        await page.setContent(buildHtmlForJob({ ...job, dur: durSec }), { waitUntil: 'load' });
        await page.evaluate(() => document.fonts.ready);

        for (let i = 0; i < totalFrames; i++) {
          await page.evaluate((t) => window.setFrameTime(t), i / fps);
          await page.screenshot({
            path: path.join(tmpDir, `f_${String(i).padStart(5, '0')}.png`),
            omitBackground: true,
          });
        }
        await page.close();

        const res = spawnSync('ffmpeg', [
          '-y', '-hide_banner', '-loglevel', 'error',
          '-framerate', String(fps),
          '-i', path.join(tmpDir, 'f_%05d.png'),
          '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le',
          movPath,
        ], { encoding: 'utf8' });
        if (res.status !== 0) {
          throw new Error(`FFmpeg ProRes failed for ${job.filename}: ${res.stderr}`);
        }
        fs.writeFileSync(sigPath, sig, 'utf8');
        console.log(`Rendered ${job.filename} (${totalFrames}f)`);
      } finally {
        fs.rmSync(tmpDir, { recursive: true, force: true });
      }
    }
  } finally {
    await browser.close();
    fs.rmSync(chromeProfileDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
