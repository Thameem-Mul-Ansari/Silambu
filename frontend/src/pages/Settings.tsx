import { useState, type FormEvent } from "react";
import { api, day, time, useDo, useGet, type Me, type Role } from "../api";
import { ROLE, useCan, useMe } from "../App";
import { Check } from "lucide-react";
import { Button, Failed, Field, Loading, Modal, Page, Panel, Tabs, Tag } from "../ui";

type Rule = { code: string; group: string; title: string; points: number; enabled: boolean; custom: boolean; keywords: string };
type Category = { id: number; website_type: string; fraud_type: string; keywords: string; justification: string; provisions: string; enabled: boolean };
type List = { id: number; name: string; reliability: number; enabled: boolean; entries: { id: number; domain: string; reason: string; listed_on: string | null; action: string }[] };
type All = { values: Record<string, Record<string, number | string>>; rules: Rule[]; categories: Category[]; blacklists: List[] };
type Ai = { online: boolean; note: string; url: string; mode: string; models: Record<string, { name: string; ready: boolean }> };

const GROUP: Record<string, string> = { domain: "Address and server", content: "Page content", payment: "Payment", history: "Earlier cases", genuine: "Signs of a genuine site" };
const LABEL: Record<string, [string, string]> = {
  medium: ["Medium starts at", ""], high: ["High starts at", ""], critical: ["Critical starts at", ""], full_website: ["Points for a score of 100", "Total red-flag points that count as 100"], full_payment: ["Payment points for 100", ""], min_confidence: ["Ask an officer below", "AI confidence in %"],
  min_clues: ["Clues needed for a link", "At least 2"], dna_match: ["Design match for Scam DNA", "From 0.3 to 1"], harm_cost: ["Cost of hurting a genuine site", "Higher means more careful cuts"], unit: ["Unit name", ""], address: ["Address", ""], state: ["State", ""], ref_prefix: ["Reference prefix", ""],
};

function Values({ name, title, note, values, edit }: { name: string; title: string; note: string; values: Record<string, number | string>; edit: boolean }) {
  const [v, set] = useState(values), save = useDo(() => api(`settings/${name}`, { method: "PUT", body: v }), { say: "Saved. Every website was scored again" });
  return (
    <Panel title={title} note={note}>
      <form className="stack" onSubmit={(e: FormEvent) => { e.preventDefault(); save.mutate(undefined); }}>
        <div className="grid2" style={{ gap: 14 }}>{Object.entries(v).map(([k, x]) => <Field key={k} label={LABEL[k]?.[0] ?? k} hint={LABEL[k]?.[1]}><input disabled={!edit} type={typeof x === "number" ? "number" : "text"} step="any" value={x} onChange={(e) => set({ ...v, [k]: typeof x === "number" ? +e.target.value : e.target.value })} /></Field>)}</div>
        {edit && <Button type="submit" busy={save.isPending} style={{ justifySelf: "start" }}>Save</Button>}
      </form>
    </Panel>
  );
}

function RuleRow({ r, edit }: { r: Rule; edit: boolean }) {
  const [points, set] = useState(r.points);
  const save = useDo((x: Partial<Rule>) => api(`rules/${r.code}`, { method: "PUT", body: { points, enabled: r.enabled, keywords: r.keywords, ...x } }), { say: "Rule saved. Every website was scored again" }), remove = useDo(() => api(`rules/${r.code}`, { method: "DELETE" }), { say: "Rule removed" });
  return (
    <div className="rule" style={{ opacity: r.enabled ? 1 : 0.55 }}>
      <span className="row">{r.title}{r.custom && <><Tag tone="blue">Added here</Tag>{edit && <Button kind="plain" className="tiny" onClick={() => remove.mutate(undefined)}>Remove</Button>}</>}</span>
      <input type="number" aria-label={`Points for ${r.title}`} disabled={!edit || save.isPending} value={points} onChange={(e) => set(+e.target.value)} onBlur={() => points !== r.points && save.mutate({})} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
      <button className="switch" role="switch" aria-checked={r.enabled} aria-label={`Use ${r.title}`} disabled={!edit || save.isPending} onClick={() => save.mutate({ enabled: !r.enabled })}>{r.enabled ? "On" : "Off"}<i /></button>
    </div>
  );
}

