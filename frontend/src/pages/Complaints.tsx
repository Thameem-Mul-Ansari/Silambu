import { useQueryClient } from "@tanstack/react-query";
import { Check, FileSpreadsheet } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState, type DragEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, day, many, rupees, useDo, useGet, type Batch, type Complaint } from "../api";
import { useCan } from "../App";
import { LEVEL } from "../art";
import { Button, Empty, Failed, Hl, Loading, Modal, Page, Panel, SearchBox, Tag } from "../ui";
import { ClueTag, Marked } from "../words";

const STEPS: { key: string; name: string; say: (s: Record<string, number>) => string }[] = [
  { key: "read", name: "Read", say: (s) => (s.clues === undefined ? "Find links, UPI IDs and phones" : `${many(s.complaints ?? 0, "complaint")}, ${many(s.clues, "clue")}`) },
  { key: "match", name: "Match", say: (s) => (s.sites === undefined ? "Compare with earlier cases" : `${many(s.new_sites, "new website")}, ${s.known_sites} known`) },
  { key: "open", name: "Open", say: (s) => (s.opened === undefined ? "Capture each website" : `${s.opened} captured, ${s.failed ?? 0} unavailable`) },
  { key: "check", name: "Check", say: () => "Ask the local AI models" },
  { key: "score", name: "Score", say: (s) => (s.risky === undefined ? "Weigh the evidence" : `${s.risky} at high or critical risk`) },
];

function Progress({ batch }: { batch: Batch }) {
  const real = batch.status === "done" ? 5 : STEPS.findIndex((s) => s.key === batch.step), [at, setAt] = useState(real === 5 ? 5 : 0);
  // A small file is done in a second. Each step still gets a moment on screen, so that people can follow it.
  useEffect(() => { if (at >= real) return; const t = setTimeout(() => setAt(at + 1), 550); return () => clearTimeout(t); }, [at, real]);
  const part = batch.total ? batch.done / batch.total : 0;
  return <ol className="steps" aria-label="Progress">{STEPS.map((s, i) => <li key={s.key} className={i < at ? "done" : ""} aria-current={i === at ? "step" : undefined}><motion.i initial={{ width: 0 }} animate={{ width: i < at ? "100%" : i === at ? `${Math.max(12, i === real ? part * 100 : 100)}%` : "0%" }} transition={{ duration: 0.4 }} /><b>{i < at ? <Check size={17} strokeWidth={2.6} /> : i === at ? <span className="spin" /> : null}{s.name}</b><small>{s.say(batch.stats)}</small></li>)}</ol>;
}

