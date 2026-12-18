import { useEffect, useRef } from "react";
import { vantaBackground, type Backdrop as Kind } from "../lib/motion";

/** A Vanta background behind the whole app; a new `kind` swaps the effect with a fade. */
export default function Backdrop({ kind, dim }: { kind: Kind; dim: boolean }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let fx: { destroy(): void } | undefined;
    let gone = false;
    const stop = (f?: { destroy(): void }) => { try { f?.destroy(); } catch { /* a Vanta effect whose canvas is already gone */ } };
    vantaBackground(el.current, kind).then((f) => (gone ? stop(f) : (fx = f))).catch(() => {});
    // Some Vanta effects throw while tearing down; that must never take the app with it.
    return () => { gone = true; stop(fx); };
  }, [kind]);
  return <div key={kind} ref={el} aria-hidden className={`backdrop pointer-events-none fixed inset-0 -z-10 ${dim ? "opacity-50" : ""}`} />;
}