function Rules({ d, edit }: { d: All; edit: boolean }) {
  const [open, setOpen] = useState(false), [n, set] = useState({ title: "", group: "content", points: 6, keywords: "" });
  const add = useDo(() => api("rules", { body: n }), { say: "Rule added. Every website was scored again", done: () => { setOpen(false); set({ title: "", group: "content", points: 6, keywords: "" }); } });
  return (
    <div className="stack" style={{ gap: 20 }}>
      <Values name="scoring" title="Risk levels" note="The score is red-flag points minus genuine signs, on a scale of 0 to 100." values={d.values.scoring} edit={edit} />
      {Object.entries(GROUP).map(([g, name]) => <Panel key={g} title={name} tools={g === "content" && edit ? <Button onClick={() => setOpen(true)}>Add a word rule</Button> : undefined}>{d.rules.filter((r) => r.group === g).map((r) => <RuleRow key={r.code} r={r} edit={edit} />)}</Panel>)}
      <Modal open={open} close={() => setOpen(false)} title="Add a word rule">
        <form className="stack" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}>
          <Field label="Name"><input required minLength={3} value={n.title} onChange={(e) => set({ ...n, title: e.target.value })} placeholder="Lucky draw" /></Field>
          <div className="grid2" style={{ gap: 14 }}><Field label="Group"><select value={n.group} onChange={(e) => set({ ...n, group: e.target.value })}><option value="content">Page content</option><option value="payment">Payment</option></select></Field><Field label="Points"><input type="number" min={1} max={100} value={n.points} onChange={(e) => set({ ...n, points: +e.target.value })} /></Field></div>
          <Field label="Words to look for" hint="One word or phrase on each line. Any language."><textarea required rows={4} value={n.keywords} onChange={(e) => set({ ...n, keywords: e.target.value })} placeholder={"lucky draw\nspin the wheel"} /></Field>
          <Button type="submit" busy={add.isPending}>Add rule</Button>
        </form>
      </Modal>
    </div>
  );
}

function Types({ d, edit }: { d: All; edit: boolean }) {
  const [c, set] = useState<Category | null>(null);
  const save = useDo((x: Category) => (x.id ? api(`categories/${x.id}`, { method: "PUT", body: x }) : api("categories", { body: x })), { say: "Fraud type saved", done: () => set(null) });
  return (
    <Panel title="Types of fraud" note="These appear in the decision form. The law text goes into the notice." tools={edit && <Button onClick={() => set({ id: 0, website_type: "", fraud_type: "", keywords: "", justification: "", provisions: "", enabled: true })}>Add a type</Button>}>
      <div className="scroll"><table><thead><tr><th>Type of website</th><th>Fraud</th><th>Law</th><th /></tr></thead><tbody>{d.categories.map((x) => <tr key={x.id} style={{ opacity: x.enabled ? 1 : 0.5 }}><td><b>{x.website_type}</b></td><td>{x.fraud_type}</td><td className="small mute" style={{ maxWidth: 380 }}>{x.provisions}</td><td>{edit && <Button kind="soft" className="tiny" onClick={() => set(x)}>Edit</Button>}</td></tr>)}</tbody></table></div>
      <Modal open={!!c} close={() => set(null)} title={c?.id ? c.website_type : "Add a type"}>
        {c && <form className="stack" onSubmit={(e) => { e.preventDefault(); save.mutate(c); }}>
          {!c.id && <Field label="Type of website"><input required minLength={3} value={c.website_type} onChange={(e) => set({ ...c, website_type: e.target.value })} /></Field>}
          <Field label="Fraud"><input value={c.fraud_type} onChange={(e) => set({ ...c, fraud_type: e.target.value })} /></Field>
          <Field label="Words that point to this type" hint="One on each line"><textarea rows={4} value={c.keywords} onChange={(e) => set({ ...c, keywords: e.target.value })} /></Field>
          <Field label="Nature of the unlawful act"><textarea rows={2} value={c.justification} onChange={(e) => set({ ...c, justification: e.target.value })} /></Field>
          <Field label="Statutory provisions"><textarea rows={2} value={c.provisions} onChange={(e) => set({ ...c, provisions: e.target.value })} /></Field>
          <label className="row"><input type="checkbox" checked={c.enabled} onChange={(e) => set({ ...c, enabled: e.target.checked })} /> Use this type</label>
          <Button type="submit" busy={save.isPending}>Save type</Button>
        </form>}
      </Modal>
    </Panel>
  );
}