function Upload() {
  const client = useQueryClient(), list = useGet<Batch[]>("batches"), [live, setLive] = useState<number | null>(null), [over, setOver] = useState(false), pick = useRef<HTMLInputElement>(null);
  const running = live ?? list.data?.find((b) => b.status === "running" || b.status === "queued")?.id ?? null;
  const batch = useGet<Batch>(`batches/${running}`, { enabled: !!running, every: 500 }).data, state = batch?.status, busy = state === "running" || state === "queued";
  const send = useDo((f: File | null) => { if (!f) return api<Batch>("batches/sample", { method: "POST" }); const d = new FormData(); d.append("file", f); return api<Batch>("batches", { body: d }); }, { done: (b) => setLive(b.id) });
  useEffect(() => { if (state === "done") client.invalidateQueries({ predicate: (q) => q.queryKey[0] !== "batches" }); }, [state, client]);
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f && !busy) send.mutate(f); };
  return (
    <>
      <div className={`drop${over ? " over" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
        <div className="lead"><FileSpreadsheet size={32} strokeWidth={1.5} /><div><h2>Add the daily NCRP file</h2><p className="mute">Drop an Excel or CSV file here. Repeated complaints are skipped, and the data stays on this computer.</p></div></div>
        <div className="row"><input ref={pick} type="file" accept=".xlsx,.csv" onChange={(e) => { const f = e.target.files?.[0]; if (f) send.mutate(f); e.target.value = ""; }} tabIndex={-1} aria-label="NCRP file" /><Button kind="soft" busy={send.isPending || busy} onClick={() => send.mutate(null)}>Use today's sample</Button><Button onClick={() => pick.current?.click()} disabled={busy}>Choose a file</Button></div>
      </div>
      {batch && <Panel title={batch.filename} tools={state === "done" ? <Link className="btn soft" to="/sites">See the websites</Link> : undefined}>{state === "failed" ? <p className="bad">{batch.error}</p> : <Progress batch={batch} />}</Panel>}
    </>
  );
}

function Detail({ id, open }: { id: number; open: (id: number) => void }) {
  const c = useGet<Complaint>(`complaints/${id}`).data;
  if (!c) return <Loading />;
  return (
    <div className="stack">
      <p style={{ fontSize: "1.03rem", lineHeight: 1.6 }}><Marked text={c.narrative} clues={c.clues} /></p>
      <div className="row" style={{ gap: 6 }}>{c.clues.map((x) => <ClueTag key={x.kind + x.value} clue={x} />)}</div>
      <dl className="facts">
        <dt>Acknowledgement</dt><dd className="num">{c.ack_no}</dd><dt>Reported</dt><dd>{day(c.reported_on)}, {c.police_station}, {c.district}</dd>
        <dt>Complainant</dt><dd>{c.complainant}, {c.complainant_mobile}{c.masked && <span className="mute"> (hidden for your role)</span>}</dd><dt>Amount lost</dt><dd>{rupees(c.amount)}</dd>
      </dl>
      {!!c.similar?.length && <div><h3>Similar complaints</h3><table><tbody>{c.similar.map((s) => <tr key={s.id} className="go" onClick={() => open(s.id)}><td className="num strong">{s.similarity}%</td><td>{s.narrative.slice(0, 120)}…<span className="sub">{s.district}, {day(s.reported_on)}, {s.language}</span></td></tr>)}</tbody></table></div>}
    </div>
  );
}

export default function Complaints() {
  const can = useCan(), [params] = useSearchParams(), wanted = params.get("q") ?? "", [q, setQ] = useState(wanted), [find, setFind] = useState(wanted), [language, setLanguage] = useState(""), [page, setPage] = useState(1), [open, setOpen] = useState<number | null>(null);
  useEffect(() => setQ(wanted), [wanted]);
  useEffect(() => { const t = setTimeout(() => { setFind(q); setPage(1); }, 250); return () => clearTimeout(t); }, [q]);
  const list = useGet<{ total: number; items: Complaint[]; languages: Record<string, number> }>(`complaints?q=${encodeURIComponent(find)}&language=${language}&page=${page}`), d = list.data, all = d ? Object.values(d.languages).reduce((a, b) => a + b, 0) : 0;
  return (
    <Page title="Complaints" say={d ? <><Hl>{many(all, "complaint")}</Hl> on file, in Tamil, English and Tanglish.</> : "Complaints"} lead="SILAMBU marks every clue in the victim's own words.">
      {can("complaint.upload") && <Upload />}
      <div className="row between">
        <div className="filters">{["", "English", "Tamil", "Tanglish"].map((l) => <button key={l} aria-pressed={language === l} onClick={() => { setLanguage(l); setPage(1); }}>{l || "All"}{l && d && <b>{d.languages[l] ?? 0}</b>}</button>)}</div>
        <SearchBox value={q} onChange={setQ} placeholder="Link, UPI ID, district or words" />
      </div>
      <Panel flush>
        {list.error ? <Failed error={list.error} again={list.refetch} /> : !d ? <Loading /> : !d.items.length ? <Empty title="No complaint matches">Try fewer words, or part of a link or UPI ID.</Empty> : d.items.map((c) => (
          <article key={c.id} className="case">
            <div className="row between"><div className="meta"><b className="num" style={{ color: "var(--ink)" }}>{c.ack_no}</b><span>{day(c.reported_on)}</span><span>{c.district}</span><span>{c.sub_category}</span></div><div className="row"><Tag>{c.language}</Tag><b className="num">{rupees(c.amount)}</b></div></div>
            <p className="words"><Marked text={c.narrative} clues={c.clues} /></p>
            <div className="row between"><div className="row">{c.sites.map((s) => <Link key={s.id} to={`/sites/${s.id}`} className="row" style={{ gap: 6 }}><i style={{ width: 9, height: 9, borderRadius: 2, background: LEVEL[s.level] }} />{s.domain}, risk {s.risk}</Link>)}</div><Button kind="soft" className="tiny" onClick={() => setOpen(c.id)}>Open complaint</Button></div>
          </article>
        ))}
        {d && d.total > 20 && <div className="pager"><Button kind="soft" disabled={page === 1} onClick={() => setPage(page - 1)}>Newer</Button><span className="num">Page {page} of {Math.ceil(d.total / 20)}</span><Button kind="soft" disabled={page * 20 >= d.total} onClick={() => setPage(page + 1)}>Older</Button></div>}
      </Panel>
      <Modal open={open !== null} close={() => setOpen(null)} title="Complaint">{open !== null && <Detail key={open} id={open} open={setOpen} />}</Modal>
    </Page>
  );
}
