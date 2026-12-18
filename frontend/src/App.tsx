import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import { SessionProvider, useSession } from "./lib/session";

// One chunk per page, so the charts library loads only when a chart page is opened.
const Overview = lazy(() => import("./pages/Overview"));
const Traffic = lazy(() => import("./pages/Traffic"));
const Anomalies = lazy(() => import("./pages/Anomalies"));
const Threats = lazy(() => import("./pages/Threats"));
const Forecast = lazy(() => import("./pages/Forecast"));
const Analyst = lazy(() => import("./pages/Analyst"));
const Datasets = lazy(() => import("./pages/Datasets"));
const Models = lazy(() => import("./pages/Models"));

function Gate() {
  const { user, ready } = useSession();
  if (!ready) return <p className="p-8 text-sm text-ink-3" role="status">Loading…</p>;
  if (!user) return <Login />;
  return (
    <Suspense fallback={<p className="p-8 text-sm text-ink-3" role="status">Loading…</p>}>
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
  );
}

export default function App() {
  return <SessionProvider><Gate /></SessionProvider>;
}