function Lists({ d, edit }: { d: All; edit: boolean }) {
  const [to, setTo] = useState<number | null>(null), [domains, setDomains] = useState(""), [reason, setReason] = useState(""), [name, setName] = useState("");
  const add = useDo(() => api<{ added: number }>(`blacklists/${to}/entries`, { body: { domains, reason } }), { say: (r) => `${r.added} added. Every website was scored again`, done: () => { setTo(null); setDomains(""); setReason(""); } });
  const change = useDo((b: List) => api(`blacklists/${b.id}`, { method: "PUT", body: { reliability: b.reliability, enabled: b.enabled } }), { say: "List saved" }), remove = useDo((id: number) => api(`blacklist-entries/${id}`, { method: "DELETE" }), { say: "Entry removed" }), create = useDo(() => api("blacklists", { body: { name } }), { say: "List added", done: () => setName("") });
  return (
    <div className="stack" style={{ gap: 20 }}>
      {d.blacklists.map((b) => (
        <Panel key={b.id} title={b.name} note={`${b.reliability}% reliable. ${b.reliability >= 80 ? "A match counts as confirmed." : b.reliability >= 50 ? "A match counts as reported." : "A match counts only as suspected."}`} tools={edit && <div className="row"><button className="switch" style={{ width: "auto" }} role="switch" aria-checked={b.enabled} onClick={() => change.mutate({ ...b, enabled: !b.enabled })}>In use<i /></button><Button kind="soft" onClick={() => setTo(b.id)}>Add sites</Button></div>}>
          <div className="scroll"><table><tbody>{b.entries.map((e) => <tr key={e.id}><td><b className="break">{e.domain}</b></td><td>{e.reason}</td><td className="mute small">{day(e.listed_on)}</td><td>{e.action}</td><td>{edit && <Button kind="plain" className="tiny" onClick={() => remove.mutate(e.id)}>Remove</Button>}</td></tr>)}</tbody></table></div>
        </Panel>
      ))}
      {edit && <Panel title="Add another list"><form className="row" onSubmit={(e) => { e.preventDefault(); create.mutate(undefined); }}><input required minLength={3} aria-label="List name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Name of the list" style={{ maxWidth: 320 }} /><Button type="submit" busy={create.isPending}>Add list</Button></form></Panel>}
      <Modal open={to !== null} close={() => setTo(null)} title="Add sites to the list"><form className="stack" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}><Field label="Website addresses" hint="One on each line. You can paste a long list."><textarea required rows={6} value={domains} onChange={(e) => setDomains(e.target.value)} /></Field><Field label="Reason"><input value={reason} onChange={(e) => setReason(e.target.value)} /></Field><Button type="submit" busy={add.isPending}>Add to list</Button></form></Modal>
    </div>
  );
}

type Draft = { id: number; email: string; name: string; rank: string; role: Role; active: boolean; password: string };
const CAN: Record<string, string> = { "case.read": "See cases", "pii.read": "See victim names and phones", "complaint.upload": "Upload complaints", "site.verify": "Decide on sites", "network.hunt": "Hunt for sites", "notice.draft": "Draft notices", "notice.approve": "Approve notices", "monitor.run": "Run monitoring", export: "Download data", "rules.edit": "Change rules", "users.manage": "Manage people", "audit.read": "Read the history", "demo.reset": "Reset sample data" };

