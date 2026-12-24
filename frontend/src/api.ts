import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "./ui";

export type Role = "admin" | "supervisor" | "officer" | "viewer";
export type Level = "Low" | "Medium" | "High" | "Critical";
export const LEVELS: Level[] = ["Critical", "High", "Medium", "Low"];
export type Me = { id: number; email: string; name: string; rank: string; role: Role; active: boolean; permissions: string[] };
export type Batch = { id: number; filename: string; created_at: string; status: "queued" | "running" | "done" | "failed"; step: string; done: number; total: number; stats: Record<string, number>; error: string };
export type Clue = { kind: string; value: string; found_by: string; snippet: string };
export type Complaint = {
  id: number; ack_no: string; category: string; sub_category: string; reported_on: string | null; district: string; police_station: string; complainant: string; complainant_mobile: string;
  masked: boolean; amount: number; narrative: string; language: string; clues: Clue[]; sites: { id: number; domain: string; risk: number; level: Level }[]; similarity?: number; similar?: Complaint[];
};
export type Site = {
  id: number; domain: string; url: string; status: string; source: string; trusted: boolean; watched: boolean; risk: number; level: Level; payment_risk: number; red_flags: number; type: string; fraud: string;
  confidence: number; unsure: boolean; action: string; verification: "Pending" | "Confirmed" | "Rejected" | "Deferred"; verified_type: string; network_id: number | null; network: string; reports: number;
  lost: number; trap: boolean; copies: string; result: string; checked_at: string; beads: number[]; shot: number | null; upi: string[];
};
export type Flag = { id: number; code: string; group: string; title: string; points: number; reason: string; found_by: string; review: "Pending" | "Confirmed" | "Rejected" };
export type Evidence = { id: number; captured_at: string; url: string; final_url: string; result: string; http_status: number | null; redirects: string[]; title: string; view: string; sha256: string; has_picture: boolean; unchanged: boolean | null };
export type SiteFull = Site & {
  reason: string; engine: string; remarks: string; applicable: number; verified_by: string; verified_at: string | null; flags: Flag[]; text: string; dna: number[]; dna_group: string; genuine_shot: boolean; ai_ran: boolean;
  intel: { ip?: string; asn?: string; host?: string; registrar?: string; registrant?: string; privacy?: boolean; created?: string; expires?: string; ns?: string[]; mx?: string[]; history?: { ip: string; seen: string }[]; ssl?: { issuer?: string; serial?: string; valid_to?: string; shared?: boolean } | null; source?: string };
  page: { title?: string; hidden?: string[]; ai_trap?: string; asks?: string[]; forms?: { name: string; type: string }[]; cloaked?: boolean; redirects?: string[]; phones?: string[]; telegram?: string[] };
  payment: { modes?: string[]; gateway?: string; gateway_domain?: string; upi?: string[]; accounts?: string[]; crypto?: string[]; beneficiary?: string; illegal_gateway?: string; red_flags?: number; changed?: string };
  blacklist: { status: string; hits: { source: string; reliability: number; reason: string; listed_on: string; action: string }[] };
  lookalike: { brand?: string; domain?: string; how?: string }; evidence: Evidence[]; complaints: Complaint[]; scale: { medium: number; high: number; critical: number };
};
export type Count = { seen: number; reports: number; once: number; twice: number; hidden: number; total: number; low: number; high: number; covered: number; found: number; hunted: number; left: number };
export type Net = { id: number; name: string; hunted_at: string | null; count: Count; lost: number; risk: number; sites: { id: number; domain: string; source: string; risk: number }[] };
export type Point = { id: string; kind: string; value: string; label: string; who: string; sites: number[]; genuine: string[]; weight: number };
export type Candidate = { id: number; domain: string; status: "proposed" | "weak" | "confirmed" | "rejected"; upi: string; has_picture: boolean; clues: { kind: string; label: string; value: string; same_as: string }[] };
export type NetFull = Net & {
  graph: { sites: { id: number; domain: string; risk: number; level: Level; reports: number; source: string; verification: string; upi: string[]; shot: number | null }[]; points: Point[]; genuine: string[] };
  plan: { points: string[]; stops: number[]; genuine_hit: string[]; one_by_one: number; left: number[] }; words: string[]; candidates: Candidate[]; hunt?: { words: string[]; searched: number; already_known: number };
};
export type Notice = {
  id: number; ref_no: string; site_id: number; domain: string; recipient: string; recipient_email: string; recipient_role: string; status: "Draft" | "Sent for approval" | "Approved" | "Returned"; comment: string;
  author: string; created_by: number; created_at: string; decider: string; decided_at: string | null;
  body: { unit: string; address: string; state: string; subject: string; facts: string; basis: string; provisions: string; act: string; findings: string[]; urls: string[]; ip: string; payment: string; request: string; acks: string[]; evidence: { captured: string; sha256: string; title: string } };
};
export type AlertRow = { id: number; at: string; site_id: number; domain: string; field: string; old: string; new: string; important: boolean; seen: boolean };
export type Overview = {
  sites: Site[]; networks: Net[]; numbers: Record<"complaints" | "lost" | "scams" | "networks" | "unseen" | "waiting" | "unsure" | "confirmed" | "evidence" | "traps", number>;
  tasks: Record<"verify" | "proposed" | "not_hunted" | "approve" | "returned" | "alerts", number>; days: { day: string; complaints: number; lost: number }[]; kinds: [string, number][]; districts: [string, number][];
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T = unknown>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const form = options.body instanceof FormData;
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, {
      method: options.method ?? (options.body === undefined ? "GET" : "POST"),
      headers: options.body !== undefined && !form ? { "Content-Type": "application/json" } : undefined,
      body: form ? (options.body as FormData) : options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "The SILAMBU server did not answer. Check that it is running, then try again.");
  }
  if (r.status === 204) return undefined as T;
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    throw new ApiError(r.status, typeof d === "string" ? d : Array.isArray(d) ? "Check the form: a value is missing or not valid." : "Something went wrong on the server. Try again.");
  }
  return data as T;
}

