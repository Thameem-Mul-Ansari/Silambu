import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { BadgeCheck, Building2, FileText, Fingerprint, Globe, IndianRupee, MapPin, MessageCircleQuestion, Minus, Network as Dns, Phone, Plus, Send, Server, type LucideIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, many, rupees, useGet, type ApiError, type Graph, type GNode, type Net, type Why } from "../api";
import { FILL } from "../art";
import { openAsk } from "../Ask";
import { layout, type Spot } from "../force";
import { Button, Empty, Failed, Hl, Loading, Page, Tag } from "../ui";

const ICON: Record<string, LucideIcon> = { site: Globe, complaint: FileText, upi: IndianRupee, phone: Phone, telegram: Send, ip: Server, ns: Dns, cert: BadgeCheck, dna: Fingerprint, brand: Building2, district: MapPin };
const START = ["site", "upi", "phone", "telegram", "ip", "dna"], short = (s: string, n = 22) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const TONE = { Strong: "red", Weak: "gold", Direct: "blue", Indirect: "gold", None: "", "": "" } as const;
const SAID = { Strong: "Strong link", Weak: "Weak link", Direct: "Direct link", Indirect: "Indirect link", None: "No link found", "": "" };

/** The facts arrive at once. The local model then puts them in simple words. */
function Explain({ a, b, clear }: { a: GNode; b?: GNode; clear: () => void }) {
  const [language, setLanguage] = useState<"English" | "Tamil">("English"), models = useGet<{ models: Record<string, { ready: boolean }> }>("ai").data, smart = !!models?.models.chat?.ready;
  const get = (simple: boolean) => () => api<Why>("graph/explain", { body: { a: a.id, b: b?.id ?? "", language, simple } });
  const facts = useQuery<Why, ApiError>({ queryKey: ["why", a.id, b?.id], queryFn: get(false) }), words = useQuery<Why, ApiError>({ queryKey: ["why", a.id, b?.id, language], queryFn: get(true), enabled: smart, staleTime: Infinity, retry: false });
  const f = facts.data, w = words.data;
  return (
    <div className="why">
      <div className="why-names"><b className="break">{a.value}</b>{b && <><span>and</span><b className="break">{b.value}</b></>}</div>
      <div className="row between">{f?.strength ? <Tag tone={TONE[f.strength]}>{SAID[f.strength]}</Tag> : <span className="mute">{b ? "" : "Choose a second item to see how they connect."}</span>}<Button kind="plain" className="tiny" onClick={clear}>Clear</Button></div>
      <section className="bot">
        <div className="row between"><h3>In simple words</h3>{smart && <div className="filters small">{(["English", "Tamil"] as const).map((l) => <button key={l} aria-pressed={language === l} onClick={() => setLanguage(l)}>{l === "Tamil" ? "தமிழ்" : l}</button>)}</div>}</div>
        {smart && words.isPending ? <p className="ask-wait"><span className="spin" />The local AI is reading the facts</p> : <p>{w?.text ?? f?.text}</p>}
        <small className="mute">{w && w.engine !== "rules" ? `Written by ${w.engine} from the facts below.` : smart && words.isPending ? "" : "Taken directly from the facts, without an AI model."}</small>
      </section>
      {facts.error ? <p className="bad">{facts.error.message}</p> : f && <section><h3>The facts</h3><ul className="facts-list">{f.facts.map((x) => <li key={x}>{x}</li>)}</ul></section>}
      <div className="row">
        <Button kind="soft" onClick={() => openAsk(b ? `How are ${a.value} and ${b.value} connected?` : `Tell me more about ${a.value}`)}><MessageCircleQuestion size={18} />Ask a follow-up</Button>
        {[a, b].map((n) => n?.kind === "site" && <Link key={n.id} className="btn plain" to={`/sites/${n.ref}`}>Open {short(n.value, 20)}</Link>)}
      </div>
    </div>
  );
}