function People() {
  const q = useGet<{ items: Me[]; matrix: Record<string, Role[]> }>("users"), [u, set] = useState<Draft | null>(null);
  const save = useDo((x: Draft) => (x.id ? api(`users/${x.id}`, { method: "PUT", body: x }) : api("users", { body: x })), { say: "Person saved", done: () => set(null) });
  if (!q.data) return q.error ? <Failed error={q.error} /> : <Loading />;
  const roles = Object.keys(ROLE) as Role[];
  return (
    <div className="stack" style={{ gap: 20 }}>
      <Panel title="People" tools={<Button onClick={() => set({ id: 0, email: "", name: "", rank: "", role: "officer", active: true, password: "" })}>Add a person</Button>}>
        <div className="scroll"><table><tbody>{q.data.items.map((x) => <tr key={x.id} style={{ opacity: x.active ? 1 : 0.5 }}><td><b>{x.name}</b><br /><span className="mute small">{x.rank}</span></td><td>{x.email}</td><td>{ROLE[x.role]}{!x.active && ", disabled"}</td><td><Button kind="soft" className="tiny" onClick={() => set({ ...x, password: "" })}>Edit</Button></td></tr>)}</tbody></table></div>
      </Panel>
      <Panel title="Who can do what" note="The server checks these on every request, not only the screen."><div className="scroll"><table className="matrix"><thead><tr><th>Permission</th>{roles.map((r) => <th key={r}>{ROLE[r]}</th>)}</tr></thead><tbody>{Object.entries(q.data.matrix).map(([p, r]) => <tr key={p}><td>{CAN[p] ?? p}</td>{roles.map((x) => <td key={x} aria-label={r.includes(x) ? "Yes" : "No"}>{r.includes(x) ? <Check size={18} strokeWidth={2.6} /> : <span className="mute">–</span>}</td>)}</tr>)}</tbody></table></div></Panel>
      <Modal open={!!u} close={() => set(null)} title={u?.id ? u.name : "Add a person"}>
        {u && <form className="stack" onSubmit={(e) => { e.preventDefault(); save.mutate(u); }}>
          <Field label="Email"><input type="email" required disabled={!!u.id} value={u.email} onChange={(e) => set({ ...u, email: e.target.value })} /></Field>
          <div className="grid2" style={{ gap: 14 }}><Field label="Name"><input required minLength={2} value={u.name} onChange={(e) => set({ ...u, name: e.target.value })} /></Field><Field label="Rank"><input value={u.rank} onChange={(e) => set({ ...u, rank: e.target.value })} /></Field></div>
          <Field label="Role"><select value={u.role} onChange={(e) => set({ ...u, role: e.target.value as Role })}>{roles.map((r) => <option key={r} value={r}>{ROLE[r]}</option>)}</select></Field>
          <Field label={u.id ? "New password" : "Password"} hint={u.id ? "Leave empty to keep the old one. At least 10 characters." : "At least 10 characters"}><input type="password" autoComplete="new-password" required={!u.id} minLength={u.password || !u.id ? 10 : undefined} value={u.password} onChange={(e) => set({ ...u, password: e.target.value })} /></Field>
          {!!u.id && <label className="row"><input type="checkbox" checked={u.active} onChange={(e) => set({ ...u, active: e.target.checked })} /> Can sign in</label>}
          <Button type="submit" busy={save.isPending}>Save person</Button>
        </form>}
      </Modal>
    </div>
  );
}

function History() {
  const [before, setBefore] = useState<number | null>(null), q = useGet<{ items: { id: number; at: string; who: string; action: string; target: string; detail: string; hash: string }[]; chain: { ok: boolean; rows: number; broken_at: number | null } }>(`audit${before ? `?before=${before}` : ""}`), d = q.data;
  if (!d) return q.error ? <Failed error={q.error} /> : <Loading />;
  return (
    <Panel title="History" note="Each line holds the fingerprint of the line before it. If someone edits an old line, the chain breaks." tools={<Tag tone={d.chain.ok ? "green" : "red"}>{d.chain.ok ? `Chain complete, ${d.chain.rows} lines` : `Line ${d.chain.broken_at} was changed`}</Tag>}>
      <div className="scroll"><table className="audit"><thead><tr><th>When</th><th>Who</th><th>What</th><th>Details</th><th>Fingerprint</th></tr></thead><tbody>{d.items.map((r) => <tr key={r.id}><td className="num" style={{ whiteSpace: "nowrap" }}>{time(r.at)}</td><td>{r.who.split(" <")[0]}</td><td><b>{r.action}</b><br /><span className="break">{r.target}</span></td><td className="small break" style={{ maxWidth: 340 }}>{r.detail}</td><td className="hash">{r.hash.slice(0, 14)}</td></tr>)}</tbody></table></div>
      <div className="pager" style={{ marginTop: 16 }}>{before && <Button kind="soft" onClick={() => setBefore(null)}>Newest</Button>}{d.items.length === 50 && <Button kind="soft" onClick={() => setBefore(d.items.at(-1)!.id)}>Older</Button>}</div>
    </Panel>
  );
}

const JOB: Record<string, string> = { chat: "Reads complaints and explains", decision: "Answers yes or no for each red flag", embedding: "Finds complaints that read alike" };

