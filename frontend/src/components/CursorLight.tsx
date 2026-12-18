import { useEffect, useRef } from "react";
import { gsap } from "../lib/motion";

/** A soft light that trails the pointer, behind the glass so the panels frost it. Fine pointers only. */
export default function CursorLight() {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = el.current;
    if (!node || !matchMedia("(hover: hover) and (pointer: fine)").matches || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    gsap.set(node, { xPercent: -50, yPercent: -50 });
    const x = gsap.quickTo(node, "x", { duration: 0.7, ease: "power3.out" });
    const y = gsap.quickTo(node, "y", { duration: 0.7, ease: "power3.out" });
    const move = (e: PointerEvent) => { x(e.clientX); y(e.clientY); node.style.opacity = "1"; };
    const leave = () => { node.style.opacity = "0"; };
    addEventListener("pointermove", move, { passive: true });
    document.documentElement.addEventListener("pointerleave", leave);
    return () => { removeEventListener("pointermove", move); document.documentElement.removeEventListener("pointerleave", leave); };
  }, []);
  return <div ref={el} aria-hidden className="cursor-light" />;
}
