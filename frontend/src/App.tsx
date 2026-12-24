import { useQueryClient } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { createContext, lazy, Suspense, useContext, useEffect, useRef } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api, useGet, type Me, type Overview, type Role } from "./api";
import { Mark } from "./art";
import { Ask } from "./Ask";
import Login from "./pages/Login";
import { Loading } from "./ui";

const Home = lazy(() => import("./pages/Home"));
const Complaints = lazy(() => import("./pages/Complaints"));
const Sites = lazy(() => import("./pages/Sites"));
const SitePage = lazy(() => import("./pages/Site"));
const Networks = lazy(() => import("./pages/Networks"));
const NetworkPage = lazy(() => import("./pages/Network"));
const Graph = lazy(() => import("./pages/Graph"));
const Radar = lazy(() => import("./pages/Radar"));
const Activity = lazy(() => import("./pages/Activity"));
const Notices = lazy(() => import("./pages/Notices"));
const Watch = lazy(() => import("./pages/Watch"));
const Scoreboard = lazy(() => import("./pages/Scoreboard"));
const Settings = lazy(() => import("./pages/Settings"));

const Who = createContext<Me>(null!);
export const useMe = () => useContext(Who);
export const useCan = () => { const me = useMe(); return (p: string) => me.permissions.includes(p); };
export const ROLE: Record<Role, string> = { officer: "Patrolling officer", supervisor: "Supervisor", admin: "Administrator", viewer: "Auditor" };

const LINKS: { to: string; label: string; count?: (t: Overview["tasks"]) => number }[] = [
  { to: "/", label: "Today" }, { to: "/complaints", label: "Complaints" }, { to: "/sites", label: "Websites", count: (t) => t.verify }, { to: "/networks", label: "Networks", count: (t) => t.proposed }, { to: "/graph", label: "Graph" }, { to: "/radar", label: "Radar" },
  { to: "/notices", label: "Notices", count: (t) => t.approve + t.returned }, { to: "/watch", label: "Monitoring", count: (t) => t.alerts }, { to: "/ai", label: "AI activity" }, { to: "/scoreboard", label: "Accuracy" }, { to: "/settings", label: "Settings" },
];

function Top() {
  const me = useMe(), client = useQueryClient(), tasks = useGet<Overview>("overview").data?.tasks, { pathname } = useLocation(), bar = useRef<HTMLElement>(null);
  const leave = async () => { await api("auth/logout", { method: "POST" }).catch(() => {}); client.clear(); location.assign("/"); };
  // On a phone the links scroll sideways. Keep the current one in view.
  useEffect(() => { const a = bar.current?.querySelector<HTMLElement>(".active"); if (a && bar.current) bar.current.scrollLeft = a.offsetLeft - bar.current.clientWidth / 2 + a.clientWidth / 2; }, [pathname]);
  return (
    <header className="top">
      <Link to="/" className="brand"><Mark /><b>SILAMBU</b></Link>
      <nav ref={bar} aria-label="Main">{LINKS.map(({ to, label, count }) => <NavLink key={to} to={to} end={to === "/"}>{label}{!!(tasks && count?.(tasks)) && <span className="n">{count(tasks)}</span>}</NavLink>)}</nav>
      <div className="who"><span><b>{me.name}</b><small>{ROLE[me.role]}</small></span><button onClick={leave} aria-label="Sign out" title="Sign out"><LogOut size={18} /></button></div>
    </header>
  );
}

function Shell() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return (
    <>
      <Top />
      <main>
        <Suspense fallback={<Loading />}>
          <Routes>
            <Route path="/" element={<Home />} /><Route path="/complaints" element={<Complaints />} /><Route path="/sites" element={<Sites />} /><Route path="/sites/:id" element={<SitePage />} />
            <Route path="/networks" element={<Networks />} /><Route path="/networks/:id" element={<NetworkPage />} /><Route path="/notices" element={<Notices />} /><Route path="/watch" element={<Watch />} />
            <Route path="/graph" element={<Graph />} /><Route path="/radar" element={<Radar />} /><Route path="/ai" element={<Activity />} />
            <Route path="/scoreboard" element={<Scoreboard />} /><Route path="/settings" element={<Settings />} /><Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </main>
      <Ask />
    </>
  );
}

export function App() {
  const me = useGet<Me | null>("auth/me");
  if (me.isPending) return <Loading text="Opening SILAMBU" />;
  if (!me.data) return <Login offline={me.error && me.error.status !== 401 ? me.error.message : ""} />;
  return <Who.Provider value={me.data}><Shell /></Who.Provider>;
}
