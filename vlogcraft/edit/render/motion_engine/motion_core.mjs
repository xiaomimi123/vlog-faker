/**
 * VlogCraft Motion Engine v2 — Deterministic Math, Springs, Seeded Noise & Local Font Server.
 * Zero Math.random() / Date.now() — every frame render(t) is 100% pure & repeatable.
 */

import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

const FONT_CANDIDATES = {
  WeibeiSC: {
    fmt: 'opentype',
    mime: 'font/otf',
    known: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/c745f84f5eb15b1f594d3769dc86146fccee61ff.asset/AssetData/WeibeiSC-Bold.otf'],
    match: 'WeibeiSC-Bold.otf',
  },
  WawaSC: {
    fmt: 'opentype',
    mime: 'font/otf',
    known: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/37618f984b05fb22375ca0987912653aba363389.asset/AssetData/WawaSC-Regular.otf'],
    match: 'WawaSC-Regular.otf',
  },
  YuppySC: {
    fmt: 'opentype',
    mime: 'font/otf',
    known: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/b860c3b445cd974141686f9fcfee362886d80bd9.asset/AssetData/YuppySC-Regular.otf'],
    match: 'YuppySC-Regular.otf',
  },
  LingWaiSC: {
    fmt: 'opentype',
    mime: 'font/otf',
    known: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/78f88149335340bffebcfade41e6a326a865625c.asset/AssetData/LingWaiSC-Medium.otf'],
    match: 'LingWaiSC-Medium.otf',
  },
  LiSongPro: {
    fmt: 'truetype',
    mime: 'font/ttf',
    known: ['/System/Library/AssetsV2/com_apple_MobileAsset_Font8/6372627020b45393e500bb1661c460d4a93aff49.asset/AssetData/LiSongPro.ttf'],
    match: 'LiSongPro.ttf',
  },
  DINCond: {
    fmt: 'truetype',
    mime: 'font/ttf',
    known: ['/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf'],
    match: 'DIN Condensed Bold.ttf',
  },
  DINAlt: {
    fmt: 'truetype',
    mime: 'font/ttf',
    known: ['/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf'],
    match: 'DIN Alternate Bold.ttf',
  },
  CourierB: {
    fmt: 'truetype',
    mime: 'font/ttf',
    known: ['/System/Library/Fonts/Supplemental/Courier New Bold.ttf'],
    match: 'Courier New Bold.ttf',
  },
};

function scanMobileAssetFont(filename) {
  const root = '/System/Library/AssetsV2/com_apple_MobileAsset_Font8';
  if (!fs.existsSync(root)) return null;
  try {
    for (const entry of fs.readdirSync(root)) {
      const cand = path.join(root, entry, 'AssetData', filename);
      if (fs.existsSync(cand)) return cand;
    }
  } catch (_) {
    return null;
  }
  return null;
}

function resolveFontPath(spec) {
  for (const p of spec.known) {
    if (fs.existsSync(p)) return p;
  }
  if (spec.match) {
    const found = scanMobileAssetFont(spec.match);
    if (found) return found;
    const supp = path.join('/System/Library/Fonts/Supplemental', spec.match);
    if (fs.existsSync(supp)) return supp;
  }
  return null;
}

/**
 * Starts a loopback HTTP server serving local macOS font files with CORS and Connection: close.
 * Always call `close()` in a finally block so Keep-Alive sockets never hang Node exit.
 */
export function startFontServer() {
  const bufs = {};
  const loadedFamilies = [];
  for (const [name, spec] of Object.entries(FONT_CANDIDATES)) {
    const fpath = resolveFontPath(spec);
    if (!fpath) continue;
    try {
      bufs[name] = { buf: fs.readFileSync(fpath), mime: spec.mime, fmt: spec.fmt, path: fpath };
      loadedFamilies.push(name);
    } catch (_) {
      // skip unreadable font
    }
  }

  const server = http.createServer((req, res) => {
    const rawUrl = (req.url || '').split('?')[0];
    const key = rawUrl.replace(/^\/fonts\//, '');
    if (!key || !bufs[key]) {
      res.writeHead(404, { 'Connection': 'close' });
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
      const fontUrls = {};
      for (const [name, meta] of Object.entries(bufs)) {
        fontUrls[name] = { url: `http://127.0.0.1:${port}/fonts/${name}`, fmt: meta.fmt };
      }
      const close = () => new Promise((resClose) => {
        try { server.closeAllConnections?.(); } catch (_) {}
        server.close(() => resClose());
      });
      resolve({ server, fontUrls, loadedFamilies, close });
    });
  });
}

/**
 * Returns deterministic math/spring/noise/ReadCheck helper JS source to inline in Chrome pages.
 */
