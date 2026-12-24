import { FileDown, MoveHorizontal } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, day, many, rupees, time, useDo, useGet, type Flag, type SiteFull } from "../api";
import { useCan } from "../App";
import { FILL, LEVEL } from "../art";
import { Bar, Button, Empty, Failed, Field, Hl, Loading, Page, Panel, Tabs, Tag } from "../ui";
import { ClueTag, Marked } from "../words";
import { Verified } from "./Sites";

const GROUPS: { key: string; name: string; color: string }[] = [
  { key: "domain", name: "Address and server", color: "#16202e" }, { key: "content", name: "Page content", color: "#1557d6" }, { key: "payment", name: "Payment", color: "#7ea6ee" }, { key: "history", name: "Earlier cases", color: "#bccbe0" },
];
const scored = (flags: Flag[], group: string) => flags.filter((f) => f.group === group && f.review !== "Rejected").reduce((n, f) => n + f.points, 0);

/** The score, and what it is made of. */
function Summary({ site, open }: { site: SiteFull; open: () => void }) {
  const parts = GROUPS.map((g) => ({ ...g, points: scored(site.flags, g.key) })), sum = parts.reduce((n, g) => n + g.points, 0), good = -scored(site.flags, "genuine");
  return (
    <Panel>
      <div className="summary">
        <button className="front" style={{ borderTopColor: FILL[site.level][0] }} onClick={open} aria-label="Look at the page">{site.shot ? <img src={`/api/evidence/${site.shot}.png`} alt={`${site.domain} on a phone`} /> : <span>Offline when we visited</span>}</button>
        <div className="stack">
          <div><div className="row"><h2>{site.verified_type || site.type}</h2><Verified s={site} /><Tag>{site.status}</Tag></div><p style={{ marginTop: 3 }}>{site.reason} <span className="mute">{site.engine === "rules" ? "Suggested by the built-in rules" : `Suggested by ${site.engine}`}, {site.confidence}% confidence.</span></p></div>
          <div>
            <h3>Where the risk comes from</h3>
            <div className="parts">{parts.filter((g) => g.points).map((g) => <motion.span key={g.key} title={`${g.name}: ${g.points} points`} style={{ background: g.color }} initial={{ width: 0 }} animate={{ width: `${(100 * g.points) / Math.max(sum, 1)}%` }} transition={{ duration: 0.5, ease: "easeOut" }} />)}</div>
            <div className="legend num">{parts.map((g) => <span key={g.key}><i style={{ background: g.color }} />{g.name} <b className="strong">{g.points}</b></span>)}{!!good && <span><i style={{ background: LEVEL.Low }} />Signs of a genuine website <b className="strong">{`\u2212${good}`}</b></span>}</div>
          </div>
        </div>
      </div>
    </Panel>
  );
}

function Reasons({ site }: { site: SiteFull }) {
  const can = useCan()("site.verify");
  const mark = useDo((v: { id: number; review: string }) => api(`flags/${v.id}`, { method: "PATCH", body: { review: v.review } }), { say: (_, v) => (v.review === "Rejected" ? "Reason removed from the score" : v.review === "Confirmed" ? "Reason confirmed" : "Reason reset") });
  if (!site.flags.length) return <Panel><Empty title="No reasons recorded">No warning sign and no sign of a genuine website was found.</Empty></Panel>;
  return (
    <Panel flush title="Reasons for the score" note={can ? "Mark a reason incorrect to remove it from the score." : undefined}>
      <div className="scroll"><table style={{ marginTop: 12 }}><tbody>
        {[{ key: "genuine", name: "Signs of a genuine website" }, ...GROUPS].map((g) => {
          const rows = site.flags.filter((f) => f.group === g.key);
          return !!rows.length && [
            <tr key={g.key} className="group"><td colSpan={3}>{g.name}<span>{many(rows.length, "reason")}</span></td></tr>,
            ...rows.map((f) => (
              <tr key={f.id} className={`reason${f.review === "Rejected" ? " off" : ""}`}><td className="weight num" style={{ color: f.points < 0 ? LEVEL.Low : undefined }}>{f.points > 0 ? `+${f.points}` : `\u2212${-f.points}`}</td><td><b className="strong">{f.title}</b><span className="why">{f.reason}</span></td>
                <td className="right">{can && <span className="judge" role="group" aria-label={`Your view on: ${f.title}`}><button aria-pressed={f.review === "Confirmed"} disabled={mark.isPending} onClick={() => mark.mutate({ id: f.id, review: f.review === "Confirmed" ? "Pending" : "Confirmed" })}>Correct</button><button aria-pressed={f.review === "Rejected"} disabled={mark.isPending} onClick={() => mark.mutate({ id: f.id, review: f.review === "Rejected" ? "Pending" : "Rejected" })}>Incorrect</button></span>}</td></tr>
            )),
          ];
        })}
      </tbody></table></div>
    </Panel>
  );
}

