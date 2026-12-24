import { FileDown } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, day, many, useDo, useGet, type Notice } from "../api";
import { useCan, useMe } from "../App";
import { Button, Empty, Failed, Field, Hl, Loading, Modal, Page, Panel, Tag } from "../ui";

type Ready = { id: number; domain: string; type: string; recipients: { role: string; name: string }[] };
const TONE: Record<Notice["status"], "" | "red" | "green" | "gold"> = { Draft: "", "Sent for approval": "gold", Approved: "green", Returned: "red" };

function Edit({ n, close }: { n: Notice; close: () => void }) {
  const [b, set] = useState({ subject: n.body.subject, facts: n.body.facts, act: n.body.act, provisions: n.body.provisions, request: n.body.request });
  const save = useDo(() => api(`notices/${n.id}`, { method: "PUT", body: b }), { say: "Notice saved", done: close });
  const box = (k: keyof typeof b, label: string, rows: number) => <Field label={label}><textarea rows={rows} required minLength={3} value={b[k]} onChange={(e) => set({ ...b, [k]: e.target.value })} /></Field>;
  return <form className="stack" onSubmit={(e: FormEvent) => { e.preventDefault(); save.mutate(undefined); }}>{box("subject", "Subject", 2)}{box("facts", "Facts", 5)}{box("act", "Nature of the unlawful act", 3)}{box("provisions", "Statutory provisions", 3)}{box("request", "Action requested", 4)}<Button type="submit" busy={save.isPending}>Save notice</Button></form>;
}

function Letter({ n }: { n: Notice }) {
  const can = useCan(), me = useMe(), [edit, setEdit] = useState(false), [comment, setComment] = useState(""), b = n.body;
  const send = useDo(() => api(`notices/${n.id}/submit`, { method: "POST" }), { say: "Sent for approval" });
  const decide = useDo((approve: boolean) => api(`notices/${n.id}/decide`, { body: { approve, comment } }), { say: (_, a) => (a ? "Notice approved" : "Notice returned") });
  const open = n.status === "Draft" || n.status === "Returned";
  return (
    <div className="stack" style={{ gap: 20 }}>
      <div className="row between">
        <div className="row">
          {open && can("notice.draft") && <><Button busy={send.isPending} onClick={() => send.mutate(undefined)}>Send for approval</Button><Button kind="soft" onClick={() => setEdit(true)}>Edit</Button></>}
          {!open && n.status !== "Approved" && !can("notice.approve") && <p className="mute">Waiting for a supervisor.</p>}
        </div>
        {can("export") && <div className="row"><a className="btn soft" href={`/api/notices/${n.id}/file.docx`} download><FileDown size={16} />Word</a><a className="btn soft" href={`/api/notices/${n.id}/file.pdf`} download><FileDown size={16} />PDF</a></div>}
      </div>
      {n.status === "Sent for approval" && can("notice.approve") && (
        <Panel title="Your approval" note={n.created_by === me.id ? "You drafted this notice yourself, so another supervisor must approve it." : "Check the address, the reasons and the law before you approve."}>
          <div className="stack"><Field label="Comment" hint="Needed when you return a notice."><textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} /></Field><div className="row"><Button disabled={n.created_by === me.id} busy={decide.isPending} onClick={() => decide.mutate(true)}>Approve</Button><Button kind="soft" disabled={decide.isPending || !comment.trim()} onClick={() => decide.mutate(false)}>Return for changes</Button></div></div>
        </Panel>
      )}
      {n.comment && <p className={n.status === "Returned" ? "bad" : "note"}><b>{n.decider}:</b> {n.comment}</p>}
      <article className="paper">
        <p className="mark">{n.status === "Approved" ? "Approved draft. Not issued until signed by the authorised officer" : "Draft. Not for issue"}</p>
        <h2>{b.unit}</h2><p className="addr">{b.address}, {b.state}</p>
        <div className="row between"><span>Reference: <b>{n.ref_no}</b></span><span>{day(n.created_at)}</span></div>
        <p style={{ margin: "16px 0" }}>To<br /><b>{n.recipient}</b> ({n.recipient_role})<br />{n.recipient_email}</p>
        <p className="strong">Subject: {b.subject}</p>
        <h3>1. Specific URL or identifier</h3><ul>{b.urls.map((u) => <li key={u}>{u}</li>)}{b.ip && <li>Server IP address: {b.ip}</li>}</ul>
        <h3>2. Facts</h3><p>{b.facts}</p><h3>3. Nature of the unlawful act</h3><p>{b.act}</p>
        <h3>4. Reasons</h3><ul>{b.findings.map((f) => <li key={f}>{f}</li>)}</ul>
        <h3>5. Legal basis</h3><p>{b.basis}</p><h3>6. Statutory provisions</h3><p>{b.provisions}</p>
        <h3>7. Evidence</h3><ul><li>Captured: {b.evidence.captured || "not available"}</li><li>SHA-256: {b.evidence.sha256 || "not available"}</li>{b.payment && <li>Payment ID on the page: {b.payment}</li>}{!!b.acks.length && <li>NCRP numbers: {b.acks.join(", ")}</li>}</ul>
        <h3>8. Action requested</h3><p>{b.request}</p>
      </article>
      <Modal open={edit} close={() => setEdit(false)} title={`Edit ${n.ref_no}`}><Edit n={n} close={() => setEdit(false)} /></Modal>
    </div>
  );
}

