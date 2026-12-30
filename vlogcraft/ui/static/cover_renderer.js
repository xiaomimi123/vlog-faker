// 杂志级双安全区封面渲染器（Cover A / D1 规范 · 1080x1440 · 核心安全区 x:76-1004 y:180-1260 · 零外链 · 零 Emoji）

function loadModalCoverFrame(biStr) {
  if (!state.bundle) return;
  if (biStr === '') {
    state.coverImages.top = null;
    drawModalCover();
    return;
  }
  const bt = (state.bundle.script?.beats || [])[parseInt(biStr, 10)];
  if (!bt) return;
  state.bundle.cover = state.bundle.cover || {};
  state.bundle.cover.top_frame = biStr;
  const img = new Image();
  img.onload = () => {
    state.coverImages.top = img;
    drawModalCover();
  };
  const midSec = ((Number(bt.in || 0) + Number(bt.out || 1)) / 2).toFixed(2);
  img.src = `/api/frame?video=${encodeURIComponent(getBeatSrcRel(bt))}&sec=${midSec}&rotate_180=${bt.rotate_180 ? 1 : 0}&grid=0`;
}

function _wrapEditorialCoverLines(ctx, text, maxWidth) {
  const clean = String(text || '').trim();
  if (!clean) return ['真实记录高光瞬间'];
  const manualParts = clean.split(/[\n｜|]+/).map(x => x.trim()).filter(Boolean);
  const lines = [];
  for (const part of manualParts) {
    let cur = '';
    for (const ch of part) {
      if (ctx.measureText(cur + ch).width > maxWidth && cur) {
        lines.push(cur);
        cur = ch;
      } else {
        cur += ch;
      }
    }
    if (cur) lines.push(cur);
  }
  return lines.slice(0, 3);
}