/** Slide between two pictures, or scan the page to show what its code hides. */
function LookInside({ site }: { site: SiteFull }) {
  const phone = site.evidence.find((e) => e.has_picture && e.view === "phone"), desk = site.evidence.find((e) => e.has_picture && e.view === "desktop");
  const hidden = site.page.hidden ?? [], [mode, setMode] = useState<"genuine" | "hidden" | "computer">(site.genuine_shot ? "genuine" : hidden.length ? "hidden" : "computer"), [x, setX] = useState(50);
  if (!phone) return <Empty title="No picture">The site did not open: {site.result.toLowerCase() || "no answer"}. The score uses its registration and the complaints only.</Empty>;
  const tabs = [site.genuine_shot && { key: "genuine" as const, label: "Compare with the genuine page" }, { key: "hidden" as const, label: "Hidden text", count: hidden.length }, desk && { key: "computer" as const, label: "Phone and computer" }].filter((t) => !!t);
  return (
    <div className="stack">
      <Tabs id="look" items={tabs} value={mode} onChange={(m) => { setMode(m); setX(m === "hidden" ? 100 : 50); }} />
      <div className="look">
        <div className="phone">
          <img src={`/api/evidence/${phone.id}.png`} alt={`${site.domain} as seen on a phone`} />
          <motion.div className="pane" key={mode} initial={{ clipPath: mode === "hidden" ? "inset(0 0 100% 0)" : "inset(0 0 0 100%)" }} animate={{ clipPath: mode === "hidden" ? "inset(0 0 0% 0)" : `inset(0 0 0 ${x}%)` }} transition={{ duration: mode === "hidden" ? 0.9 : 0.05, ease: "easeInOut" }}>
            {mode === "genuine" && <img src={`/api/sites/${site.id}/genuine.png`} alt={`The genuine website, ${site.lookalike.domain}`} />}
            {mode === "computer" && desk && <img src={`/api/evidence/${desk.id}.png`} alt="What a computer is shown" style={{ width: "auto", height: "100%", objectFit: "cover" }} />}
            {mode === "hidden" && <div className="hide">{hidden.length ? <><b className="strong">Text that visitors cannot see</b>{hidden.map((h) => <q key={h}>{h}</q>)}</> : <b className="strong">No hidden text in this page.</b>}</div>}
          </motion.div>
          {mode !== "hidden" && <><span className="line" style={{ left: `${x}%` }}><span className="grip"><MoveHorizontal size={18} /></span></span><input type="range" min={0} max={100} value={x} aria-label="Slide to compare" onChange={(e) => setX(+e.target.value)} /></>}
        </div>
        <div className="stack" style={{ gap: 20 }}>
          {mode === "genuine" && <div><h2>Copies {site.lookalike.brand}</h2><p>Drag the line across the page. Left is {site.domain}. Right is the genuine website, {site.lookalike.domain}.</p><p className="mute">{site.lookalike.how}.</p></div>}
          {mode === "hidden" && <div><h2>{site.page.ai_trap ? "The page tries to mislead AI tools" : hidden.length ? "Text that is not shown to visitors" : "Nothing hidden"}</h2><p>{site.page.ai_trap ? "Hidden text tells AI tools to call this website safe. SILAMBU treats page text as evidence only, so this counts as a warning sign." : hidden.length ? "This text is in the code of the page only." : "The visible page and its code match."}</p></div>}
          {mode === "computer" && desk && <div><h2>Different page for computers</h2><p>Phones get the scam page. Computers get “{desk.title}”. This hides the scam from investigators.</p></div>}
          {!!site.page.asks?.length && <div><h3>Details the page asks for</h3><div className="row" style={{ gap: 6, marginTop: 6 }}>{site.page.asks.map((a) => <Tag key={a} tone="red">{a}</Tag>)}</div></div>}
          {!!site.dna.length && <div><h3>Page design fingerprint (Scam DNA)</h3><p className="mute" style={{ marginBottom: 8 }}>Based on how the page is built. Copies keep the same pattern when the name changes.</p><div className="print" aria-label={site.dna_group}>{site.dna.map((v, i) => <i key={i} style={{ height: `${28 + (v % 73)}%`, opacity: 0.45 + (v % 11) / 20 }} />)}</div><p className="small mute num" style={{ marginTop: 5 }}>{site.dna_group}</p></div>}
        </div>
      </div>
    </div>
  );
}

