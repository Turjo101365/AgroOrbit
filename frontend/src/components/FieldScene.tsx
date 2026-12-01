import { useEffect, useRef, type PointerEvent } from 'react';
import { CROPS, type CropId } from '../data';
import { place, SLOTS, type Growth } from '../lib';
import { motionOn } from '../motion';
import { useApp } from '../state';
import { paint, type Side } from './paint';

interface Props { left: Growth | null; right: Growth | null; split: number; rain: number; wetness: number }

/** Paints the field. It only animates while something changes (a crop growing, a swipe), then rests. */
export function FieldScene(props: Props) {
  const { motion } = useApp();
  const canvas = useRef<HTMLCanvasElement>(null);
  const latest = useRef(props);
  latest.current = props;
  const draw = useRef<() => void>(() => {});

  useEffect(() => {
    const el = canvas.current!, g = el.getContext('2d')!;
    const shown: Record<'left' | 'right', Side> = { left: { crop: null, progress: 0 }, right: { crop: null, progress: 0 } };
    let rain = latest.current.rain, wetness = latest.current.wetness, frame = 0, last = 0;
    const live = motionOn();
    /** Draws one frame and says whether anything is still moving. */
    const render = (ease: number): boolean => {
      const p = latest.current;
      let left = 0;
      for (const k of ['left', 'right'] as const) {
        const want = p[k];
        if (shown[k].crop !== (want?.crop ?? null)) shown[k] = { crop: want?.crop ?? null, progress: 0 };
        const gap = (want?.progress ?? 0) - shown[k].progress;
        shown[k].progress += gap * ease;
        left = Math.max(left, Math.abs(gap) * (1 - ease));
      }
      left = Math.max(left, (Math.abs(p.rain - rain) / 600) * (1 - ease));
      rain += (p.rain - rain) * ease; wetness += (p.wetness - wetness) * ease;
      const dpr = Math.min(1.5, devicePixelRatio), w = el.clientWidth, h = el.clientHeight;
      if (!w || !h) return false;
      if (el.width !== Math.round(w * dpr) || el.height !== Math.round(h * dpr)) { el.width = Math.round(w * dpr); el.height = Math.round(h * dpr); }
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      paint(g, w, h, { ...shown, split: p.split / 100, rain, wetness, time: 12 });
      return left > 0.004;
    };
    const loop = (t: number) => {
      if (t - last < 24) { frame = requestAnimationFrame(loop); return; }
      last = t;
      frame = render(0.12) ? requestAnimationFrame(loop) : 0;
    };
    draw.current = () => { if (!live) render(1); else if (!frame) frame = requestAnimationFrame(loop); };
    render(1);
    const size = new ResizeObserver(() => render(1));
    size.observe(el);
    return () => { cancelAnimationFrame(frame); size.disconnect(); };
  }, [motion]);
  useEffect(() => draw.current(), [props.left?.crop, props.left?.progress, props.right?.crop, props.right?.progress, props.split, props.rain, props.wetness]);
  return <canvas ref={canvas} aria-hidden />;
}

export function Ribbon({ crops, month, pick }: { crops: CropId[]; month: number; pick: (m: number) => void }) {
  const { L } = useApp();
  const click = (e: PointerEvent) => { const r = e.currentTarget.getBoundingClientRect(); pick(Math.max(0, Math.min(23, Math.floor(((e.clientX - r.left) / r.width) * 24)))); };
  // The slider below is the accessible control; this is a pointer shortcut.
  return (
    <div className="ribbon" aria-hidden onPointerDown={click}>
      {(place(crops) ?? []).map(p => <i key={p.start} className={p.start <= month * 2 + 1 && month * 2 + 1 < p.end ? 'on' : ''} style={{ left: `${(p.start / SLOTS) * 100}%`, width: `${((p.end - p.start) / SLOTS) * 100}%`, background: CROPS[p.crop].color }}>{L(CROPS[p.crop].name)}</i>)}
      <b style={{ left: `${((month + 0.5) / 24) * 100}%` }} />
    </div>
  );
}
