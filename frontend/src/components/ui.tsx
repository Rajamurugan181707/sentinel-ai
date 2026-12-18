import { useEffect, useRef, useState, type PointerEvent, type ReactNode } from "react";
import { CircleAlert, CircleCheck, CircleDashed, CircleX, LoaderCircle, Minus, OctagonAlert, TriangleAlert, type LucideIcon } from "lucide-react";
import { useGSAP } from "@gsap/react";
import { ApiError } from "../lib/api";
import { NO_MOTION, gsap } from "../lib/motion";
import { ViewLink } from "../lib/nav";
import { useSession } from "../lib/session";

// Chart colours are read by Recharts as strings, so they live here once, matching the tokens in index.css.
export const C = { grid: "#263140", muted: "#8896a5", neutral: "#5f6f80", accent: "#3dd6c6", warn: "#e8b04a", danger: "#f2897c", critical: "#ff6b6b", ok: "#5ad88a" };
export const tip = { contentStyle: { background: "rgba(19,26,34,0.82)", backdropFilter: "blur(10px)", border: "1px solid rgba(255,255,255,0.12)", borderRadius: 10, fontSize: 13, boxShadow: "0 10px 30px rgba(0,0,0,0.4)" }, labelStyle: { color: "#a9b6c3" }, itemStyle: { color: "#e7edf3" } };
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

/** A glass panel that rises into place as it scrolls into view. */
export function Card({ title, note, children, className = "" }: { title?: string; note?: string; children: ReactNode; className?: string }) {
  const ref = useRef<HTMLElement>(null);
  useGSAP(() => {
    const el = ref.current;
    if (!el) return;
    gsap.matchMedia().add(NO_MOTION, () => {
      gsap.from(el, {
        autoAlpha: 0, y: 28, rotateX: -6, transformPerspective: 900, duration: 0.7, ease: "power3.out",
        delay: Math.min(Array.prototype.indexOf.call(el.parentElement?.children ?? [], el), 4) * 0.06,
        clearProps: "transform,opacity,visibility",
        scrollTrigger: { trigger: el, scroller: el.closest("main") ?? undefined, start: "top 92%", once: true },
      });
    });
  }, { scope: ref });
  return (
  <section ref={ref} className={`glass rounded-xl ${className}`}>
    {title && (
      <header className="flex flex-wrap items-baseline justify-between gap-x-4 border-b border-line px-5 py-3">
        <h2 className="text-base font-medium">{title}</h2>
        {note && <span className="text-[13px] text-ink-3">{note}</span>}
      </header>
    )}
    <div className="p-5">{children}</div>
  </section>
  );
}

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Turns its content a few degrees toward the pointer and catches a glare. The outer box stays still, so the pointer target never moves. */
export function Tilt({ children, className = "", max = 7 }: { children: ReactNode; className?: string; max?: number }) {
  const surface = useRef<HTMLDivElement>(null);
  const move = (e: PointerEvent) => {
    const el = surface.current;
    if (!el || e.pointerType !== "mouse" || reducedMotion()) return;
    const r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    el.style.setProperty("--ry", `${(x - 0.5) * 2 * max}deg`);
    el.style.setProperty("--rx", `${-(y - 0.5) * 2 * max}deg`);
    el.style.setProperty("--gx", `${x * 100}%`);
    el.style.setProperty("--gy", `${y * 100}%`);
  };
  const leave = () => { surface.current?.style.removeProperty("--rx"); surface.current?.style.removeProperty("--ry"); };
  return (
    <div className="tilt" onPointerMove={move} onPointerLeave={leave}>
      <div ref={surface} className={`tilt-surface ${className}`}>
        {children}
        <span className="tilt-glare" aria-hidden />
      </div>
    </div>
  );
}

