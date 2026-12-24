import { ArrowRight, RefreshCw } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, many, time, useDo, useGet, type AlertRow, type Site } from "../api";
import { useCan } from "../App";
import { Button, Empty, Failed, Hl, Loading, Page, Panel, Risk, Tabs, Tag } from "../ui";

export default function Watch() {
  const can = useCan(), go = useNavigate(), q = useGet<{ items: AlertRow[]; watched: number; minutes: number }>("alerts"), sites = useGet<{ items: Site[] }>("sites?watched=true").data?.items ?? [], [show, setShow] = useState<"new" | "all" | "sites">("new"), d = q.data;
  const check = useDo(() => api<{ checked: number; changes: number }>("alerts/check", { method: "POST" }), { say: (r) => `${r.checked} websites checked, ${many(r.changes, "change")} found`, done: () => setShow("new") });
  const seen = useDo((ids: number[]) => api("alerts/seen", { body: { ids } }), { say: "Marked as seen" });
  const rows = d?.items.filter((a) => show === "all" || !a.seen) ?? [], fresh = d?.items.filter((a) => !a.seen).length ?? 0;
  return (
    <Page title="Monitoring" say={d ? <>{fresh ? <><Hl>{many(fresh, "new change")}</Hl> on</> : "No new changes on"} {many(sites.length, "monitored website")}.</> : "Monitoring"} lead={`SILAMBU looks for a change of server, payment ID, page or status. ${d?.minutes ? `Checked every ${d.minutes} minutes.` : "Checked when an officer starts it."}`} actions={can("monitor.run") && <Button busy={check.isPending} onClick={() => check.mutate(undefined)}>{!check.isPending && <RefreshCw size={16} />}Check all now</Button>}>
      <div className="row between"><Tabs id="watch" value={show} onChange={setShow} items={[{ key: "new", label: "New changes", count: fresh }, { key: "all", label: "All changes", count: d?.items.length ?? 0 }, { key: "sites", label: "Monitored websites", count: sites.length }]} />{show === "new" && !!fresh && can("monitor.run") && <Button kind="soft" onClick={() => seen.mutate([])}>Mark all as seen</Button>}</div>
      <Panel flush>
        {q.error ? <Failed error={q.error} again={q.refetch} /> : !d ? <Loading /> : show === "sites" ? (
          <div className="scroll"><table><thead><tr><th>Risk</th><th>Website</th><th>Status</th><th>Last checked</th></tr></thead><tbody>{sites.map((s) => <tr key={s.id} className="go" onClick={() => go(`/sites/${s.id}`)}><td><Risk value={s.risk} level={s.level} /></td><td><Link className="name" to={`/sites/${s.id}`} onClick={(e) => e.stopPropagation()}>{s.domain}</Link></td><td>{s.result === "Opened" ? "Online" : s.result || "Not known"}</td><td className="num">{time(s.checked_at)}</td></tr>)}</tbody></table></div>
        ) : !rows.length ? <Empty title={show === "new" ? "No new changes" : "No changes recorded"}>{can("monitor.run") ? "Select “Check all now” to visit every monitored website again." : "Changes appear here after the next check."}</Empty> : (
          <div className="scroll"><table><thead><tr><th>When</th><th>Website</th><th>What changed</th><th>Before and after</th><th>Priority</th><th /></tr></thead><tbody>
            {rows.map((a) => <tr key={a.id}><td className="num" style={{ whiteSpace: "nowrap" }}>{time(a.at)}</td><td><Link className="name" to={`/sites/${a.site_id}`}>{a.domain}</Link></td><td>{a.field}</td><td><span className="row" style={{ gap: 8 }}><span className="mute break">{a.old}</span><ArrowRight size={15} aria-label="changed to" /><b className="strong break">{a.new}</b></span></td><td>{a.important ? <Tag tone="red">High</Tag> : <Tag>Normal</Tag>}</td><td className="right">{!a.seen && can("monitor.run") && <Button kind="plain" className="tiny" onClick={() => seen.mutate([a.id])}>Mark as seen</Button>}</td></tr>)}
          </tbody></table></div>
        )}
      </Panel>
    </Page>
  );
}
