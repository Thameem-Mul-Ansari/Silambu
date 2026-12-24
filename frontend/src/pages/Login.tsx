import { useQueryClient } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, useGet, type Level, type Me, type Role } from "../api";
import { ROLE } from "../App";
import { Mark } from "../art";
import type { CityGroup } from "../city";
import { CityMap, type Place } from "../CityMap";
import { Button, Field, Hl } from "../ui";

type Options = { demo: boolean; password: string; accounts: { email: string; name: string; rank: string; role: Role }[] };

// A drawing only. The sign-in page never shows a real case.
const LEVELS: Level[] = ["Critical", "High", "Critical", "Medium", "Critical", "High"];
const draw = (id: number, streets: number[], hidden: number): CityGroup<Place> => ({ id, name: "", note: "", hidden, sites: streets.flatMap((n, s) => Array.from({ length: n }, (_, i) => ({ id: id * 100 + s * 10 + i, upi: [`${id}-${s}-payment-id`], domain: "", level: LEVELS[(i * 2 + s + id) % 6], reports: 1 + ((i * 5 + id + s) % 5) }))) });
const TOWN = [draw(1, [7, 4], 4), draw(2, [6, 3], 2), draw(3, [5, 3], 1), draw(4, [4, 6], 2)], PARKS = [9001, 9002, 9003].map((id) => ({ id, domain: "" })), ROUND = [{ site: 100 }, { site: 212 }, { site: 401 }];

export default function Login({ offline }: { offline: string }) {
  const client = useQueryClient(), options = useGet<Options>("auth/options").data;
  const [email, setEmail] = useState(""), [password, setPassword] = useState(""), [wrong, setWrong] = useState(""), [busy, setBusy] = useState("");
  const enter = async (e: string, p: string, who: string) => {
    setBusy(who); setWrong("");
    try { client.setQueryData(["auth", "me", "auth/me"], await api<Me>("auth/login", { body: { email: e, password: p } })); }
    catch (x) { setWrong((x as Error).message); setBusy(""); }
  };
  return (
    <div className="login">
      <div className="login-side">
        <div className="brand"><Mark size={34} /><b>SILAMBU</b></div>
        <div><h1 className="say">Scam websites live on streets. <Hl>Patrol them.</Hl></h1><p>SILAMBU reads complaints, finds the websites behind them, and shows officers which payment IDs hold them together.</p></div>
        <form className="login-form" onSubmit={(e: FormEvent) => { e.preventDefault(); enter(email, password, "form"); }}>
          <h2>Sign in</h2>
          <Field label="Email"><input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="Password"><input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          {(wrong || offline) && <p className="bad" role="alert">{wrong || offline}</p>}
          <Button type="submit" className="big" busy={busy === "form"}>Sign in</Button>
        </form>
        {options?.demo && <div className="accounts"><h3>Or use a demo account</h3><ul>{options.accounts.map((a) => <li key={a.email}><button disabled={!!busy} onClick={() => enter(a.email, options.password, a.email)}><span><b className="strong">{ROLE[a.role]}</b><small>{a.name}, {a.rank}</small></span><ChevronRight size={18} /></button></li>)}</ul></div>}
        <p className="mute small">Prototype by Team SILAMBU for the Tamil Nadu Police Hackathon 2026. This is not an official police website.</p>
      </div>
      <CityMap quiet groups={TOWN} genuine={PARKS} stops={ROUND} />
    </div>
  );
}
