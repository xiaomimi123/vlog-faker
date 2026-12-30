/**
 * VlogCraft Motion Engine v2 — Hand-Drawn, Comic & Liquid Glass Canvas 2D Primitives.
 * Browser-injectable JS string generator (inspired by explainer-video sketch-fx & cinema-fx).
 */

export function getSketchCinemaBrowserCode() {
  return `
function roundRectPath(ctx, x, y, w, h, r) {
  const rr = Math.min(Math.max(0, r), w / 2, h / 2);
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

function serratedCardPath(ctx, x, y, w, h, teeth = 28, toothH = 8) {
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

function fillPaperGrain(ctx, x, y, w, h, seed = 11, alpha = 0.06) {
  ctx.save();
  ctx.fillStyle = 'rgba(110, 74, 38, ' + alpha + ')';
  for (let gx = x + 8; gx < x + w - 4; gx += 18) {
    for (let gy = y + 8; gy < y + h - 4; gy += 16) {
      if (((gx * 7 + gy * 13 + seed * 31) % 5) === 0) {
        ctx.fillRect(gx, gy, 2.2, 2.2);
      }
    }
  }
  ctx.restore();
}

function drawWashiTape(ctx, cx, cy, w, h, rotDeg, color) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rotDeg * Math.PI / 180);
  ctx.fillStyle = color || 'rgba(147, 197, 253, 0.78)';
  ctx.beginPath();
  ctx.moveTo(-w/2, -h/2);
  ctx.lineTo(w/2, -h/2);
  ctx.lineTo(w/2 - 5, -h/6);
  ctx.lineTo(w/2 + 2, h/6);
  ctx.lineTo(w/2 - 3, h/2);
  ctx.lineTo(-w/2 + 3, h/2);
  ctx.lineTo(-w/2 - 2, h/6);
  ctx.lineTo(-w/2 + 4, -h/6);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.45)';
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(-w/2 + 8, -h/2 + 4);
  ctx.lineTo(w/2 - 8, -h/2 + 4);
  ctx.stroke();
  ctx.restore();
}

function drawSketchPolyline(ctx, points, progress = 1, opts = {}) {
  if (!points || points.length < 2 || progress <= 0.005) return;
  const color = opts.color || '#1F160E';
  const width = opts.width || 4.5;
  const roughness = opts.roughness !== undefined ? opts.roughness : 2.1;
  const seed = opts.seed || 17;
  const passes = opts.passes || 2;
  const alpha = opts.alpha !== undefined ? opts.alpha : 0.94;

  const segLens = [];
  let total = 0;
  for (let i = 1; i < points.length; i++) {
    const d = Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]);
    segLens.push(d);
    total += d;
  }
  const targetLen = total * clamp(progress, 0, 1);

  ctx.save();
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  for (let pass = 0; pass < passes; pass++) {
    ctx.beginPath();
    ctx.strokeStyle = hexToRgba(color, alpha * (pass === 0 ? 1.0 : 0.42));
    ctx.lineWidth = width * (pass === 0 ? 1.0 : 0.62);
    let acc = 0;
    for (let i = 0; i < segLens.length; i++) {
      if (acc >= targetLen) break;
      const p0 = points[i], p1 = points[i + 1];
      const seg = segLens[i];
      const frac = clamp((targetLen - acc) / Math.max(0.001, seg), 0, 1);
      const steps = Math.max(2, Math.ceil((seg * frac) / 14));
      for (let s = 0; s <= steps; s++) {
        const u = (s / steps) * frac;
        const px = lerp(p0[0], p1[0], u) + noise2D(u * 6.5 + i * 1.9, pass * 4.7, seed) * roughness;
        const py = lerp(p0[1], p1[1], u) + noise2D(pass * 5.3, u * 6.5 + i * 1.9, seed + 13) * roughness;
        if (i === 0 && s === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      acc += seg;
    }
    ctx.stroke();
  }
  ctx.restore();
}

function drawHandCircle(ctx, cx, cy, rx, ry, progress = 1, opts = {}) {
  if (progress <= 0.01) return;
  const steps = 42;
  const pts = [];
  const seed = opts.seed || 29;
  const startA = -Math.PI * 0.68;
  const endA = startA + TAU * 1.09; // playful slight overshoot loop
  for (let i = 0; i <= steps; i++) {
    const u = i / steps;
    const a = lerp(startA, endA, u);
    const wob = noise2D(Math.cos(a) * 1.8, Math.sin(a) * 1.8, seed) * 5.5;
    pts.push([cx + Math.cos(a) * (rx + wob), cy + Math.sin(a) * (ry + wob * 0.7)]);
  }
  drawSketchPolyline(ctx, pts, progress, {
    color: opts.color || '#DC2626',
    width: opts.width || 6.5,
    roughness: 1.8,
    seed: seed + 7,
    passes: 2,
    alpha: opts.alpha !== undefined ? opts.alpha : 0.94,
  });
}

function drawHighlighterWipe(ctx, x, y, w, h, progress = 1, color = '#FEF08A', seed = 41) {
  if (progress <= 0.01) return;
  const curW = w * Easing.easeOutQuart(clamp(progress));
  ctx.save();
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x - 6, y + 6 + noise2D(0.3, 1.1, seed) * 3);
  ctx.lineTo(x + curW + 8, y + noise2D(2.1, 0.7, seed) * 3);
  ctx.lineTo(x + curW + 2, y + h - 2 + noise2D(3.5, 1.9, seed) * 3);
  ctx.lineTo(x - 10, y + h + 3 + noise2D(0.9, 2.7, seed) * 3);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function drawRubberStamp(ctx, cx, cy, topTxt, botTxt, rot, localT, color = '#B91C1C', r = 44) {
  if (localT <= 0) return;
  const sp = spring(localT, { stiffness: 340, damping: 14 });
  const sc = lerp(1.9, 1.0, sp);
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.scale(sc, sc);
  ctx.globalAlpha *= clamp(localT / 0.08) * 0.90;
  ctx.strokeStyle = color;
  ctx.lineWidth = 4.2;
  ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.stroke();
  ctx.lineWidth = 1.8;
  ctx.beginPath(); ctx.arc(0, 0, r - 8, 0, TAU); ctx.stroke();
  ctx.fillStyle = color;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '700 ' + Math.round(r * 0.42) + 'px "LiSongPro","WeibeiSC",serif';
  if (botTxt) {
    ctx.fillText(topTxt, 0, -r * 0.22);
    ctx.fillText(botTxt, 0, r * 0.24);
  } else {
    ctx.fillText(topTxt, 0, 2);
  }
  ctx.restore();
}

function drawLiquidGlassCard(ctx, x, y, w, h, r, t, th) {
  ctx.save();
  roundRectPath(ctx, x, y, w, h, r);
  const grad = ctx.createLinearGradient(x, y, x + w * 0.25, y + h);
  grad.addColorStop(0, 'rgba(26, 38, 66, 0.80)');
  grad.addColorStop(1, 'rgba(10, 14, 26, 0.84)');
  ctx.fillStyle = grad;
  ctx.shadowColor = 'rgba(56, 189, 248, 0.28)';
  ctx.shadowBlur = 32;
  ctx.shadowOffsetY = 12;
  ctx.fill();
  ctx.shadowColor = 'transparent';

  // Animated diagonal sheen sweep
  ctx.save();
  roundRectPath(ctx, x, y, w, h, r);
  ctx.clip();
  const sweepU = ((t * 0.48) % 2.1) - 0.55;
  const sx = x + sweepU * w;
  const sheen = ctx.createLinearGradient(sx - 90, y, sx + 90, y + h);
  sheen.addColorStop(0, 'rgba(255,255,255,0)');
  sheen.addColorStop(0.5, 'rgba(125,211,252,0.18)');
  sheen.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = sheen;
  ctx.fillRect(x, y, w, h);

  // Subtle top specular highlight
  const topRim = ctx.createLinearGradient(x, y, x + w, y);
  topRim.addColorStop(0, 'rgba(255,255,255,0.08)');
  topRim.addColorStop(0.35, 'rgba(255,255,255,0.62)');
  topRim.addColorStop(0.75, 'rgba(56,189,248,0.45)');
  topRim.addColorStop(1, 'rgba(255,255,255,0.06)');
  ctx.strokeStyle = topRim;
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(x + r, y + 1.5);
  ctx.lineTo(x + w - r, y + 1.5);
  ctx.stroke();
  ctx.restore();

  roundRectPath(ctx, x, y, w, h, r);
  ctx.strokeStyle = th.border;
  ctx.lineWidth = 2.2;
  ctx.stroke();
  ctx.restore();
}

function drawThemeCard(ctx, x, y, w, h, t, th, opts = {}) {
  const r = opts.radius !== undefined ? opts.radius : th.radius;
  ctx.save();
  if (th.style === 'glass') {
    drawLiquidGlassCard(ctx, x, y, w, h, r, t, th);
  } else if (th.style === 'luxe_glass') {
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,0.36)';
    ctx.shadowBlur = 28;
    ctx.shadowOffsetY = 12;
    roundRectPath(ctx, x, y, w, h, r);
    const lg = ctx.createLinearGradient(x, y, x, y + h);
    lg.addColorStop(0, 'rgba(20,22,30,0.80)');
    lg.addColorStop(1, 'rgba(10,12,18,0.68)');
    ctx.fillStyle = lg;
    ctx.fill();
    ctx.restore();
    ctx.save();
    roundRectPath(ctx, x, y, w, h, r);
    ctx.clip();
    const tw = ctx.createLinearGradient(x, y, x, y + h * 0.45);
    tw.addColorStop(0, 'rgba(255,255,255,0.14)');
    tw.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = tw;
    ctx.fillRect(x, y, w, h * 0.45);
    const ph = (t - 0.16) / 0.85;
    if (ph > 0 && ph < 1) {
      const sx = x - w * 0.3 + ph * w * 1.6;
      const sg = ctx.createLinearGradient(sx - 90, y, sx + 90, y + h);
      sg.addColorStop(0, 'rgba(255,255,255,0)');
      sg.addColorStop(0.5, 'rgba(255,255,255,0.16)');
      sg.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = sg;
      ctx.fillRect(x, y, w, h);
    }
    ctx.restore();
    roundRectPath(ctx, x, y, w, h, r);
    const rm = ctx.createLinearGradient(x, y, x, y + h);
    rm.addColorStop(0, 'rgba(255,255,255,0.36)');
    rm.addColorStop(0.5, 'rgba(255,255,255,0.14)');
    rm.addColorStop(1, 'rgba(246,200,122,0.22)');
    ctx.strokeStyle = rm;
    ctx.lineWidth = 1.6;
    ctx.stroke();
  } else if (th.style === 'editorial_receipt') {
    ctx.save();
    ctx.shadowColor = 'rgba(30,18,11,0.22)';
    ctx.shadowBlur = 22;
    ctx.shadowOffsetY = 9;
    roundRectPath(ctx, x, y, w, h, opts.radius !== undefined ? opts.radius : 8);
    const pg = ctx.createLinearGradient(x, y, x, y + h);
    pg.addColorStop(0, '#FFFDF7');
    pg.addColorStop(1, '#F5EBDA');
    ctx.fillStyle = pg;
    ctx.fill();
    ctx.restore();
    roundRectPath(ctx, x, y, w, h, opts.radius !== undefined ? opts.radius : 8);
    ctx.strokeStyle = 'rgba(30,18,11,0.16)';
    ctx.lineWidth = 1.2;
    ctx.stroke();
  } else if (th.style === 'handdrawn') {
    if (opts.serrated) {
      serratedCardPath(ctx, x, y, w, h, Math.max(16, Math.round(w / 24)), 9);
    } else {
      roundRectPath(ctx, x, y, w, h, r);
    }
    ctx.fillStyle = th.cardBg;
    ctx.shadowColor = 'rgba(31,22,14,0.34)';
    ctx.shadowBlur = 0;
    ctx.shadowOffsetX = 9;
    ctx.shadowOffsetY = 9;
    ctx.fill();
    ctx.shadowColor = 'transparent';
    ctx.lineWidth = 4;
    ctx.strokeStyle = '#1F160E';
    ctx.stroke();
    fillPaperGrain(ctx, x, y, w, h, opts.seed || 7, 0.055);
    if (opts.tape !== false) {
      drawWashiTape(ctx, x + w * 0.16, y - 4, 86, 22, -7, th.tapeColor);
      drawWashiTape(ctx, x + w * 0.84, y - 2, 76, 22, 6, th.tapeColor2);
    }
  } else if (th.style === 'variety') {
    // Hard offset 3D comic shadow + double border
    roundRectPath(ctx, x + 10, y + 10, w, h, r);
    ctx.fillStyle = '#261308';
    ctx.fill();
    roundRectPath(ctx, x, y, w, h, r);
    ctx.fillStyle = opts.altBg ? th.cardBgAlt : th.cardBg;
    ctx.fill();
    ctx.lineWidth = 5.5;
    ctx.strokeStyle = '#261308';
    ctx.stroke();
    roundRectPath(ctx, x + 8, y + 8, w - 16, h - 16, Math.max(6, r - 6));
    ctx.lineWidth = 2.5;
    ctx.strokeStyle = opts.altBg ? th.accent : 'rgba(255,255,255,0.85)';
    ctx.stroke();
  } else if (th.style === 'cinematic') {
    roundRectPath(ctx, x, y, w, h, r);
    ctx.fillStyle = th.cardBg;
    ctx.shadowColor = 'rgba(0,0,0,0.52)';
    ctx.shadowBlur = 28;
    ctx.shadowOffsetY = 10;
    ctx.fill();
    ctx.shadowColor = 'transparent';
    ctx.strokeStyle = th.border;
    ctx.lineWidth = 1.8;
    ctx.stroke();
    // 35mm sprocket holes on left edge
    ctx.fillStyle = 'rgba(226,194,133,0.45)';
    for (let sy = y + 14; sy < y + h - 12; sy += 22) {
      roundRectPath(ctx, x + 9, sy, 8, 12, 2);
      ctx.fill();
    }
  } else {
    // editorial v1_minimal
    roundRectPath(ctx, x, y, w, h, r);
    ctx.fillStyle = th.cardBg;
    ctx.shadowColor = 'rgba(0,0,0,0.40)';
    ctx.shadowBlur = 28;
    ctx.shadowOffsetY = 10;
    ctx.fill();
    ctx.shadowColor = 'transparent';
    ctx.strokeStyle = th.border;
    ctx.lineWidth = 2.6;
    ctx.stroke();
    // Clean accent top pill line
    const barGrad = ctx.createLinearGradient(x, y, x + w * 0.55, y);
    barGrad.addColorStop(0, th.accent);
    barGrad.addColorStop(1, th.accent2);
    roundRectPath(ctx, x + 22, y + 0, Math.min(180, w * 0.34), 6, 3);
    ctx.fillStyle = barGrad;
    ctx.fill();
  }
  ctx.restore();
}

function drawComicBurst(ctx, cx, cy, rIn, rOut, spikes = 16, rot = 0, fill = '#FFE135', stroke = '#261308', strokeW = 5) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.beginPath();
  for (let i = 0; i < spikes * 2; i++) {
    const a = (i / (spikes * 2)) * TAU;
    const rad = i % 2 === 0 ? rOut : rIn;
    const px = Math.cos(a) * rad, py = Math.sin(a) * rad;
    if (i === 0) ctx.moveTo(px, py);
    else ctx.lineTo(px, py);
  }
  ctx.closePath();
  ctx.fillStyle = fill;
  ctx.fill();
  if (strokeW > 0) {
    ctx.lineWidth = strokeW;
    ctx.strokeStyle = stroke;
    ctx.lineJoin = 'round';
    ctx.stroke();
  }
  ctx.restore();
}

function drawSpeedLines(ctx, cx, cy, rMin, rMax, count, t, color, alpha = 0.5) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = hexToRgba(color, alpha);
  ctx.lineCap = 'round';
  const rng = createRng(409);
  for (let i = 0; i < count; i++) {
    const a = (i / count) * TAU + Math.sin(t * 2.2 + i) * 0.04;
    const jit = rng();
    const r0 = rMin + jit * 28;
    const r1 = rMax + Math.sin(t * 8 + i * 2.1) * 18;
    ctx.lineWidth = 2 + jit * 3.5;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
    ctx.lineTo(Math.cos(a) * r1, Math.sin(a) * r1);
    ctx.stroke();
  }
  ctx.restore();
}

function drawFourPointStar(ctx, x, y, r, color, rot = 0) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.fillStyle = color;
  ctx.beginPath();
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * TAU;
    const rad = i % 2 === 0 ? r : r * 0.28;
    if (i === 0) ctx.moveTo(Math.cos(a) * rad, Math.sin(a) * rad);
    else ctx.lineTo(Math.cos(a) * rad, Math.sin(a) * rad);
  }
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function drawStarBurst(ctx, cx, cy, dt, count = 18, colors = ['#FBBF24','#FFFFFF'], seed = 101) {
  if (dt <= 0 || dt > 0.95) return;
  const rng = createRng(seed);
  ctx.save();
  for (let i = 0; i < count; i++) {
    const a = rng() * TAU;
    const spd = 110 + rng() * 260;
    const life = 0.45 + rng() * 0.45;
    const p = dt / life;
    if (p >= 1) continue;
    const drag = 1 - Math.exp(-4.5 * dt);
    const px = cx + Math.cos(a) * spd * drag;
    const py = cy + Math.sin(a) * spd * drag + 85 * dt * dt;
    const sz = (7 + rng() * 11) * (1 - p * 0.78);
    ctx.globalAlpha = (1 - p * p) * 0.95;
    drawFourPointStar(ctx, px, py, sz, colors[i % colors.length], dt * (3 + rng() * 4));
  }
  ctx.restore();
}

function drawConfetti(ctx, cx, cy, dt, count = 20, colors = ['#FFE135','#FF2E5B','#22D3EE'], seed = 211) {
  if (dt <= 0 || dt > 1.2) return;
  const rng = createRng(seed);
  ctx.save();
  for (let i = 0; i < count; i++) {
    const a = -Math.PI + rng() * TAU;
    const spd = 130 + rng() * 250;
    const life = 0.7 + rng() * 0.5;
    const p = dt / life;
    if (p >= 1) continue;
    const drag = 1 - Math.exp(-3.4 * dt);
    const px = cx + Math.cos(a) * spd * drag;
    const py = cy + Math.sin(a) * spd * drag * 0.75 + 210 * dt * dt;
    ctx.save();
    ctx.translate(px, py);
    ctx.rotate(dt * (5 + rng() * 8) + rng() * TAU);
    ctx.globalAlpha = 1 - p * p;
    ctx.fillStyle = colors[i % colors.length];
    ctx.fillRect(-7, -4, 14, 8);
    ctx.restore();
  }
  ctx.restore();
}

function drawKinetic3DText(ctx, text, x, y, opts = {}) {
  const font = opts.font || '900 76px "WeibeiSC","PingFang SC",sans-serif';
  const fill = opts.fill || '#FFE135';
  const stroke = opts.stroke || '#261308';
  const extrude = opts.extrude || '#261308';
  const depth = opts.depth !== undefined ? opts.depth : 6;
  const strokeW = opts.strokeW !== undefined ? opts.strokeW : 11;
  const sheenT = opts.sheenT;

  ctx.save();
  ctx.font = font;
  ctx.textAlign = opts.align || 'center';
  ctx.textBaseline = opts.baseline || 'middle';
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';

  for (let d = depth; d >= 1; d--) {
    ctx.fillStyle = extrude;
    ctx.fillText(text, x + d * 1.4, y + d * 1.6);
  }
  if (strokeW > 0) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = strokeW;
    ctx.strokeText(text, x, y);
  }
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);

  if (sheenT !== undefined && sheenT >= 0 && sheenT <= 1) {
    const m = ctx.measureText(text);
    const sx = x - m.width * 0.6 + sheenT * m.width * 1.25;
    const grad = ctx.createLinearGradient(sx - 45, y - 35, sx + 45, y + 35);
    grad.addColorStop(0, 'rgba(255,255,255,0)');
    grad.addColorStop(0.5, 'rgba(255,255,255,0.72)');
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = grad;
    ctx.fillText(text, x, y);
  }
  const metrics = ctx.measureText(text);
  ctx.restore();
  return metrics;
}

function drawMeasuredTextWithBox(ctx, text, x, y, opts = {}) {
  ctx.save();
  ctx.font = opts.font || '700 32px "PingFang SC",sans-serif';
  ctx.textAlign = opts.align || 'left';
  ctx.textBaseline = opts.baseline || 'middle';
  const m = ctx.measureText(text);
  const w = m.width;
  const h = (opts.fontSize || 34) * 1.15;
  let x0 = x;
  if (ctx.textAlign === 'center') x0 = x - w / 2;
  else if (ctx.textAlign === 'right') x0 = x - w;
  const y0 = ctx.textBaseline === 'middle' ? y - h / 2 : y;
  if (opts.stroke && opts.strokeW) {
    ctx.lineJoin = 'round';
    ctx.strokeStyle = opts.stroke;
    ctx.lineWidth = opts.strokeW;
    ctx.strokeText(text, x, y);
  }
  ctx.fillStyle = opts.color || '#FFFFFF';
  ctx.fillText(text, x, y);
  ctx.restore();
  if (opts.checkLabel) {
    registerReadcheckBox(opts.checkLabel, x0, y0, x0 + w, y0 + h);
  }
  return { x0, y0, x1: x0 + w, y1: y0 + h, width: w, height: h };
}
`;
}
