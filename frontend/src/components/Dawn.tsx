import type { CSSProperties } from 'react';

/** Decorative hero background: sunrise dome, rays, orbit arcs and drifting particles. */
export function Dawn({ fixed = false }: { fixed?: boolean }) {
  return (
    <div className={fixed ? 'dawn fixed' : 'dawn'} aria-hidden>
      <div className="rays">{Array.from({ length: 23 }, (_, i) => (
        <i key={i} style={{ '--a': `${(i - 11) * 4.6}deg`, '--h': `${62 + ((i * 37) % 38)}%`, '--w': `${26 + ((i * 29) % 50)}px`, '--d': `${-((i * 1.7) % 8)}s`, '--c': i % 3 === 1 ? 'var(--ray2)' : 'var(--ray1)' } as CSSProperties} />
      ))}</div>
      <div className="arc a1" /><div className="arc a2" />
      <div className="dome" />
      {Array.from({ length: 32 }, (_, i) => (
        <i key={i} className="mote" style={{ left: `${(i * 61.8) % 100}%`, top: `${(i * 38.2 + 7) % 92}%`, '--s': `${3 + ((i * 5) % 8)}px`, '--t': `${7 + ((i * 3) % 8)}s`, '--d': `${-i * 0.9}s`, '--c': i % 2 ? 'var(--ray1)' : 'var(--ray2)' } as CSSProperties} />
      ))}
    </div>
  );
}