export const useGet = <T>(path: string, options: { every?: number | false; enabled?: boolean } = {}) =>
  useQuery<T, ApiError>({ queryKey: path.split(/[/?]/).concat(path), queryFn: () => api<T>(path), refetchInterval: options.every, enabled: options.enabled });

/** Runs a change, then refreshes every list, because one site can change what is known about the others. */
export function useDo<A, R = unknown>(run: (arg: A) => Promise<R>, options: { done?: (r: R, arg: A) => void; say?: string | ((r: R, arg: A) => string) } = {}) {
  const client = useQueryClient();
  return useMutation<R, ApiError, A>({
    mutationFn: run,
    onSuccess: (r, arg) => {
      client.invalidateQueries();
      if (options.say) toast(typeof options.say === "function" ? options.say(r, arg) : options.say);
      options.done?.(r, arg);
    },
    onError: (e) => toast(e.message, true),
  });
}

export const rupees = (n: number) => `₹${Math.round(n).toLocaleString("en-IN")}`;
export const shortRupees = (n: number) => (n >= 1e7 ? `₹${(n / 1e7).toFixed(1)} crore` : n >= 1e5 ? `₹${(n / 1e5).toFixed(1)} lakh` : rupees(n));
export const day = (d?: string | null) => (d ? new Date(d).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "Not known");
export const time = (d?: string | null) => (d ? new Date(d).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "Not known");
export const many = (n: number, one: string, more = `${one}s`) => `${n.toLocaleString("en-IN")} ${n === 1 ? one : more}`;

export type GNode = { id: string; kind: string; value: string; links: number; ref?: number; risk?: number; level?: Level; genuine?: boolean; type?: string; reports?: number; lost?: number; network_name?: string; district?: string; day?: string };
export type Graph = { nodes: GNode[]; edges: [string, string][]; kinds: Record<string, string> };
export type Why = { strength: "" | "Strong" | "Weak" | "Direct" | "Indirect" | "None"; facts: string[]; path: string[]; names: string[]; text: string; engine: string };
export type Region = { district: string; day: string; kind: string; network_id: number | null; network: string; complaints: number; lost: number };
export type AiRun = { id: number; at: string; task: string; model: string; subject: string; link: string; read: string; answer: Record<string, any>; ok: boolean; ms: number };
export type Activity = {
  runs: AiRun[]; totals: Record<string, { runs: number; failed: number; seconds: number }>; effect: Record<"clues" | "ai_clues" | "sites" | "ai_sites" | "ai_flags" | "unsure", number>;
  waiting: number; job: { running: boolean; done: number; total: number; error: string };
};
export type Reply = { type: "step" | "answer" | "error"; text: string; facts?: string[]; engine?: string; links?: { label: string; to: string }[] };

/** Asks SILAMBU a question and reports each step as soon as the server sends it. */
export async function ask(question: string, history: { who: string; text: string }[], onReply: (r: Reply) => void) {
  const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, history }) }).catch(() => null);
  if (!r?.ok || !r.body) throw new ApiError(r?.status ?? 0, r?.status === 401 ? "Your session has ended. Please sign in again." : "SILAMBU did not answer. Try again.");
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  for (;;) {
    const { value, done } = await reader.read();
    const lines = (rest + (value ?? "")).split("\n");
    rest = done ? "" : lines.pop()!;
    for (const l of lines) if (l.trim()) onReply(JSON.parse(l));
    if (done) return;
  }
}
