// Canvas painting of the field. Illustrative only: nothing here feeds the scores.
import type { CropId } from '../data';

export interface Side { crop: CropId | null; progress: number }
export interface Scene { left: Side; right: Side; split: number; rain: number; wetness: number; time: number }
type G = CanvasRenderingContext2D;

/** Repeatable pseudo-random number, so plants keep their place between frames. */
const rnd = (n: number) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const mix = (a: number[], b: number[], k: number) => `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join()})`;
const down = (g: G, y0: number, y1: number, ...c: string[]) => { const f = g.createLinearGradient(0, y0, 0, y1); c.forEach((v, i) => f.addColorStop(i / (c.length - 1), v)); return f; };
const oval = (g: G, x: number, y: number, rx: number, ry: number, fill: string) => { g.fillStyle = fill; g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, 7); g.fill(); };

function sky(g: G, w: number, hy: number, wet: number, time: number) {
  g.fillStyle = down(g, 0, hy, mix([74, 158, 196], [72, 98, 118], wet), mix([158, 212, 211], [132, 158, 168], wet), mix([255, 226, 178], [205, 214, 205], wet));
  g.fillRect(0, 0, w, hy + 2);
  const sx = w * 0.63, sy = hy * 0.5, r = hy * 1.1;
  const f = g.createRadialGradient(sx, sy, 0, sx, sy, r);
  f.addColorStop(0, `rgba(255,240,190,${0.95 - wet * 0.75})`); f.addColorStop(0.13, `rgba(255,228,150,${0.7 - wet * 0.6})`); f.addColorStop(1, 'rgba(255,215,140,0)');
  g.fillStyle = f; g.fillRect(0, 0, w, hy);
  oval(g, sx, sy, hy * 0.105, hy * 0.105, `rgba(255,246,212,${1 - wet * 0.85})`);
  for (let i = 0; i < 5; i++) {
    const x = ((rnd(i) * (w + 360) + time * (5 + i * 1.6)) % (w + 360)) - 180, y = hy * (0.16 + 0.48 * rnd(i + 9)), s = hy * (0.07 + 0.06 * rnd(i + 5));
    for (let k = 0; k < 9; k++) {
      const px = x + (k - 4) * s * 0.72, py = y + Math.sin(k * 1.9 + i) * s * 0.3 - (4 - Math.abs(k - 4)) * s * 0.16, pr = s * (1.15 + rnd(i * 9 + k) * 0.5);
      const c = g.createRadialGradient(px, py - pr * 0.25, 0, px, py, pr);
      const tone = mix([255, 250, 238], [176, 190, 197], wet).slice(4, -1), a = 0.28 + wet * 0.3;
      c.addColorStop(0, `rgba(${tone},${a})`); c.addColorStop(0.6, `rgba(${tone},${a * 0.6})`); c.addColorStop(1, `rgba(${tone},0)`);
      g.fillStyle = c; g.fillRect(px - pr, py - pr, pr * 2, pr * 2);
    }
  }
}

function palm(g: G, x: number, y: number, h: number, time: number, k: number) {
  const lean = h * 0.13 * (k % 2 ? 1 : -1), sway = Math.sin(time * 0.9 + k) * h * 0.015, tx = x + lean + sway, ty = y - h;
  g.lineCap = 'round'; g.strokeStyle = '#5a4a38'; g.lineWidth = h * 0.045;
  g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + lean * 0.2, y - h * 0.6, tx, ty); g.stroke();
  for (let i = 0; i < 9; i++) {
    const a = Math.PI * (1.02 + i * 0.12), l = h * 0.36, ex = tx + Math.cos(a) * l + sway, ey = ty + Math.sin(a) * l * 0.42 + l * (0.1 + Math.abs(i - 4) * 0.12);
    g.strokeStyle = i % 2 ? '#2f6b46' : '#4a8b54'; g.lineWidth = h * 0.04;
    g.beginPath(); g.moveTo(tx, ty); g.quadraticCurveTo(tx + Math.cos(a) * l * 0.6, ty + Math.sin(a) * l * 0.75, ex, ey); g.stroke();
  }
}

