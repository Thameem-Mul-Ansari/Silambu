import { ArrowDown, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { day, many, rupees, shortRupees, useGet, type Overview, type Site } from "../api";
import { useCan, useMe } from "../App";
import { LEVEL } from "../art";
import type { CityGroup } from "../city";
import { CityMap, MapKey, type Stop } from "../CityMap";
import { Bar, Failed, Foot, Hl, Loading, Panel } from "../ui";

const small = (d: string) => new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

function LossChart({ days }: { days: Overview["days"] }) {
  const W = 720, H = 220, L = 58, B = 26, top = Math.max(...days.map((d) => d.lost), 1), unit = 10 ** Math.floor(Math.log10(top)), max = Math.ceil(top / unit) * unit, w = (W - L) / days.length, y = (v: number) => 8 + (H - B - 8) * (1 - v / max);
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Reported loss on each day">
      {[0, 0.5, 1].map((f) => <g key={f}><line x1={L} x2={W} y1={y(max * f)} y2={y(max * f)} stroke="#dfe5ec" /><text x={L - 8} y={y(max * f) + 4} textAnchor="end">{f ? shortRupees(max * f).replace(" lakh", " L") : "0"}</text></g>)}
      {days.map((d, i) => <g key={d.day}><rect x={L + i * w + w * 0.16} width={w * 0.68} y={y(d.lost)} height={Math.max(1, H - B - y(d.lost))}><title>{`${day(d.day)}: ${rupees(d.lost)}, ${many(d.complaints, "complaint")}`}</title></rect>{i % Math.ceil(days.length / 7) === 0 && <text x={L + (i + 0.5) * w} y={H - 7} textAnchor="middle">{small(d.day)}</text>}</g>)}
    </svg>
  );
}

const HBars = ({ rows }: { rows: [string, number][] }) => { const top = Math.max(...rows.map((r) => r[1]), 1); return <ul className="hbars">{rows.map(([k, v]) => <li key={k}><span>{k || "Not given"}</span><Bar value={(100 * v) / top} /><b className="num right">{v}</b></li>)}</ul>; };

type Task = Stop & { name: string; why: string; act: string; to: string };

/** The day's route: the worst website, the network with the most hidden websites, then the worst of the other networks. */
function patrol(d: Overview, decide: boolean, hunt: boolean): Task[] {
  const queue = d.sites.filter((s) => s.verification === "Pending" && !s.trusted && s.level !== "Low"), stops: Task[] = [], seen = new Set<number | null>();
  const visit = (s: Site) => { seen.add(s.network_id); stops.push({ site: s.id, name: s.domain, why: `${many(s.reports, "complaint")}, risk ${s.risk}`, act: decide ? "Decide" : "Open", to: `/sites/${s.id}` }); };
  if (queue[0]) visit(queue[0]);
  const net = [...d.networks].filter((n) => n.count.left > 0 && !n.hunted_at).sort((a, b) => b.count.left - a.count.left)[0];
  if (net) stops.push({ group: net.id, name: net.name, why: `About ${many(net.count.left, "website")} still hidden`, act: hunt ? "Hunt" : "Open", to: `/networks/${net.id}?step=hunt` });
  for (const fresh of [true, false]) for (const s of queue) if (stops.length < 4 && !stops.some((x) => x.site === s.id) && (!fresh || !seen.has(s.network_id))) visit(s);
  return stops;
}

function Finder({ sites, pick }: { sites: Site[]; pick: (s: Stop) => void }) {
  const [q, setQ] = useState(""), word = q.trim().toLowerCase(), hits = word.length > 1 ? sites.filter((s) => s.level !== "Low" && (s.domain.includes(word) || s.upi.some((u) => u.includes(word)))).slice(0, 6) : [];
  const choose = (s: Site) => { pick({ site: s.id }); setQ(""); };
  return (
    <form className="finder" role="search" onSubmit={(e) => { e.preventDefault(); if (hits[0]) choose(hits[0]); }}>
      <Search size={18} /><input type="search" aria-label="Find a website or payment ID on the map" placeholder="Find a website or payment ID" value={q} onChange={(e) => setQ(e.target.value)} />
      {word.length > 1 && <ul>{hits.length ? hits.map((s) => <li key={s.id}><button type="button" onClick={() => choose(s)}><b className="strong break">{s.domain}</b><span className="mute break">{s.upi.join(", ") || "No payment ID seen"}</span></button></li>) : <li className="none">Nothing on the map matches.</li>}</ul>}
    </form>
  );
}

function Card({ stop, d, hunt }: { stop: Stop; d: Overview; hunt: boolean }) {
  const s = d.sites.find((x) => x.id === stop.site), n = d.networks.find((x) => x.id === (s ? s.network_id : stop.group));
  if (s) return (
    <div className={s.shot ? "with-shot" : ""}>
      {s.shot && <img src={`/api/evidence/${s.shot}.png`} alt={`Picture of ${s.domain}`} />}
      <div><b className="t break">{s.domain}</b><p><b style={{ color: LEVEL[s.level] }}>Risk {s.risk}.</b> {s.copies ? `Copies ${s.copies}. ` : ""}{many(s.reports, "complaint")}{s.lost ? `, ${rupees(s.lost)} lost` : ""}.</p><Link to={`/sites/${s.id}`}>Open the case file</Link>{n && <Link to={`/networks/${n.id}`}>See this network</Link>}</div>
    </div>
  );
  return n ? <div><b className="t">{n.name}</b><p>Victims named {many(n.count.seen, "website")}. The estimate is {n.count.total}. Each dotted plot is one that nobody has found yet.</p><Link to={`/networks/${n.id}?step=hunt`}>{hunt ? "Start the hunt" : "See this network"}</Link></div> : null;
}

