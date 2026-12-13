// Schlanke SVG-Diagramme mit Hover-Tooltip. Farbe folgt der Liga (feste Reihenfolge), Text in Textfarben.
import { createContext, useContext, useState, type ReactNode } from "react";

type Tip = { x: number; y: number; content: ReactNode } | null;
const TipCtx = createContext<(t: Tip) => void>(() => {});

export function TooltipLayer({ children }: { children: ReactNode }) {
  const [tip, setTip] = useState<Tip>(null);
  return (
    <TipCtx.Provider value={setTip}>
      {children}
      {tip && (
        <div className="tooltip" style={{ left: tip.x + 14, top: tip.y + 14 }} role="tooltip">
          {tip.content}
        </div>
      )}
    </TipCtx.Provider>
  );
}

export function useTip() {
  const set = useContext(TipCtx);
  return {
    show: (e: React.MouseEvent, content: ReactNode) => set({ x: e.clientX, y: e.clientY, content }),
    hide: () => set(null),
  };
}

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  if (items.length < 2) return null;
  return (
    <div className="legend">
      {items.map((i) => (
        <span key={i.label}><i style={{ background: i.color }} />{i.label}</span>
      ))}
    </div>
  );
}

export type Bar = { key: string; label: string; value: number | null; color: string; note: string; tip: ReactNode };

// Horizontale Balken, sortiert übergeben; Wert und Zusatz als Text rechts
export function BarList({ bars, max, format }: { bars: Bar[]; max: number; format: (v: number | null) => string }) {
  const tip = useTip();
  return (
    <div className="barlist">
      {bars.map((b, i) => (
        <div key={b.key} className="bar-row" onMouseMove={(e) => tip.show(e, b.tip)} onMouseLeave={tip.hide}>
          <span className="bar-rank">{i + 1}</span>
          <span className="bar-label" title={b.label}>{b.label}</span>
          <span className="bar-track">
            <span className="bar-fill" style={{ width: `${max ? ((b.value ?? 0) / max) * 100 : 0}%`, background: b.color }} />
          </span>
          <span className="bar-value">{format(b.value)}</span>
          <span className="bar-note">{b.note}</span>
        </div>
      ))}
    </div>
  );
}

export type Dot = { key: string; x: number; y: number; color: string; label: string; tip: ReactNode };

// Streudiagramm: x = Tabellenplatz (1 links), y = Anteil
export function Scatter({ dots, xMax, yLabel }: { dots: Dot[]; xMax: number; yLabel: string }) {
  const tip = useTip();
  const W = 760, H = 380, m = { l: 52, r: 16, t: 14, b: 40 };
  const yMax = Math.max(0.1, Math.ceil(Math.max(0, ...dots.map((d) => d.y)) * 10) / 10);
  const sx = (x: number) => m.l + ((x - 1) / Math.max(1, xMax - 1)) * (W - m.l - m.r);
  const sy = (y: number) => H - m.b - (y / yMax) * (H - m.t - m.b);
  const yTicks = Array.from({ length: 6 }, (_, i) => (yMax * i) / 5);
  const xTicks = Array.from({ length: xMax }, (_, i) => i + 1).filter((x) => x === 1 || x % 2 === 0 || xMax <= 10);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={`Streudiagramm Platz gegen ${yLabel}`}>
      {yTicks.map((t) => (
        <g key={t}>
          <line x1={m.l} x2={W - m.r} y1={sy(t)} y2={sy(t)} className="grid" />
          <text x={m.l - 8} y={sy(t) + 4} textAnchor="end" className="axis">{Math.round(t * 100)} %</text>
        </g>
      ))}
      {xTicks.map((x) => (
        <text key={x} x={sx(x)} y={H - m.b + 18} textAnchor="middle" className="axis">{x}</text>
      ))}
      <text x={(W + m.l) / 2} y={H - 4} textAnchor="middle" className="axis">Tabellenplatz</text>
      {dots.map((d) => (
        <g key={d.key} onMouseMove={(e) => tip.show(e, d.tip)} onMouseLeave={tip.hide}>
          <circle cx={sx(d.x)} cy={sy(d.y)} r={14} fill="transparent" />
          <circle cx={sx(d.x)} cy={sy(d.y)} r={6} fill={d.color} className="dot" />
        </g>
      ))}
    </svg>
  );
}
