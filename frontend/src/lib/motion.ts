import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";

gsap.registerPlugin(ScrollTrigger);

export { gsap, ScrollTrigger };
export const NO_MOTION = "(prefers-reduced-motion: no-preference)";
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Lenis smooth scrolling on one scrolling element, driven by GSAP's ticker so ScrollTrigger stays in step. */
export function smoothScroll(wrapper: HTMLElement): () => void {
  const content = wrapper.firstElementChild;
  if (reduced() || !content) return () => {};
  const lenis = new Lenis({ wrapper, content, lerp: 0.1 });
  lenis.on("scroll", ScrollTrigger.update);
  const tick = (t: number) => lenis.raf(t * 1000);
  gsap.ticker.add(tick);
  gsap.ticker.lagSmoothing(0);
  return () => {
    gsap.ticker.remove(tick);
    lenis.destroy();
  };
}

/** A design token as the 0xRRGGBB number Vanta wants; the canvas does the colour conversion, so oklch tokens work. */
function cssColor(token: string): number {
  const ctx = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
  ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue(token).trim();
  ctx.fillRect(0, 0, 1, 1);
  const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
  return (r << 16) | (g << 8) | b;
}

export type Backdrop = "net" | "globe" | "dots";
type Effect = (options: Record<string, unknown>) => { destroy(): void };
type Loaded = { default: Effect | { default?: Effect } };

const effects: Record<Backdrop, () => Promise<Loaded>> = {
  net: () => import("vanta/dist/vanta.net.min"),
  globe: () => import("vanta/dist/vanta.globe.min"),
  dots: () => import("vanta/dist/vanta.dots.min"),
};
const tuning = (kind: Backdrop): Record<string, unknown> =>
  kind === "net" ? { points: 8, maxDistance: 22, spacing: 20, showDots: true }
  : kind === "globe" ? { color2: cssColor("--color-ink-3"), size: 1.05 }
  : { color2: cssColor("--color-ink-3"), size: 3, spacing: 36, showLines: true };

/** One of Vanta's WebGL backgrounds in the accent colour, loaded on demand so three.js stays out of the main bundle. */
export async function vantaBackground(el: HTMLElement, kind: Backdrop): Promise<{ destroy(): void }> {
  const [vanta, THREE] = await Promise.all([effects[kind](), import("three")]);
  // Vanta ships as UMD, so depending on the bundler the effect is the default export, nested one level down, or on window.
  const mod = vanta.default as { default?: Effect } | Effect;
  const effect = typeof mod === "function" ? mod : (mod.default ?? (window as unknown as { VANTA: Record<string, Effect> }).VANTA[kind.toUpperCase()]);
  return effect({
    el, THREE, mouseControls: false, touchControls: false, gyroControls: false,
    color: cssColor("--color-accent"), backgroundColor: cssColor("--color-bg"), backgroundAlpha: 0,
    ...tuning(kind),
  });
}