function distance(g: G, w: number, hy: number, wet: number, time: number) {
  [[0.3, [158, 190, 190], [134, 158, 162], 0.008], [0.2, [111, 160, 140], [97, 135, 125], 0.012], [0.11, [75, 131, 98], [66, 112, 92], 0.02]].forEach(([h, a, b, f], i) => {
    g.fillStyle = mix(a as number[], b as number[], wet);
    g.beginPath(); g.moveTo(0, hy + 2);
    for (let x = 0; x <= w + 8; x += 8) g.lineTo(x, hy - hy * (h as number) * (0.62 + 0.28 * Math.sin(x * (f as number) + i * 2) + 0.12 * Math.sin(x * (f as number) * 2.7 + i)));
    g.lineTo(w + 8, hy + 2); g.fill();
  });
  for (let i = 0; i < w / 11; i++) {
    const r = hy * (0.04 + rnd(i + 70) * 0.05), x = i * 11 + rnd(i) * 10, y = hy - r * 0.5;
    oval(g, x, y, r, r * 0.95, mix([45, 105, 69], [52, 94, 76], wet)); oval(g, x - r * 0.25, y - r * 0.3, r * 0.6, r * 0.5, mix([88, 150, 91], [78, 122, 92], wet));
  }
  const s = Math.min(1, w / 600), x = w * 0.14;
  g.fillStyle = '#caa778'; g.fillRect(x, hy - 24 * s, 46 * s, 25 * s); g.fillStyle = '#6d4c33'; g.fillRect(x + 18 * s, hy - 16 * s, 10 * s, 17 * s);
  g.fillStyle = '#9a6b3c'; g.beginPath(); g.moveTo(x - 9 * s, hy - 22 * s); g.quadraticCurveTo(x + 23 * s, hy - 62 * s, x + 55 * s, hy - 22 * s); g.fill();
  palm(g, x - 12 * s, hy + 2, 88 * s, time, 1); palm(g, x + 62 * s, hy + 2, 72 * s, time, 2); palm(g, w * 0.86, hy + 2, 96 * s, time, 3); palm(g, w * 0.9, hy + 2, 70 * s, time, 4);
}

function river(g: G, w: number, hy: number, rh: number, wet: number, time: number) {
  g.fillStyle = down(g, hy, hy + rh, mix([232, 219, 180], [168, 185, 184], wet), mix([88, 165, 180], [92, 130, 143], wet));
  g.fillRect(0, hy, w, rh + 1);
  g.strokeStyle = 'rgba(255,255,255,.4)'; g.lineWidth = 1.2;
  for (let i = 0; i < 20; i++) { const x = (rnd(i) * w + time * (3 + rnd(i + 4) * 6)) % w, y = hy + 3 + rnd(i + 30) * (rh - 5), l = 8 + rnd(i + 8) * 24; g.beginPath(); g.moveTo(x, y); g.lineTo(x + l, y); g.stroke(); }
  const x = ((time * 8 + w * 0.36) % (w + 160)) - 80, y = hy + rh * 0.62 + Math.sin(time * 1.4), k = Math.min(1, w / 600);
  g.fillStyle = '#57321f'; g.beginPath(); g.moveTo(x - 32 * k, y - 8 * k); g.quadraticCurveTo(x, y + 13 * k, x + 32 * k, y - 8 * k); g.quadraticCurveTo(x, y + 1, x - 32 * k, y - 8 * k); g.fill();
  g.fillStyle = '#c4703c'; g.beginPath(); g.moveTo(x + 2 * k, y - 4 * k); g.lineTo(x + 2 * k, y - 58 * k); g.quadraticCurveTo(x + 34 * k, y - 34 * k, x + 25 * k, y - 8 * k); g.fill();
  g.strokeStyle = '#46291b'; g.lineWidth = 2 * k; g.beginPath(); g.moveTo(x, y); g.lineTo(x, y - 62 * k); g.stroke();
}

