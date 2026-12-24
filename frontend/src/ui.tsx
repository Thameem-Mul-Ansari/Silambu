import { ChevronLeft, Search } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { LEVEL } from "./art";
import { useGet, type ApiError, type Level } from "./api";

type Note = { id: number; text: string; bad: boolean };
let push: (n: Note) => void = () => {};
let last = 0;
export const toast = (text: string, bad = false) => push({ id: ++last, text, bad });

export function Toasts() {
  const [notes, set] = useState<Note[]>([]);
  useEffect(() => {
    push = (n) => { set((x) => [...x.slice(-2), n]); setTimeout(() => set((x) => x.filter((y) => y.id !== n.id)), n.bad ? 7000 : 3500); };
  }, []);
  return (
    <div className="toasts" role="status" aria-live="polite">
      <AnimatePresence>
        {notes.map((n) => <motion.button key={n.id} layout className={n.bad ? "toast err" : "toast"} onClick={() => set((x) => x.filter((y) => y.id !== n.id))} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>{n.text}</motion.button>)}
      </AnimatePresence>
    </div>
  );
}

/** Every page opens with a sentence that says what is going on. The highlighted parts are live numbers. */
export function Page({ title, say, lead, back, actions, children }: { title: string; say?: ReactNode; lead?: ReactNode; back?: { to: string; label: string }; actions?: ReactNode; children: ReactNode }) {
  useEffect(() => { document.title = `${title} | SILAMBU`; }, [title]);
  return (
    <>
      <header className="head">
        <div>{back && <Link className="crumb" to={back.to}><ChevronLeft size={16} />{back.label}</Link>}<h1 className="say">{say ?? title}</h1>{lead && <p>{lead}</p>}</div>
        {actions && <div className="row">{actions}</div>}
      </header>
      <div className="body">{children}</div>
      <Foot />
    </>
  );
}

export const Hl = ({ to, children }: { to?: string; children: ReactNode }) => (to ? <Link className="hl" to={to}>{children}</Link> : <span className="hl">{children}</span>);

export function Foot() {
  const ai = useGet<{ mode: string; models: Record<string, { ready: boolean }> }>("ai").data, ready = ai ? Object.values(ai.models).filter((m) => m.ready).length : 0;
  return <footer className="foot">{ai?.mode === "mock" && <span>Sample data. Every name, website and account here is invented.</span>}{ai && <span>{ready ? `${ready} of 3 local AI models ready` : "AI models are off. Using built-in rules."}</span>}</footer>;
}

export function Button({ kind = "main", busy, children, className = "", ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "main" | "soft" | "danger" | "plain"; busy?: boolean }) {
  return <button type="button" {...rest} disabled={rest.disabled || busy} aria-busy={busy || undefined} className={`btn ${kind} ${className}`}>{busy && <span className="spin" aria-hidden="true" />}{children}</button>;
}

export const LevelTag = ({ level, trusted }: { level: Level; trusted?: boolean }) => <span className="level" style={{ color: trusted ? LEVEL.Low : LEVEL[level] }}><i />{trusted ? "Known genuine" : level}</span>;
export const Tag = ({ tone = "", children, title }: { tone?: "" | "red" | "green" | "gold" | "blue"; children: ReactNode; title?: string }) => <span className={`tag ${tone}`} title={title}>{children}</span>;

export function Panel({ title, note, tools, children, flush }: { title?: ReactNode; note?: ReactNode; tools?: ReactNode; children: ReactNode; flush?: boolean }) {
  return (
    <section className={`panel${flush ? " flush" : ""}`}>
      {title && <div className="panel-head"><div><h2>{title}</h2>{note && <p>{note}</p>}</div>{tools}</div>}
      {children}
    </section>
  );
}

export const Loading = ({ text = "Loading" }: { text?: string }) => <div className="loading" role="status"><span className="spin" />{text}</div>;
export const Failed = ({ error, again }: { error: ApiError; again?: () => void }) => <div className="failed"><p className="strong">{error.message}</p>{again && <Button kind="soft" onClick={again}>Try again</Button>}</div>;
export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => <div className="empty"><h3>{title}</h3><div>{children}</div></div>;

export function Tabs<T extends string>({ items, value, onChange, id }: { items: { key: T; label: ReactNode; count?: number }[]; value: T; onChange: (k: T) => void; id: string }) {
  return (
    <div className="tabs" role="tablist">
      {items.map((t) => <button key={t.key} role="tab" aria-selected={value === t.key} onClick={() => onChange(t.key)}>{t.label}{t.count !== undefined && <b>{t.count}</b>}{value === t.key && <motion.span layoutId={`tab-${id}`} className="tab-ink" transition={{ duration: 0.2 }} />}</button>)}
    </div>
  );
}

export function Modal({ open, close, title, children }: { open: boolean; close: () => void; title: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (!d) return; if (open && !d.open) d.showModal(); if (!open && d.open) d.close(); }, [open]);
  return (
    <dialog ref={ref} className="modal" onClose={close} onClick={(e) => e.target === ref.current && close()} aria-label={title}>
      {open && <motion.div className="modal-in" initial={{ y: 14, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ duration: 0.18 }}><div className="modal-head"><h2>{title}</h2><Button kind="plain" onClick={close}>Close</Button></div>{children}</motion.div>}
    </dialog>
  );
}

export const Bar = ({ value, color = "var(--blue)" }: { value: number; color?: string }) => <span className="bar"><motion.i style={{ background: color }} initial={{ width: 0 }} animate={{ width: `${Math.min(100, value)}%` }} transition={{ duration: 0.45, ease: "easeOut" }} /></span>;
export const Risk = ({ value, level }: { value: number; level: Level }) => <span className="risk num" role="img" aria-label={`Risk ${value} of 100, ${level}`}><b style={{ color: LEVEL[level] }}>{value}</b><Bar value={value} color={LEVEL[level]} /></span>;
export const Field = ({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) => <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>;
export const SearchBox = ({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) => <span className="search"><Search size={16} /><input type="search" placeholder={placeholder} aria-label={placeholder} value={value} onChange={(e) => onChange(e.target.value)} /></span>;