function Drawing({ nodes, edges, picked, path, focus, pick }: { nodes: GNode[]; edges: [string, string][]; picked: string[]; path: string[]; focus: boolean; pick: (id: string) => void }) {
  const key = nodes.map((n) => n.id).join("|"), start = useMemo(() => layout(nodes.map((n) => n.id), edges), [key]);
  const [moved, setMoved] = useState<Map<string, Spot>>(new Map()), [cam, setCam] = useState<{ x: number; y: number; k: number } | null>(null), [over, setOver] = useState<string | null>(null);
  const svg = useRef<SVGSVGElement>(null), grab = useRef<{ id: string | null; x: number; y: number; from: Spot; far: boolean } | null>(null);
  useEffect(() => { setMoved(new Map()); setCam(null); }, [key]);
  const at = (id: string) => moved.get(id) ?? start.get(id)!;
  const aim = focus ? path.filter((id) => start.has(id)).join("|") : "";
  const fit = useMemo(() => { const p = aim ? aim.split("|").map((id) => start.get(id)!) : [...start.values()], x = p.map((s) => s.x), y = p.map((s) => s.y), l = Math.min(...x) - 90, t = Math.min(...y) - 60, w = Math.max(...x) + 90 - l, h = Math.max(...y) + 70 - t; return { l, t, w, h }; }, [start, aim]);
  const [box, setBox] = useState({ w: 900, h: 640 });
  useEffect(() => { const el = svg.current; if (!el) return; const o = new ResizeObserver(() => setBox({ w: el.clientWidth || 900, h: el.clientHeight || 640 })); o.observe(el); return () => o.disconnect(); }, []);
  const k0 = Math.min(box.w / fit.w, box.h / fit.h, 1.5), view = cam ?? { k: k0, x: box.w / 2 - (fit.l + fit.w / 2) * k0, y: box.h / 2 - (fit.t + fit.h / 2) * k0 };
  const now = useRef(view); now.current = view;
  const zoom = (f: number, cx = box.w / 2, cy = box.h / 2) => { const v = now.current, k = Math.min(3.5, Math.max(0.25, v.k * f)); setCam({ k, x: cx - ((cx - v.x) * k) / v.k, y: cy - ((cy - v.y) * k) / v.k }); };
  useEffect(() => { const el = svg.current!; const wheel = (e: WheelEvent) => { e.preventDefault(); const r = el.getBoundingClientRect(); zoom(Math.exp(-e.deltaY / 500), e.clientX - r.left, e.clientY - r.top); }; el.addEventListener("wheel", wheel, { passive: false }); return () => el.removeEventListener("wheel", wheel); }, []);
  const down = (e: PointerEvent, id: string | null) => { e.stopPropagation(); svg.current!.setPointerCapture(e.pointerId); grab.current = { id, x: e.clientX, y: e.clientY, from: id ? at(id) : { x: view.x, y: view.y }, far: false }; };
  const move = (e: PointerEvent) => {
    const g = grab.current; if (!g) return;
    const dx = e.clientX - g.x, dy = e.clientY - g.y;
    if (!g.far && Math.hypot(dx, dy) < 5) return;
    g.far = true;
    if (g.id) { const id = g.id; setMoved((m) => new Map(m).set(id, { x: g.from.x + dx / view.k, y: g.from.y + dy / view.k })); } else setCam({ k: view.k, x: g.from.x + dx, y: g.from.y + dy });
  };
  const up = () => { const g = grab.current; grab.current = null; if (g?.id && !g.far) pick(g.id); };
  const lit = new Set(path.length ? path : picked), near = new Set(over ? edges.flatMap(([a, b]) => (a === over ? [b] : b === over ? [a] : [])).concat(over) : []);
  const faint = (id: string) => (over ? !near.has(id) : lit.size > 0 && !lit.has(id)), byId = new Map(nodes.map((n) => [n.id, n]));
  const hot = (a: string, b: string) => (picked.length ? lit.has(a) && lit.has(b) : over === a || over === b);
  return (
    <div className="web">
      <svg ref={svg} onPointerDown={(e) => down(e, null)} onPointerMove={move} onPointerUp={up} onPointerCancel={() => (grab.current = null)} role="group" aria-label={`Graph with ${nodes.length} items`}>
        <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
          {edges.map(([a, b]) => byId.has(a) && byId.has(b) && <line key={a + b} x1={at(a).x} y1={at(a).y} x2={at(b).x} y2={at(b).y} className={hot(a, b) ? "hot" : faint(a) || faint(b) ? "faint" : ""} />)}
          {nodes.map((n) => {
            const p = at(n.id), Icon = ICON[n.kind], site = n.kind === "site", r = site ? 21 : 15, on = picked.includes(n.id), fill = site ? (n.genuine ? FILL.Low[0] : FILL[n.level ?? "Low"][0]) : "#fff";
            return (
              <g key={n.id} transform={`translate(${p.x} ${p.y})`} className={`dot${on ? " on" : ""}${faint(n.id) ? " faint" : ""}`} tabIndex={0} role="button" aria-pressed={on} aria-label={`${n.kind} ${n.value}`}
                onPointerDown={(e) => down(e, n.id)} onPointerEnter={() => !grab.current && setOver(n.id)} onPointerLeave={() => setOver(null)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(n.id); } }}>
                <circle r={r + 6} className="halo" />{site ? <circle r={r} fill={fill} className="ring" /> : <rect x={-r} y={-r} width={2 * r} height={2 * r} rx={5} className="chip" />}
                <Icon x={-9} y={-9} width={18} height={18} color={site && n.level !== "Medium" ? "#fff" : "#16202e"} strokeWidth={2.2} />
                <text y={r + 15} textAnchor="middle">{short(n.value)}</text><title>{`${n.value}${site ? `, risk ${n.risk}, ${many(n.reports ?? 0, "complaint")}` : ""}`}</title>
              </g>
            );
          })}
        </g>
      </svg>
      <div className="zoom"><button onClick={() => zoom(1.3)} aria-label="Zoom in"><Plus size={18} /></button><button onClick={() => zoom(1 / 1.3)} aria-label="Zoom out"><Minus size={18} /></button><button onClick={() => { setCam(null); setMoved(new Map()); }} aria-label="Show everything" title="Show everything">All</button></div>
    </div>
  );
}

