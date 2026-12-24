import { Pause, Play, TrendingUp } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { day, many, rupees, shortRupees, useGet, type Region } from "../api";
import { allPlaces, outline, place, SIZE } from "../tamilnadu";
import { Bar, Empty, Failed, Hl, Loading, Page, Panel, Tag } from "../ui";

const DAY = 864e5, iso = (t: number) => new Date(t).toISOString().slice(0, 10), utc = (d: string) => Date.parse(`${d}T00:00:00Z`);
type Row = { name: string; complaints: number; lost: number; week: number; before: number; rising: boolean; rows: Region[] };
const add = (rows: Region[], key: (r: Region) => string) => { const m = new Map<string, number>(); rows.forEach((r) => m.set(key(r), (m.get(key(r)) ?? 0) + r.complaints)); return [...m].sort((a, b) => b[1] - a[1]); };
const sum = (rows: Region[], k: "complaints" | "lost") => rows.reduce((n, r) => n + r[k], 0);

type Box = { l: number; r: number; t: number; b: number };
/** Puts each name on the first side of its circle where it covers nothing else. */
function names(rows: Row[], size: (r: Row) => number) {
  const spots = rows.flatMap((r) => { const p = place(r.name); return p ? [{ r, p, s: size(r) }] : []; }), taken: Box[] = [];
  return new Map(spots.map(({ r, p, s }) => {
    const w = (r.name.length + (r.rising ? 2 : 0)) * 7.6, sides = [
      { x: p.x + s + 5, y: p.y + 4, a: "start", l: p.x + s + 5 }, { x: p.x - s - 5, y: p.y + 4, a: "end", l: p.x - s - 5 - w }, { x: p.x, y: p.y + s + 16, a: "middle", l: p.x - w / 2 }, { x: p.x, y: p.y - s - 7, a: "middle", l: p.x - w / 2 },
    ].map((o) => ({ ...o, box: { l: o.l, r: o.l + w, t: o.y - 13, b: o.y + 4 } }));
    const free = ({ box: b }: (typeof sides)[number]) => b.l > 0 && b.r < SIZE.w && !taken.some((t) => b.l < t.r && b.r > t.l && b.t < t.b && b.b > t.t) && !spots.some((o) => o.r !== r && b.l < o.p.x + o.s && b.r > o.p.x - o.s && b.t < o.p.y + o.s && b.b > o.p.y - o.s);
    const best = sides.find(free) ?? sides[0];
    taken.push(best.box);
    return [r.name, best] as const;
  }));
}

function Detail({ r, days }: { r: Row; days: string[] }) {
  const kinds = add(r.rows, (x) => x.kind), nets = add(r.rows.filter((x) => x.network_id), (x) => `${x.network_id}|${x.network}`), each = days.map((d) => sum(r.rows.filter((x) => x.day === d), "complaints")), top = Math.max(...each, 1);
  return (
    <Panel title={r.name} note={`${many(r.complaints, "complaint")}, ${rupees(r.lost)} lost`} tools={r.rising && <Tag tone="red"><TrendingUp size={14} />Rising</Tag>}>
      <div className="stack">
        <div><svg className="chart" viewBox={`0 0 ${days.length * 12} 60`} preserveAspectRatio="none" style={{ height: 60 }} role="img" aria-label={`Complaints from ${r.name} on each day`}>{each.map((n, i) => <rect key={days[i]} x={i * 12 + 1} width={10} y={58 - (54 * n) / top} height={Math.max(n ? 2 : 0.6, (54 * n) / top)}><title>{`${day(days[i])}: ${many(n, "complaint")}`}</title></rect>)}</svg><small className="mute">Complaints each day, {day(days[0])} to {day(days.at(-1))}</small></div>
        <div><h3>Kinds of fraud</h3><ul className="hbars">{kinds.map(([k, n]) => <li key={k}><span>{k}</span><Bar value={(100 * n) / kinds[0][1]} /><b className="num right">{n}</b></li>)}</ul></div>
        {!!nets.length && <div><h3>Networks active here</h3><ul className="more">{nets.map(([k, n]) => { const [id, name] = k.split("|"); return <li key={k}><Link to={`/networks/${id}`}>{name}</Link> <span className="mute">{many(n, "complaint")}</span></li>; })}</ul></div>}
        <Link to={`/complaints?q=${encodeURIComponent(r.name)}`}>Read the complaints from {r.name}</Link>
      </div>
    </Panel>
  );
}