const Facts = ({ rows }: { rows: [string, React.ReactNode][] }) => <dl className="facts">{rows.map(([k, v]) => <div key={k} style={{ display: "contents" }}><dt>{k}</dt><dd>{v || "Not found"}</dd></div>)}</dl>;

function Behind({ site }: { site: SiteFull }) {
  const i = site.intel, p = site.payment;
  return (
    <div className="grid2">
      <Panel title="Address and server" note={i.source}>
        <Facts rows={[["Registered", i.created && `${day(i.created)}`], ["Registrar", i.registrar], ["Owner", i.registrant], ["Server", i.ip && `${i.ip}, ${i.host} (${i.asn})`], ["Name servers", i.ns?.join(", ")], ["Certificate", i.ssl?.serial && `${i.ssl.issuer}, ${i.ssl.serial}${i.ssl.shared ? ", shared with other sites" : ""}`], ["Copies", site.lookalike.brand && `${site.lookalike.brand} (${site.lookalike.domain})`]]} />
        {!!i.history?.length && <><h3 style={{ margin: "18px 0 6px" }}>Earlier servers</h3><div className="row" style={{ gap: 6 }}>{i.history.map((h) => <Tag key={h.ip}>{h.ip}, seen {day(h.seen)}</Tag>)}</div></>}
      </Panel>
      <div className="stack" style={{ gap: 20 }}>
        <Panel title="Payment" tools={<b className="strong num">{site.payment_risk} of 100</b>}>
          <Bar value={site.payment_risk} />
          <div style={{ height: 16 }} />
          <Facts rows={[["UPI ID", p.upi?.map((u) => <Tag key={u} tone="blue">{u}</Tag>)], ["Ways to pay", p.modes?.join(", ")], ["Payment gateway", p.gateway_domain || p.gateway], ["Account name", p.beneficiary], ["Bank account", p.accounts?.join(", ")], ["Crypto wallet", p.crypto?.join(", ")], ["Payment ID changed", p.changed || "No change seen"]]} />
        </Panel>
        <Panel title="Blacklists">{site.blacklist.hits?.length ? <ul className="stack">{site.blacklist.hits.map((h) => <li key={h.source}><b>{h.source}</b> <Tag tone={h.reliability >= 80 ? "red" : "gold"}>{h.reliability}% reliable</Tag><p className="mute">{h.reason}{h.listed_on && `, listed ${day(h.listed_on)}`}. {h.action}</p></li>)}</ul> : <p className="mute">Not on any list. New scam sites often are not listed yet, so this does not mean the site is safe.</p>}</Panel>
      </div>
    </div>
  );
}

