import { Check, ChevronLeft } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, many, rupees, useDo, useGet, type Candidate, type NetFull, type Point } from "../api";
import { useCan } from "../App";
import { FILL } from "../art";
import { streetsOf } from "../city";
import { Button, Empty, Failed, Foot, Hl, Loading, Tag, toast } from "../ui";

type Step = "count" | "hunt" | "break";
type Sim = { points: string[]; stops: number[]; total: number; complaints: number; genuine_hit: string[] };
type Home = { key: string; upi: string[]; site?: NetFull["graph"]["sites"][number]; found?: Candidate };
const short = (s: string, n = 24) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);
const list = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x.at(-1)}`);
/** Name servers come in pairs with the same sites, so one of each pair is enough. */
const services = (all: Point[]) => all.filter((p, i) => (p.kind === "ip" || p.kind === "ns") && !(p.kind === "ns" && all.slice(0, i).some((o) => o.kind === "ns" && o.sites.join() === p.sites.join())));

function Plot({ home, stopped, n }: { home: Home; stopped: boolean; n: number }) {
  const s = home.site, c = home.found, name = s?.domain ?? c!.domain, img = s?.shot ? `/api/evidence/${s.shot}.png` : c?.has_picture ? `/api/networks/candidates/${c.id}.png` : "";
  const body = <><span className="pic">{img ? <img src={img} alt="" /> : <span>{c ? "Picture after you confirm" : "Offline when we visited"}</span>}</span><b>{name}</b></>;
  return (
    <motion.div className={`home${stopped ? " stopped" : ""}`} style={{ borderTopColor: s ? FILL[s.level][0] : "#ffd84d" }} initial={{ opacity: 0, y: 26, scale: 0.85 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ type: "spring", stiffness: 260, damping: 22, delay: c ? 0.1 + n * 0.16 : n * 0.03 }}>
      {s ? <Link to={`/sites/${s.id}`} aria-label={`${name}, risk ${s.risk}, ${many(s.reports, "complaint")}${stopped ? ", stopped" : ""}`}>{body}</Link> : <div className="in">{body}</div>}
      {c || s?.source === "hunt" ? <span className="badge new">New</span> : !!s?.reports && <span className="badge">{s.reports}</span>}
    </motion.div>
  );
}

/** Two rows of websites with their payment ID running between them. */
function StreetRow({ upi, lots, step, closed, stops, freeze }: { upi: string; lots: (Home | null)[]; step: Step; closed: boolean; stops: number[]; freeze: () => void }) {
  const count = lots.filter(Boolean).length, cell = (h: Home | null, i: number) => <div key={h?.key ?? `empty${i}`} className="lot">{h ? <Plot home={h} n={i} stopped={!!h.site && stops.includes(h.site.id)} /> : <span className="unseen" title="Expected, but not found yet">?</span>}</div>;
  return (
    <section className={`street-row${closed ? " closed" : ""}`} aria-label={upi || "No payment ID seen"}>
      <div className="lots">{lots.map((h, i) => (i % 2 ? null : cell(h, i)))}</div>
      <div className="tar">
        <AnimatePresence>{closed && <motion.span className="barrier" aria-hidden="true" initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} exit={{ scaleY: 0 }} transition={{ type: "spring", stiffness: 320, damping: 18 }} />}</AnimatePresence>
        {step === "break" && upi && <Button kind={closed ? "soft" : "danger"} aria-pressed={closed} onClick={freeze}>{closed ? "Open again" : "Freeze this ID"}</Button>}
        <b className="break">{upi || "No payment ID seen"}</b><span>{closed ? "closed" : many(count, "website")}</span>
      </div>
      <div className="lots">{lots.map((h, i) => (i % 2 ? cell(h, i) : null))}</div>
    </section>
  );
}

function CountSide({ net, next }: { net: NetFull; next: () => void }) {
  const c = net.count, top = Math.max(c.high, c.total) * 1.05 || 1, at = (n: number) => `${(100 * n) / top}%`;
  return (
    <>
      <p className="say">Victims told us about {many(c.seen, "website")}. We expect <Hl>{c.total}</Hl>.</p>
      <p>{c.once > 1 ? `${c.once} of the ${c.seen} were named only once. When that happens, more are usually hiding.` : "Most were named more than once, so few are likely to be hidden."} {c.left ? `The dotted plots are the ${c.left} still to find.` : "None are left to find."}</p>
      <div className="range num" aria-label={`Likely range: ${c.low} to ${c.high}`}><span className="base" /><span className="fill" style={{ left: at(c.low), width: `calc(${at(c.high)} - ${at(c.low)})` }} /><span className="pin" style={{ left: at(c.total) }} /><small style={{ left: at(c.low) }}>{c.low}</small><small style={{ left: at(c.high) }}>{c.high}</small></div>
      <Button className="big" onClick={next}>{c.left ? `Hunt for the other ${c.left}` : "Hunt for more"}</Button>
      <details><summary>How this is estimated</summary><p className="mute">{many(c.reports, "complaint")} named {many(c.seen, "website")}: {c.once} once and {c.twice} twice. The Chao1 method (1984), made for counting animals that hide, turns this into a lowest likely total. The bar shows the 95% range.</p></details>
    </>
  );
}

function HuntSide({ net, hunt, hunting, next }: { net: NetFull; hunt: () => void; hunting: boolean; next: () => void }) {
  const can = useCan()("network.hunt"), waiting = net.candidates.filter((c) => c.status === "proposed"), weak = net.candidates.filter((c) => c.status === "weak"), yes = net.candidates.filter((c) => c.status === "confirmed").length;
  const decide = useDo((v: { id: number; decision: string }) => api<NetFull>(`networks/${net.id}/candidates/${v.id}`, { body: { decision: v.decision } }), { say: (_, v) => (v.decision === "confirmed" ? "Added to the network" : "Rejected") });
  return (
    <>
      <p className="say">{hunting ? <>Searching public records…</> : waiting.length ? <>The hunt found <Hl>{many(waiting.length, "website")}</Hl> that nobody has reported.</> : net.hunted_at ? yes ? <><Hl>{many(yes, "website")}</Hl> added from the hunt.</> : <>The hunt found nothing new.</> : <>Look for websites that <Hl>nobody has reported</Hl>.</>}</p>
      {!waiting.length && <p>SILAMBU looks in public certificate records for names with {net.words.map((w) => `“${w}”`).join(" or ")}. It proposes a website only when at least two clues match.</p>}
      {can ? !waiting.length && <Button className="big" kind={net.hunted_at ? "soft" : "main"} busy={hunting} onClick={hunt}>{hunting ? "Searching" : net.hunted_at ? "Hunt again" : "Start the hunt"}</Button> : !net.hunted_at && <p className="mute">An officer or supervisor can start the hunt.</p>}
      {!hunting && !!waiting.length && (
        <div className="cands"><AnimatePresence initial={false}>
          {waiting.map((c) => (
            <motion.div key={c.id} style={{ overflow: "hidden" }} exit={{ opacity: 0, height: 0 }} transition={{ duration: 0.22 }}><div className="cand">
              <h3 className="break">{c.domain}</h3>
              <div className="row" style={{ gap: 5 }}>{c.clues.map((x) => <Tag key={x.kind} title={x.same_as ? `Same as ${x.same_as}` : undefined}>{x.label}: {short(x.value)}</Tag>)}</div>
              {can && <div className="row"><Button className="tiny" busy={decide.isPending && decide.variables?.id === c.id} disabled={decide.isPending} onClick={() => decide.mutate({ id: c.id, decision: "confirmed" })}>Confirm link</Button><Button className="tiny" kind="soft" disabled={decide.isPending} onClick={() => decide.mutate({ id: c.id, decision: "rejected" })}>Reject</Button></div>}
            </div></motion.div>
          ))}
        </AnimatePresence></div>
      )}
      {!hunting && !!net.hunted_at && !waiting.length && <Button className="big" onClick={next}>Plan how to stop them</Button>}
      {!hunting && !!weak.length && <details><summary>{many(weak.length, "similar name")} not proposed</summary><p className="mute">Only the name is similar. Genuine websites can have similar names too: {weak.map((c) => c.domain).join(", ")}.</p></details>}
    </>
  );
}

function BreakSide({ net, cut, sim, setCut, toggle }: { net: NetFull; cut: string[]; sim: Sim | null; setCut: (c: string[]) => void; toggle: (id: string) => void }) {
  const [playing, setPlaying] = useState(false), timers = useRef<number[]>([]), plan = net.plan, names = plan.points.map((id) => net.graph.points.find((p) => p.id === id)).filter((p) => !!p), who = [...new Set(names.map((p) => p.who))];
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const play = () => { setPlaying(true); setCut([]); plan.points.forEach((_, i) => timers.current.push(window.setTimeout(() => { setCut(plan.points.slice(0, i + 1)); if (i === plan.points.length - 1) setPlaying(false); }, 350 + i * 1100))); };
  return (
    <>
      <p className="say" role="status">{sim && cut.length ? <>{many(cut.length, "request closes", "requests close")} <Hl>{sim.stops.length === sim.total ? `all ${sim.total}` : `${sim.stops.length} of ${sim.total}`}</Hl> websites.</> : <>All {plan.one_by_one} websites depend on just <Hl>{many(plan.points.length, "point")}</Hl>.</>}</p>
      {sim && !!cut.length ? <p className={sim.genuine_hit.length ? "bad" : "ok"}>{sim.genuine_hit.length ? <><b className="strong">This would also stop genuine websites:</b> {list(sim.genuine_hit)}.</> : <>No genuine website is affected. {sim.stops.length > 0 && `The closed websites are named in ${many(sim.complaints, "complaint")}.`}</>}</p>
        : <p>Freeze a payment ID and its street closes. The best plan is {list(names.map((p) => p.value))}{who.length ? `. Who can act: ${list(who.map((w) => w[0].toLowerCase() + w.slice(1)))}` : ""}.</p>}
      <div className="row"><Button className="big" busy={playing} onClick={play}>Show the best plan</Button>{!!cut.length && !playing && <Button className="big" kind="soft" onClick={() => setCut([])}>Start again</Button>}</div>
      <div><h3>Other services they share</h3><div className="cuts">{services(net.graph.points).map((p) => <button key={p.id} aria-pressed={cut.includes(p.id)} onClick={() => toggle(p.id)}><span className="box">{cut.includes(p.id) && <Check size={13} strokeWidth={3} />}</span><span><b className="strong break">{p.value}</b><small>{p.label}, {many(p.sites.length, "website")}{p.genuine.length ? <b className="warn"> and {many(p.genuine.length, "genuine one")}</b> : ""}</small></span></button>)}</div></div>
      <p className="mute">A simulation only. Scammers can open a new payment ID, so keep the websites on monitoring. Nothing is sent to anyone.</p>
    </>
  );
}

const STEPS: { key: Step; name: string }[] = [{ key: "count", name: "Count" }, { key: "hunt", name: "Hunt" }, { key: "break", name: "Break" }];

function Full({ net }: { net: NetFull }) {
  const [query, setQuery] = useSearchParams(), step = (STEPS.find((s) => s.key === query.get("step"))?.key ?? "count") as Step, setStep = (s: Step) => { setQuery({ step: s }, { replace: true }); setCut([]); };
  const [cut, setCutState] = useState<string[]>([]), [sim, setSim] = useState<Sim | null>(null), latest = useRef(0);
  const setCut = (c: string[]) => {
    setCutState(c);
    const me = ++latest.current;
    if (!c.length) return setSim(null);
    api<Sim>(`networks/${net.id}/simulate`, { body: { points: c } }).then((r) => { if (me === latest.current) setSim(r); }).catch((e) => toast(e.message, true));
  };
  const toggle = (id: string) => setCut(cut.includes(id) ? cut.filter((x) => x !== id) : [...cut, id]);
  const hunt = useDo(async () => { const [r] = await Promise.all([api<NetFull>(`networks/${net.id}/hunt`, { method: "POST" }), new Promise((ok) => setTimeout(ok, 1500))]); return r; }, { say: (r) => `${r.hunt!.searched} addresses checked, ${r.hunt!.already_known} already on file` });
  useEffect(() => { document.title = `${net.name} | SILAMBU`; }, [net.name]);

  const waiting = step === "count" || hunt.isPending ? [] : net.candidates.filter((c) => c.status === "proposed");
  const homes: Home[] = [...net.graph.sites.map((s) => ({ key: `s${s.id}`, upi: s.upi, site: s })), ...waiting.map((c) => ({ key: `c${c.id}`, upi: c.upi ? [c.upi] : [], found: c }))];
  // In the last step only the websites on file matter, so the dotted plots go away.
  const streets = streetsOf(homes, step === "break" ? 0 : Math.max(0, net.count.total - homes.length)), shared = net.graph.points.filter((p) => p.kind === "ip" && p.genuine.length);
  return (
    <>
      <div className="beat">
        <section className="side">
          <div><Link className="crumb" to="/"><ChevronLeft size={16} />Whole map</Link><h1>{net.name}</h1><p className="mute">{many(net.count.reports, "complaint")}, {rupees(net.lost)} lost</p></div>
          <div className="steps3" role="tablist" aria-label="Steps">{STEPS.map((s) => <button key={s.key} role="tab" aria-selected={step === s.key} onClick={() => setStep(s.key)}>{step === s.key && <motion.i layoutId="step3" transition={{ duration: 0.22 }} />}<span>{s.name}</span></button>)}</div>
          {step === "count" ? <CountSide net={net} next={() => setStep("hunt")} /> : step === "hunt" ? <HuntSide net={net} hunting={hunt.isPending} hunt={() => hunt.mutate(undefined)} next={() => setStep("break")} /> : <BreakSide net={net} cut={cut} sim={sim} setCut={setCut} toggle={toggle} />}
        </section>
        <section className={`scene${hunt.isPending ? " hunting" : ""}`} aria-label="Streets of this network">
          <div className="streets">{streets.map((s) => <StreetRow key={s.upi} upi={s.upi} lots={s.lots} step={step} closed={!!s.upi && cut.includes(`upi:${s.upi}`)} stops={step === "break" ? sim?.stops ?? [] : []} freeze={() => toggle(`upi:${s.upi}`)} />)}</div>
          <p className="hint">Each street is a payment ID. Each building is a website that collects money through it. The black number shows complaints.</p>
          {shared.map((p) => <div key={p.id} className="spared"><b className="strong">Genuine, left alone</b><p>{list(p.genuine)} {p.genuine.length > 1 ? "use" : "uses"} server {p.value}, like {many(p.sites.length, "website")} here. No other clue matches, so the best plan does not touch that server.</p></div>)}
        </section>
      </div>
      <Foot />
    </>
  );
}

export default function NetworkPage() {
  const { id } = useParams(), q = useGet<NetFull>(`networks/${id}`);
  if (q.error) return q.error.status === 404 ? <Empty title="This network was merged or removed"><Link to="/networks">See all networks</Link></Empty> : <Failed error={q.error} again={q.refetch} />;
  return q.data ? <Full key={q.data.id} net={q.data} /> : <Loading />;
}
