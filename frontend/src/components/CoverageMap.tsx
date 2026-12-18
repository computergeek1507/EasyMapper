import { memo, useEffect, useMemo, useRef, useState } from "react";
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

interface View { x: number; y: number; w: number; h: number }

const MAX_ZOOM = 20;

/** Scroll-wheel zoom toward the pointer, drag to pan once zoomed in, double-click to see the whole layout again. */
function useZoom(width: number, height: number) {
  const ref = useRef<SVGSVGElement>(null);
  const full = useMemo<View>(() => ({ x: 0, y: 0, w: width, h: height }), [width, height]);
  const [view, setView] = useState<View>(full);
  const drag = useRef<{ px: number; py: number; v: View } | null>(null);
  useEffect(() => setView(full), [full]);               // another layout: start from the whole of it

  // the pointer's place in layout units: the box the drawing really fills (the svg keeps its aspect ratio)
  const toLayout = (v: View, clientX: number, clientY: number) => {
    const r = ref.current!.getBoundingClientRect();
    const scale = Math.max(v.w / r.width, v.h / r.height);
    const ox = (r.width * scale - v.w) / 2, oy = (r.height * scale - v.h) / 2;
    return { x: v.x - ox + (clientX - r.left) * scale, y: v.y - oy + (clientY - r.top) * scale, scale };
  };

  useEffect(() => {
    const svg = ref.current;
    if (!svg) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();                                // zoom the drawing, not scroll the page
      // sideways (Shift + wheel, a tilting wheel, a trackpad swipe): pan left and right once zoomed in
      const side = e.shiftKey ? e.deltaY || e.deltaX : Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : 0;
      if (side) {
        setView((v) => {
          if (v.w >= full.w) return v;
          const { scale } = toLayout(v, e.clientX, e.clientY);
          const x = Math.min(full.w - v.w, Math.max(0, v.x + side * scale));
          return x === v.x ? v : { ...v, x };
        });
        return;
      }
      setView((v) => {
        const k = Math.exp(Math.sign(e.deltaY) * Math.min(Math.abs(e.deltaY), 100) * 0.0025);   // > 1 zooms out
        const w = Math.min(full.w, Math.max(full.w / MAX_ZOOM, v.w * k));
        const f = w / v.w;
        if (f === 1) return v;
        if (w >= full.w) return full;
        const at = toLayout(v, e.clientX, e.clientY);
        return { x: at.x - (at.x - v.x) * f, y: at.y - (at.y - v.y) * f, w, h: v.h * f };
      });
    };
    svg.addEventListener("wheel", onWheel, { passive: false });   // React's own wheel handler cannot stop the page scrolling
    return () => svg.removeEventListener("wheel", onWheel);
  }, [full]);

  const zoomed = view.w < full.w;
  const handlers = {
    onMouseDown: (e: React.MouseEvent) => { if (zoomed && e.button === 0) drag.current = { px: e.clientX, py: e.clientY, v: view }; },
    onMouseMove: (e: React.MouseEvent) => {
      const d = drag.current;
      if (!d) return;
      const { scale } = toLayout(d.v, e.clientX, e.clientY);
      setView({ ...d.v, x: d.v.x - (e.clientX - d.px) * scale, y: d.v.y - (e.clientY - d.py) * scale });
    },
    onMouseUp: () => { drag.current = null; },
    onDoubleClick: () => setView(full),
  };
  return { ref, view, zoomed, handlers, reset: () => setView(full), dragging: () => drag.current !== null, endDrag: () => { drag.current = null; } };
}

/** A layout drawn light by light, each prop coloured by the vendor row that feeds it. */
export function CoverageMap({ title, drawing, points, highlight, onHighlight, showLit }: Props) {
  const [hover, setHover] = useState<Point | null>(null);
  const byName = useMemo(() => new Map(points.map((p) => [p.name, p])), [points]);
  const zoom = useZoom(drawing.width, drawing.height);
  const v = zoom.view;

  return (
    <div className="map">
      <div className="map-title">
        {title}
        {zoom.zoomed && <button className="map-reset" onClick={zoom.reset} title="Show the whole layout (or double-click it)">Reset zoom</button>}
      </div>
      <svg ref={zoom.ref} viewBox={`${v.x} ${v.y} ${v.w} ${v.h}`} strokeLinecap="round"
        className={zoom.zoomed ? "zoomed" : undefined} {...zoom.handlers}
        onMouseLeave={() => { zoom.endDrag(); setHover(null); onHighlight(null); }}>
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
          <span className="muted">Hover a prop or a vendor row to trace where it goes · scroll to zoom{zoom.zoomed ? ", drag or Shift + scroll to move, double-click for all" : ""}</span>
        )}
      </div>
    </div>
  );
}
