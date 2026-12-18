import { useCallback, useEffect, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { preload } from "./pages";
import { sections } from "./sections";

const order = sections.map((s) => s.path);
let release: (() => void) | null = null; // resolves when the router has put the new page on screen

/** Mount once inside the router: resets scroll and tells a waiting transition that the new page is ready. */
export function useTransitionGate(scroller: React.RefObject<HTMLElement | null>) {
  const { pathname } = useLocation();
  useEffect(() => {
    scroller.current?.scrollTo(0, 0);
    release?.();
    release = null;
  }, [pathname, scroller]);
}

/** Go to a page with a 3D turn where the browser supports view transitions and the user allows motion. */
export function useGo() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  return useCallback(
    async (to: string) => {
      if (to === pathname) return;
      await preload(to);
      const root = document.documentElement;
      if (!("startViewTransition" in document) || matchMedia("(prefers-reduced-motion: reduce)").matches) return navigate(to);
      root.dataset.nav = order.indexOf(to) >= order.indexOf(pathname) ? "forward" : "back";
      const t = document.startViewTransition(() => {
        navigate(to);
        return new Promise<void>((res) => { release = res; setTimeout(res, 1500); }); // never leave the page frozen
      });
      t.finished.finally(() => delete root.dataset.nav);
    },
    [navigate, pathname],
  );
}

type Props = { to: string; className?: string | ((s: { isActive: boolean }) => string); children: ReactNode; end?: boolean };

export function ViewLink({ to, className, children, end }: Props) {
  const go = useGo();
  return (
    <NavLink
      to={to}
      end={end}
      className={className}
      onPointerEnter={() => preload(to)}
      onFocus={() => preload(to)}
      onClick={(e) => {
        if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        go(to);
      }}
    >
      {children}
    </NavLink>
  );
}
