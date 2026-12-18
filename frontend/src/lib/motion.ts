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

/** Vanta's connected-nodes background, loaded on demand so three.js stays out of the main bundle. */
export async function netBackground(el: HTMLElement): Promise<{ destroy(): void }> {
  const [vanta, THREE] = await Promise.all([import("vanta/dist/vanta.net.min"), import("three")]);
  // Vanta ships as UMD, so depending on the bundler the effect is the default export, nested one level down, or on window.
  const mod = vanta.default as unknown as { default?: typeof vanta.default };
  const NET = typeof mod === "function" ? vanta.default : (mod.default ?? (window as unknown as { VANTA: { NET: typeof vanta.default } }).VANTA.NET);
  return NET({
    el, THREE, mouseControls: false, touchControls: false, gyroControls: false,
    color: cssColor("--color-accent"), backgroundColor: cssColor("--color-bg"), backgroundAlpha: 0,
    points: 8, maxDistance: 22, spacing: 20, showDots: true,
  });
}