export default function Notices() {
  const can = useCan(), q = useGet<Notice[]>("notices"), ready = useGet<Ready[]>("notices/ready").data ?? [], [open, setOpen] = useState<number | null>(null), d = q.data;
  useEffect(() => { if (d?.length && !d.some((n) => n.id === open)) setOpen((d.find((n) => n.status === "Sent for approval") ?? d[0]).id); }, [d, open]);
  const make = useDo((v: { site_id: number; role: string }) => api<Notice>("notices", { body: v }), { say: "Notice drafted", done: (n) => setOpen(n.id) });
  const n = d?.find((x) => x.id === open), wait = d?.filter((x) => x.status === "Sent for approval").length ?? 0;
  return (
    <Page title="Notices" say={d?.length ? <><Hl>{many(wait, "notice")}</Hl> {wait === 1 ? "waits" : "wait"} for approval. {many(d.filter((x) => x.status === "Approved").length, "is", "are")} approved.</> : "Notices"} lead="Draft intimations under Section 79(3)(b). One person drafts and another approves. SILAMBU never sends anything.">
      {can("notice.draft") && !!ready.length && (
        <Panel flush title="Confirmed websites without a notice"><div className="scroll"><table style={{ marginTop: 10 }}><tbody>{ready.map((r) => <tr key={r.id}><td><Link className="name" to={`/sites/${r.id}`}>{r.domain}</Link><span className="sub">{r.type}</span></td><td className="right"><span className="row" style={{ justifyContent: "flex-end" }}>{r.recipients.map((x) => <Button key={x.role} className="tiny" kind="soft" busy={make.isPending && make.variables?.site_id === r.id && make.variables.role === x.role} disabled={make.isPending} onClick={() => make.mutate({ site_id: r.id, role: x.role })}>Draft to {x.name}</Button>)}</span></td></tr>)}</tbody></table></div></Panel>
      )}
      {q.error ? <Failed error={q.error} again={q.refetch} /> : !d ? <Loading /> : !d.length ? <Panel><Empty title="No notices yet">Confirm a website as a scam, then draft a notice for it. <Link to="/sites">Go to websites</Link></Empty></Panel> : (
        <div className="desk">
          <Panel flush><div className="letters">{d.map((x) => <button key={x.id} aria-current={x.id === open} onClick={() => setOpen(x.id)}><span className="row between"><b className="strong num">{x.ref_no}</b><Tag tone={TONE[x.status]}>{x.status}</Tag></span><span className="break">{x.domain}</span><span className="mute small">To {x.recipient}, by {x.author}</span></button>)}</div></Panel>
          {n && <Letter key={n.id} n={n} />}
        </div>
      )}
      <p className="note"><b className="strong">Before a notice is issued:</b> since 15 November 2025, the IT Rules need a reasoned intimation from a specially authorised police officer not below Deputy Inspector General. Ask the legal section to check the wording.</p>
    </Page>
  );
}
