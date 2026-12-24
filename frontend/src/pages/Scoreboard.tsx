import { many, useGet } from "../api";
import { Bar, Failed, Hl, Loading, Page, Panel, Tag } from "../ui";

type Board = {
  detection: { scam_total: number; scam_caught: number; missed: string[]; good_total: number; false_alarms: string[]; traps_total: number; traps_caught: number; unopened: string[]; line: number; sites: { domain: string; scam: boolean; score: number; flagged: boolean }[] };
  languages: { language: string; total: number; right: number }[];
  count: { network: string; reports: number; shown: number; seen: number; estimate: number; real: number; inside: number }[];
  linking: { networks: { id: number; network: string; true_size: number; found: number; reported: number; wrong: string[] }[]; found: number; wrong: number; total: number };
  review: { cases: number; median_seconds: number | null };
};

export default function Scoreboard() {
  const q = useGet<Board>("scoreboard"), d = q.data;
  if (q.error) return <Page title="Accuracy"><Failed error={q.error} /></Page>;
  if (!d) return <Loading />;
  const x = d.detection, t = d.review.median_seconds, missed = x.scam_total - x.scam_caught;
  return (
    <Page title="Accuracy" say={<>SILAMBU flagged <Hl>{x.scam_caught} of {x.scam_total}</Hl> scam websites, with <Hl>{many(x.false_alarms.length, "false alarm")}</Hl> on {x.good_total} genuine ones.</>} lead="Compared with known answers, including its mistakes. Each website is scored alone, without blacklists.">
      <p className="note"><b className="strong">These results use sample data made by the team.</b> They show that the system works as designed. They do not predict results on real cases, which need a test with real, checked complaints.</p>
      <div className="figures num">
        <div><span>Hidden text aimed at AI</span><b>{x.traps_caught} of {x.traps_total}</b><small>pages detected</small></div>
        <div><span>Related websites found</span><b>{d.linking.found} of {d.linking.total}</b><small>{many(d.linking.wrong, "incorrect link")}</small></div><div><span>Review time for each case</span><b>{t === null ? "No data" : t < 90 ? `${t} s` : `${Math.round(t / 60)} min`}</b><small>{t === null ? "starts with the first decision" : `median of ${many(d.review.cases, "decision")}`}</small></div>
      </div>
      <div className="grid2">
        <Panel title="Detection results" note={`A website is flagged at a score of ${x.line} or more.`}>
          <table className="num"><thead><tr><th /><th className="right">Flagged</th><th className="right">Not flagged</th></tr></thead><tbody><tr><td>Scam websites</td><td className="right strong">{x.scam_caught}</td><td className="right">{missed}</td></tr><tr><td>Genuine websites</td><td className="right">{x.false_alarms.length}</td><td className="right strong">{x.good_total - x.false_alarms.length}</td></tr></tbody></table>
          {!!x.missed.length && <p style={{ marginTop: 12 }}><b className="strong">Missed:</b> {x.missed.join(", ")}. {x.missed.every((m) => x.unopened.includes(m)) && "It did not open, so there was very little to judge."}</p>}
        </Panel>
        <Panel title="Clue reading by language" note="Websites found in complaints, including links typed in a broken way.">
          <table className="num"><thead><tr><th>Language</th><th>Found</th><th className="right">Complaints</th></tr></thead><tbody>{d.languages.map((l) => <tr key={l.language}><td>{l.language}</td><td style={{ width: "50%" }}><Bar value={(100 * l.right) / l.total} /></td><td className="right">{l.right} of {l.total}</td></tr>)}</tbody></table>
        </Panel>
        <Panel title="Estimated and true network size" note="40% of the complaints are hidden, then the size is estimated. Average of 400 tries.">
          <div className="scroll"><table className="num"><thead><tr><th>Network</th><th className="right">Seen</th><th className="right">Estimated</th><th className="right">True size</th><th className="right">True size in range</th></tr></thead><tbody>{d.count.map((c) => <tr key={c.network}><td>{c.network}</td><td className="right">{c.seen}</td><td className="right strong">{c.estimate}</td><td className="right">{c.real}</td><td className="right"><Tag tone={c.inside >= 90 ? "green" : "gold"}>{c.inside}%</Tag></td></tr>)}</tbody></table></div>
        </Panel>
        <Panel title="Linking websites into networks" note="Reported by victims, then with the search added.">
          <div className="scroll"><table className="num"><thead><tr><th>Network</th><th className="right">Reported</th><th className="right">Found now</th><th className="right">True size</th><th className="right">Incorrect</th></tr></thead><tbody>{d.linking.networks.map((n) => <tr key={n.id}><td>{n.network}</td><td className="right">{n.reported}</td><td className="right strong">{n.found}</td><td className="right">{n.true_size}</td><td className="right">{n.wrong.length}</td></tr>)}</tbody></table></div>
        </Panel>
      </div>
    </Page>
  );
}
