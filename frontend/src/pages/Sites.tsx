import { Download, LayoutGrid, List, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, LEVELS, many, rupees, useDo, useGet, type Level, type Site } from "../api";
import { useCan } from "../App";
import { FILL, LEVEL } from "../art";
import { Button, Empty, Failed, Field, Hl, Loading, Modal, Page, Panel, Risk, SearchBox, Tag } from "../ui";

export const Verified = ({ s }: { s: Pick<Site, "verification" | "trusted" | "unsure"> }) =>
  s.trusted ? <Tag tone="green">Known genuine</Tag> : s.verification === "Confirmed" ? <Tag tone="red">Scam confirmed</Tag> : s.verification === "Rejected" ? <Tag tone="green">Marked genuine</Tag> : s.verification === "Deferred" ? <Tag tone="blue">Deferred</Tag> : s.unsure ? <Tag tone="gold">Low AI confidence</Tag> : <Tag>Pending</Tag>;

function AddSite() {
  const [open, setOpen] = useState(false), [address, set] = useState(""), go = useNavigate();
  const add = useDo((a: string) => api<{ id: number; fresh: boolean }>("sites", { body: { address: a } }), { say: (r) => (r.fresh ? "Website examined and scored" : "This website is already on file"), done: (r) => go(`/sites/${r.id}`) });
  return (
    <>
      <Button onClick={() => setOpen(true)}><Plus size={17} />Examine a website</Button>
      <Modal open={open} close={() => setOpen(false)} title="Examine a website">
        <form className="stack" onSubmit={(e: FormEvent) => { e.preventDefault(); add.mutate(address); }}><Field label="Website address" hint="In the sample data, try velgrow-nursery.example or kpb-reconnect.example."><input autoFocus required value={address} onChange={(e) => set(e.target.value)} placeholder="shop-offer.example" /></Field><Button type="submit" busy={add.isPending}>Examine</Button></form>
      </Modal>
    </>
  );
}

export default function Sites() {
  const can = useCan(), go = useNavigate(), [q, setQ] = useState(""), [level, setLevel] = useState(""), [state, setState] = useState(""), [view, setView] = useState<"street" | "list">("street");
  const query = `q=${encodeURIComponent(q)}&level=${level}&verification=${state}`;
  const list = useGet<{ items: Site[]; total: number; levels: Partial<Record<Level, number>>; pending: number }>(`sites?${query}`), d = list.data;
  return (
    <Page title="Websites" say={d ? <><Hl>{many(d.pending, "website")}</Hl> {d.pending === 1 ? "waits" : "wait"} for an officer’s decision.</> : "Websites"} lead="Every website named in a complaint or found by a hunt. The highest risk comes first." actions={<>{can("export") && <><a className="btn soft" href={`/api/sites/export.xlsx?${query}`} download><Download size={16} />Excel</a><a className="btn soft" href={`/api/sites/export.csv?${query}`} download><Download size={16} />CSV</a></>}{can("complaint.upload") && <AddSite />}</>}>
      <div className="row between">
        <div className="filters"><button aria-pressed={!level} onClick={() => setLevel("")}>All{d && <b>{d.total}</b>}</button>{LEVELS.map((l) => <button key={l} aria-pressed={level === l} onClick={() => setLevel(l)}><i style={{ width: 9, height: 9, borderRadius: 2, background: FILL[l][0] }} />{l}<b>{d?.levels[l] ?? 0}</b></button>)}</div>
        <div className="row"><select aria-label="Decision" value={state} onChange={(e) => setState(e.target.value)} style={{ width: 180 }}><option value="">Any decision</option><option value="Pending">Pending</option><option value="Unsure">Low AI confidence</option><option value="Confirmed">Scam confirmed</option><option value="Rejected">Marked genuine</option><option value="Deferred">Deferred</option></select><SearchBox value={q} onChange={setQ} placeholder="Website, UPI ID or IP address" /><div className="filters" role="group" aria-label="View"><button aria-pressed={view === "street"} onClick={() => setView("street")}><LayoutGrid size={16} />Pictures</button><button aria-pressed={view === "list"} onClick={() => setView("list")}><List size={16} />List</button></div></div>
      </div>
      {list.error ? <Failed error={list.error} again={list.refetch} /> : !d ? <Loading /> : !d.items.length ? <Empty title="No website matches">Clear a filter to see more.</Empty> : view === "street" ? (
        <ul className="wall">{d.items.map((s) => (
          <li key={s.id}><Link to={`/sites/${s.id}`} style={{ borderTopColor: FILL[s.level][0] }}>
            <span className="pic">{s.shot ? <img src={`/api/evidence/${s.shot}.png`} alt="" loading="lazy" /> : <span>Offline when we visited</span>}</span>
            <span className="txt"><b className="name break">{s.domain}</b><span className="row between"><b style={{ color: LEVEL[s.level] }}>{s.level === "Low" ? "Low risk" : `Risk ${s.risk}`}</b><span className="mute">{s.lost ? rupees(s.lost) : "No loss"}</span></span><span className="row" style={{ gap: 5 }}><Verified s={s} />{s.trap && <Tag title="The page hides text that is written to mislead AI tools">Hidden AI text</Tag>}{s.source === "hunt" && <Tag tone="blue">Found by hunt</Tag>}</span></span>
            {!!s.reports && <span className="badge" title={many(s.reports, "complaint")}>{s.reports}</span>}
          </Link></li>
        ))}</ul>
      ) : (
        <Panel flush>
          <div className="scroll"><table><thead><tr><th>Risk</th><th>Website</th><th className="right">Payment risk</th><th className="right">Red flags</th><th>Network</th><th className="right">Complaints</th><th className="right">Loss</th><th>Decision</th></tr></thead><tbody>
            {d.items.map((s) => (
              <tr key={s.id} className="go" onClick={() => go(`/sites/${s.id}`)}>
                <td><Risk value={s.risk} level={s.level} /></td>
                <td><span className="row" style={{ gap: 7 }}><Link className="name" to={`/sites/${s.id}`} onClick={(e) => e.stopPropagation()}>{s.domain}</Link>{s.trap && <Tag title="The page hides text that is written to mislead AI tools">Hidden AI text</Tag>}{s.source === "hunt" && <Tag tone="blue">Found by hunt</Tag>}</span><span className="sub">{s.verified_type || s.type}</span></td>
                <td className="right num">{s.payment_risk}</td><td className="right num">{s.red_flags}</td><td>{s.network || <span className="mute">None</span>}</td><td className="right num">{s.reports}</td><td className="right num">{rupees(s.lost)}</td><td><Verified s={s} /></td>
              </tr>
            ))}
          </tbody></table></div>
        </Panel>
      )}
    </Page>
  );
}
