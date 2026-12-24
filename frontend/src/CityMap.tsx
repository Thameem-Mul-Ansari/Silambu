import { Maximize2, Minus, Plus } from "lucide-react";
import { animate, motion, useReducedMotion } from "motion/react";
import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import type { Level } from "./api";
import { FILL } from "./art";
import { block, buildCity, LOT, routeOf, turn, TILT_DEG, type CityGroup } from "./city";

export type Place = { id: number; upi: string[]; domain: string; level: Level; reports: number };
export type Stop = { site?: number; group?: number };
type View = { x: number; y: number; k: number };

/** Every network as a neighbourhood. Drag to move, scroll to zoom. `quiet` shows the drawing only, for the sign-in page. */
export function CityMap({ groups, genuine, stops = [], picked, onPick, onGroup, card, quiet, children }: {
  groups: CityGroup<Place>[]; genuine: { id: number; domain: string }[]; stops?: Stop[]; picked?: Stop | null; onPick?: (s: Stop | null) => void; onGroup?: (id: number) => void; card?: ReactNode; quiet?: boolean; children?: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null), svg = useRef<SVGSVGElement>(null), [size, setSize] = useState({ w: 0, h: 0 }), [view, setView] = useState<View>({ x: 0, y: 0, k: 1 });
  const city = useMemo(() => buildCity(groups, genuine), [groups, genuine]), still = useReducedMotion(), now = useRef(view), moved = useRef(false), touched = useRef(false), [rise, setRise] = useState(still ? 1 : 0);
  now.current = view;

  const home = (): View => {
    const pad = quiet ? { t: 30, b: 30, x: 20 } : { t: 84, b: 20, x: 26 }, b = city.box, fit = Math.min((size.w - pad.x * 2) / b.w, (size.h - pad.t - pad.b) / b.h), k = Math.min(1.25, Math.max(fit, size.w < 600 ? 0.62 : 0.7));
    const tall = b.h * k > size.h - pad.t - pad.b;
    return { k, x: b.x + b.w / 2, y: tall ? b.y + (size.h / 2 - pad.t) / k : b.y + b.h / 2 - (pad.t - pad.b) / 2 / k };
  };
  const fly = (to: View) => {
    if (still) return setView(to);
    const from = now.current;
    animate(0, 1, { duration: 0.55, ease: "easeInOut", onUpdate: (t) => setView({ x: from.x + (to.x - from.x) * t, y: from.y + (to.y - from.y) * t, k: from.k + (to.k - from.k) * t }) });
  };
  const zoom = (by: number, px = size.w / 2, py = size.h / 2) => {
    touched.current = true;
    setView((v) => { const k = Math.min(2.4, Math.max(0.4, v.k * by)); return { k, x: v.x + (px - size.w / 2) * (1 / v.k - 1 / k), y: v.y + (py - size.h / 2) * (1 / v.k - 1 / k) }; });
  };

  useEffect(() => {
    const el = box.current!, o = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    o.observe(el);
    return () => o.disconnect();
  }, []);
  useEffect(() => { if (size.w && !touched.current) setView(home()); }, [size.w, size.h, city]);
  useEffect(() => { if (still) return setRise(1); const run = animate(0, 1, { duration: 1.1, ease: "easeOut", onUpdate: setRise }); return () => run.stop(); }, []);
  useEffect(() => {
    const el = svg.current!;
    if (quiet) return;
    const wheel = (e: WheelEvent) => { e.preventDefault(); const r = el.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top); };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, [size.w, size.h, quiet]);

  const spot = (s: Stop) => { const lot = s.site ? city.lots.find((l) => l.site?.id === s.site) : city.lots.find((l) => l.group === s.group && !l.site) ?? city.lots.find((l) => l.group === s.group); return lot && { x: lot.x + LOT.w / 2, y: lot.y + LOT.h / 2, road: lot.road }; };
  const at = picked ? spot(picked) : undefined, atScreen = at && turn(at.x, at.y);
  const marks = stops.map((s, n) => ({ s, n: n + 1, p: spot(s) })).filter((m) => !!m.p);
  // Bring a chosen place into view when it is near an edge.
  useEffect(() => {
    if (!atScreen || !size.w) return;
    const v = now.current, sx = (atScreen.x - v.x) * v.k + size.w / 2, sy = (atScreen.y - v.y) * v.k + size.h / 2;
    if (sx < 60 || sy < 120 || sx > size.w - 60 || sy > size.h - 60) fly({ ...v, x: atScreen.x, y: atScreen.y });
  }, [picked?.site, picked?.group]);

  const down = (e: React.PointerEvent) => {
    if (quiet || e.button) return;
    const start = { x: e.clientX, y: e.clientY, v: now.current };
    moved.current = false;
    const move = (m: PointerEvent) => { const dx = m.clientX - start.x, dy = m.clientY - start.y; if (Math.hypot(dx, dy) > 4) moved.current = touched.current = true; if (moved.current) setView({ ...start.v, x: start.v.x - dx / start.v.k, y: start.v.y - dy / start.v.k }); };
    const up = () => { removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up); };
    addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up);
  };
  const tap = (run: () => void) => (e: React.MouseEvent) => { e.stopPropagation(); if (!moved.current) run(); };
  const key = (run: () => void) => (e: React.KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); run(); } };

  const type = Math.min(1.25, Math.max(1, 0.95 / view.k)); // labels stay readable when the map is small
  const W = size.w / view.k, H = size.h / view.k, r = city.river, far = 2400;
  const px = atScreen && { x: (atScreen.x - view.x) * view.k + size.w / 2, y: (atScreen.y - view.y) * view.k + size.h / 2 };
  const cardW = 300, cardX = px && Math.max(12, Math.min(size.w - cardW - 12, px.x - cardW / 2)), below = px && px.y < size.h * 0.56;
  return (
    <div className={`city${quiet ? " quiet" : ""}`} ref={box}>
      <svg ref={svg} style={{ "--type": type } as CSSProperties} viewBox={`${view.x - W / 2} ${view.y - H / 2} ${W || 1} ${H || 1}`} onPointerDown={down} onClick={() => !moved.current && onPick?.(null)} role="group" aria-label="Street map of the scam networks. Each street is a payment ID. Each building is a website.">
        <g transform={`rotate(${TILT_DEG})`}>
          {r !== null && <path className="river" d={`M${-far} ${r + 10}C-900 ${r - 26} -500 ${r + 38} -240 ${r + 12}S260 ${r - 20} 520 ${r + 14}S1500 ${r - 10} ${far} ${r + 6}V${r + 62}C1400 ${r + 40} 900 ${r + 74} 520 ${r + 66}S200 ${r + 34} -160 ${r + 66}S-1200 ${r + 40} ${-far} ${r + 66}Z`} />}
          {city.parks.map((p) => <rect key={p.id} className="park" x={p.x} y={p.y} width={128} height={88} rx={14} />)}
          {city.streets.map((s, i) => <path key={i} className="lane" d={`M${s.to} ${s.y}H${s.side * far}`} />)}
          {[-1, 1].map((d) => <path key={d} className="lane" d={`M${d < 0 ? city.box.x - 60 : city.box.x + city.box.w + 40} ${city.top}V${r ?? city.bottom}M${d < 0 ? city.box.x - 10 : city.box.x + city.box.w + 90} ${(r ?? 0) + 70}V${city.bottom}`} />)}
          {city.areas.map((a, i) => <rect key={i} className="area" x={a.x} y={a.y} width={a.w} height={a.h} rx={10} />)}
          <path className="kerb main" d={`M0 ${city.top}V${city.bottom}`} />
          {city.streets.map((s, i) => <path key={i} className="kerb" d={`M0 ${s.y}H${s.to}`} />)}
          {city.streets.map((s, i) => <path key={i} className="road" d={`M0 ${s.y}H${s.to}`} />)}
          <path className="road main" d={`M0 ${city.top}V${city.bottom}`} />
          {!!marks.length && <motion.path key={marks.map((m) => m.s.site ?? `g${m.s.group}`).join()} className="route" d={routeOf(marks.map((m) => m.p!), city.top)} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 2.4, ease: "easeInOut", delay: 0.2 }} />}
          {!quiet && city.streets.map((s, i) => <text key={i} className="street" x={s.to - s.side * 8} y={s.y + 5} textAnchor={s.side < 0 ? "start" : "end"}>{s.name}</text>)}
          {city.lots.map((l, i) => {
            const s = l.site;
            if (!s) return <g key={`e${i}`} className="plot empty"><rect x={l.x} y={l.y} width={LOT.w} height={LOT.h} rx={3} /><text x={l.x + LOT.w / 2} y={l.y + 27} textAnchor="middle">?</text><title>Expected, but not found yet</title></g>;
            const b = block(l.x, l.y, s.reports, Math.min(1, Math.max(0, rise * 2.2 - i * 0.03))), c = FILL[s.level], on = picked?.site === s.id, choose = () => onPick?.({ site: s.id });
            return (
              <g key={s.id} className={`plot${on ? " on" : ""}`} {...(quiet ? {} : { role: "button", tabIndex: 0, "aria-label": `${s.domain}, ${s.level} risk, ${s.reports} complaints`, onClick: tap(choose), onKeyDown: key(choose) })}>
                <rect x={l.x} y={l.y} width={LOT.w} height={LOT.h} rx={3} />
                <path d={b.south} fill={c[1]} /><path d={b.east} fill={c[2]} /><path d={b.roof} fill={c[0]} />
                {!quiet && <title>{s.domain}</title>}
              </g>
            );
          })}
        </g>
        {!quiet && city.names.map((n) => <g key={n.id} className={`area-name${n.id > 0 ? " go" : ""}`} transform={`translate(${n.at.x} ${n.at.y - n.up}) scale(${type})`} textAnchor={n.side < 0 ? "end" : "start"} {...(n.id > 0 ? { role: "link", tabIndex: 0, onClick: tap(() => onGroup?.(n.id)), onKeyDown: key(() => onGroup?.(n.id)) } : {})}><text y={-19}>{n.name}</text><text className="note" y={0}>{n.note}</text></g>)}
        {!quiet && city.parks.map((p) => { const t = turn(p.x + 64, p.y + 48); return <text key={p.id} className="park-name" x={t.x} y={t.y} textAnchor="middle">{p.name}</text>; })}
        {marks.map(({ s, n, p }) => { const t = turn(p!.x, p!.road), on = !!picked && picked.site === s.site && picked.group === s.group; return <g key={n} className="pin" transform={`translate(${t.x} ${t.y})`} onClick={tap(() => onPick?.(s))}><circle r={on ? 20 : 15} />{!quiet && <text y={6} textAnchor="middle">{n}</text>}</g>; })}
      </svg>
      {card && px && !quiet && <motion.div key={`${picked?.site}-${picked?.group}`} className="map-card" style={{ left: cardX, width: cardW, ...(below ? { top: px.y + 34 * view.k } : { bottom: size.h - px.y + 40 * view.k }) }} initial={{ opacity: 0, y: below ? -8 : 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>{card}</motion.div>}
      {!quiet && <div className="zoom" role="group" aria-label="Zoom"><button aria-label="Zoom in" onClick={() => zoom(1.25)}><Plus size={18} /></button><button aria-label="Zoom out" onClick={() => zoom(0.8)}><Minus size={18} /></button><button aria-label="Show the whole map" onClick={() => { touched.current = false; const b = city.box, k = Math.min((size.w - 40) / b.w, (size.h - 110) / b.h, 1.25); fly({ k, x: b.x + b.w / 2, y: b.y + b.h / 2 - 32 / k }); }}><Maximize2 size={16} /></button></div>}
      {children}
    </div>
  );
}

export const MapKey = () => (
  <div className="map-key"><b className="strong">Each street is a payment ID</b>{(["Critical", "High", "Medium"] as Level[]).map((l) => <span key={l}><i style={{ background: FILL[l][0] }} />{l}</span>)}<span><i className="dash" />Expected, not found</span><span><i style={{ background: "#cbe5cf" }} />Genuine</span></div>
);