export default function GraphPage() {
  const [params, setParams] = useSearchParams(), nets = useGet<Net[]>("networks").data, asked = params.get("network"), wantA = params.get("a"), wantB = params.get("b");
  const net = asked ?? (wantA ? "all" : nets?.[0] ? String(nets[0].id) : nets ? "all" : ""), [kinds, setKinds] = useState(new Set(START)), [picked, setPicked] = useState<string[]>([]);
  const path = `graph${net === "all" ? "" : `?network=${net}`}`, q = useQuery<Graph, ApiError>({ queryKey: ["graph", net], queryFn: () => api<Graph>(path), enabled: !!net, placeholderData: keepPreviousData }), d = q.data;
  useEffect(() => { if (!d || !wantA) return; const find = (v: string | null) => d.nodes.find((n) => n.value === v)?.id; setPicked([find(wantA), find(wantB)].filter((x) => !!x) as string[]); }, [d, wantA, wantB]);
  const alive = picked.filter((id) => d?.nodes.some((n) => n.id === id)), why = useQuery<Why, ApiError>({ queryKey: ["why", alive[0], alive[1]], queryFn: () => api<Why>("graph/explain", { body: { a: alive[0], b: alive[1] ?? "" } }), enabled: !!alive[0] }).data;
  const route = alive.length === 2 ? why?.path ?? [] : [], keep = new Set([...alive, ...route]);
  const nodes = useMemo(() => d?.nodes.filter((n) => kinds.has(n.kind) || keep.has(n.id)) ?? [], [d, kinds, [...keep].join("|")]);
  const pick = (id: string) => setPicked(alive.includes(id) ? alive.filter((x) => x !== id) : alive.length === 1 ? [alive[0], id] : [id]);
  const node = (id?: string) => d?.nodes.find((n) => n.id === id), a = node(alive[0]), b = node(alive[1]);
  const count = (k: string) => d?.nodes.filter((n) => n.kind === k).length ?? 0, scams = d?.nodes.filter((n) => n.kind === "site" && !n.genuine) ?? [];
  const toggle = (k: string) => setKinds((s) => { const x = new Set(s); if (!x.delete(k)) x.add(k); return x; });
  return (
    <Page title="Knowledge graph" say={d ? <>{many(scams.length, "suspect website")}, and <Hl>what connects them</Hl>.</> : "Knowledge graph"} lead="Choose two items to see why they are connected. Drag to move, scroll to zoom.">
      {q.error ? <Failed error={q.error} again={q.refetch} /> : !d ? <Loading text="Drawing the graph" /> : (
        <>
          <div className="row between graph-tools">
            <label className="row"><span className="strong">Show</span><select value={net} onChange={(e) => { setPicked([]); setParams({ network: e.target.value }); }} aria-label="Network"><option value="all">All networks</option>{nets?.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}</select></label>
            <div className="filters kinds">{Object.keys(ICON).filter(count).map((k) => { const I = ICON[k]; return <button key={k} aria-pressed={kinds.has(k)} onClick={() => toggle(k)}><I size={15} />{d.kinds[k]}<b>{count(k)}</b></button>; })}</div>
          </div>
          {!nodes.length ? <Empty title="Nothing to draw">Add complaints, or turn on more kinds of item above.</Empty> : nodes.length > 450 ? <Empty title="Too much to draw at once">Choose one network above.</Empty> : (
            <div className="graph">
              <Drawing nodes={nodes} edges={d.edges} picked={alive} path={route} focus={!!wantA} pick={pick} />
              <div className="graph-side">
                {a ? <Explain key={`${a.id}|${b?.id ?? ""}`} a={a} b={b} clear={() => setPicked([])} /> : (
                  <div className="why">
                    <h2>Why are these linked?</h2><p>Click one item, then another. SILAMBU lists what they share and explains it in simple words.</p>
                    <ul className="graph-key"><li><i style={{ background: FILL.Critical[0] }} />Critical risk website</li><li><i style={{ background: FILL.High[0] }} />High risk website</li><li><i style={{ background: FILL.Medium[0] }} />Medium risk website</li><li><i style={{ background: FILL.Low[0] }} />Genuine or low risk website</li><li><i className="sq" />Something that websites share</li></ul>
                    <h3>Websites in this view</h3>
                    <ul className="graph-list">{[...scams].sort((x, y) => (y.risk ?? 0) - (x.risk ?? 0)).slice(0, 14).map((n) => <li key={n.id}><button onClick={() => pick(n.id)}><b className="break">{n.value}</b><small>Risk {n.risk}, {many(n.reports ?? 0, "complaint")}{n.lost ? `, ${rupees(n.lost)}` : ""}</small></button></li>)}</ul>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </Page>
  );
}
