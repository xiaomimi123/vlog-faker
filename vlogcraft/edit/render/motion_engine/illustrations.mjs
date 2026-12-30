/**
 * VlogCraft Motion Engine v2 — 16 Procedural Animated Vector Illustrations.
 * Every icon draws deterministically as a pure function of (t, dur, palette).
 */

export const COFFEE_VLOG_ILLUSTRATIONS = [
  'pour_over_v60',
  'coffee_beans_trio',
  'espresso_crema',
  'freeze_dried_jar',
  'iced_americano',
  'citrus_berry',
  'nutty_chocolate',
  'blind_cup_mystery',
  'latte_art_heart',
  'coffee_grinder',
  'concert_glowstick',
  'vlog_day_clock',
  'store_awning',
  'unbox_gift',
  'shopping_bag',
  'mood_sun_cloud',
];

export const ILLUSTRATION_KINDS = [
  'coffee_steam',
  'food_sparkle',
  'money_pop',
  'car_ride',
  'shock_bolt',
  'question_pop',
  'laugh_burst',
  'fire_hype',
  'heart_bloom',
  'sweat_awkward',
  'idea_bulb',
  'location_radar',
  'camera_frame',
  'trophy_crown',
  'warning_tape',
  'thumbs_up',
  ...COFFEE_VLOG_ILLUSTRATIONS,
];

export const ILLUSTRATION_LABELS = {
  coffee_steam: '热气咖啡杯',
  food_sparkle: '美味冒烟碗',
  money_pop: '金币/省钱',
  car_ride: '出行座驾',
  shock_bolt: '震惊闪电',
  question_pop: '灵魂问号',
  laugh_burst: '爆笑喷射',
  fire_hype: '燃爆火焰',
  heart_bloom: '心动爆裂',
  sweat_awkward: '尴尬冒汗',
  idea_bulb: '灵感灯泡',
  location_radar: '打卡雷达标',
  camera_frame: '电影取景框',
  trophy_crown: '冠军皇冠',
  warning_tape: '避坑警示',
  thumbs_up: '真香点赞',
  // Coffee Review Pack (10)
  pour_over_v60: 'V60 手冲萃取',
  coffee_beans_trio: '深中浅烘焙豆',
  espresso_crema: '意式油脂萃取',
  freeze_dried_jar: '冻干咖啡瓶',
  iced_americano: '分层冰美式',
  citrus_berry: '柑橘莓果酸',
  nutty_chocolate: '坚果黑巧韵',
  blind_cup_mystery: '神秘盲测杯',
  latte_art_heart: '爱心拉花杯',
  coffee_grinder: '手摇磨豆机',
  // Daily Vlog Pack (6)
  concert_glowstick: '演唱会荧光棒',
  vlog_day_clock: '一日时间钟',
  store_awning: '探店小门头',
  unbox_gift: '惊喜拆箱礼',
  shopping_bag: '买单手提袋',
  mood_sun_cloud: '晴云好心情',
};