export default function Home() {
  const q = useGet<Overview>("overview"), can = useCan(), me = useMe(), go = useNavigate(), [picked, setPicked] = useState<Stop | null>(null), d = q.data;
  useEffect(() => { document.title = "Today | SILAMBU"; }, []);
  const map = useMemo(() => {
    if (!d) return null;
    const bad = d.sites.filter((s) => !s.trusted && s.level !== "Low" && s.verification !== "Rejected"), loose = bad.filter((s) => !s.network_id);
    const groups: CityGroup<Site>[] = d.networks.map((n) => ({ id: n.id, name: n.name, hidden: n.count.left, sites: bad.filter((s) => s.network_id === n.id), note: `${many(n.count.found, "website")} found${n.count.left ? `, about ${n.count.left} more` : ""}` })).filter((g) => g.sites.length);
    if (loose.length) groups.push({ id: 0, name: "Not linked to a network", hidden: 0, sites: loose, note: many(loose.length, "website") });
    return { groups, genuine: d.sites.filter((s) => s.trusted || s.level === "Low" || s.verification === "Rejected") };
  }, [d]);
  if (q.error) return <Failed error={q.error} again={q.refetch} />;
  if (!d || !map) return <Loading />;
  const n = d.numbers, t = d.tasks, stops = patrol(d, can("site.verify"), can("network.hunt")), hunt = can("network.hunt");
  const more = [
    t.approve && can("notice.approve") && { to: "/notices", b: many(t.approve, "notice"), s: "to approve" }, t.returned && { to: "/notices", b: many(t.returned, "notice"), s: "returned to you" },
    t.alerts && { to: "/watch", b: many(t.alerts, "change"), s: "on watched websites" }, t.proposed && { to: "/networks", b: many(t.proposed, "new website"), s: "to check from a hunt" },
    t.verify > stops.filter((s) => s.site).length && { to: "/sites", b: many(t.verify, "website"), s: "without a decision" },
  ].filter((x) => !!x);
  const same = (a: Stop | null, b: Stop) => !!a && a.site === b.site && a.group === b.group;
  return (
    <>
      <div className="today">
        <section className="brief">
          {n.complaints ? <h1 className="say">Since {new Date(d.days[0]?.day ?? Date.now()).toLocaleDateString("en-IN", { day: "numeric", month: "long" })}, <Hl to="/complaints">{many(n.complaints, "person", "people")}</Hl> reported losing <Hl to="/complaints">{shortRupees(n.lost)}</Hl>. Their complaints lead to <Hl to="/sites">{many(n.scams, "likely scam website")}</Hl>{n.networks > 0 && <> in <Hl to="/networks">{many(n.networks, "network")}</Hl></>}.</h1>
            : <h1 className="say">No complaints yet. <Hl to="/complaints">Add the first NCRP file</Hl> to start.</h1>}
          <div>
            <h2>Today's patrol</h2>
            {stops.length ? <ol className="patrol">{stops.map((s, i) => <li key={s.to} className={same(picked, s) ? "on" : ""}><button aria-pressed={same(picked, s)} onClick={() => setPicked(same(picked, s) ? null : { site: s.site, group: s.group })}><i>{i + 1}</i><span><b className="break">{s.name}</b><small>{s.why}</small></span></button><Link to={s.to} aria-label={`${s.act}: ${s.name}`}>{s.act}</Link></li>)}</ol> : <p className="ok" style={{ marginTop: 10 }}>Every risky website has a decision.</p>}
          </div>
          {!!more.length && <div className="more"><h3>Also waiting</h3><ul>{more.map((m) => <li key={m.b + m.s}><Link to={m.to}>{m.b}</Link> {m.s}</li>)}</ul></div>}
          <p className="mute">For {me.name}. <a href="#figures" className="down">Figures behind this brief<ArrowDown size={15} /></a></p>
        </section>
        <div className="map-pane">
          <CityMap groups={map.groups} genuine={map.genuine} stops={stops} picked={picked} onPick={setPicked} onGroup={(id) => go(`/networks/${id}`)} card={picked && <Card stop={picked} d={d} hunt={hunt} />}><Finder sites={d.sites} pick={setPicked} /></CityMap>
          <MapKey />
        </div>
      </div>
      <div className="body" id="figures">
        <h2 className="big">Figures behind this brief</h2>
        <div className="grid2">
          <Panel title="Reported loss by day" note={`${n.evidence} pictures saved as evidence. ${n.confirmed} of ${n.scams} websites confirmed by officers.`}>{d.days.length ? <LossChart days={d.days} /> : <p className="mute">No complaints yet.</p>}</Panel>
          <Panel title="Complaints by district" tools={<Link to="/radar">See the radar</Link>}><HBars rows={d.districts} /></Panel>
          <Panel title="Likely scam websites by type"><HBars rows={d.kinds} /></Panel>
          <Panel title="Loss by network"><ul className="hbars">{d.networks.map((x) => <li key={x.id} className="cash"><Link to={`/networks/${x.id}`}>{x.name}</Link><Bar value={(100 * x.lost) / Math.max(...d.networks.map((y) => y.lost), 1)} /><b className="num right">{shortRupees(x.lost)}</b></li>)}</ul></Panel>
        </div>
      </div>
      <Foot />
    </>
  );
}