function System() {
  const can = useCan(), q = useGet<Ai>("ai"), [sure, setSure] = useState(false), d = q.data, [p, setP] = useState({ old: "", new: "" });
  const look = useDo(() => api("ai?refresh=true"), { say: "Checked again" }), reset = useDo(() => api("demo/reset", { method: "POST" }), { say: "Sample data loaded again", done: () => setSure(false) }), change = useDo(() => api("auth/password", { body: p }), { say: "Password changed", done: () => setP({ old: "", new: "" }) });
  return (
    <div className="grid2">
      <Panel title="Local AI models" note={d?.note} tools={<Button kind="soft" busy={look.isPending} onClick={() => look.mutate(undefined)}>Check again</Button>}>
        {!d ? <Loading /> : <ul className="stack">{Object.entries(d.models).map(([k, m]) => <li key={k} className="row between"><span className="row"><span><b>{m.name}</b><br /><span className="mute small">{JOB[k]}</span></span></span>{m.ready ? <Tag tone="green">Ready</Tag> : <code className="tag">ollama pull {m.name}</code>}</li>)}</ul>}
        <p className="mute" style={{ marginTop: 14 }}>All three run on this computer through Ollama. Without them, SILAMBU still works with its built-in rules.</p>
      </Panel>
      <div className="stack" style={{ gap: 20 }}>
        <Panel title="Change your password"><form className="stack" onSubmit={(e) => { e.preventDefault(); change.mutate(undefined); }}><Field label="Current password"><input type="password" autoComplete="current-password" required value={p.old} onChange={(e) => setP({ ...p, old: e.target.value })} /></Field><Field label="New password" hint="At least 10 characters"><input type="password" autoComplete="new-password" required minLength={10} value={p.new} onChange={(e) => setP({ ...p, new: e.target.value })} /></Field><Button type="submit" busy={change.isPending} style={{ justifySelf: "start" }}>Change password</Button></form></Panel>
        {can("demo.reset") && d?.mode === "mock" && <Panel title="Sample data" note="Clears every case and loads the first set again. People stay."><Button kind="danger" onClick={() => setSure(true)}>Reset sample data</Button></Panel>}
      </div>
      <Modal open={sure} close={() => setSure(false)} title="Reset sample data?"><div className="stack"><p>All decisions, notices and added sites will be removed. You cannot undo this.</p><div className="row"><Button kind="danger" busy={reset.isPending} onClick={() => reset.mutate(undefined)}>Reset sample data</Button><Button kind="soft" onClick={() => setSure(false)}>Keep my work</Button></div></div></Modal>
    </div>
  );
}

type Tab = "system" | "rules" | "types" | "lists" | "network" | "people" | "history";

export default function Settings() {
  const can = useCan(), me = useMe(), q = useGet<All>("settings"), [tab, setTab] = useState<Tab>("system"), d = q.data, edit = can("rules.edit");
  const tabs: { key: Tab; label: string }[] = [{ key: "system", label: "System" }, { key: "rules", label: "Scoring rules" }, { key: "types", label: "Fraud types" }, { key: "lists", label: "Blacklists" }, { key: "network", label: "Networks and office" }];
  if (can("users.manage")) tabs.push({ key: "people", label: "People" });
  if (can("audit.read")) tabs.push({ key: "history", label: "History" });
  return (
    <Page title="Settings" lead={edit ? "Rules, lists, people and history. Every change is recorded." : `You can look at every rule. Your role (${ROLE[me.role]}) cannot change them.`}>
      <Tabs id="settings" items={tabs} value={tab} onChange={setTab} />
      {tab === "system" ? <System /> : tab === "people" ? <People /> : tab === "history" ? <History /> : q.error ? <Failed error={q.error} again={q.refetch} /> : !d ? <Loading /> : tab === "rules" ? <Rules d={d} edit={edit} /> : tab === "types" ? <Types d={d} edit={edit} /> : tab === "lists" ? <Lists d={d} edit={edit} /> : (
        <div className="grid2"><Values name="network" title="Linking sites" note="How sure SILAMBU must be before it ties two sites together." values={d.values.network} edit={edit} /><Values name="office" title="Office details" note="Printed at the top of each notice." values={d.values.office} edit={edit} /></div>
      )}
    </Page>
  );
}
