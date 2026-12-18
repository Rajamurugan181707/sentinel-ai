import { lazy, Suspense } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import Backdrop from "./components/Backdrop";
import CursorLight from "./components/CursorLight";
import type { Backdrop as Kind } from "./lib/motion";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import { pages } from "./lib/pages";
import { SessionProvider, useSession } from "./lib/session";
import { PageSkeleton } from "./components/ui";

// One chunk per page; the loaders live in lib/pages.ts so navigation can preload them.
const Overview = lazy(pages["/"]);
const Traffic = lazy(pages["/traffic"]);
const Anomalies = lazy(pages["/anomalies"]);
const Threats = lazy(pages["/threats"]);
const Forecast = lazy(pages["/forecast"]);
const Analyst = lazy(pages["/analyst"]);
const Datasets = lazy(pages["/datasets"]);
const Models = lazy(pages["/models"]);

// Each screen gets its own Vanta effect, so moving around the app feels like moving through different views of the network.
const kinds: Record<string, Kind> = { "/": "globe", "/traffic": "dots", "/anomalies": "net", "/threats": "globe", "/forecast": "dots", "/analyst": "net", "/datasets": "dots", "/models": "globe" };

function Gate() {
  const { user, ready } = useSession();
  const { pathname } = useLocation();
  if (!ready) return <p className="p-8 text-sm text-ink-3" role="status">Loading…</p>;
  if (!user) return <><Backdrop kind="net" dim={false} /><CursorLight /><Login /></>;
  return (
    <>
    <Backdrop kind={kinds[pathname] ?? "globe"} dim />
    <CursorLight />
    <Suspense fallback={<div className="p-8"><PageSkeleton /></div>}>
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="traffic" element={<Traffic />} />
        <Route path="anomalies" element={<Anomalies />} />
        <Route path="threats" element={<Threats />} />
        <Route path="forecast" element={<Forecast />} />
        <Route path="analyst" element={<Analyst />} />
        <Route path="datasets" element={<Datasets />} />
        <Route path="models" element={<Models />} />
        <Route path="*" element={<Overview />} />
      </Route>
    </Routes>
    </Suspense>
    </>
  );
}

export default function App() {
  return <SessionProvider><Gate /></SessionProvider>;
}
