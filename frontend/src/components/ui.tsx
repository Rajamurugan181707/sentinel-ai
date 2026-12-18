import type { ReactNode } from "react";
import { CircleAlert, CircleCheck, CircleDashed, CircleX, LoaderCircle, Minus, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";
import { ApiError } from "../lib/api";
import { ViewLink } from "../lib/nav";
import { useSession } from "../lib/session";

// Chart colours are read by Recharts as strings, so they live here once, matching the tokens in index.css.
export const C = { grid: "#263140", muted: "#8896a5", neutral: "#5f6f80", accent: "#3dd6c6", warn: "#e8b04a", danger: "#f2897c", critical: "#ff6b6b", ok: "#5ad88a" };
export const tip = { contentStyle: { background: "#1a232d", border: "1px solid #263140", borderRadius: 8, fontSize: 13 }, labelStyle: { color: "#a9b6c3" }, itemStyle: { color: "#e7edf3" } };
export const axis = { stroke: C.muted, fontSize: 12, tickLine: false, axisLine: { stroke: C.grid } } as const;

export function Page({ title, sub, children, right }: { title: string; sub?: string; children: ReactNode; right?: ReactNode }) {
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div className="min-w-0">
          <h1 className="text-[26px] font-semibold leading-tight tracking-tight">{title}</h1>
          {sub && <p className="mt-1 max-w-3xl text-[15px] text-ink-2">{sub}</p>}
        </div>
        {right}
      </div>
      <div className="mt-6 space-y-6">{children}</div>
    </>
  );
}

export const Card = ({ title, note, children, className = "" }: { title?: string; note?: string; children: ReactNode; className?: string }) => (
  <section className={`rounded-xl border border-line bg-surface ${className}`}>
    {title && (
      <header className="flex flex-wrap items-baseline justify-between gap-x-4 border-b border-line px-5 py-3">
        <h2 className="text-base font-medium">{title}</h2>
        {note && <span className="text-[13px] text-ink-3">{note}</span>}
      </header>
    )}
    <div className="p-5">{children}</div>
  </section>
);

/** A figure and its label. Hover only brightens the border; nothing moves. */
export const Stat = ({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) => (
  <div className="rounded-xl border border-line bg-surface p-5 transition-colors hover:border-ink-3/40">
    <p className="text-sm text-ink-2">{label}</p>
    <p className="mt-2 font-mono text-[28px] font-medium leading-none tabular-nums">{value}</p>
    {sub && <p className="mt-2 text-[13px] leading-snug text-ink-3">{sub}</p>}
  </div>
);

export const Grid = ({ children, cols = 4 }: { children: ReactNode; cols?: 2 | 3 | 4 }) => (
  <div className={`grid grid-cols-2 gap-4 ${cols === 4 ? "lg:grid-cols-4" : cols === 3 ? "lg:grid-cols-3" : ""}`}>{children}</div>
);

/** Status is an icon and a word, never colour alone. */
const tone: Record<string, [LucideIcon, string]> = {
  ready: [CircleCheck, "text-ok"], failed: [CircleX, "text-critical"], training: [LoaderCircle, "text-ink-2"], processing: [LoaderCircle, "text-ink-2"],
  "not trained": [CircleDashed, "text-ink-3"], "not implemented": [CircleDashed, "text-ink-3"], "not configured": [CircleDashed, "text-warn"], unavailable: [CircleAlert, "text-warn"],
  "needs mapping": [CircleAlert, "text-warn"], uploaded: [CircleDashed, "text-ink-2"], low: [Minus, "text-ink-3"], elevated: [TriangleAlert, "text-warn"],
  medium: [TriangleAlert, "text-warn"], high: [OctagonAlert, "text-danger"], critical: [OctagonAlert, "text-critical"],
};
export const Level = ({ v }: { v: string }) => {
  const [Icon, color] = tone[v] ?? [CircleDashed, "text-ink-2"];
  return (
    <span className={`inline-flex items-center gap-1.5 text-sm ${color}`}>
      <Icon size={15} strokeWidth={1.75} aria-hidden className={v === "training" || v === "processing" ? "spin" : ""} />
      {v}
    </span>
  );
};

export const Skeleton = ({ className = "" }: { className?: string }) => <div className={`skeleton ${className}`} aria-hidden />;

/** The shape of a data page while it loads. */
export const PageSkeleton = () => (
  <div role="status" aria-label="Loading" className="space-y-6">
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[112px]" />)}</div>
    <Skeleton className="h-[280px]" />
  </div>
);
export const Loading = PageSkeleton;

export function Empty({ error, what, children }: { error?: ApiError | null; what?: string; children?: ReactNode }) {
  const known = error && (error.status === 404 || error.status === 409);
  const msg = error ? (known ? error.message : `Could not load ${what ?? "this"}: ${error.message}`) : null;
  return (
    <div className="rounded-xl border border-dashed border-line px-6 py-8 text-[15px] text-ink-2">
      <p className="flex items-start gap-2.5">
        {error && !known ? <CircleAlert size={18} strokeWidth={1.75} className="mt-0.5 shrink-0 text-warn" aria-hidden /> : <CircleDashed size={18} strokeWidth={1.75} className="mt-0.5 shrink-0 text-ink-3" aria-hidden />}
        <span>{msg ?? children}</span>
      </p>
      {(known || !error) && (
        <p className="mt-3 pl-7">
          <ViewLink to="/datasets" className="font-medium text-accent underline underline-offset-4">Open dataset management</ViewLink>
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

export const Table = ({ head, rows, align, tall }: { head: string[]; rows: ReactNode[][]; align?: ("l" | "r")[]; tall?: boolean }) => (
  <div className={`overflow-x-auto ${tall ? "max-h-[28rem] overflow-y-auto" : ""}`}>
    <table className="tbl w-full text-sm">
      <thead className="text-left text-[13px] text-ink-3">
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
  f ? <span className="font-mono text-[13px] text-ink-2">{f.map((d) => d.feature).join(", ")}</span> : <span className="text-ink-3">–</span>;

/** The severity bar: one row showing how all flows split, with the counts underneath. */
export function Composition({ parts }: { parts: { label: string; value: number; color: string }[] }) {
  const total = parts.reduce((a, p) => a + p.value, 0) || 1;
  return (
    <div>
      <div className="flex h-3 gap-0.5 overflow-hidden rounded-full" role="img" aria-label={parts.map((p) => `${p.label} ${((p.value / total) * 100).toFixed(1)}%`).join(", ")}>
        {parts.filter((p) => p.value > 0).map((p) => <div key={p.label} style={{ flexGrow: p.value, background: p.color, minWidth: 3 }} />)}
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
        {parts.map((p) => (
          <div key={p.label}>
            <dt className="flex items-center gap-2 text-sm text-ink-2"><span className="size-2.5 rounded-sm" style={{ background: p.color }} aria-hidden />{p.label}</dt>
            <dd className="mt-0.5 font-mono text-lg tabular-nums">{p.value.toLocaleString("en-IN")}<span className="ml-2 text-[13px] text-ink-3">{((p.value / total) * 100).toFixed(1)}%</span></dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