const RICE: Record<string, [number[], number[]]> = { aman: [[72, 152, 62], [40, 102, 48]], boro: [[55, 148, 92], [28, 98, 66]], aus: [[120, 164, 62], [82, 118, 44]], wheat: [[128, 158, 76], [88, 118, 56]] };
function plant(g: G, crop: CropId, p: number, x: number, y: number, s: number, seed: number, sway: number, near: boolean) {
  const size = s * (0.2 + 0.8 * Math.min(1, p * 1.45)), ripe = Math.max(0, (p - 0.65) / 0.35);
  g.lineCap = 'round';
  if (crop === 'mustard' || crop === 'mung') {
    const h = size * (crop === 'mustard' ? 1 : 0.6);
    g.strokeStyle = '#447d3b'; g.lineWidth = Math.max(0.8, s * 0.035);
    for (let i = -1; i <= 1; i++) { g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + i * h * 0.12, y - h * 0.5, x + i * h * 0.3 + sway * h, y - h * (0.95 - Math.abs(i) * 0.18)); g.stroke(); }
    for (let i = 0; i < (near ? 6 : 3); i++) {
      const lx = x + (rnd(seed + i) - 0.5) * h * 0.85 + sway * h * 0.5, ly = y - h * (0.22 + rnd(seed + i + 3) * 0.5);
      oval(g, lx, ly, h * 0.16, h * 0.085, mix([62 + i * 9, 140 + i * 5, 70], [150, 138, 62], ripe));
    }
    if (crop === 'mustard' && p > 0.3) for (let i = 0; i < (near ? 9 : 4); i++) oval(g, x + (rnd(seed + i + 9) - 0.5) * h * 0.75 + sway * h, y - h * (0.72 + rnd(seed + i + 20) * 0.38), h * 0.07, h * 0.065, i % 3 ? mix([250, 208, 48], [186, 150, 70], ripe) : '#ffe682');
    if (crop === 'mung' && p > 0.45) for (let i = 0; i < 3; i++) { g.strokeStyle = ripe > 0.5 ? '#4a3724' : '#b2c95c'; g.lineWidth = Math.max(1, h * 0.06); const px = x + (i - 1) * h * 0.3; g.beginPath(); g.moveTo(px, y - h * 0.62); g.lineTo(px + h * 0.05, y - h * 0.3); g.stroke(); }
    return;
  }
  const [light, dark] = RICE[crop], blades = near ? 9 : 5;
  for (let i = 0; i < blades; i++) {
    const a = (i / (blades - 1) - 0.5) * 1.15 + (rnd(seed + i) - 0.5) * 0.2, h = size * (0.7 + rnd(seed + i + 7) * 0.35), tx = x + a * h * 0.62 + sway * h, ty = y - h * (1 - Math.abs(a) * 0.32);
    g.strokeStyle = mix(i % 2 ? light : dark, i % 2 ? [222, 180, 82] : [176, 140, 60], ripe * 0.85); g.lineWidth = Math.max(0.9, size * 0.042);
    g.beginPath(); g.moveTo(x + (i - blades / 2) * s * 0.018, y); g.quadraticCurveTo(x + a * h * 0.14, y - h * 0.66, tx, ty); g.stroke();
    if (p > 0.5 && i % 2 === 0) {
      const d = a >= 0 ? 1 : -1; g.strokeStyle = mix([206, 208, 122], [240, 196, 84], ripe); g.lineWidth = Math.max(1.2, size * 0.065);
      g.beginPath(); g.moveTo(tx, ty); if (crop === 'wheat') g.lineTo(tx + sway * h, ty - h * 0.17); else g.quadraticCurveTo(tx + d * h * 0.1, ty - h * 0.02, tx + d * h * 0.17, ty + h * 0.16); g.stroke();
    }
  }
}