export function getIllustrationsBrowserCode() {
  return `
function drawIllustration(ctx, kind, cx, cy, size, t, dur, th) {
  const s = size / 100;
  const sp = spring(t, { stiffness: 270, damping: 14 });
  const drawP = Easing.easeOutCubic(clamp(t / 0.36));
  const ink = (th && (th.style === 'handdrawn' || th.style === 'variety')) ? '#1F160E' : '#FFFFFF';
  const accent = (th && th.accent) || '#F59E0B';
  const accent2 = (th && th.accent2) || '#F97316';
  const pop = (th && th.highlight) || '#FFE135';
  const danger = (th && th.danger) || '#EF4444';

  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(s * Math.max(0.01, sp), s * Math.max(0.01, sp));
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  switch (kind) {
    case 'coffee_steam': {
      // Saucer
      ctx.fillStyle = '#FFFFFF';
      ctx.strokeStyle = '#3B2314';
      ctx.lineWidth = 4;
      ctx.beginPath(); ctx.ellipse(0, 31, 34, 8, 0, 0, TAU); ctx.fill(); ctx.stroke();
      // Handle
      ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 9;
      ctx.beginPath(); ctx.arc(24, 9, 12, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
      ctx.strokeStyle = '#FFF7ED'; ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.arc(24, 9, 12, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
      // Cup body
      ctx.fillStyle = '#FFF7ED';
      ctx.strokeStyle = '#3B2314';
      ctx.lineWidth = 4.2;
      ctx.beginPath();
      ctx.moveTo(-26, -12);
      ctx.lineTo(26, -12);
      ctx.quadraticCurveTo(24, 28, 0, 30);
      ctx.quadraticCurveTo(-24, 28, -26, -12);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Coffee band
      ctx.fillStyle = '#92400E';
      ctx.fillRect(-20, 2, 40, 11);
      // Coffee top ellipse
      ctx.fillStyle = '#451A03';
      ctx.beginPath(); ctx.ellipse(0, -12, 26, 7, 0, 0, TAU); ctx.fill(); ctx.stroke();
      // Animated steam wisps
      for (let i = -1; i <= 1; i++) {
        const bx = i * 13;
        const ph = t * 4.5 + i * 1.4;
        ctx.strokeStyle = hexToRgba(accent, 0.85 * drawP);
        ctx.lineWidth = 3.8;
        ctx.beginPath();
        ctx.moveTo(bx, -21);
        ctx.bezierCurveTo(bx + Math.sin(ph) * 7, -31, bx - Math.sin(ph) * 7, -40, bx + Math.sin(ph + 1) * 5, -49);
        ctx.stroke();
      }
      // Bouncing mini bean
      const bY = -36 + Math.sin(t * 7) * 4;
      ctx.save(); ctx.translate(33, bY); ctx.rotate(0.5);
      ctx.fillStyle = '#78350F'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.ellipse(0, 0, 7, 5, 0, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-5, 0); ctx.quadraticCurveTo(0, 2, 5, 0); ctx.stroke();
      ctx.restore();
      break;
    }

    case 'food_sparkle': {
      // Chopsticks
      ctx.strokeStyle = '#78350F'; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.moveTo(10, -8); ctx.lineTo(40, -34); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(16, -2); ctx.lineTo(43, -24); ctx.stroke();
      // Noodle dome
      ctx.fillStyle = '#FDE68A'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.5;
      ctx.beginPath(); ctx.arc(0, 0, 28, Math.PI, 0); ctx.closePath(); ctx.fill(); ctx.stroke();
      // Bowl
      ctx.fillStyle = '#EF4444'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-36, -2); ctx.lineTo(36, -2);
      ctx.quadraticCurveTo(32, 34, 0, 34);
      ctx.quadraticCurveTo(-32, 34, -36, -2);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // White stripe
      ctx.strokeStyle = '#FEF3C7'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(-28, 12); ctx.lineTo(28, 12); ctx.stroke();
      // Base
      ctx.fillStyle = '#B91C1C';
      roundRectPath(ctx, -14, 32, 28, 8, 3); ctx.fill(); ctx.stroke();
      // Sparkles + aroma
      for (let i = 0; i < 3; i++) {
        const ax = -18 + i * 18;
        ctx.strokeStyle = hexToRgba(pop, 0.9); ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(ax, -22);
        ctx.quadraticCurveTo(ax + Math.sin(t * 6 + i) * 6, -32, ax, -42);
        ctx.stroke();
      }
      drawFourPointStar(ctx, -32, -26, 9 + Math.sin(t * 8) * 2.5, pop, t * 2);
      drawFourPointStar(ctx, 30, -40, 7 + Math.cos(t * 7) * 2, '#FFFFFF', -t * 2);
      break;
    }

    case 'money_pop': {
      // Back coin
      const bob1 = Math.sin(t * 5.2) * 5;
      ctx.save(); ctx.translate(-18, -10 + bob1); ctx.rotate(-0.18);
      ctx.fillStyle = '#F59E0B'; ctx.strokeStyle = '#78350F'; ctx.lineWidth = 3.5;
      ctx.beginPath(); ctx.arc(0, 0, 22, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#FEF08A'; ctx.font = '900 26px "DINCond",sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('¥', 0, 1);
      ctx.restore();
      // Front spinning coin
      const bob2 = Math.cos(t * 6.0) * 4;
      const spinX = 0.55 + 0.45 * Math.abs(Math.cos(t * 3.8));
      ctx.save(); ctx.translate(12, 10 + bob2); ctx.scale(spinX, 1);
      ctx.fillStyle = '#FBBF24'; ctx.strokeStyle = '#78350F'; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(0, 0, 28, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = '#FEF08A'; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(0, 0, 21, 0, TAU); ctx.stroke();
      ctx.fillStyle = '#78350F'; ctx.font = '900 32px "DINCond",sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('¥', 0, 2);
      ctx.restore();
      drawFourPointStar(ctx, 34, -26, 10 + Math.sin(t * 9) * 2.5, '#FEF08A', t * 3);
      drawFourPointStar(ctx, -36, 20, 7 + Math.cos(t * 8) * 2, '#FFFFFF', -t * 2);
      break;
    }

    case 'car_ride': {
      const bounce = Math.sin(t * 14) * 2;
      // Speed streaks
      for (let i = 0; i < 3; i++) {
        const sx = -44 - ((t * 90 + i * 28) % 24);
        const sy = -10 + i * 16;
        ctx.strokeStyle = hexToRgba(accent, 0.78); ctx.lineWidth = 3.5;
        ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(sx + 20, sy); ctx.stroke();
      }
      ctx.save(); ctx.translate(0, bounce);
      // Car body
      ctx.fillStyle = accent; ctx.strokeStyle = '#16161A'; ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.moveTo(-36, 14);
      ctx.lineTo(-34, -2);
      ctx.quadraticCurveTo(-18, -24, 2, -24);
      ctx.quadraticCurveTo(22, -24, 34, -2);
      ctx.lineTo(42, 4);
      ctx.lineTo(42, 16);
      ctx.lineTo(-36, 16);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Cabin window
      ctx.fillStyle = '#BAE6FD';
      ctx.beginPath();
      ctx.moveTo(-22, -2);
      ctx.quadraticCurveTo(-10, -17, 4, -17);
      ctx.quadraticCurveTo(17, -17, 25, -2);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Headlight
      ctx.fillStyle = '#FEF08A';
      ctx.beginPath(); ctx.arc(38, 6, 4.5, 0, TAU); ctx.fill();
      ctx.restore();
      // Wheels
      for (const wx of [-20, 22]) {
        ctx.save(); ctx.translate(wx, 20); ctx.rotate(t * 10);
        ctx.fillStyle = '#18181B'; ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.arc(0, 0, 11, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#E4E4E7';
        ctx.fillRect(-5, -2, 10, 4);
        ctx.restore();
      }
      break;
    }

    case 'shock_bolt': {
      const jitX = Math.sin(t * 48) * 2.5 * Math.max(0.25, 1 - t * 0.5);
      ctx.save(); ctx.translate(jitX, 0);
      // Radial shock ring
      ctx.strokeStyle = hexToRgba(pop, 0.72); ctx.lineWidth = 3.5;
      const rr = 34 + (t * 28) % 14;
      ctx.beginPath(); ctx.arc(0, 0, rr, 0, TAU); ctx.stroke();
      // Main lightning bolt
      ctx.fillStyle = '#FFE135'; ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 4.2;
      ctx.beginPath();
      ctx.moveTo(6, -42); ctx.lineTo(-22, 4); ctx.lineTo(-2, 4);
      ctx.lineTo(-10, 42); ctx.lineTo(24, -6); ctx.lineTo(4, -6);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Side mini bolt
      ctx.fillStyle = '#FF2E5B'; ctx.lineWidth = 2.8;
      ctx.beginPath();
      ctx.moveTo(30, -34); ctx.lineTo(18, -14); ctx.lineTo(27, -14);
      ctx.lineTo(22, 0); ctx.lineTo(38, -20); ctx.lineTo(28, -20);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.restore();
      break;
    }

    case 'question_pop': {
      // Dashed orbit ring
      ctx.save(); ctx.rotate(t * 0.7);
      ctx.strokeStyle = hexToRgba(accent, 0.6); ctx.lineWidth = 3;
      ctx.setLineDash([8, 8]);
      ctx.beginPath(); ctx.arc(0, 0, 36, 0, TAU); ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();
      const qs = [
        { x: -24, y: 8, sc: 0.66, rot: -0.28, c: '#38BDF8', off: 0.08 },
        { x: 24, y: 6, sc: 0.66, rot: 0.28, c: '#F97316', off: 0.14 },
        { x: 0, y: -2 + Math.sin(t * 6) * 4, sc: 1.05, rot: Math.sin(t * 5) * 0.08, c: '#FFE135', off: 0 },
      ];
      for (const q of qs) {
        const qp = spring(Math.max(0, t - q.off), { stiffness: 300, damping: 13 });
        ctx.save();
        ctx.translate(q.x, q.y); ctx.rotate(q.rot); ctx.scale(q.sc * qp, q.sc * qp);
        ctx.font = '900 58px "WeibeiSC","PingFang SC",sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 9; ctx.strokeText('?', 0, 0);
        ctx.fillStyle = q.c; ctx.fillText('?', 0, 0);
        ctx.restore();
      }
      break;
    }

    case 'laugh_burst': {
      // Speed rays behind
      drawSpeedLines(ctx, 0, 0, 34, 48, 12, t, pop, 0.8);
      // Face circle
      const j = Math.sin(t * 16) * 2.5;
      ctx.save(); ctx.translate(0, j);
      ctx.fillStyle = '#FFE135'; ctx.strokeStyle = '#261308'; ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.arc(0, 0, 32, 0, TAU); ctx.fill(); ctx.stroke();
      // Happy squint eyes
      ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.moveTo(-18, -8); ctx.lineTo(-9, -2); ctx.lineTo(-18, 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(18, -8); ctx.lineTo(9, -2); ctx.lineTo(18, 2); ctx.stroke();
      // Wide laugh mouth
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath(); ctx.arc(0, 6, 17, 0, Math.PI); ctx.closePath(); ctx.fill(); ctx.stroke();
      // Tears of joy
      ctx.fillStyle = '#38BDF8';
      ctx.beginPath(); ctx.ellipse(-28, 10, 7, 4.5, -0.5, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.ellipse(28, 10, 7, 4.5, 0.5, 0, TAU); ctx.fill();
      ctx.restore();
      break;
    }

    case 'fire_hype': {
      const flick = Math.sin(t * 15) * 4;
      // Outer flame
      ctx.fillStyle = '#EF4444'; ctx.strokeStyle = '#450A0A'; ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(0, -44 + flick);
      ctx.bezierCurveTo(30, -18, 38, 18, 16, 36);
      ctx.quadraticCurveTo(0, 44, -16, 36);
      ctx.bezierCurveTo(-38, 18, -28, -14, -10, -28);
      ctx.quadraticCurveTo(-2, -16, 0, -44 + flick);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Inner golden flame
      ctx.fillStyle = '#FBBF24';
      ctx.beginPath();
      ctx.moveTo(0, -18 - flick * 0.5);
      ctx.bezierCurveTo(18, 0, 20, 22, 0, 34);
      ctx.bezierCurveTo(-20, 22, -18, 0, 0, -18 - flick * 0.5);
      ctx.closePath(); ctx.fill();
      // Core
      ctx.fillStyle = '#FEF9C3';
      ctx.beginPath(); ctx.ellipse(0, 20, 9, 12, 0, 0, TAU); ctx.fill();
      // Rising embers
      for (let i = 0; i < 4; i++) {
        const u = ((t * 1.4 + i * 0.25) % 1);
        ctx.fillStyle = hexToRgba('#FEF08A', 1 - u);
        ctx.beginPath(); ctx.arc(Math.sin(i * 4 + t * 5) * 20, -10 - u * 42, 4 * (1 - u * 0.5), 0, TAU); ctx.fill();
      }
      break;
    }

    case 'heart_bloom': {
      const pulse = 1 + Math.sin(t * 7.5) * 0.10;
      ctx.save(); ctx.scale(pulse, pulse);
      ctx.fillStyle = '#FF2E5B'; ctx.strokeStyle = '#4C0519'; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, 30);
      ctx.bezierCurveTo(-38, 6, -42, -26, -18, -32);
      ctx.bezierCurveTo(-6, -35, 0, -22, 0, -16);
      ctx.bezierCurveTo(0, -22, 6, -35, 18, -32);
      ctx.bezierCurveTo(42, -26, 38, 6, 0, 30);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Specular gloss
      ctx.fillStyle = 'rgba(255,255,255,0.55)';
      ctx.beginPath(); ctx.ellipse(-15, -15, 7, 4, -0.6, 0, TAU); ctx.fill();
      ctx.restore();
      drawFourPointStar(ctx, 32, -28, 9 + Math.sin(t * 9) * 2.5, '#FEF08A', t * 2);
      drawFourPointStar(ctx, -34, -18, 7 + Math.cos(t * 8) * 2, '#FFFFFF', -t * 2);
      break;
    }

    case 'sweat_awkward': {
      // Storm cloud
      ctx.fillStyle = '#94A3B8'; ctx.strokeStyle = '#1E293B'; ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.arc(-16, -12, 18, Math.PI * 0.5, Math.PI * 1.5);
      ctx.arc(-2, -24, 18, Math.PI, TAU);
      ctx.arc(18, -14, 16, Math.PI * 1.2, Math.PI * 0.5);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Falling sweat drops
      for (let i = 0; i < 3; i++) {
        const u = ((t * 1.8 + i * 0.33) % 1);
        const dx = -16 + i * 16;
        const dy = 8 + u * 30;
        ctx.fillStyle = hexToRgba('#38BDF8', 1 - u * 0.55);
        ctx.strokeStyle = '#0369A1'; ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(dx, dy - 8);
        ctx.quadraticCurveTo(dx + 7, dy + 4, dx, dy + 8);
        ctx.quadraticCurveTo(dx - 7, dy + 4, dx, dy - 8);
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }
      break;
    }

    case 'idea_bulb': {
      const glow = 0.55 + 0.45 * Math.sin(t * 8);
      // Rays
      ctx.strokeStyle = hexToRgba('#FEF08A', glow * drawP); ctx.lineWidth = 4;
      for (let i = 0; i < 8; i++) {
        const a = -Math.PI * 1.25 + (i / 7) * Math.PI * 1.5;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * 30, -8 + Math.sin(a) * 30);
        ctx.lineTo(Math.cos(a) * (40 + glow * 4), -8 + Math.sin(a) * (40 + glow * 4));
        ctx.stroke();
      }
      // Glass bulb
      ctx.fillStyle = '#FEF08A'; ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, -8, 22, Math.PI * 0.78, Math.PI * 2.22);
      ctx.quadraticCurveTo(14, 14, 10, 22);
      ctx.lineTo(-10, 22);
      ctx.quadraticCurveTo(-14, 14, -17, 7);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Filament
      ctx.strokeStyle = '#D97706'; ctx.lineWidth = 2.8;
      ctx.beginPath(); ctx.moveTo(-6, 16); ctx.lineTo(-5, -2); ctx.lineTo(0, -8); ctx.lineTo(5, -2); ctx.lineTo(6, 16); ctx.stroke();
      // Screw base
      ctx.fillStyle = '#94A3B8'; ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 3.2;
      roundRectPath(ctx, -11, 22, 22, 16, 4); ctx.fill(); ctx.stroke();
      break;
    }

    case 'location_radar': {
      // Expanding radar rings at ground
      for (let i = 0; i < 2; i++) {
        const u = ((t * 1.05 + i * 0.5) % 1);
        ctx.strokeStyle = hexToRgba(accent2, (1 - u) * 0.85);
        ctx.lineWidth = 3.5;
        ctx.beginPath();
        ctx.ellipse(0, 30, 12 + u * 30, 5 + u * 11, 0, 0, TAU);
        ctx.stroke();
      }
      // Pin bounce
      const bounceY = -Math.abs(Math.sin(t * 5.2)) * 8;
      ctx.save(); ctx.translate(0, bounceY);
      ctx.fillStyle = danger; ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(0, 26);
      ctx.bezierCurveTo(-26, 2, -26, -34, 0, -34);
      ctx.bezierCurveTo(26, -34, 26, 2, 0, 26);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#FFFFFF';
      ctx.beginPath(); ctx.arc(0, -10, 9.5, 0, TAU); ctx.fill();
      ctx.restore();
      break;
    }

    case 'camera_frame': {
      ctx.strokeStyle = (th && th.style === 'handdrawn') ? '#1F160E' : '#F8FAFC'; ctx.lineWidth = 5;
      const b = 34, l = 14;
      // 4 corner brackets
      ctx.beginPath();
      ctx.moveTo(-b, -b + l); ctx.lineTo(-b, -b); ctx.lineTo(-b + l, -b);
      ctx.moveTo(b - l, -b); ctx.lineTo(b, -b); ctx.lineTo(b, -b + l);
      ctx.moveTo(-b, b - l); ctx.lineTo(-b, b); ctx.lineTo(-b + l, b);
      ctx.moveTo(b - l, b); ctx.lineTo(b, b); ctx.lineTo(b, b - l);
      ctx.stroke();
      // Center crosshair
      ctx.strokeStyle = hexToRgba(accent, 0.85); ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(-10, 0); ctx.lineTo(10, 0); ctx.moveTo(0, -10); ctx.lineTo(0, 10); ctx.stroke();
      // Blinking REC dot
      ctx.fillStyle = hexToRgba('#EF4444', 0.45 + 0.55 * Math.abs(Math.sin(t * 4.5)));
      ctx.beginPath(); ctx.arc(-18, -18, 7, 0, TAU); ctx.fill();
      break;
    }

    case 'trophy_crown': {
      const tilt = Math.sin(t * 4.2) * 0.06;
      ctx.save(); ctx.rotate(tilt);
      ctx.fillStyle = '#FBBF24'; ctx.strokeStyle = '#78350F'; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-34, 24);
      ctx.lineTo(-38, -14);
      ctx.lineTo(-16, 4);
      ctx.lineTo(0, -28);
      ctx.lineTo(16, 4);
      ctx.lineTo(38, -14);
      ctx.lineTo(34, 24);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Base band
      ctx.fillStyle = '#F59E0B';
      roundRectPath(ctx, -34, 14, 68, 12, 4); ctx.fill(); ctx.stroke();
      // Gems
      for (const gx of [-18, 0, 18]) {
        ctx.fillStyle = gx === 0 ? '#EF4444' : '#38BDF8';
        ctx.beginPath(); ctx.arc(gx, 20, 4.5, 0, TAU); ctx.fill();
      }
      ctx.restore();
      drawFourPointStar(ctx, -30, -34, 9 + Math.sin(t * 8) * 2, '#FEF08A', t * 2);
      drawFourPointStar(ctx, 32, -30, 8 + Math.cos(t * 7) * 2, '#FFFFFF', -t * 2);
      break;
    }

    case 'warning_tape': {
      const shake = Math.sin(t * 36) * 2.2 * Math.max(0.15, 1 - t * 0.8);
      ctx.save(); ctx.translate(shake, 0);
      ctx.fillStyle = '#FFE135'; ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(0, -34); ctx.lineTo(38, 30); ctx.lineTo(-38, 30);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#1F160E';
      roundRectPath(ctx, -5, -14, 10, 24, 5); ctx.fill();
      ctx.beginPath(); ctx.arc(0, 19, 5.5, 0, TAU); ctx.fill();
      ctx.restore();
      break;
    }

    case 'pour_over_v60': {
      // Glass server carafe
      ctx.fillStyle = 'rgba(224,242,254,0.34)'; ctx.strokeStyle = '#E2E8F0'; ctx.lineWidth = 3.2;
      ctx.beginPath();
      ctx.moveTo(-16, 4); ctx.lineTo(16, 4); ctx.lineTo(26, 36); ctx.quadraticCurveTo(0, 42, -26, 36);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Amber brewed coffee filling gently
      const fillH = 12 + Math.sin(t * 2.2) * 2.5 + 8 * drawP;
      ctx.fillStyle = '#92400E';
      ctx.beginPath();
      ctx.moveTo(-18 - fillH * 0.25, 36 - fillH);
      ctx.lineTo(18 + fillH * 0.25, 36 - fillH);
      ctx.lineTo(24, 35); ctx.quadraticCurveTo(0, 40, -24, 35);
      ctx.closePath(); ctx.fill();
      // Dark outline for carafe readability on both light & dark themes
      ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 3.4;
      ctx.beginPath();
      ctx.moveTo(-16, 4); ctx.lineTo(16, 4); ctx.lineTo(26, 36); ctx.quadraticCurveTo(0, 42, -26, 36);
      ctx.closePath(); ctx.stroke();
      // Carafe handle
      ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.arc(21, 20, 9, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
      // V60 ribbed cone dripper
      ctx.fillStyle = '#FFF7ED'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.6;
      ctx.beginPath();
      ctx.moveTo(-28, -22); ctx.lineTo(28, -22); ctx.lineTo(12, 4); ctx.lineTo(-12, 4);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // V60 base ring
      roundRectPath(ctx, -18, 2, 36, 6, 3); ctx.fillStyle = '#D97706'; ctx.fill(); ctx.stroke();
      // Rib lines
      ctx.strokeStyle = 'rgba(180,83,9,0.45)'; ctx.lineWidth = 2;
      for (const rx of [-12, 0, 12]) {
        ctx.beginPath(); ctx.moveTo(rx * 1.4, -20); ctx.lineTo(rx * 0.55, 1); ctx.stroke();
      }
      // Gooseneck spout pouring animated curved stream
      ctx.strokeStyle = '#334155'; ctx.lineWidth = 6.5;
      ctx.beginPath(); ctx.moveTo(-42, -40); ctx.quadraticCurveTo(-24, -44, -14, -30); ctx.stroke();
      ctx.strokeStyle = '#F59E0B'; ctx.lineWidth = 3.6;
      ctx.beginPath();
      ctx.moveTo(-14, -29);
      ctx.quadraticCurveTo(-4 + Math.sin(t * 9) * 2, -26, -1 + Math.sin(t * 11) * 1.5, -18);
      ctx.stroke();
      // Falling amber drops into server
      for (let i = 0; i < 2; i++) {
        const u = (t * 2.2 + i * 0.5) % 1;
        ctx.fillStyle = '#D97706';
        ctx.beginPath(); ctx.arc(0, 8 + u * 20, 3.2, 0, TAU); ctx.fill();
      }
      drawFourPointStar(ctx, 28, -32, 7 + Math.sin(t * 8) * 2, '#FEF08A', t * 2);
      break;
    }

    case 'coffee_beans_trio': {
      const beans = [
        { x: -24, y: 10, rot: -0.35, c: '#C68B59', seam: '#6B3E26', ph: 0 },
        { x: 24, y: 10, rot: 0.35, c: '#3B1F11', seam: '#A8744E', ph: 1.6 },
        { x: 0, y: -14, rot: 0.08, c: '#7F4F24', seam: '#2C160C', ph: 3.1 },
      ];
      for (const b of beans) {
        const bob = Math.sin(t * 4.5 + b.ph) * 4;
        ctx.save();
        ctx.translate(b.x, b.y + bob);
        ctx.rotate(b.rot + Math.sin(t * 3 + b.ph) * 0.06);
        ctx.fillStyle = b.c;
        ctx.strokeStyle = '#FFF7ED';
        ctx.lineWidth = 2.8;
        ctx.beginPath(); ctx.ellipse(0, 0, 15, 22, 0, 0, TAU); ctx.fill(); ctx.stroke();
        // Highlight sheen
        ctx.fillStyle = 'rgba(255,255,255,0.20)';
        ctx.beginPath(); ctx.ellipse(-5, -6, 4.5, 9, -0.2, 0, TAU); ctx.fill();
        // Center S-seam
        ctx.strokeStyle = b.seam; ctx.lineWidth = 3.2;
        ctx.beginPath();
        ctx.moveTo(-2, -18);
        ctx.bezierCurveTo(6, -6, -6, 6, 2, 18);
        ctx.stroke();
        ctx.restore();
      }
      drawFourPointStar(ctx, 28, -28, 8 + Math.sin(t * 7) * 2, '#FDE68A', t * 2);
      drawFourPointStar(ctx, -30, -20, 6 + Math.cos(t * 8) * 1.5, '#FFFFFF', -t * 2);
      break;
    }

    case 'espresso_crema': {
      // Portafilter head
      ctx.fillStyle = '#475569'; ctx.strokeStyle = '#0F172A'; ctx.lineWidth = 3.5;
      roundRectPath(ctx, -28, -36, 56, 14, 5); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#78350F';
      roundRectPath(ctx, 24, -33, 22, 8, 4); ctx.fill(); ctx.stroke();
      // Double spout
      ctx.fillStyle = '#94A3B8';
      ctx.fillRect(-14, -22, 8, 9);
      ctx.fillRect(6, -22, 8, 9);
      // Golden tiger-striped extraction ribbons
      for (const sx of [-10, 10]) {
        const wv = Math.sin(t * 14 + sx) * 1.4;
        ctx.strokeStyle = '#D97706'; ctx.lineWidth = 4.2;
        ctx.beginPath();
        ctx.moveTo(sx, -13);
        ctx.quadraticCurveTo(sx + wv, -2, sx * 0.65, 10);
        ctx.stroke();
        ctx.strokeStyle = '#FEF3C7'; ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(sx, -13); ctx.lineTo(sx * 0.72, 6); ctx.stroke();
      }
      // Demitasse cup
      ctx.fillStyle = '#FFFBEB'; ctx.strokeStyle = '#261308'; ctx.lineWidth = 3.6;
      ctx.beginPath();
      ctx.moveTo(-24, 8); ctx.lineTo(24, 8); ctx.quadraticCurveTo(22, 34, 0, 34); ctx.quadraticCurveTo(-22, 34, -24, 8);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Handle
      ctx.strokeStyle = '#261308'; ctx.lineWidth = 6.5;
      ctx.beginPath(); ctx.arc(22, 20, 8, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
      ctx.strokeStyle = '#FFFBEB'; ctx.lineWidth = 3.2;
      ctx.beginPath(); ctx.arc(22, 20, 8, -Math.PI * 0.45, Math.PI * 0.45); ctx.stroke();
      // Shimmering crema layer
      ctx.fillStyle = '#B45309';
      ctx.beginPath(); ctx.ellipse(0, 9, 22, 6, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = '#F59E0B';
      ctx.beginPath(); ctx.ellipse(-4 + Math.sin(t * 5) * 2, 9, 10, 3, 0, 0, TAU); ctx.fill();
      break;
    }

    case 'freeze_dried_jar': {
      // Tilted jar body
      ctx.save();
      ctx.rotate(Math.sin(t * 3.5) * 0.05);
      // Glass body
      ctx.fillStyle = 'rgba(255,247,237,0.92)'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.8;
      roundRectPath(ctx, -20, -10, 40, 46, 8); ctx.fill(); ctx.stroke();
      // Dark coffee crystal fill
      ctx.fillStyle = '#451A03';
      roundRectPath(ctx, -16, 4, 32, 28, 5); ctx.fill();
      // Label band
      ctx.fillStyle = '#F59E0B';
      ctx.fillRect(-18, 12, 36, 13);
      ctx.fillStyle = '#FFFFFF'; ctx.font = '900 9px "CourierB",monospace';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('FREEZE', 0, 19);
      // Popped lid floating above
      const lidY = -28 - Math.abs(Math.sin(t * 5)) * 8;
      ctx.save(); ctx.translate(6, lidY); ctx.rotate(0.24);
      ctx.fillStyle = '#DC2626'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.2;
      roundRectPath(ctx, -21, -7, 42, 13, 4); ctx.fill(); ctx.stroke();
      ctx.restore();
      ctx.restore();
      // Floating crystal granules
      const cr = [[-28, -26], [-10, -34], [26, -16]];
      cr.forEach(([bx, by], i) => {
        const u = (t * 2 + i * 0.35) % 1;
        ctx.save();
        ctx.translate(bx, by - u * 10);
        ctx.rotate(t * 3 + i);
        ctx.fillStyle = i === 1 ? '#FDE68A' : '#92400E';
        ctx.strokeStyle = '#FFF7ED'; ctx.lineWidth = 1.6;
        ctx.fillRect(-5, -5, 10, 10); ctx.strokeRect(-5, -5, 10, 10);
        ctx.restore();
      });
      break;
    }

    case 'iced_americano': {
      // Straw
      ctx.strokeStyle = '#F97316'; ctx.lineWidth = 6.5;
      ctx.beginPath(); ctx.moveTo(6, -18); ctx.lineTo(18, -44); ctx.stroke();
      // Glass silhouette
      ctx.fillStyle = 'rgba(224,242,254,0.35)';
      ctx.beginPath();
      ctx.moveTo(-24, -22); ctx.lineTo(24, -22); ctx.lineTo(18, 36); ctx.lineTo(-18, 36);
      ctx.closePath(); ctx.fill();
      // Amber-to-espresso layered gradient inside glass
      const gr = ctx.createLinearGradient(0, -14, 0, 34);
      gr.addColorStop(0, '#271206');
      gr.addColorStop(0.45, '#78350F');
      gr.addColorStop(1, '#F59E0B');
      ctx.fillStyle = gr;
      ctx.beginPath();
      ctx.moveTo(-21, -12); ctx.lineTo(21, -12); ctx.lineTo(16, 34); ctx.lineTo(-16, 34);
      ctx.closePath(); ctx.fill();
      // Bobbing ice cubes
      const cubes = [[-9, -6, 0.25, 0], [8, -2, -0.2, 2.1], [0, 8, 0.12, 4.0]];
      for (const [ix, iy, ir, ph] of cubes) {
        ctx.save();
        ctx.translate(ix, iy + Math.sin(t * 4 + ph) * 2.5);
        ctx.rotate(ir);
        ctx.fillStyle = 'rgba(255,255,255,0.68)';
        ctx.strokeStyle = 'rgba(186,230,253,0.95)'; ctx.lineWidth = 2;
        roundRectPath(ctx, -7, -7, 14, 14, 3); ctx.fill(); ctx.stroke();
        ctx.restore();
      }
      // Crisp outer glass stroke
      ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(-24, -22); ctx.lineTo(24, -22); ctx.lineTo(18, 36); ctx.lineTo(-18, 36);
      ctx.closePath(); ctx.stroke();
      // Condensation dots
      ctx.fillStyle = '#BAE6FD';
      ctx.beginPath(); ctx.arc(-28, 8, 3.2, 0, TAU); ctx.arc(28, -4, 2.6, 0, TAU); ctx.fill();
      drawFourPointStar(ctx, -28, -24, 8 + Math.sin(t * 8) * 2, '#7DD3FC', t * 2);
      break;
    }

    case 'citrus_berry': {
      // Citrus wheel
      ctx.save();
      ctx.translate(-10, -4);
      ctx.rotate(t * 0.45);
      ctx.fillStyle = '#F97316'; ctx.strokeStyle = '#FFF7ED'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, 26, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#FEF3C7';
      ctx.beginPath(); ctx.arc(0, 0, 21, 0, TAU); ctx.fill();
      ctx.fillStyle = '#FB923C';
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * TAU;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.arc(0, 0, 18, a + 0.14, a + TAU / 6 - 0.14);
        ctx.closePath(); ctx.fill();
      }
      ctx.restore();
      // Leaf accent
      ctx.fillStyle = '#22C55E'; ctx.strokeStyle = '#14532D'; ctx.lineWidth = 2.4;
      ctx.beginPath();
      ctx.moveTo(-24, -28); ctx.quadraticCurveTo(-8, -44, 6, -28); ctx.quadraticCurveTo(-8, -18, -24, -28);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Glossy blueberries
      for (const [bx, by, br, ph] of [[22, 18, 13, 0], [34, 2, 10, 1.8]]) {
        ctx.save();
        ctx.translate(bx, by + Math.sin(t * 5 + ph) * 2.5);
        ctx.fillStyle = '#4F46E5'; ctx.strokeStyle = '#E0E7FF'; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.arc(0, 0, br, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.fillStyle = 'rgba(255,255,255,0.55)';
        ctx.beginPath(); ctx.arc(-br * 0.3, -br * 0.3, br * 0.25, 0, TAU); ctx.fill();
        ctx.restore();
      }
      drawFourPointStar(ctx, 26, -26, 9 + Math.sin(t * 9) * 2, '#FEF08A', t * 2);
      break;
    }

    case 'nutty_chocolate': {
      // Dark chocolate bar square
      ctx.save();
      ctx.translate(-12, -8); ctx.rotate(-0.18);
      ctx.fillStyle = '#451A03'; ctx.strokeStyle = '#FDE68A'; ctx.lineWidth = 3;
      roundRectPath(ctx, -24, -20, 48, 40, 6); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#78350F';
      roundRectPath(ctx, -18, -14, 15, 11, 2); ctx.fill();
      roundRectPath(ctx, 3, -14, 15, 11, 2); ctx.fill();
      roundRectPath(ctx, -18, 3, 15, 11, 2); ctx.fill();
      roundRectPath(ctx, 3, 3, 15, 11, 2); ctx.fill();
      ctx.restore();
      // Roasted hazelnut bouncing on front-right
      const hy = 16 + Math.sin(t * 5.2) * 3;
      ctx.save();
      ctx.translate(22, hy); ctx.rotate(0.2);
      ctx.fillStyle = '#B45309'; ctx.strokeStyle = '#3B1F11'; ctx.lineWidth = 3.2;
      ctx.beginPath();
      ctx.moveTo(0, -18);
      ctx.bezierCurveTo(18, -12, 20, 14, 0, 18);
      ctx.bezierCurveTo(-20, 14, -18, -12, 0, -18);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Cap
      ctx.fillStyle = '#FDE68A';
      ctx.beginPath(); ctx.ellipse(0, -12, 13, 6, 0, Math.PI, TAU); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.restore();
      drawFourPointStar(ctx, 28, -26, 8 + Math.sin(t * 8) * 2, '#FBBF24', t * 2);
      break;
    }

    case 'blind_cup_mystery': {
      // Dashed orbit ring
      ctx.save(); ctx.rotate(t * 0.65);
      ctx.strokeStyle = hexToRgba(pop, 0.72); ctx.lineWidth = 3;
      ctx.setLineDash([8, 8]);
      ctx.beginPath(); ctx.arc(0, 0, 42, 0, TAU); ctx.stroke();
      ctx.setLineDash([]); ctx.restore();
      // Takeaway cup body
      const wig = Math.sin(t * 6) * 0.06;
      ctx.save(); ctx.rotate(wig);
      ctx.fillStyle = '#FFF7ED'; ctx.strokeStyle = '#261308'; ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.moveTo(-24, -18); ctx.lineTo(24, -18); ctx.lineTo(17, 34); ctx.lineTo(-17, 34);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Kraft sleeve band
      ctx.fillStyle = '#D97706';
      ctx.beginPath();
      ctx.moveTo(-22, -4); ctx.lineTo(22, -4); ctx.lineTo(19, 20); ctx.lineTo(-19, 20);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Dome lid
      ctx.fillStyle = '#18181B';
      roundRectPath(ctx, -28, -27, 56, 11, 5); ctx.fill(); ctx.stroke();
      roundRectPath(ctx, -20, -34, 40, 9, 4); ctx.fill(); ctx.stroke();
      // Mystery ?
      ctx.fillStyle = '#FEF08A'; ctx.strokeStyle = '#261308'; ctx.lineWidth = 4;
      ctx.font = '900 32px "WeibeiSC",sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.strokeText('?', 0, 9); ctx.fillText('?', 0, 9);
      ctx.restore();
      break;
    }

    case 'latte_art_heart': {
      // Handle
      ctx.strokeStyle = '#FFF7ED'; ctx.lineWidth = 9;
      ctx.beginPath(); ctx.arc(32, 0, 10, -Math.PI * 0.5, Math.PI * 0.5); ctx.stroke();
      // Cup rim top-down
      ctx.fillStyle = '#FFFBEB'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.8;
      ctx.beginPath(); ctx.arc(0, 0, 34, 0, TAU); ctx.fill(); ctx.stroke();
      // Espresso crema disc
      ctx.fillStyle = '#9A5B2F';
      ctx.beginPath(); ctx.arc(0, 0, 27, 0, TAU); ctx.fill();
      // Animated milk-foam heart/rosetta pour
      const hSc = (0.85 + 0.15 * Math.sin(t * 5)) * Math.max(0.2, drawP);
      ctx.save(); ctx.scale(hSc, hSc);
      ctx.fillStyle = '#FFFBEB';
      ctx.beginPath();
      ctx.moveTo(0, 18);
      ctx.bezierCurveTo(-24, 4, -24, -17, -10, -17);
      ctx.bezierCurveTo(-3, -17, 0, -9, 0, -7);
      ctx.bezierCurveTo(0, -9, 3, -17, 10, -17);
      ctx.bezierCurveTo(24, -17, 24, 4, 0, 18);
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#9A5B2F';
      ctx.beginPath(); ctx.arc(0, -7, 4.5, 0, TAU); ctx.fill();
      ctx.fillStyle = '#FFFBEB';
      ctx.beginPath(); ctx.arc(0, -8, 2.4, 0, TAU); ctx.fill();
      ctx.restore();
      drawFourPointStar(ctx, -30, -28, 7 + Math.sin(t * 8) * 2, '#FEF08A', t * 2);
      break;
    }

    case 'coffee_grinder': {
      // Wooden box hopper base
      ctx.fillStyle = '#92400E'; ctx.strokeStyle = '#FFF7ED'; ctx.lineWidth = 3;
      roundRectPath(ctx, -20, 6, 40, 28, 6); ctx.fill(); ctx.stroke();
      // Drawer knob
      ctx.fillStyle = '#FBBF24';
      ctx.beginPath(); ctx.arc(0, 21, 5.5, 0, TAU); ctx.fill();
      // Funnel bowl
      ctx.fillStyle = '#64748B'; ctx.strokeStyle = '#0F172A'; ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(-24, -12); ctx.lineTo(24, -12); ctx.lineTo(14, 6); ctx.lineTo(-14, 6);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Revolving crank arm
      const knobX = Math.cos(t * 5.2) * 26;
      const knobY = -28 + Math.sin(t * 5.2) * 5;
      ctx.strokeStyle = '#CBD5E1'; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.moveTo(0, -12); ctx.lineTo(0, -28); ctx.lineTo(knobX, knobY); ctx.stroke();
      ctx.fillStyle = '#78350F'; ctx.strokeStyle = '#FFF7ED'; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.arc(knobX, knobY, 7, 0, TAU); ctx.fill(); ctx.stroke();
      // Falling coffee ground specks
      for (let i = 0; i < 4; i++) {
        const u = (t * 2.2 + i * 0.25) % 1;
        ctx.fillStyle = hexToRgba('#451A03', 1 - u);
        ctx.beginPath(); ctx.arc(-6 + i * 4, 34 + u * 12, 2.5, 0, TAU); ctx.fill();
      }
      break;
    }

    case 'concert_glowstick': {
      // Stage glow halo
      ctx.fillStyle = 'rgba(236,72,153,0.22)';
      ctx.beginPath(); ctx.arc(0, -4, 38 + Math.sin(t * 8) * 4, 0, TAU); ctx.fill();
      const sway = Math.sin(t * 6.5) * 0.14;
      // Left pink glowstick
      ctx.save(); ctx.translate(-12, 24); ctx.rotate(-0.45 + sway);
      ctx.fillStyle = '#18181B'; roundRectPath(ctx, -6, -12, 12, 22, 4); ctx.fill();
      ctx.fillStyle = '#FF2E5B'; ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.5;
      roundRectPath(ctx, -7, -56, 14, 46, 7); ctx.fill(); ctx.stroke();
      ctx.restore();
      // Right cyan glowstick
      ctx.save(); ctx.translate(12, 24); ctx.rotate(0.45 - sway);
      ctx.fillStyle = '#18181B'; roundRectPath(ctx, -6, -12, 12, 22, 4); ctx.fill();
      ctx.fillStyle = '#22D3EE'; ctx.strokeStyle = '#FFFFFF'; ctx.lineWidth = 2.5;
      roundRectPath(ctx, -7, -56, 14, 46, 7); ctx.fill(); ctx.stroke();
      ctx.restore();
      // Music note floating
      ctx.save(); ctx.translate(0, -32 + Math.sin(t * 7) * 5);
      ctx.fillStyle = '#FEF08A'; ctx.font = '900 28px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('♪', 0, 0);
      ctx.restore();
      drawFourPointStar(ctx, -32, -26, 8 + Math.sin(t * 9) * 2, '#FEF08A', t * 2);
      drawFourPointStar(ctx, 32, -20, 7 + Math.cos(t * 8) * 2, '#F472B6', -t * 2);
      break;
    }

    case 'vlog_day_clock': {
      // Dial circle
      ctx.fillStyle = '#FFFBEB'; ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 4.2;
      ctx.beginPath(); ctx.arc(0, 2, 32, 0, TAU); ctx.fill(); ctx.stroke();
      // Warm sunrise arc
      ctx.strokeStyle = '#F59E0B'; ctx.lineWidth = 6;
      ctx.beginPath(); ctx.arc(0, 2, 25, -Math.PI * 0.5, -Math.PI * 0.5 + TAU * 0.35); ctx.stroke();
      // Tick marks
      ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 2.6;
      for (let i = 0; i < 4; i++) {
        const a = i * Math.PI * 0.5;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * 21, 2 + Math.sin(a) * 21);
        ctx.lineTo(Math.cos(a) * 27, 2 + Math.sin(a) * 27);
        ctx.stroke();
      }
      // Animated hands
      const minA = -Math.PI * 0.5 + t * 2.2;
      ctx.strokeStyle = '#DC2626'; ctx.lineWidth = 3.8;
      ctx.beginPath(); ctx.moveTo(0, 2); ctx.lineTo(Math.cos(minA) * 18, 2 + Math.sin(minA) * 18); ctx.stroke();
      ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.moveTo(0, 2); ctx.lineTo(10, -6); ctx.stroke();
      ctx.fillStyle = '#F59E0B';
      ctx.beginPath(); ctx.arc(0, 2, 4.5, 0, TAU); ctx.fill();
      // Top bell ring
      ctx.strokeStyle = '#F59E0B'; ctx.lineWidth = 3.5;
      ctx.beginPath(); ctx.arc(0, -34, 6, Math.PI, TAU); ctx.stroke();
      break;
    }

    case 'store_awning': {
      // Shop wall
      ctx.fillStyle = '#FEF3C7'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.6;
      roundRectPath(ctx, -32, -8, 64, 42, 4); ctx.fill(); ctx.stroke();
      // Warm window + door
      ctx.fillStyle = '#38BDF8';
      roundRectPath(ctx, -24, 4, 22, 18, 3); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#92400E';
      roundRectPath(ctx, 6, 4, 18, 30, 3); ctx.fill(); ctx.stroke();
      // Striped awning
      const stripes = 5, aw = 72 / stripes;
      for (let i = 0; i < stripes; i++) {
        ctx.fillStyle = i % 2 === 0 ? '#EF4444' : '#FFFFFF';
        ctx.beginPath();
        const x0 = -36 + i * aw;
        ctx.moveTo(x0, -24); ctx.lineTo(x0 + aw, -24);
        ctx.lineTo(x0 + aw, -8);
        ctx.arc(x0 + aw / 2, -8, aw / 2, 0, Math.PI);
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }
      // Swinging OPEN badge
      const sw = Math.sin(t * 4.5) * 0.14;
      ctx.save(); ctx.translate(-13, 14); ctx.rotate(sw);
      ctx.fillStyle = '#18181B';
      roundRectPath(ctx, -10, -5, 20, 10, 2); ctx.fill();
      ctx.fillStyle = '#FDE047'; ctx.font = '800 6px "CourierB",monospace';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('OPEN', 0, 0.5);
      ctx.restore();
      drawFourPointStar(ctx, 32, -32, 8 + Math.sin(t * 8) * 2, '#FEF08A', t * 2);
      break;
    }

    case 'unbox_gift': {
      // Box base
      ctx.fillStyle = '#F59E0B'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.8;
      roundRectPath(ctx, -28, -4, 56, 38, 5); ctx.fill(); ctx.stroke();
      // Ribbon vertical
      ctx.fillStyle = '#EF4444';
      ctx.fillRect(-6, -4, 12, 38);
      // Spring-popped lid
      const lidOff = 12 + Math.abs(Math.sin(t * 4.8)) * 10;
      ctx.save();
      ctx.translate(-2, -10 - lidOff * 0.5);
      ctx.rotate(-0.24 - Math.sin(t * 4.8) * 0.08);
      ctx.fillStyle = '#FBBF24'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.6;
      roundRectPath(ctx, -32, -8, 64, 14, 4); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#EF4444';
      ctx.fillRect(-6, -8, 12, 14);
      // Bow loops
      ctx.beginPath(); ctx.ellipse(-10, -14, 9, 5, -0.4, 0, TAU); ctx.ellipse(10, -14, 9, 5, 0.4, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.restore();
      // Stars popping out
      drawFourPointStar(ctx, 18, -28 - (t * 10) % 10, 9, '#FEF08A', t * 3);
      drawFourPointStar(ctx, -16, -34, 7, '#38BDF8', -t * 2);
      break;
    }

    case 'shopping_bag': {
      const sway = Math.sin(t * 3.8) * 0.06;
      ctx.save(); ctx.rotate(sway);
      // Handle arc
      ctx.strokeStyle = '#78350F'; ctx.lineWidth = 4.5;
      ctx.beginPath(); ctx.arc(0, -14, 13, Math.PI, TAU); ctx.stroke();
      // Bag body
      ctx.fillStyle = '#FDE68A'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.moveTo(-24, -14); ctx.lineTo(24, -14); ctx.lineTo(29, 32); ctx.lineTo(-29, 32);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Accent logo dot
      ctx.fillStyle = '#EF4444';
      ctx.beginPath(); ctx.arc(0, 8, 9, 0, TAU); ctx.fill();
      ctx.fillStyle = '#FFFBEB'; ctx.font = '900 11px "DINCond",sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('GO', 0, 8.5);
      // Hanging tag
      ctx.save(); ctx.translate(22, -4); ctx.rotate(0.35 + sway * 2);
      ctx.fillStyle = '#FFFFFF'; ctx.strokeStyle = '#3B2314'; ctx.lineWidth = 2.4;
      roundRectPath(ctx, -4, 0, 14, 20, 3); ctx.fill(); ctx.stroke();
      ctx.restore();
      ctx.restore();
      drawFourPointStar(ctx, -30, -24, 7 + Math.sin(t * 7) * 2, '#FEF08A', t * 2);
      break;
    }

    case 'mood_sun_cloud': {
      // Rotating sun behind cloud
      ctx.save(); ctx.translate(12, -12);
      ctx.save(); ctx.rotate(t * 0.9);
      ctx.strokeStyle = '#FBBF24'; ctx.lineWidth = 4.2;
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * TAU;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * 21, Math.sin(a) * 21);
        ctx.lineTo(Math.cos(a) * 29, Math.sin(a) * 29);
        ctx.stroke();
      }
      ctx.restore();
      ctx.fillStyle = '#FDE047'; ctx.strokeStyle = '#B45309'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, 17, 0, TAU); ctx.fill(); ctx.stroke();
      ctx.restore();
      // Fluffy cloud bouncing gently
      const cyOff = Math.sin(t * 3.5) * 3;
      ctx.save(); ctx.translate(-6, 12 + cyOff);
      ctx.fillStyle = '#FFFFFF'; ctx.strokeStyle = '#475569'; ctx.lineWidth = 3.4;
      ctx.beginPath();
      ctx.arc(-18, 6, 14, Math.PI * 0.5, Math.PI * 1.5);
      ctx.arc(-2, -6, 17, Math.PI, TAU);
      ctx.arc(18, 4, 15, Math.PI * 1.25, Math.PI * 0.5);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      // Happy tiny smile
      ctx.fillStyle = '#334155';
      ctx.beginPath(); ctx.arc(-6, 4, 2.2, 0, TAU); ctx.arc(6, 4, 2.2, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#334155'; ctx.lineWidth = 2.4;
      ctx.beginPath(); ctx.arc(0, 6, 5, 0.2, Math.PI - 0.2); ctx.stroke();
      ctx.restore();
      break;
    }

    case 'thumbs_up':
    default: {
      drawSpeedLines(ctx, 0, -4, 34, 46, 10, t, accent, 0.72);
      // Cuff
      ctx.fillStyle = '#2563EB'; ctx.strokeStyle = '#1E1B4B'; ctx.lineWidth = 3.8;
      roundRectPath(ctx, -38, 2, 18, 30, 4); ctx.fill(); ctx.stroke();
      // Fist + thumb
      ctx.fillStyle = '#FDE047'; ctx.strokeStyle = '#1F160E'; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(-20, 4);
      ctx.quadraticCurveTo(-8, -6, -4, -26);
      ctx.quadraticCurveTo(0, -38, 10, -32);
      ctx.quadraticCurveTo(14, -24, 8, -8);
      ctx.lineTo(28, -8);
      ctx.quadraticCurveTo(36, -8, 36, 2);
      ctx.quadraticCurveTo(36, 26, 22, 30);
      ctx.lineTo(-20, 30);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      break;
    }
  }

  ctx.restore();
}
`;
}
