import { useState } from "react";
import { sourceColor } from "../colors";
import type { Point } from "../types";

interface Props {
  title: string;
  points: Point[];
  highlight: string | null;
  onHighlight: (source: string | null) => void;
  showLit?: boolean;
}

const W = 640;
const H = 300;
const PAD = 14;

const px = (x: number) => PAD + x * (W - 2 * PAD);
const py = (y: number) => H - PAD - y * (H - 2 * PAD);

/** A layout drawn from model positions, each prop coloured by the vendor row that feeds it. */
export function CoverageMap({ title, points, highlight, onHighlight, showLit }: Props) {
  const [hover, setHover] = useState<Point | null>(null);
  const visible = points.filter((p) => !p.shadow);

  return (
    <div className="map">
      <div className="map-title">{title}</div>
      <svg viewBox={`0 0 ${W} ${H}`} onMouseLeave={() => { setHover(null); onHighlight(null); }}>
        {visible.map((p) => {
          const src = p.sources[0];
          const color = src ? sourceColor(src) : "#4a4a52";
          const dim = highlight !== null && !p.sources.includes(highlight);
          const litDark = showLit && p.lit === 0 && p.sources.length > 0;
          const r = Math.max(2.5, Math.min(9, Math.sqrt(p.nodes || 1) / 3));
          const common = {
            opacity: dim ? 0.12 : 1,
            onMouseEnter: () => { setHover(p); onHighlight(src ?? null); },
            style: { cursor: "pointer" },
          };
          if (p.x2 !== undefined && p.y2 !== undefined) {
            return (
              <line key={p.name} x1={px(p.x)} y1={py(p.y)} x2={px(p.x2)} y2={py(p.y2)}
                stroke={litDark ? "#ff4d4d" : color} strokeWidth={src ? 3 : 1.5}
                strokeDasharray={src ? undefined : "3 3"} {...common} />
            );
          }
          return (
            <circle key={p.name} cx={px(p.x)} cy={py(p.y)} r={r}
              fill={src ? color : "none"} stroke={litDark ? "#ff4d4d" : src ? "none" : "#6a6a72"}
              strokeWidth={litDark ? 2 : 1} {...common} />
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