function land(g: G, w: number, h: number, top: number, side: Side, s: Scene, x0: number, x1: number) {
  const { time } = s, wet = Math.min(1, s.rain / 600), H = h - top, at = (t: number) => top + H * t ** 1.6, k = Math.min(1, h / 420);
  const flooded = !side.crop && s.wetness > 0.8;
  g.fillStyle = flooded ? down(g, top, h, mix([204, 214, 193], [150, 172, 174], wet), mix([96, 158, 160], [86, 126, 138], wet), '#3f7778')
    : side.crop ? down(g, top, h, mix([140, 166, 94], [114, 148, 94], wet), mix([104, 98, 56], [82, 88, 58], wet), mix([84, 63, 40], [60, 56, 42], s.wetness))
    : down(g, top, h, '#dfc986', mix([176, 180, 94], [134, 164, 88], s.wetness), mix([104, 132, 62], [72, 116, 60], s.wetness));
  g.fillRect(0, top, w, H);
  if (flooded) {
    for (let i = 0; i < 34; i++) { const y = at(0.06 + rnd(i) * 0.92), l = (y - top) * 0.22 + 10, x = (rnd(i + 40) * w + Math.sin(time * 0.6 + i) * 9); g.strokeStyle = `rgba(255,255,255,${0.12 + 0.16 * Math.abs(Math.sin(time + i))})`; g.lineWidth = 1.4; g.beginPath(); g.ellipse(x, y, l, l * 0.1, 0, 0, Math.PI); g.stroke(); }
    const lilies = Array.from({ length: 38 }, (_, i) => ({ i, t: 0.14 + rnd(i + 3) * 0.86, x: rnd(i + 90) * w })).sort((a, b) => a.t - b.t);
    for (const { i, t, x } of lilies) {
      const r = (6 + 24 * t) * k, y = at(t) + Math.sin(time * 1.1 + i) * 1.4;
      oval(g, x, y + r * 0.06, r, r * 0.34, '#2c6a4b'); oval(g, x, y, r * 0.95, r * 0.29, i % 2 ? '#5fa567' : '#4a9460');
      if (i % 3 === 0) { for (let q = 0; q < 7; q++) { const a = Math.PI * (1.1 + q * 0.133); g.fillStyle = q % 2 ? '#f7b4c6' : '#fde3e9'; g.beginPath(); g.ellipse(x + Math.cos(a) * r * 0.26, y - r * 0.12 + Math.sin(a) * r * 0.26, r * 0.28, r * 0.1, a, 0, 7); g.fill(); } oval(g, x, y - r * 0.12, r * 0.09, r * 0.08, '#f2c14e'); }
    }
  } else if (side.crop) {
    g.strokeStyle = 'rgba(60,45,22,.2)'; for (let i = -16; i <= 16; i++) { g.lineWidth = 3 + Math.abs(i) * 0.3; g.beginPath(); g.moveTo(w / 2 + i * w * 0.033, top); g.lineTo(w / 2 + i * w * 0.14, h); g.stroke(); }
    const rows = 17;
    for (let r = 0; r < rows; r++) {
      const t = (r + 0.6) / rows, y = at(t), gap = (11 + 34 * t) * k, size = (14 + 76 * t ** 1.15) * k;
      for (let i = -1; i * gap < w + gap; i++) {
        const seed = r * 97 + i, x = i * gap + (r % 2) * gap * 0.5 + (rnd(seed) - 0.5) * gap * 0.35;
        if (x < x0 - size || x > x1 + size) continue;
        plant(g, side.crop, side.progress, x, y + (rnd(seed + 2) - 0.5) * 5 * t, size * (0.88 + rnd(seed + 5) * 0.24), seed, Math.sin(time * 1.5 + x * 0.013 + r * 0.35) * 0.055, t > 0.5);
      }
    }
  } else {
    for (let r = 0; r < 24; r++) {
      const t = (r + 0.4) / 24, y = at(t), gap = (8 + 20 * t) * k, size = (5 + 23 * t) * k;
      for (let i = 0; i * gap < w + gap; i++) {
        const seed = r * 53 + i, x = i * gap + (rnd(seed) - 0.5) * gap; if (x < x0 - size || x > x1 + size) continue;
        const sway = Math.sin(time * 1.3 + x * 0.018 + r) * size * 0.14;
        g.strokeStyle = mix([174 - r, 170, 76], [96, 152, 72], rnd(seed + 3) * 0.6 + s.wetness * 0.4); g.lineWidth = Math.max(0.9, 1.7 * t);
        g.beginPath(); for (let b = -1; b <= 1; b++) { g.moveTo(x, y); g.quadraticCurveTo(x + b * size * 0.14, y - size * 0.6, x + b * size * 0.38 + sway, y - size); } g.stroke();
        if (rnd(seed + 8) > 0.94) oval(g, x + sway, y - size, 1.2 + 2 * t, 1.2 + 2 * t, ['#fff6da', '#f2b94a', '#d98ac0'][i % 3]);
      }
    }
    for (const [fx, t] of [[0.16, 0.42], [0.84, 0.46], [0.38, 0.56], [0.66, 0.6]]) {
      const x = fx * w, y = at(t), r = (14 + 46 * t) * k;
      oval(g, x + r * 0.2, y + 2, r * 0.95, r * 0.15, 'rgba(60,60,25,.28)');
      const f = g.createLinearGradient(x - r, 0, x + r, 0); f.addColorStop(0, '#f2cf7c'); f.addColorStop(0.5, '#d8a650'); f.addColorStop(1, '#a87734'); g.fillStyle = f;
      g.beginPath(); g.moveTo(x - r * 0.7, y); g.quadraticCurveTo(x - r * 0.72, y - r * 0.85, x, y - r * 1.5); g.quadraticCurveTo(x + r * 0.72, y - r * 0.85, x + r * 0.7, y); g.quadraticCurveTo(x, y + r * 0.16, x - r * 0.7, y); g.fill();
      g.strokeStyle = 'rgba(120,80,28,.35)'; g.lineWidth = 1; for (let i = 0; i < 14; i++) { const a = (i / 13 - 0.5) * 1.2; g.beginPath(); g.moveTo(x, y - r * 1.4); g.quadraticCurveTo(x + a * r * 0.9, y - r * 0.7, x + a * r, y - r * 0.02); g.stroke(); }
    }
  }
  if (!side.crop) for (const [fx, t] of [[0.1, 0.5], [0.44, 0.72], [0.9, 0.62]]) {
    const x = fx * w, y = at(t), e = (16 + 22 * t) * k, dip = Math.max(0, Math.sin(time * 0.8 + fx * 9)) * e * 0.12;
    g.strokeStyle = '#33403a'; g.lineWidth = 1.6; g.beginPath(); g.moveTo(x - e * 0.07, y); g.lineTo(x - e * 0.05, y - e * 0.5); g.moveTo(x + e * 0.1, y); g.lineTo(x + e * 0.07, y - e * 0.5); g.stroke();
    oval(g, x, y - e * 0.62, e * 0.42, e * 0.2, '#fffdf4'); g.strokeStyle = '#fffdf4'; g.lineWidth = e * 0.11; g.beginPath(); g.moveTo(x + e * 0.3, y - e * 0.68); g.quadraticCurveTo(x + e * 0.62, y - e * 0.9, x + e * 0.42, y - e * 1.22 + dip); g.stroke();
    g.strokeStyle = '#e39a2d'; g.lineWidth = e * 0.06; g.beginPath(); g.moveTo(x + e * 0.45, y - e * 1.23 + dip); g.lineTo(x + e * 0.72, y - e * 1.14 + dip); g.stroke();
  }
  g.fillStyle = down(g, top, top + H * 0.35, `rgba(255,238,200,${0.38 - wet * 0.2})`, 'rgba(255,238,200,0)'); g.fillRect(0, top, w, H * 0.35);
}

export function paint(g: G, w: number, h: number, s: Scene) {
  const hy = h * 0.37, rh = h * 0.065, wet = Math.min(1, s.rain / 600), cut = w * s.split;
  sky(g, w, hy, wet, s.time); distance(g, w, hy, wet, s.time); river(g, w, hy, rh, wet, s.time);
  for (const [side, a, b] of [[s.left, 0, cut], [s.right, cut, w]] as [Side, number, number][]) {
    if (b - a < 1) continue;
    g.save(); g.beginPath(); g.rect(a, hy + rh, b - a, h); g.clip(); land(g, w, h, hy + rh, side, s, a, b); g.restore();
  }
  const v = g.createRadialGradient(w / 2, h * 0.45, h * 0.45, w / 2, h * 0.5, w * 0.75); v.addColorStop(0, 'rgba(20,35,25,0)'); v.addColorStop(1, 'rgba(20,35,25,.28)'); g.fillStyle = v; g.fillRect(0, 0, w, h);
}