function drawCover(canvas, safezone) {
  const W = canvas.width;
  const H = canvas.height;
  const s = W / 1080;
  const ctx = canvas.getContext('2d');
  const cov = state.bundle?.cover || {};
  const isKoubo = (state.bundle?.project?.template_id || '').includes('koubo')
    || String(state.projectId || '').toLowerCase().includes('coffee')
    || String(state.projectId || '').toLowerCase().includes('koubo');

  ctx.clearRect(0, 0, W, H);

  // 1. Photo or rich studio editorial backdrop
  if (state.coverImages.top) {
    const img = state.coverImages.top;
    const ir = img.width / img.height;
    const dr = W / H;
    let sx = 0, sy = 0, sw = img.width, sh = img.height;
    if (ir > dr) {
      sw = img.height * dr;
      sx = (img.width - sw) / 2;
    } else {
      sh = img.width / dr;
      sy = Math.max(0, (img.height - sh) * 0.28);
    }
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, W, H);
  } else {
    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, '#1C1714');
    bg.addColorStop(0.52, '#2B211B');
    bg.addColorStop(1, '#4A2816');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    const glow = ctx.createRadialGradient(W * 0.65, H * 0.34, 20 * s, W * 0.55, H * 0.38, 560 * s);
    glow.addColorStop(0, 'rgba(246, 200, 122, 0.24)');
    glow.addColorStop(1, 'rgba(246, 200, 122, 0)');
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);
  }

  // 2. Magazine editorial top & bottom contrast vignette (preserves clean subject face in middle)
  const topGrad = ctx.createLinearGradient(0, 0, 0, 380 * s);
  topGrad.addColorStop(0, 'rgba(12, 10, 9, 0.52)');
  topGrad.addColorStop(1, 'rgba(12, 10, 9, 0)');
  ctx.fillStyle = topGrad;
  ctx.fillRect(0, 0, W, 380 * s);

  const botGrad = ctx.createLinearGradient(0, 740 * s, 0, H);
  botGrad.addColorStop(0, 'rgba(12, 10, 9, 0)');
  botGrad.addColorStop(0.38, 'rgba(14, 12, 10, 0.72)');
  botGrad.addColorStop(1, 'rgba(10, 9, 8, 0.92)');
  ctx.fillStyle = botGrad;
  ctx.fillRect(0, 740 * s, W, H - 740 * s);

  // 3. Top-left smoked glass Kicker capsule strictly inside 1:1 safe zone (x >= 96, y >= 204)
  const kickerRaw = (cov.kicker || (isKoubo ? 'REVIEW LAB · 实测盲评' : 'DAILY VLOG · 真实记录')).trim();
  ctx.save();
  ctx.font = `700 ${Math.round(25 * s)}px "PingFang SC", "Hiragino Sans GB", sans-serif`;
  const kw = Math.min(820 * s, ctx.measureText(kickerRaw).width + 58 * s);
  const kx = 98 * s;
  const ky = 208 * s;
  const kh = 52 * s;
  ctx.fillStyle = 'rgba(18, 16, 14, 0.68)';
  ctx.strokeStyle = 'rgba(246, 200, 122, 0.62)';
  ctx.lineWidth = Math.max(1, 2 * s);
  ctx.beginPath();
  ctx.roundRect(kx, ky, kw, kh, 26 * s);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#F6C87A';
  ctx.beginPath();
  ctx.arc(kx + 24 * s, ky + kh / 2, 5.5 * s, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = '#FAF6F0';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(kickerRaw, kx + 40 * s, ky + kh / 2 + 1 * s);
  ctx.restore();

  // 4. Lower safe-zone magazine headline block (x: 98..982, y: 880..1232 <= 1260)
  ctx.save();
  const rawTitle = cov.headline || state.bundle?.story?.hook || state.bundle?.story?.title || '高能实测名场面';
  const fontPx = rawTitle.length > 18 ? 64 : 72;
  ctx.font = `900 ${Math.round(fontPx * s)}px "PingFang SC", "Hiragino Sans GB", sans-serif`;
  const lines = _wrapEditorialCoverLines(ctx, rawTitle, 880 * s);
  const lineStep = (fontPx + 18) * s;
  const bottomAnchorY = 1178 * s;
  const firstLineY = bottomAnchorY - (lines.length - 1) * lineStep;

  // Gold editorial accent rule above headline
  ctx.fillStyle = '#F6C87A';
  ctx.beginPath();
  ctx.roundRect(98 * s, firstLineY - fontPx * s - 22 * s, 76 * s, 7 * s, 3.5 * s);
  ctx.fill();

  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  lines.forEach((ln, idx) => {
    const ly = firstLineY + idx * lineStep;
    const isPunchLine = lines.length > 1 ? idx === lines.length - 1 : false;
    ctx.shadowColor = 'rgba(0, 0, 0, 0.72)';
    ctx.shadowBlur = 16 * s;
    ctx.shadowOffsetY = 4 * s;
    ctx.lineJoin = 'round';
    ctx.strokeStyle = 'rgba(12, 10, 9, 0.88)';
    ctx.lineWidth = Math.max(2, 10 * s);
    ctx.strokeText(ln, 98 * s, ly);
    ctx.fillStyle = isPunchLine ? '#FDE047' : '#FFFFFF';
    ctx.fillText(ln, 98 * s, ly);
  });

  // Clean bottom editorial signature line at y = 1228 (strictly inside y <= 1260)
  ctx.shadowBlur = 0;
  ctx.shadowOffsetY = 0;
  ctx.font = `600 ${Math.round(24 * s)}px "PingFang SC", "Hiragino Sans GB", sans-serif`;
  ctx.fillStyle = 'rgba(246, 200, 122, 0.88)';
  const subMeta = isKoubo ? '原片盲测直出 · 零滤镜真实对比' : '第一人称纪实 · 原片高清直出';
  ctx.fillText(subMeta, 100 * s, 1228 * s);
  ctx.restore();

  // 5. Optional 1:1 Core Safe-Zone Verification Overlay (x: 76..1004, y: 180..1260)
  if (safezone) {
    ctx.save();
    ctx.strokeStyle = '#10B981';
    ctx.lineWidth = Math.max(1.5, 4 * s);
    ctx.setLineDash([12 * s, 8 * s]);
    ctx.strokeRect(76 * s, 180 * s, 928 * s, 1080 * s);
    ctx.setLineDash([]);
    ctx.fillStyle = 'rgba(16, 185, 129, 0.90)';
    ctx.beginPath();
    ctx.roundRect(76 * s, 146 * s, 214 * s, 30 * s, 6 * s);
    ctx.fill();
    ctx.fillStyle = '#FFFFFF';
    ctx.font = `700 ${Math.round(17 * s)}px monospace`;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText('1:1 SAFE ZONE 76-1004', 86 * s, 161 * s);
    ctx.restore();
  }
}

function drawModalCover() {
  const c = document.getElementById('modalCoverCanvas');
  if (c && state.bundle) {
    if (!state.coverImages.top && (state.bundle.script?.beats || []).length > 0 && state.bundle.cover?.top_frame == null) {
      loadModalCoverFrame('0');
      return;
    }
    drawCover(c, true);
  }
}

async function doExportCover() {
  const c1 = document.createElement('canvas');
  c1.width = 1080;
  c1.height = 1440;
  drawCover(c1, false);
  const c2 = document.createElement('canvas');
  c2.width = 1080;
  c2.height = 1440;
  drawCover(c2, true);
  try {
    state.bundle = await VCApi.post(`/api/projects/${encodeURIComponent(state.projectId)}/cover`, {
      clean_png_b64: c1.toDataURL('image/png'),
      safezone_png_b64: c2.toDataURL('image/png'),
      meta: state.bundle.cover,
    });
    VCApi.toast('已导出 1080×1440 杂志级封面与双安全区核验图', 'ok');
  } catch (err) {
    VCApi.toast(err.message, 'error');
  }
}
