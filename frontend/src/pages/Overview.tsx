import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CircleCheck, CircleX } from "lucide-react";
import { type Status, type Summ, type IEvent } from "../lib/api";
import { useGet } from "../lib/useGet";
import { int, pct, when } from "../lib/format";
import { axis, C, Card, Composition, Grid, Level, NeedDataset, Page, Skeleton, Stat, Table, tip, Why } from "../components/ui";
import { useSession } from "../lib/session";

export default function Overview() {
  const { dataset } = useSession();
  const status = useGet<Status>("/status");
  const up = !!status.data;
  return (
    <Page title="Security overview" sub="Every figure comes from the backend. A dash means it has not been measured yet."
      right={<span className={`inline-flex items-center gap-1.5 text-sm ${up ? "text-ink-2" : "text-warn"}`} role="status">{up ? <CircleCheck size={16} strokeWidth={1.75} className="text-ok" aria-hidden /> : <CircleX size={16} strokeWidth={1.75} aria-hidden />}{up ? `Backend v${status.data!.version} connected` : status.loading ? "Connecting" : "Backend unreachable"}</span>}>
      <NeedDataset>{(id) => <ForDataset id={id} />}</NeedDataset>
      <Grid>
        <Stat label="Flows analysed" value={int(status.data?.counts.flows)} sub="All datasets, after cleaning" />
        <Stat label="Datasets" value={int(status.data?.counts.datasets)} />
        <Stat label="Models trained" value={int(status.data?.counts.models)} sub="Detector, classifier, forecast" />
        <Stat label="Selected dataset" value={<span className="text-xl leading-tight">{dataset?.name ?? "–"}</span>} sub={dataset ? `${int(dataset.rows)} flows` : "None yet"} />
      </Grid>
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
  if (!s.data) return <><Skeleton className="h-[188px]" /><Grid>{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[112px]" />)}</Grid></>;
  const d = s.data;
  const sev = d.by_severity;
  const cat = Object.entries(d.by_category ?? {}).map(([k, v]) => ({ name: k, flows: v }));
  const f = d.forecast;
  return (
    <>
      <Card title="Held-out period by severity" note={`${int(d.flows)} flows the models did not train on`}>
        <Composition parts={[
          { label: "Low", value: sev.low ?? 0, color: C.neutral }, { label: "Medium", value: sev.medium ?? 0, color: C.warn },
          { label: "High", value: sev.high ?? 0, color: C.danger }, { label: "Critical", value: sev.critical ?? 0, color: C.critical },
        ]} />
        <p className="mt-4 max-w-3xl text-[13px] text-ink-3">Critical needs the classifier and the anomaly detector to agree. High needs a confident classifier, or the detector and a classifier that leans attack.</p>
      </Card>
      <Grid>
        <Stat label="Detector-only flags" value={int(d.detector_only)} sub="Unusual, not a known attack" />
        <Stat label="Critical flows" value={int(sev.critical)} sub="Classifier and detector both firm" />
        <Stat label="Forecast level" value={f ? <Level v={f.next.level} /> : "–"} sub={f ? `${pct(f.next.rate)} suspicious at ${when(f.next.for)}` : "Needs timestamps"} />
        <Stat label="Current level" value={f ? <Level v={f.current.level} /> : "–"} sub={f ? `${pct(f.current.rate)} in the last window${f.current.emerging ? ", rising" : ""}` : "Needs timestamps"} />
      </Grid>
      <Card title="Threat categories" note="medium severity and above">
        <ResponsiveContainer width="100%" height={Math.max(140, cat.length * 44 + 40)}>
          <BarChart data={cat} layout="vertical" margin={{ left: 8 }}><defs><linearGradient id="gc" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stopColor={C.accent} stopOpacity={0.35} /><stop offset="100%" stopColor={C.accent} stopOpacity={1} /></linearGradient></defs><CartesianGrid stroke={C.grid} horizontal={false} /><XAxis type="number" {...axis} tickFormatter={(v: number) => int(v)} /><YAxis type="category" dataKey="name" {...axis} width={96} />
            <Tooltip {...tip} cursor={{ fill: "rgba(255,255,255,0.04)" }} formatter={(v) => int(Number(v))} /><Bar dataKey="flows" fill="url(#gc)" radius={[0, 6, 6, 0]} barSize={18} /></BarChart>
        </ResponsiveContainer>
      </Card>
      <Card title="Recent security events" note="most severe first">
        {ev.data?.length === 0 && <p className="text-sm text-ink-2">No high or critical events.</p>}
        {!ev.data && !ev.error && <Skeleton className="h-40" />}
        <Table head={["Time", "Severity", "Category", "Dataset label", "Drivers"]} rows={(ev.data ?? []).map((e) => [e.timestamp ? when(e.timestamp) : `row ${int(e.row)}`, <Level key="s" v={e.severity} />, e.category ?? "–", e.dataset_label, <Why key="w" f={e.drivers} />])} />
      </Card>
    </>
  );
}
