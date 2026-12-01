import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type RefObject } from 'react';
import { useApp } from './state';

export const reduced = (): boolean => matchMedia('(prefers-reduced-motion: reduce)').matches;
/** False when the viewer stopped motion in the footer or asked their device to reduce it. */
export const motionOn = (): boolean => document.documentElement.dataset.motion !== 'off' && !reduced();

/** Runs fn(0..1) over ms. Always ends on 1, even in a background tab. Returns a cancel function. */
export function tween(ms: number, fn: (p: number) => void): () => void {
  let frame = 0, done = false;
  const t0 = performance.now();
  const step = (t: number) => {
    const p = Math.max(0, Math.min(1, (t - t0) / ms));
    fn(1 - (1 - p) ** 3);
    if (p < 1 && !done) frame = requestAnimationFrame(step); else done = true;
  };
  frame = requestAnimationFrame(step);
  const end = window.setTimeout(() => { if (!done) { done = true; cancelAnimationFrame(frame); fn(1); } }, ms + 120);
  return () => { done = true; cancelAnimationFrame(frame); clearTimeout(end); };
}

/** A number that counts to its value. Screen readers only get the final value. */
export function Num({ value, digits = 0 }: { value: number; digits?: number }) {
  const { n } = useApp();
  const [shown, setShown] = useState(value);
  const last = useRef(0);
  useEffect(() => {
    const from = last.current;
    if (!motionOn() || from === value) { last.current = value; setShown(value); return; }
    return tween(700, p => { last.current = from + (value - from) * p; setShown(last.current); });
  }, [value]);
  return <><span aria-hidden>{n(shown.toFixed(digits))}</span><span className="sr">{n(value.toFixed(digits))}</span></>;
}

/** Fades blocks up as they scroll in. Nothing is hidden at rest, so content never depends on it. */
export function useReveal(root: RefObject<HTMLElement | null>, page: string) {
  useEffect(() => {
    const el = root.current;
    if (!el || !motionOn()) return;
    const items = el.querySelectorAll<HTMLElement>('.panel, .split-head, .split-body > *, .steps > li, .limits > div, .sdgs > li, .sources > li');
    const seen = new IntersectionObserver(entries => {
      entries.filter(e => e.isIntersecting).forEach((e, i) => {
        seen.unobserve(e.target);
        (e.target as HTMLElement).dataset.in = '';
        if (motionOn()) e.target.animate([{ opacity: 0, transform: 'translateY(30px)' }, { opacity: 1, transform: 'none' }], { duration: 650, delay: i * 70, easing: 'cubic-bezier(.2,.7,.2,1)', fill: 'backwards' });
      });
    });
    items.forEach(x => seen.observe(x));
    return () => seen.disconnect();
  }, [root, page]);
}

/** Slides children to their new place when their order changes. Children need data-k. */
export function useFlip(box: RefObject<HTMLElement | null>, order: string) {
  const tops = useRef(new Map<string, number>());
  useLayoutEffect(() => {
    const next = new Map<string, number>();
    box.current?.querySelectorAll<HTMLElement>('[data-k]').forEach(el => {
      const k = el.dataset.k!, old = tops.current.get(k);
      next.set(k, el.offsetTop);
      if (old !== undefined && old !== el.offsetTop && motionOn())
        el.animate([{ transform: `translateY(${old - el.offsetTop}px)` }, { transform: 'none' }], { duration: 480, easing: 'cubic-bezier(.2,.8,.2,1)' });
    });
    tops.current = next;
  }, [box, order]);
}

/** Decorative rain. `count` carries the meaning: more rain, more drops. */
export function Rain({ count }: { count: number }) {
  return (
    <div className="rain" aria-hidden>
      {Array.from({ length: count }, (_, i) => (
        <i key={i} style={{ left: `${(i * 61.8) % 100}%`, '--d': `${-((i * 0.37) % 1.6)}s`, '--t': `${0.9 + ((i * 7) % 8) / 10}s` } as CSSProperties} />
      ))}
    </div>
  );
}

export function Orbit({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 400 400" aria-hidden>
      <ellipse cx="200" cy="200" rx="185" ry="72" />
      <ellipse cx="200" cy="200" rx="150" ry="185" />
      <g className="sat"><rect x="-7" y="-7" width="14" height="14" /><path d="M-26 -4h15v8h-15zM11 -4h15v8h-15z" /></g>
    </svg>
  );
}
