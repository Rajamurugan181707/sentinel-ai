import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { type Status, type Summ, type IEvent } from "../lib/api";
import { useGet } from "../lib/useGet";
import { int, pct, when } from "../lib/format";
import { axis, C, Card, Grid, Level, NeedDataset, Page, Stat, Table, tip, Why } from "../components/ui";
import { useSession } from "../lib/session";

const sevColor: Record<string, string> = { low: C.neutral, medium: C.warn, high: C.danger, critical: C.danger };

export default function Overview() {
  const { dataset } = useSession();
  const status = useGet<Status>("/status");
  return (
    <Page title="Security overview" sub="Every figure comes from the backend. A dash means it has not been measured yet."
      right={<span className="inline-flex items-center gap-1.5 text-xs text-ink-2" role="status"><span className={`size-1.5 rounded-full ${status.data ? "bg-ok" : "bg-warn"}`} aria-hidden />{status.data ? `Backend v${status.data.version} connected` : "Backend unreachable"}</span>}>
      <Grid>
        <Stat label="Flows analysed" value={int(status.data?.counts.flows)} sub="All datasets, after cleaning" />
        <Stat label="Datasets" value={int(status.data?.counts.datasets)} />
        <Stat label="Models trained" value={int(status.data?.counts.models)} sub="Detector, classifier, forecast" />
        <Stat label="Selected dataset" value={<span className="text-xl">{dataset?.name ?? "—"}</span>} sub={dataset ? `${int(dataset.rows)} flows` : "None yet"} />
      </Grid>
      <NeedDataset>{(id) => <ForDataset id={id} />}</NeedDataset>
      <Card title="Module readiness">
        <Table head={["Module", "Status"]} rows={(status.data?.modules ?? []).map((m) => [m.label, <Level key={m.key} v={m.status === "ready" ? "ready" : m.status.replace("_", " ")} />])} />
      </Card>
    </Page>
  );
}

function ForDataset({ id }: { id: number }) {
  const s = useGet<Summ>(`/datasets/${id}/intelligence/summary`);
  const ev = useGet<IEvent[]>(`/datasets/${id}/intelligence/events?min_severity=high&limit=8`);
  if (s.error) return <Card title="Threat summary"><p className="text-sm text-ink-2">{s.error.message}. Train the detector or the classifier on the Dataset management page.</p></Card>;
  const sev = Object.entries(s.data?.by_severity ?? {}).map(([k, v]) => ({ name: k, flows: v }));
  const cat = Object.entries(s.data?.by_category ?? {}).map(([k, v]) => ({ name: k, flows: v }));
  const f = s.data?.forecast;
  return (
    <>
      <Grid>
        <Stat label="High severity flows" value={int(s.data?.by_severity.high)} sub={s.data ? `${pct((s.data.by_severity.high ?? 0) / s.data.flows)} of the held-out period` : undefined} />
        <Stat label="Critical flows" value={int(s.data?.by_severity.critical)} sub="Classifier and detector both firm" />
        <Stat label="Detector-only flags" value={int(s.data?.detector_only)} sub="Unusual, not a known attack" />
        <Stat label="Forecast level" value={f ? <Level v={f.next.level} /> : "—"} sub={f ? `${pct(f.next.rate)} suspicious, ${when(f.next.for)}` : "Needs timestamps"} />
      </Grid>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Flows by severity" note="held-out period">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={sev}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} width={56} tickFormatter={(v: number) => int(v)} />
              <Tooltip {...tip} formatter={(v) => int(Number(v))} /><Bar dataKey="flows" radius={[4, 4, 0, 0]}>{sev.map((d) => <Cell key={d.name} fill={sevColor[d.name]} />)}</Bar></BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Threat categories" note="medium severity and above">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={cat} layout="vertical"><CartesianGrid stroke={C.grid} horizontal={false} /><XAxis type="number" {...axis} tickFormatter={(v: number) => int(v)} /><YAxis type="category" dataKey="name" {...axis} width={90} />
              <Tooltip {...tip} formatter={(v) => int(Number(v))} /><Bar dataKey="flows" fill={C.accent} radius={[0, 4, 4, 0]} /></BarChart>
          </ResponsiveContainer>
        </Card>
      </div>
      <Card title="Recent security events" note="most severe first">
        {ev.data?.length === 0 && <p className="text-sm text-ink-2">No high or critical events.</p>}
        <Table head={["Time", "Severity", "Category", "Dataset label", "Drivers"]} rows={(ev.data ?? []).map((e) => [e.timestamp ? when(e.timestamp) : `row ${int(e.row)}`, <Level key="s" v={e.severity} />, e.category ?? "—", e.dataset_label, <Why key="w" f={e.drivers} />])} />
      </Card>
    </>
  );
}