export function getMotionCoreBrowserCode() {
  return `
const TAU = Math.PI * 2;
const clamp = (v, min = 0, max = 1) => (v < min ? min : v > max ? max : v);
const lerp = (a, b, t) => a + (b - a) * t;
const invLerp = (a, b, v) => (Math.abs(b - a) < 1e-9 ? 0 : clamp((v - a) / (b - a), 0, 1));
const remap = (v, i0, i1, o0, o1, ease = null) => {
  let u = invLerp(i0, i1, v);
  if (ease) u = ease(u);
  return lerp(o0, o1, u);
};
const smoothstep = (e0, e1, x) => { const u = invLerp(e0, e1, x); return u * u * (3 - 2 * u); };

const Easing = {
  linear: (t) => clamp(t),
  easeOutQuad: (t) => { const x = clamp(t); return 1 - (1 - x) * (1 - x); },
  easeOutCubic: (t) => { const x = clamp(t); return 1 - Math.pow(1 - x, 3); },
  easeOutQuart: (t) => { const x = clamp(t); return 1 - Math.pow(1 - x, 4); },
  easeOutExpo: (t) => { const x = clamp(t); return x >= 1 ? 1 : 1 - Math.pow(2, -10 * x); },
  easeInCubic: (t) => Math.pow(clamp(t), 3),
  easeInOutCubic: (t) => { const x = clamp(t); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; },
  easeOutBack: (t, ov = 1.55) => { const x = clamp(t); const c3 = ov + 1; return 1 + c3 * Math.pow(x - 1, 3) + ov * Math.pow(x - 1, 2); },
};

function spring(dt, opts) {
  if (dt <= 0) return 0;
  const o = opts || {};
  const k = o.stiffness !== undefined ? o.stiffness : 250;
  const d = o.damping !== undefined ? o.damping : 16;
  const m = o.mass !== undefined ? o.mass : 1;
  const w0 = Math.sqrt(k / m);
  const zeta = d / (2 * Math.sqrt(k * m));
  if (zeta < 1) {
    const wd = w0 * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * w0 * dt) * (Math.cos(wd * dt) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * dt));
  }
  return 1 - Math.exp(-w0 * dt) * (1 + w0 * dt);
}

function squashStretch(dt, opts) {
  if (dt <= 0) return { sx: 0.72, sy: 1.38 };
  const o = opts || {};
  const amp = o.amp !== undefined ? o.amp : 0.22;
  const freq = o.freq !== undefined ? o.freq : 21;
  const decay = o.decay !== undefined ? o.decay : 7.8;
  const osc = Math.exp(-decay * dt) * Math.sin(freq * dt) * amp;
  const sx = Math.max(0.65, 1 + osc);
  return { sx, sy: 1 / sx };
}

function stagger(t, idx, step = 0.048, dur = 0.36) {
  return clamp((t - idx * step) / Math.max(0.01, dur), 0, 1);
}

function createRng(seed = 1337) {
  let a = (seed >>> 0) || 1;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hash2(ix, iy, seed = 17) {
  let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return (((h ^ (h >>> 16)) >>> 0) / 4294967296) * 2 - 1;
}

function noise2D(x, y, seed = 17) {
  const ix = Math.floor(x), iy = Math.floor(y);
  const fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const a = hash2(ix, iy, seed), b = hash2(ix + 1, iy, seed);
  const c = hash2(ix, iy + 1, seed), d = hash2(ix + 1, iy + 1, seed);
  return lerp(lerp(a, b, ux), lerp(c, d, ux), uy);
}

function hexToRgba(hex, alpha = 1) {
  const h = String(hex || '#FFFFFF').replace('#', '');
  const full = h.length === 3 ? h[0]+h[0]+h[1]+h[1]+h[2]+h[2] : h;
  const n = parseInt(full.slice(0, 6), 16);
  if (Number.isNaN(n)) return 'rgba(255,255,255,' + alpha + ')';
  return 'rgba(' + ((n >> 16) & 255) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + clamp(alpha) + ')';
}

function resetReadcheck() {
  window.__VLOG_READCHECK__ = [];
}

function registerReadcheckBox(label, x0, y0, x1, y1, bounds = { w: 1080, h: 1920 }) {
  if (!Array.isArray(window.__VLOG_READCHECK__)) window.__VLOG_READCHECK__ = [];
  window.__VLOG_READCHECK__.push({
    label: String(label || ''),
    x0: Math.round(x0), y0: Math.round(y0),
    x1: Math.round(x1), y1: Math.round(y1),
    clipped: x0 < -4 || y0 < -4 || x1 > bounds.w + 4 || y1 > bounds.h + 4,
  });
}
`;
}
