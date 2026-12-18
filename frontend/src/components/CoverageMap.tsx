import { memo, useMemo, useState } from "react";
import { sourceColor } from "../colors";
import type { Drawing, Point } from "../types";

interface Props {
  title: string;
  drawing: Drawing;
  points: Point[];
  highlight: string | null;
  onHighlight: (source: string | null) => void;
  showLit?: boolean;
}

const DARK = "#55555e";

/** One prop: the lights, and a wider invisible copy so that it is easy to point at. */
const Prop = memo(function Prop({ d, kind, color, opacity }: { d: string; kind: string; color: string; opacity: number }) {
  if (kind === "head") return <path d={d} fill={color} fillOpacity={0.35} stroke={color} strokeWidth={1.2} opacity={opacity} />;
  return (
    <>
      <path d={d} fill="none" stroke="transparent" strokeWidth={kind === "bulb" ? 14 : 7} pointerEvents="stroke" />
      <path d={d} fill="none" stroke={color} strokeWidth={kind === "bulb" ? 9 : 2.3} opacity={opacity} pointerEvents="none" />
    </>
  );
});

/** A layout drawn light by light, each prop coloured by the vendor row that feeds it. */
export function CoverageMap({ title, drawing, points, highlight, onHighlight, showLit }: Props) {
  const [hover, setHover] = useState<Point | null>(null);
  const byName = useMemo(() => new Map(points.map((p) => [p.name, p])), [points]);

  return (
    <div className="map">
      <div className="map-title">{title}</div>
      <svg viewBox={`0 0 ${drawing.width} ${drawing.height}`} strokeLinecap="round"
        onMouseLeave={() => { setHover(null); onHighlight(null); }}>
        {drawing.shapes.map((s) => {
          const p = byName.get(s.name);
          if (!p || p.shadow) return null;
          const src = p.sources[0];
          // While a row is traced, every prop it reaches takes that row's colour, also where another row is on top.
          const traced = highlight !== null && p.sources.includes(highlight);
          const stayedDark = !!showLit && p.lit === 0 && !!src;     // mapped, yet never lit in the render
          const color = stayedDark ? "#ff4d4d" : traced ? sourceColor(highlight) : src ? sourceColor(src) : DARK;
          return (
            <g key={s.name} className={stayedDark ? "blink" : undefined} style={{ cursor: "pointer" }} onMouseEnter={() => { setHover(p); onHighlight(src ?? null); }}>
              <Prop d={s.d} kind={s.kind} color={color} opacity={highlight === null || traced ? (src ? 1 : 0.7) : 0.13} />
            </g>
          );
        })}
      </svg>
      <div className="map-tip">
        {hover ? (
          <>
            <b>{hover.name}</b> <span className="muted">{hover.category} · {hover.nodes} nodes</span>
            {hover.sources.length ? (
              <span> ← {hover.sources.join(", ")}</span>
            ) : (
              <span className="warn"> ← nothing (stays dark)</span>
            )}
            {showLit && hover.lit != null && <span className="muted"> · lit {Math.round(hover.lit * 100)}%</span>}
          </>
        ) : (
          <span className="muted">Hover a prop or a vendor row to trace where it goes</span>
        )}
      </div>
    </div>
  );
}
