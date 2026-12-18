import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../lib/api";
import { useSession } from "../lib/session";

export const C = { grid: "#262d32", muted: "#8a959c", neutral: "#5b6770", accent: "#3dd6c6", warn: "#e8b04a", danger: "#e5806f", ok: "#5ad88a" };
export const tip = { contentStyle: { background: "#1a1f23", border: "1px solid #262d32", borderRadius: 8, fontSize: 12 }, labelStyle: { color: "#a9b3b9" }, itemStyle: { color: "#e8ecee" } };
export const axis = { stroke: C.muted, fontSize: 11, tickLine: false, axisLine: { stroke: C.grid } } as const;

export function Page({ title, sub, children, right }: { title: string; sub?: string; children: ReactNode; right?: ReactNode }) {
  return (
    <>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-2xl font-medium tracking-tight">{title}</h1>
        {right}
      </div>
      {sub && <p className="mt-1 max-w-3xl text-ink-2">{sub}</p>}
      <div className="mt-6 space-y-6">{children}</div>
    </>
  );
}

export const Card = ({ title, note, children, className = "" }: { title?: string; note?: string; children: ReactNode; className?: string }) => (
  <section className={`rounded-xl border border-line bg-surface ${className}`}>
    {title && (
      <header className="flex items-baseline justify-between gap-3 border-b border-line px-5 py-3">
        <h2 className="text-base font-medium">{title}</h2>
        {note && <span className="text-xs text-ink-3">{note}</span>}
      </header>
    )}
    <div className="p-5">{children}</div>
  </section>
);

export const Stat = ({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) => (
  <div className="rounded-xl border border-line bg-surface p-5">
    <p className="text-sm text-ink-2">{label}</p>
    <p className="mt-2 font-mono text-3xl tabular-nums">{value}</p>
    {sub && <p className="mt-1 text-xs text-ink-3">{sub}</p>}
  </div>
);

export const Grid = ({ children, cols = 4 }: { children: ReactNode; cols?: 2 | 3 | 4 }) => (
  <div className={`grid grid-cols-2 gap-4 ${cols === 4 ? "lg:grid-cols-4" : cols === 3 ? "lg:grid-cols-3" : ""}`}>{children}</div>
);

const sev: Record<string, string> = { low: "text-ink-3", elevated: "text-warn", medium: "text-warn", high: "text-danger", critical: "text-danger" };
export const Level = ({ v }: { v: string }) => (
  <span className={`inline-flex items-center gap-1.5 text-sm ${sev[v] ?? "text-ink-2"}`}>
    <span className="size-1.5 rounded-full bg-current" aria-hidden />
    {v}
  </span>
);

export function Empty({ error, what, children }: { error?: ApiError | null; what?: string; children?: ReactNode }) {
  const msg = error ? (error.status === 404 || error.status === 409 ? error.message : `Could not load ${what ?? "this"}: ${error.message}`) : null;
  return (
    <div className="rounded-xl border border-dashed border-line p-8 text-sm text-ink-2">
      {msg ?? children}
      {(error?.status === 404 || error?.status === 409 || !error) && (
        <p className="mt-2">
          <Link to="/datasets" className="text-accent underline underline-offset-4">Go to dataset management</Link>
        </p>
      )}
    </div>
  );
}

export function NeedDataset({ children }: { children: (id: number) => ReactNode }) {
  const { dataset } = useSession();
  if (!dataset) return <Empty>No dataset yet. Upload one to see results here.</Empty>;
  if (dataset.status !== "ready") return <Empty>The dataset “{dataset.name}” is {dataset.status}. It needs to be processed first.</Empty>;
  return <>{children(dataset.id)}</>;
}

export const Loading = () => <p className="text-sm text-ink-3" role="status">Loading…</p>;

export const Table = ({ head, rows, align }: { head: string[]; rows: ReactNode[][]; align?: ("l" | "r")[] }) => (
  <div className="overflow-x-auto">
    <table className="w-full text-sm">
      <thead className="text-left text-xs text-ink-3">
        <tr>{head.map((h, i) => <th key={h} className={`px-3 py-2 font-normal ${align?.[i] === "r" ? "text-right" : ""}`}>{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-t border-line">
            {r.map((c, j) => <td key={j} className={`px-3 py-2.5 ${align?.[j] === "r" ? "text-right font-mono tabular-nums" : ""}`}>{c}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

export const Why = ({ f }: { f: { feature: string; value: number; effect?: number; deviation?: number }[] | null }) =>
  f ? <span className="font-mono text-xs text-ink-2">{f.map((d) => d.feature).join(", ")}</span> : <span className="text-ink-3">—</span>;
