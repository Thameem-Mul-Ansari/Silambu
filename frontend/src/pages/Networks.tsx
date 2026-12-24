import { Link } from "react-router-dom";
import { many, rupees, useGet, type Net } from "../api";
import { FILL, LEVEL } from "../art";
import { Empty, Failed, Hl, Loading, Page } from "../ui";

const level = (r: number) => (r >= 75 ? "Critical" : r >= 50 ? "High" : r >= 12 ? "Medium" : "Low") as "Critical" | "High" | "Medium" | "Low";

export default function Networks() {
  const q = useGet<Net[]>("networks"), d = q.data, hidden = d?.reduce((n, x) => n + x.count.left, 0) ?? 0;
  return (
    <Page title="Networks" say={d?.length ? <>The scam websites belong to <Hl>{many(d.length, "network")}</Hl>.{hidden > 0 && <> About <Hl>{hidden} more</Hl> are still hidden.</>}</> : "Networks"} lead="Two websites join one network only when they share at least two clues, such as a payment ID and a server.">
      {q.error ? <Failed error={q.error} again={q.refetch} /> : !d ? <Loading /> : !d.length ? <Empty title="No networks yet">Upload complaints first. Two websites that share two clues become a network.</Empty> : (
        <ul className="nets">{d.map((n) => { const all = Math.max(n.count.total, n.count.found), show = Math.min(all, 40); return (
          <li key={n.id}>
            <div><h2><Link to={`/networks/${n.id}`}>{n.name}</Link></h2><p className="mute">{many(n.count.reports, "complaint")}, {rupees(n.lost)} lost. <b style={{ color: LEVEL[level(n.risk)] }}>Highest risk {n.risk}</b></p></div>
            <div className="plots" role="img" aria-label={`${n.count.found} found, of about ${all}`}>{Array.from({ length: show }, (_, i) => { const s = [...n.sites].sort((a, b) => b.risk - a.risk)[i]; return <i key={i} title={s?.domain ?? "Expected, not found"} className={s ? "" : "dash"} style={s && { background: FILL[level(s.risk)][0], borderBottomColor: FILL[level(s.risk)][1] }} />; })}</div>
            <p><b className="strong">{n.count.found} found</b>{n.count.left ? `, about ${n.count.left} more` : ", probably all"}<br /><span className="mute">{n.hunted_at ? "Already hunted" : "Not hunted yet"}</span></p>
            <Link className="btn soft" to={`/networks/${n.id}${n.count.left && !n.hunted_at ? "?step=hunt" : ""}`}>{n.count.left && !n.hunted_at ? "Hunt for the rest" : "Open the streets"}</Link>
          </li>
        ); })}</ul>
      )}
    </Page>
  );
}
