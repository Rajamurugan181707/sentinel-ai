import { NavLink, Outlet } from "react-router-dom";
import { LogOut, ShieldCheck } from "lucide-react";
import { DEMO } from "../lib/api";
import { sections } from "../lib/sections";
import { useSession } from "../lib/session";

export default function Layout() {
  const { user, signOut, datasets, dataset, select } = useSession();
  const link = ({ isActive }: { isActive: boolean }) =>
    `flex h-9 items-center gap-2.5 rounded-lg px-2.5 text-sm transition-colors ${isActive ? "bg-raised text-ink" : "text-ink-2 hover:bg-raised/60 hover:text-ink"}`;
  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line bg-surface p-4 md:flex">
        <div className="flex items-center gap-2 px-2 pb-5 pt-2">
          <ShieldCheck size={20} strokeWidth={1.5} className="text-accent" aria-hidden />
          <span className="text-base font-medium tracking-tight">SENTINEL AI</span>
        </div>
        <label className="px-2.5 pb-1 text-xs text-ink-3" htmlFor="ds">Dataset</label>
        <select id="ds" value={dataset?.id ?? ""} onChange={(e) => select(Number(e.target.value))}
          className="mb-4 h-9 rounded-lg border border-line bg-bg px-2 text-sm text-ink">
          {datasets.length === 0 && <option value="">None yet</option>}
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <nav aria-label="Main" className="flex flex-col gap-0.5">
          {sections.map(({ path, title, icon: Icon }) => (
            <NavLink key={path} to={path} end className={link}>
              <Icon size={16} strokeWidth={1.5} aria-hidden />
              {title}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto border-t border-line px-2.5 pt-3 text-xs text-ink-3">
          <p className="truncate text-ink-2">{user?.email}</p>
          <p className="mt-0.5 flex items-center justify-between">
            <span>{user?.role}</span>
            {!DEMO && <button onClick={signOut} className="inline-flex items-center gap-1 text-ink-2 hover:text-ink"><LogOut size={14} strokeWidth={1.5} aria-hidden />Sign out</button>}
          </p>
        </div>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto">
        <nav aria-label="Main (compact)" className="flex gap-1 overflow-x-auto border-b border-line bg-surface p-2 md:hidden">
          {sections.map(({ path, title }) => (
            <NavLink key={path} to={path} end className={({ isActive }) => `h-9 shrink-0 rounded-lg px-3 text-sm leading-9 ${isActive ? "bg-raised text-ink" : "text-ink-2"}`}>{title}</NavLink>
          ))}
          {!DEMO && <button onClick={signOut} className="h-9 shrink-0 px-3 text-sm text-ink-2">Sign out</button>}
        </nav>
        {DEMO && <p role="note" className="border-b border-line bg-surface px-6 py-2 text-xs text-ink-2 md:px-8">Read-only demo of recorded results from two public research datasets. Sign-in, uploads, training and live AI are switched off; the analyst answers were recorded from the real analyst.</p>}
        <div className="mx-auto max-w-[1440px] p-6 md:p-8"><Outlet /></div>
      </main>
    </div>
  );
}