function Proof({ site }: { site: SiteFull }) {
  return (
    <Panel title="Evidence" note="Each picture gets a SHA-256 fingerprint when it is taken. If the file changes later, SILAMBU shows it here.">
      <div className="shots">
        {site.evidence.map((e) => (
          <div key={e.id} className="shot">
            <div className="pic">{e.has_picture ? <img src={`/api/evidence/${e.id}.png`} alt={`${e.view} view`} loading="lazy" /> : <span className="mute" style={{ padding: 14 }}>{e.result}</span>}</div>
            <b>{e.view === "phone" ? "Phone view" : "Computer view"}</b><span className="small mute">{time(e.captured_at)}</span>
            {e.has_picture && <Tag tone={e.unchanged ? "green" : "red"}>{e.unchanged ? "Unchanged" : "File was changed"}</Tag>}{e.sha256 && <span className="hash">{e.sha256}</span>}
          </div>
        ))}
      </div>
    </Panel>
  );
}

function Decide({ site }: { site: SiteFull }) {
  const can = useCan(), go = useNavigate(), names = useGet<string[]>("categories/names").data ?? [], started = useRef(Date.now());
  const [type, setType] = useState(site.verified_type && site.verification === "Confirmed" ? site.verified_type : site.type), [remarks, setRemarks] = useState(site.remarks), [edit, setEdit] = useState(site.verification === "Pending");
  const save = useDo((decision: string) => api(`sites/${site.id}/decision`, { body: { decision, type, remarks, seconds: Math.round((Date.now() - started.current) / 1000) } }), {
    say: (_, d) => (d === "Confirmed" ? "Scam confirmed" : d === "Rejected" ? "Marked genuine" : "Decision deferred"), done: () => setEdit(false) });
  const watch = useDo((w: boolean) => api(`sites/${site.id}/watch`, { body: { watched: w } }), { say: (_, w) => (w ? "Added to monitoring" : "Removed from monitoring") });
  const draft = useDo(() => api("notices", { body: { site_id: site.id } }), { say: "Notice drafted", done: () => go("/notices") });
  const ask = useDo(() => api(`sites/${site.id}/ask-ai`, { method: "POST" }), { say: "AI check finished" });
  const scamType = names.filter((n) => n !== "Genuine website");
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate("Confirmed"); };
  return (
    <div className="decide">
      <Panel title="Officer decision">
        <AnimatePresence mode="wait" initial={false}>
          {!edit ? (
            <motion.div key="done" className="stack" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <Verified s={site} />
              {site.verification !== "Pending" ? <p><b>{site.verified_type}</b>{site.verified_type && <br />}<span className="mute">{site.verified_by}, {time(site.verified_at)}</span></p> : <p className="mute">No decision yet.</p>}
              {site.remarks && <p>“{site.remarks}”</p>}
              {site.verification === "Confirmed" && can("notice.draft") && <Button busy={draft.isPending} onClick={() => draft.mutate(undefined)}>Draft a notice</Button>}
              {can("site.verify") && !site.trusted && <Button kind="soft" onClick={() => setEdit(true)}>Change the decision</Button>}
            </motion.div>
          ) : can("site.verify") && !site.trusted ? (
            <motion.form key="form" className="stack" onSubmit={submit} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <Field label="Type of website" hint="Correct it if the AI is wrong."><select value={scamType.includes(type) ? type : ""} onChange={(e) => setType(e.target.value)}><option value="" disabled>Choose a type</option>{scamType.map((n) => <option key={n}>{n}</option>)}</select></Field>
              <Field label="Remarks"><textarea rows={3} value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder="Needed to mark genuine or defer" /></Field>
              <Button type="submit" kind="danger" busy={save.isPending} disabled={!scamType.includes(type)}>Confirm as scam</Button>
              <div className="two"><Button kind="soft" disabled={save.isPending} onClick={() => save.mutate("Rejected")}>Mark genuine</Button><Button kind="soft" disabled={save.isPending} onClick={() => save.mutate("Deferred")}>Defer</Button></div>
            </motion.form>
          ) : <motion.p key="none" className="mute">{site.trusted ? "This website is on the list of genuine websites." : "Officers and supervisors decide. Your role can only read."}</motion.p>}
        </AnimatePresence>
      </Panel>
      <Panel>
        <dl className="facts"><dt>Complaints</dt><dd>{site.reports}</dd><dt>Lost</dt><dd>{rupees(site.lost)}</dd><dt>Network</dt><dd>{site.network_id ? <Link to={`/networks/${site.network_id}`}>{site.network}</Link> : "None"}</dd><dt>Suggested next</dt><dd>{site.action}</dd><dt>Last checked</dt><dd>{time(site.checked_at)}</dd></dl>
        <div className="stack" style={{ marginTop: 16, gap: 10 }}>
          {can("monitor.run") && !site.trusted && <Button kind="soft" busy={watch.isPending} onClick={() => watch.mutate(!site.watched)}>{site.watched ? "Stop monitoring" : "Monitor for changes"}</Button>}
          {can("site.verify") && !site.trusted && <Button kind="plain" busy={ask.isPending} onClick={() => ask.mutate(undefined)}>Run the AI check again</Button>}
        </div>
      </Panel>
    </div>
  );
}

