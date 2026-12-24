import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api, many, time, useDo, useGet, type Activity as Data, type AiRun } from "../api";
import { useCan } from "../App";
import { Bar, Button, Empty, Failed, Hl, Loading, Page, Panel, Tag } from "../ui";
import { ClueTag } from "../words";

const TASK: Record<string, { name: string; did: string }> = {
  clues: { name: "Find clues", did: "Read a complaint and listed the suspect's websites, payment IDs and numbers" }, type: { name: "Website type", did: "Chose the type of website and gave a reason" },
  second: { name: "Second opinion", did: "Checked the website type independently" }, flags: { name: "Red flags", did: "Answered yes-or-no questions about the page" }, similar: { name: "Similar complaints", did: "Indexed complaints by meaning, so that similar ones can be found" },
  explain: { name: "Explain a link", did: "Explained a connection in simple words" }, chat: { name: "Ask SILAMBU", did: "Worked on an officer's question" },
};
const FLAG: Record<string, string> = { C_MISLEAD: "Misleading claims", C_IDENTITY: "Pretends to be an organisation", C_RETURNS: "Unrealistic offers", C_URGENT: "Pushes for quick payment", C_SENSITIVE: "Asks for OTP, PIN or card" };
const JOB: Record<string, string> = { chat: "Reads, explains and answers", decision: "Gives a second opinion on red flags", embedding: "Finds similar complaints" };
const pct = (n: unknown) => `${Math.round(100 * Number(n))}%`;

function Said({ r }: { r: AiRun }): ReactNode {
  const a = r.answer;
  if (!r.ok) return <span className="warn">No usable answer. SILAMBU used its rules instead.</span>;
  if (r.task === "clues") return a.clues?.length ? <span className="row" style={{ gap: 6 }}>{a.clues.map((c: any, i: number) => <ClueTag key={i} clue={c} />)}</span> : "No clue found.";
  if (r.task === "type") return <><b>{a.website_type}</b>, {a.confidence}% sure. {a.reason}</>;
  if (r.task === "second" && a.type) return <><b>{a.type.choice}</b>, {pct(a.type.probabilities?.[a.type.choice])} sure</>;
  if (r.task === "flags") return <span className="row" style={{ gap: 6 }}>{Object.entries(a).map(([k, v]: [string, any]) => <Tag key={k} tone={v.noul >= 0.7 ? "red" : ""}>{FLAG[k] ?? k}: {pct(v.noul)}</Tag>)}</span>;
  if (r.task === "similar") return `${many(a.texts, "text")} indexed.`;
  if (a.tool) return a.tool === "done" ? "Decided it had enough facts." : <>Chose the look-up <b>{String(a.tool).replaceAll("_", " ")}</b>{a.text && <> for “{a.text}”</>}{a.second && <> and “{a.second}”</>}</>;
  return a.answer ?? a.explanation ?? "Done.";
}

export default function Activity() {
  const [task, setTask] = useState(""), can = useCan(), models = useGet<{ note: string; models: Record<string, { name: string; ready: boolean }> }>("ai").data;
  const q = useGet<Data>(`ai/activity?task=${task}`, { every: 3000 }), d = q.data, run = useDo(() => api("ai/run", { method: "POST" }), { say: "The AI check has started" });
  if (q.error) return <Failed error={q.error} again={q.refetch} />;
  if (!d) return <Loading />;
  const all = Object.values(d.totals).reduce((n, t) => n + t.runs, 0), e = d.effect, job = d.job, ready = !!(models?.models.chat.ready || models?.models.decision.ready);
  return (
    <Page title="AI activity" say={all ? <>The local AI has done <Hl>{many(all, "task")}</Hl>. Here is each one.</> : <>The local AI has <Hl>not done anything yet</Hl>.</>} lead="See what each model read and what it answered. Everything runs on this computer.">
      <div className="figures">
        <div><b className="num">{e.ai_sites} of {e.sites}</b><small>websites have a type suggested by AI. The rest use the built-in rules.</small></div>
        <div><b className="num">{e.ai_clues}</b><small>of {e.clues} clues were found only by AI, after the pattern search missed them.</small></div>
        <div><b className="num">{e.unsure}</b><small>AI suggestions were too unsure, so an officer is asked to decide.</small></div>
      </div>
      <Panel title="Check the waiting websites with AI" note="The sample cases start with rules only, so that SILAMBU opens quickly." tools={can("site.verify") && <Button busy={run.isPending || job.running} disabled={!ready || !d.waiting} onClick={() => run.mutate(undefined)}>{job.running ? "Checking" : d.waiting ? `Check ${many(d.waiting, "website")}` : "All checked"}</Button>}>
        {job.running ? <div className="stack"><Bar value={(100 * job.done) / Math.max(job.total, 1)} /><p className="mute num" role="status">{job.done} of {job.total} websites checked</p></div> : job.error ? <p className="bad">{job.error}</p> : !ready ? <p className="note">{models?.note ?? "The AI models are not ready."} Open Ollama and pull the models first.</p> : <p className="mute">{d.waiting ? "You can keep working while it runs." : "Every risky website that waits for a decision has an AI suggestion."}</p>}
      </Panel>
      {models && <Panel title="The three models"><ul className="models">{Object.entries(models.models).map(([k, m]) => <li key={k}><div className="row between"><b>{m.name}</b><Tag tone={m.ready ? "green" : ""}>{m.ready ? "Ready" : "Not installed"}</Tag></div><span className="mute">{JOB[k]}</span></li>)}</ul></Panel>}
      <Panel title="Every step" note="Newest first.">
        <div className="filters" style={{ marginBottom: 8 }}><button aria-pressed={!task} onClick={() => setTask("")}>All</button>{Object.entries(TASK).filter(([k]) => d.totals[k]).map(([k, t]) => <button key={k} aria-pressed={task === k} onClick={() => setTask(k)}>{t.name}<b>{d.totals[k].runs}</b></button>)}</div>
        {!d.runs.length ? <Empty title="Nothing here yet">Check the waiting websites above, ask SILAMBU a question, or import a complaint file.</Empty> : (
          <ol className="runs">{d.runs.map((r) => (
            <li key={r.id}>
              <div className="row between"><h3>{TASK[r.task]?.name ?? r.task}{r.subject && <> <span className="mute">for</span> {r.link ? <Link className="break" to={r.link}>{r.subject}</Link> : r.subject}</>}</h3><small className="mute num">{time(r.at)}, {(r.ms / 1000).toFixed(1)} s, {r.model}</small></div>
              <p className="mute">{TASK[r.task]?.did}.</p>
              <dl><dt>Read</dt><dd className="read">{r.read}</dd><dt>Answered</dt><dd><Said r={r} /></dd></dl>
            </li>
          ))}</ol>
        )}
      </Panel>
    </Page>
  );
}