export default function Radar() {
  const q = useGet<{ rows: Region[]; undated: number }>("regions"), d = q.data, [params, setParams] = useSearchParams(), chosen = params.get("district");
  const [span, setSpan] = useState(0), [by, setBy] = useState<"complaints" | "lost">("complaints"), [at, setAt] = useState<number | null>(null), [play, setPlay] = useState(false);
  const days = useMemo(() => { if (!d?.rows.length) return []; const all = d.rows.map((r) => utc(r.day)), a = Math.min(...all), n = Math.round((Math.max(...all) - a) / DAY) + 1; return Array.from({ length: n }, (_, i) => iso(a + i * DAY)); }, [d]);
  const last = days.length - 1, end = Math.min(at ?? last, last);
  useEffect(() => { if (!play) return; const t = setInterval(() => setAt((x) => Math.min((x ?? 0) + 1, last)), 350); return () => clearInterval(t); }, [play, last]);
  useEffect(() => { if (play && end >= last) setPlay(false); }, [play, end, last]);
  const from = span ? Math.max(0, end - span + 1) : 0, shown = days.slice(from, end + 1);
  const rows = useMemo<Row[]>(() => {
    if (!d || !days.length) return [];
    const back = (n: number) => iso(utc(days[end]) - n * DAY), groups = new Map<string, Region[]>();
    d.rows.forEach((r) => groups.set(r.district, [...(groups.get(r.district) ?? []), r]));
    return [...groups].map(([name, all]) => {
      const mine = all.filter((r) => r.day >= days[from] && r.day <= days[end]), week = sum(all.filter((r) => r.day > back(7) && r.day <= days[end]), "complaints"), before = sum(all.filter((r) => r.day > back(14) && r.day <= back(7)), "complaints");
      return { name, complaints: sum(mine, "complaints"), lost: sum(mine, "lost"), week, before, rising: end >= 13 && week >= 2 && week >= 2 * before, rows: mine };
    }).filter((r) => r.complaints).sort((a, b) => b[by] - a[by] || b.complaints - a.complaints);
  }, [d, days, from, end, by]);
  if (q.error) return <Failed error={q.error} again={q.refetch} />;
  if (!d) return <Loading />;
  if (!days.length) return <Page title="Regional radar"><Empty title="No complaints yet">Add an NCRP file on the Complaints page first.</Empty></Page>;
  const top = Math.max(...rows.map((r) => r[by]), 1), pick = (n: string) => setParams(n === chosen ? {} : { district: n }, { replace: true }), one = rows.find((r) => r.name === chosen), off = rows.filter((r) => !place(r.name)), rising = rows.filter((r) => r.rising), size = (r: Row) => 7 + 21 * Math.sqrt(r[by] / top), label = names(rows, size);
  return (
    <Page title="Regional radar" say={rows[0] ? <><Hl>{rows[0].name}</Hl> has {by === "lost" ? <>lost the most, <Hl>{shortRupees(rows[0].lost)}</Hl></> : <>the most complaints, <Hl>{rows[0].complaints}</Hl></>}.{rising.length > 0 && <> {many(rising.length, "district is", "districts are")} rising.</>}</> : "No complaints in these dates."} lead="A bigger circle means more. Bigger cities usually report more, so check the change too.">
      <div className="row between">
        <div className="row"><div className="filters">{([["complaints", "Complaints"], ["lost", "Money lost"]] as const).map(([k, l]) => <button key={k} aria-pressed={by === k} onClick={() => setBy(k)}>{l}</button>)}</div><div className="filters">{[[7, "7 days"], [14, "14 days"], [0, "All dates"]].map(([n, l]) => <button key={n} aria-pressed={span === n} onClick={() => setSpan(n as number)}>{l}</button>)}</div></div>
        <div className="row when"><button className="btn soft tiny" onClick={() => { if (!play && end >= last) setAt(0); setPlay(!play); }}>{play ? <Pause size={16} /> : <Play size={16} />}{play ? "Pause" : "Play"}</button><input type="range" min={0} max={last} value={end} onChange={(e) => { setPlay(false); setAt(+e.target.value); }} aria-label="Up to this date" aria-valuetext={day(days[end])} /><b className="num">{day(days[from])} to {day(days[end])}</b></div>
      </div>
      <div className="radar-grid">
        <div className="radar">
          <svg viewBox={`0 0 ${SIZE.w} ${SIZE.h}`} role="group" aria-label="Map of Tamil Nadu with a circle for each district">
            <defs><clipPath id="tn"><polygon points={outline} /></clipPath><linearGradient id="beam" x1="0" x2="1"><stop offset="0" stopColor="#1557d6" stopOpacity="0" /><stop offset="1" stopColor="#1557d6" stopOpacity=".2" /></linearGradient></defs>
            <polygon points={outline} className="land" />
            <g clipPath="url(#tn)">{[90, 180, 270, 360].map((r) => <circle key={r} cx={225} cy={280} r={r} className="ring" />)}<g className="sweep"><path d="M225 280L225 -140A420 420 0 0 1 522 -17Z" fill="url(#beam)" /></g></g>
            {allPlaces.map((p, i) => <circle key={i} cx={p.x} cy={p.y} r={2} className="town" />)}
            {[...rows].reverse().map((r) => { const p = place(r.name); if (!p) return null; const s = size(r), t = label.get(r.name)!; return (
              <g key={r.name} className={`blip${r.name === chosen ? " on" : ""}`} role="button" tabIndex={0} aria-pressed={r.name === chosen} aria-label={`${r.name}: ${many(r.complaints, "complaint")}, ${rupees(r.lost)} lost${r.rising ? ", rising" : ""}`} onClick={() => pick(r.name)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(r.name); } }}>
                {r.rising && <circle cx={p.x} cy={p.y} r={s} className="pulse" />}<circle cx={p.x} cy={p.y} r={s} className="spot" /><text x={t.x} y={t.y} textAnchor={t.a as "start"}>{r.name}{r.rising ? " ▲" : ""}</text><title>{`${r.name}: ${many(r.complaints, "complaint")}, ${rupees(r.lost)} lost`}</title>
              </g>); })}
          </svg>
          <p className="mute small">▲ Rising: at least 2 complaints in the last 7 days, and at least twice the 7 days before. Simplified outline, not an official boundary.</p>
        </div>
        <div className="stack">
          {one && <Detail r={one} days={shown} />}
          <Panel title="All districts" note={d.undated ? `${many(d.undated, "complaint")} without a date is not counted.` : undefined} flush>
            <div className="scroll"><table><thead><tr><th>District</th><th className="right">Complaints</th><th className="right">Money lost</th><th>Last 7 days</th></tr></thead><tbody>{rows.map((r) => <tr key={r.name} className="go" onClick={() => pick(r.name)} aria-selected={r.name === chosen}><td><button className="as-link" onClick={(e) => { e.stopPropagation(); pick(r.name); }}>{r.name}</button></td><td className="right num strong">{r.complaints}</td><td className="right num">{rupees(r.lost)}</td><td>{r.rising ? <Tag tone="red"><TrendingUp size={14} />{r.week}, was {r.before}</Tag> : <span className="mute num">{r.week}, was {r.before}</span>}</td></tr>)}</tbody></table></div>
            {!!off.length && <p className="mute small">Not on the map: {off.map((r) => r.name).join(", ")}.</p>}
          </Panel>
        </div>
      </div>
    </Page>
  );
}
