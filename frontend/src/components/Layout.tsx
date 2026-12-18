import { useEffect, useRef } from "react";
import { Outlet } from "react-router-dom";
import { LogOut, ShieldCheck } from "lucide-react";
import { DEMO } from "../lib/api";
import { ViewLink, useTransitionGate } from "../lib/nav";
import { smoothScroll } from "../lib/motion";
import { sections } from "../lib/sections";
import { useSession } from "../lib/session";

const groups = ["Monitor", "Assist", "Manage"];

export default function Layout() {
  const { user, signOut, datasets, dataset, select } = useSession();
  const main = useRef<HTMLElement>(null);
  useTransitionGate(main);
  useEffect(() => (main.current ? smoothScroll(main.current) : undefined), []);
  const link = ({ isActive }: { isActive: boolean }) =>
    `relative flex min-h-9 items-center gap-2.5 rounded-lg px-2.5 text-sm transition-colors ${isActive ? "bg-white/[0.07] text-ink shadow-[inset_0_1px_0_rgba(255,255,255,0.08)] before:absolute before:inset-y-2 before:-left-0.5 before:w-0.5 before:rounded-full before:bg-accent before:shadow-[0_0_10px_var(--color-accent)]" : "text-ink-2 hover:bg-white/[0.04] hover:text-ink"}`;
  return (
    <div className="flex h-full">
      <aside className="glass hidden w-64 shrink-0 flex-col rounded-none border-y-0 border-l-0 p-4 md:flex">
        <div className="flex items-center gap-2 px-2.5 pb-5 pt-1">
          <ShieldCheck size={22} strokeWidth={1.75} className="text-accent" aria-hidden />
          <span className="text-[17px] font-semibold tracking-tight">SENTINEL AI</span>
        </div>
        <label className="px-2.5 pb-1 text-[13px] text-ink-3" htmlFor="ds">Dataset</label>
        <select id="ds" value={dataset?.id ?? ""} onChange={(e) => select(Number(e.target.value))} className="field mb-5">
          {datasets.length === 0 && <option value="">None yet</option>}
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <nav aria-label="Main" className="flex flex-col gap-4 overflow-y-auto">
          {groups.map((g) => (
            <div key={g}>
              <p className="px-2.5 pb-1 text-[13px] text-ink-3">{g}</p>
              <div className="flex flex-col gap-0.5">
                {sections.filter((s) => s.group === g).map(({ path, title, icon: Icon }) => (
                  <ViewLink key={path} to={path} end className={link}>
                    <Icon size={17} strokeWidth={1.75} aria-hidden />
                    {title}
                  </ViewLink>
                ))}
              </div>
            </div>
          ))}
        </nav>
        <div className="mt-auto border-t border-line px-2.5 pt-3 text-[13px] text-ink-3">
          <p className="truncate text-ink-2">{user?.email}</p>
          <p className="mt-0.5 flex min-h-8 items-center justify-between">
            <span>{user?.role}</span>
            {!DEMO && <button onClick={signOut} className="inline-flex min-h-8 items-center gap-1.5 text-ink-2 transition-colors hover:text-ink"><LogOut size={15} strokeWidth={1.75} aria-hidden />Sign out</button>}
          </p>
        </div>
      </aside>
      <main ref={main} className="min-w-0 flex-1 overflow-y-auto"><div>
        <nav aria-label="Main (compact)" className="glass flex gap-1 overflow-x-auto rounded-none border-x-0 border-t-0 p-2 md:hidden">
          {sections.map(({ path, title }) => (
            <ViewLink key={path} to={path} end className={({ isActive }) => `flex min-h-10 shrink-0 items-center rounded-lg px-3 text-sm ${isActive ? "bg-raised text-ink" : "text-ink-2"}`}>{title}</ViewLink>
          ))}
          {!DEMO && <button onClick={signOut} className="min-h-10 shrink-0 px-3 text-sm text-ink-2">Sign out</button>}
        </nav>
        {DEMO && <p role="note" className="border-b border-line bg-bg/60 px-6 py-2 text-[13px] text-ink-2 md:px-8">Read-only demo of recorded results from two public research datasets. Sign-in, uploads, training and live AI are switched off; the analyst answers were recorded from the real analyst.</p>}
        <div className="page-frame mx-auto max-w-[1440px] p-6 md:p-8"><Outlet /></div>
      </div></main>
    </div>
  );
}
