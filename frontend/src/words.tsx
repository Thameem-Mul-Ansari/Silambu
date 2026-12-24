import type { ReactNode } from "react";
import type { Clue } from "./api";

const KIND: Record<string, string> = {
  website: "Website", upi: "UPI ID", phone: "Phone", telegram: "Telegram", bank_account: "Bank account", email: "Email", instagram: "Instagram", facebook: "Facebook", whatsapp: "WhatsApp", crypto: "Crypto wallet", handle: "Account name", url: "Full link", ifsc: "IFSC", transaction: "Transaction",
};
const kind = (k: string) => KIND[k] ?? k;

/** Finds a clue again in the victim's own spelling, such as "site dot com" or "hxxps://site[.]com". */
const pattern = (c: Clue) => {
  const body = c.value.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&").replace(/\\\./g, "\\s*(?:\\.|\\[\\.\\]|\\(\\.\\)|\\bdot\\b)\\s*");
  return new RegExp(c.kind === "website" ? `(?:h[tx]{2}ps?:\\/\\/)?(?:www\\.)?${body}` : c.kind === "telegram" || c.kind === "handle" ? `@?${body}` : c.kind === "phone" ? c.value.split("").join("[\\s-]?") : body, "i");
};

/** Marks each clue where the victim wrote it. */
export function Marked({ text, clues }: { text: string; clues: Clue[] }) {
  const spots = clues.flatMap((c) => { const m = pattern(c).exec(text); return m ? [{ i: m.index, end: m.index + m[0].length, c }] : []; }).sort((a, b) => a.i - b.i || b.end - a.end);
  const out: ReactNode[] = [];
  let at = 0;
  spots.forEach((s, n) => {
    if (s.i < at) return;
    out.push(text.slice(at, s.i), <mark key={n} className={`k-${s.c.kind}`} title={`${kind(s.c.kind)}: ${s.c.value}`}>{text.slice(s.i, s.end)}</mark>);
    at = s.end;
  });
  return <>{out}{text.slice(at)}</>;
}
export const ClueTag = ({ clue }: { clue: Clue }) => <span className="tag break"><span className="mute">{kind(clue.kind)}</span>{clue.value}</span>;