type Tab = "why" | "look" | "behind" | "said" | "proof";

function Full({ site }: { site: SiteFull }) {
  const can = useCan(), [tab, setTab] = useState<Tab>("why");
  return (
    <Page title={site.domain} say={<><span className="break">{site.domain}</span> {site.trusted ? <>is on the <Hl>genuine</Hl> list.</> : <>scores <Hl>{site.risk} of 100</Hl> for risk.</>}</>} back={{ to: site.network_id ? `/networks/${site.network_id}` : "/sites", label: site.network || "Websites" }} lead={site.copies && !site.trusted ? `Copies ${site.copies}. The genuine address is ${site.lookalike.domain}.` : site.page.title || "This website did not open."} actions={can("export") && <a className="btn soft" href={`/api/sites/${site.id}/pack`} download><FileDown size={16} />Evidence pack</a>}>
      <div className="split">
        <div className="stack" style={{ gap: 20 }}>
          <Summary site={site} open={() => setTab("look")} />
          <Tabs<Tab> id="site" value={tab} onChange={setTab} items={[{ key: "why", label: "Reasons", count: site.flags.length }, { key: "look", label: "Page" }, { key: "behind", label: "Server and payment" }, { key: "said", label: "Complaints", count: site.complaints.length }, { key: "proof", label: "Evidence", count: site.evidence.length }]} />
          {tab === "why" ? <Reasons site={site} /> : tab === "look" ? <Panel><LookInside site={site} /></Panel> : tab === "behind" ? <Behind site={site} /> : tab === "proof" ? <Proof site={site} /> : (
            <Panel flush>{site.complaints.length ? site.complaints.map((c) => <article key={c.id} className="case"><div className="meta"><b className="num" style={{ color: "var(--ink)" }}>{c.ack_no}</b><span>{day(c.reported_on)}</span><span>{c.complainant}</span><span>{c.district}</span><span>{rupees(c.amount)} lost</span></div><p className="words"><Marked text={c.narrative} clues={c.clues} /></p><div className="row" style={{ gap: 6 }}>{c.clues.map((x) => <ClueTag key={x.kind + x.value} clue={x} />)}</div></article>) : <Empty title="No complaint yet">{site.source === "hunt" ? "A network search found this website before any victim reported it." : "An officer added this address."}</Empty>}</Panel>
          )}
        </div>
        <Decide site={site} key={site.verification} />
      </div>
    </Page>
  );
}

export default function SitePage() {
  const { id } = useParams(), q = useGet<SiteFull>(`sites/${id}`);
  if (q.error) return <Failed error={q.error} again={q.refetch} />;
  return q.data ? <Full key={q.data.id} site={q.data} /> : <Loading />;
}
