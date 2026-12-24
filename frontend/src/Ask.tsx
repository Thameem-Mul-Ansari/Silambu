import { MessageCircleQuestion, Send, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ask, type Reply } from "./api";

type Turn = { q: string; steps: Reply[]; answer?: Reply; failed?: string };
const IDEAS = ["What should I check first today?", "Which UPI ID is behind the most complaints?", "Which district has the most complaints?", "எந்த மாவட்டத்தில் அதிக புகார்கள்?"];

/** Opens the assistant from any page, with a question ready to send. */
export const openAsk = (question = "") => window.dispatchEvent(new CustomEvent("ask-silambu", { detail: question }));

function Answer({ t }: { t: Turn }) {
  const a = t.answer, looked = t.steps.filter((s) => s.facts);
  return (
    <div className="ask-turn">
      <p className="ask-q">{t.q}</p>
      {!a && !t.failed && <p className="ask-wait"><span className="spin" />{t.steps.at(-1)?.text ?? "Reading the question"}</p>}
      {t.failed && <p className="bad">{t.failed}</p>}
      {a && <div className="ask-a">{a.text.split("\n").map((l, i) => <p key={i}>{l}</p>)}</div>}
      {!!a?.links?.length && <div className="row ask-links">{a.links.map((l) => <Link key={l.to} to={l.to} className="tag blue break">{l.label}</Link>)}</div>}
      {!!looked.length && a && <details><summary>How SILAMBU got this</summary>{looked.map((s, i) => <div key={i}><b>{i + 1}. {s.text}</b><ul>{s.facts!.map((f) => <li key={f}>{f}</li>)}</ul></div>)}<small className="mute">{a.engine === "rules" ? "Answered from the records, without an AI model." : `Written by ${a.engine} from these facts only.`}</small></details>}
    </div>
  );
}

export function Ask() {
  const [open, setOpen] = useState(false), [text, setText] = useState(""), [turns, setTurns] = useState<Turn[]>([]), [busy, setBusy] = useState(false), end = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null);
  useEffect(() => { const h = (e: Event) => { setOpen(true); setText((e as CustomEvent<string>).detail); }; window.addEventListener("ask-silambu", h); return () => window.removeEventListener("ask-silambu", h); }, []);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [turns, open]);
  const send = async (q: string) => {
    if (busy || q.trim().length < 2) return;
    const past = turns.filter((t) => t.answer).slice(-2).flatMap((t) => [{ who: "officer", text: t.q }, { who: "silambu", text: t.answer!.text.slice(0, 1000) }]);
    const change = (f: (t: Turn) => Turn) => setTurns((all) => all.map((t, i) => (i === all.length - 1 ? f(t) : t)));
    setBusy(true); setText(""); setTurns((all) => [...all, { q: q.trim(), steps: [] }]);
    try {
      let ended = false;
      await ask(q.trim(), past, (r) => { ended ||= r.type !== "step"; change((t) => (r.type === "answer" ? { ...t, answer: r } : r.type === "error" ? { ...t, failed: r.text } : { ...t, steps: [...t.steps, r] })); });
      if (!ended) change((t) => ({ ...t, failed: "The answer stopped half way. Try again." }));
    } catch (e) { change((t) => ({ ...t, failed: e instanceof Error ? e.message : "Try again." })); }
    setBusy(false);
  };
  if (!open) return <button className="ask-open" onClick={() => setOpen(true)}><MessageCircleQuestion size={20} />Ask SILAMBU</button>;
  return (
    <aside className="ask" role="dialog" aria-label="Ask SILAMBU" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}>
      <header><div><h2>Ask SILAMBU</h2><small>Answers from your case records only</small></div><button onClick={() => setOpen(false)} aria-label="Close"><X size={20} /></button></header>
      <div className="ask-log" aria-live="polite">
        {!turns.length && <div className="ask-ideas"><p>Ask in English, Tamil or Tanglish. For example:</p>{IDEAS.map((q) => <button key={q} onClick={() => send(q)}>{q}</button>)}</div>}
        {turns.map((t, i) => <Answer key={i} t={t} />)}
        <div ref={end} />
      </div>
      <form onSubmit={(e: FormEvent) => { e.preventDefault(); send(text); }}><input ref={input} value={text} onChange={(e) => setText(e.target.value)} maxLength={600} placeholder="Type a question" aria-label="Your question" /><button className="btn" disabled={busy || text.trim().length < 2} aria-label="Send"><Send size={18} /></button></form>
    </aside>
  );
}
