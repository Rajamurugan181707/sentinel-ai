// One loader per page. App.tsx lazy-loads from here, and navigation preloads from here, so a page's code is
// already in memory when the 3D transition takes its picture of the new page.
export const pages = {
  "/": () => import("../pages/Overview"),
  "/traffic": () => import("../pages/Traffic"),
  "/anomalies": () => import("../pages/Anomalies"),
  "/threats": () => import("../pages/Threats"),
  "/forecast": () => import("../pages/Forecast"),
  "/analyst": () => import("../pages/Analyst"),
  "/datasets": () => import("../pages/Datasets"),
  "/models": () => import("../pages/Models"),
} as const;

export const preload = (to: string) => (to in pages ? pages[to as keyof typeof pages]().catch(() => undefined) : undefined);