/** Counts up to a whole number once, when it first appears. */
export function CountUp({ to }: { to: number }) {
  const [n, setN] = useState(reducedMotion() ? to : 0);
  useEffect(() => {
    if (reducedMotion()) return setN(to);
    let raf = 0;
    const t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 800);
      setN(Math.round(to * (1 - Math.pow(1 - k, 3))));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [to]);
  return <>{n.toLocaleString("en-IN")}</>;
}

/** A figure and its label. */
export const Stat = ({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) => (
  <Tilt className="glass h-full rounded-xl p-5">
    <p className="text-sm text-ink-2">{label}</p>
    <p className="mt-2 font-mono text-[28px] font-medium leading-none tabular-nums">
      {typeof value === "string" && /^\d[\d,]*$/.test(value) ? <CountUp to={Number(value.replace(/,/g, ""))} /> : value}
    </p>
    {sub && <p className="mt-2 text-[13px] leading-snug text-ink-3">{sub}</p>}
  </Tilt>
);

const toneColor = { ok: C.ok, accent: C.accent, warn: C.warn, danger: C.danger } as const;
/** A rate from 0 to 1 drawn as a half-circle arc that fills in once. */
export function Gauge({ value, tone = "accent" }: { value: number | null; tone?: keyof typeof toneColor }) {
  const [drawn, setDrawn] = useState(false);
  useEffect(() => { const id = requestAnimationFrame(() => setDrawn(true)); return () => cancelAnimationFrame(id); }, []);
  const len = Math.PI * 64, v = Math.max(0, Math.min(1, value ?? 0));
  return (
    <svg viewBox="0 0 160 92" className="w-full max-w-[200px]" role="img" aria-label={value == null ? "not measured" : `${(v * 100).toFixed(1)} percent`}>
      <path d="M16 80 A64 64 0 0 1 144 80" fill="none" stroke={C.grid} strokeWidth="10" strokeLinecap="round" />
      {value != null && <path className="gauge-arc" d="M16 80 A64 64 0 0 1 144 80" fill="none" stroke={toneColor[tone]} strokeWidth="10" strokeLinecap="round" strokeDasharray={len} strokeDashoffset={drawn ? len * (1 - v) : len} />}
      <text x="80" y="74" textAnchor="middle" className="fill-ink font-mono" fontSize="26" fontWeight="500">{value == null ? "–" : `${(v * 100).toFixed(v >= 0.995 || v < 0.1 ? 1 : 0)}%`}</text>
    </svg>
  );
}
export const GaugeTile = ({ label, value, sub, tone }: { label: string; value: number | null; sub?: string; tone?: keyof typeof toneColor }) => (
  <Tilt className="glass h-full rounded-xl p-5">
    <p className="text-sm text-ink-2">{label}</p>
    <div className="mt-2 flex justify-center"><Gauge value={value} tone={tone} /></div>
    {sub && <p className="text-center text-[13px] leading-snug text-ink-3">{sub}</p>}
  </Tilt>
);
/** Higher is better by default; pass lowerIsBetter for a rate such as false alarms. */
export const toneFor = (v: number | null, lowerIsBetter = false): keyof typeof toneColor => (v == null ? "accent" : (lowerIsBetter ? 1 - v : v) >= 0.9 ? "ok" : (lowerIsBetter ? 1 - v : v) >= 0.7 ? "warn" : "danger");

export const Grid = ({ children, cols = 4 }: { children: ReactNode; cols?: 2 | 3 | 4 }) => (
  <div className={`stagger-grid grid grid-cols-2 gap-4 ${cols === 4 ? "lg:grid-cols-4" : cols === 3 ? "lg:grid-cols-3" : ""}`}>{children}</div>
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
  <div data-lenis-prevent={tall ? "" : undefined} className={`overflow-x-auto ${tall ? "max-h-[28rem] overflow-y-auto" : ""}`}>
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
      <div className="bar-reveal flex h-3 gap-0.5 rounded-full" role="img" aria-label={parts.map((p) => `${p.label} ${((p.value / total) * 100).toFixed(1)}%`).join(", ")}>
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
