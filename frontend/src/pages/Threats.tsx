import { useState } from "react";
import type { IEvent, Prediction } from "../lib/api";
import { useSession } from "../lib/session";
import { useGet } from "../lib/useGet";
import { int, pct, when } from "../lib/format";
import { Card, Empty, Level, Loading, NeedDataset, Page, Table, Why } from "../components/ui";

export default function Threats() {
  return <Page title="Threat intelligence" sub="Each event combines the classifier and the anomaly detector, with the reasons it was rated that way."><NeedDataset>{(id) => <Body id={id} />}</NeedDataset></Page>;
}

function Body({ id }: { id: number }) {
  const { dataset } = useSession();
  const [min, setMin] = useState("high");
  const [label, setLabel] = useState("");
  const ev = useGet<IEvent[]>(`/datasets/${id}/intelligence/events?min_severity=${min}&limit=12`);
  const pr = useGet<Prediction[]>(`/datasets/${id}/classifier/predictions?limit=15${label ? `&label=${encodeURIComponent(label)}` : ""}`);
  const labels = Object.keys(dataset?.summary?.test.labels ?? {});
  const sel = "h-9 rounded-lg border border-line bg-bg px-2 text-sm";
  return (
    <>
      <Card title="Severity-rated events" note="critical needs both signals; high needs a confident classifier or both signals leaning attack">
        <label className="mr-2 text-xs text-ink-3" htmlFor="min">Show at least</label>
        <select id="min" value={min} onChange={(e) => setMin(e.target.value)} className={`${sel} mb-4`}>{["medium", "high", "critical"].map((s) => <option key={s}>{s}</option>)}</select>
        {ev.loading && <Loading />}
        {ev.error && <Empty error={ev.error} what="events" />}
        {ev.data?.length === 0 && <p className="text-sm text-ink-2">No events at this level.</p>}
        <ul className="space-y-3">
          {ev.data?.map((e) => (
            <li key={e.row} className="rounded-lg border border-line bg-bg p-4">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
                <Level v={e.severity} /><span className="font-medium">{e.category ?? "Unclassified"}</span>
                <span className="text-ink-3">{e.timestamp ? when(e.timestamp) : `row ${int(e.row)}`} · dataset label {e.dataset_label}</span>
              </div>
              <ul className="mt-2 space-y-1 text-sm text-ink-2">{e.reasons.map((r) => <li key={r}>· {r}</li>)}</ul>
              {e.drivers && <p className="mt-2 text-xs text-ink-3">Features that drove the classifier: <Why f={e.drivers} /></p>}
            </li>
          ))}
        </ul>
      </Card>
      <Card title="Classifier predictions" note="most confident first">
        <label className="mr-2 text-xs text-ink-3" htmlFor="lab">True label</label>
        <select id="lab" value={label} onChange={(e) => setLabel(e.target.value)} className={`${sel} mb-4`}>
          <option value="">Flows predicted as attacks</option>{labels.map((l) => <option key={l}>{l}</option>)}
        </select>
        {pr.error && <Empty error={pr.error} what="predictions" />}
        <Table head={["Predicted", "Confidence", "Probabilities", "True label", "Drivers"]} align={["l", "r", "l", "l", "l"]}
          rows={(pr.data ?? []).map((p) => [p.predicted, pct(p.confidence), Object.entries(p.probabilities).map(([k, v]) => `${k} ${pct(v, 0)}`).join(" · "), p.true_label, <Why key="w" f={p.top_features} />])} />
      </Card>
    </>
  );
}
