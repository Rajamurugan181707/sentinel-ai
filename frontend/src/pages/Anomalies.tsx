import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Anomaly, Hist, Job } from "../lib/api";
import { useGet } from "../lib/useGet";
import { int, num, pct, when } from "../lib/format";
import { axis, C, Card, Empty, Grid, Loading, NeedDataset, Page, Stat, Table, tip, Why } from "../components/ui";

export default function Anomalies() {
  return <Page title="Anomaly detection" sub="Flows that deviate from normal behaviour, learned from benign traffic only. This says a flow looks unusual, not what attack it is."><NeedDataset>{(id) => <Body id={id} />}</NeedDataset></Page>;
}

function Body({ id }: { id: number }) {
  const job = useGet<Job>(`/datasets/${id}/detector`);
  const ready = job.data?.status === "ready";
  const h = useGet<Hist>(ready ? `/datasets/${id}/detector/scores` : null);
  const top = useGet<Anomaly[]>(ready ? `/datasets/${id}/detector/anomalies?limit=15` : null);
  if (job.loading) return <Loading />;
  if (!job.data || !ready) return <Empty error={job.error}>{job.data ? `The detector is ${job.data.status}${job.data.error ? `: ${job.data.error}` : ""}.` : undefined}</Empty>;
  const m = job.data.metrics!;
  const data = (h.data?.edges ?? []).slice(0, -1).map((e, i) => ({ x: (e + h.data!.edges[i + 1]) / 2, benign: h.data!.benign[i], attack: h.data!.attack[i] }));
  const auc: number | null = m.roc_auc;
  return (
    <>
      <Grid>
        <Stat label="ROC-AUC" value={num(auc, 3)} sub={auc != null && auc < 0.5 ? "Below 0.5: attacks look more normal than benign traffic" : "0.5 is random"} />
        <Stat label="Attacks flagged" value={pct(m.recall)} sub={`${int(m.confusion_matrix.tp)} of ${int(m.confusion_matrix.tp + m.confusion_matrix.fn)}`} />
        <Stat label="False-positive rate" value={pct(m.false_positive_rate, 2)} sub={`Target ${pct(job.data.params?.target_fpr, 0)}, set on held-out benign flows`} />
        <Stat label="Precision" value={pct(m.precision)} sub={`${int(m.confusion_matrix.fp)} benign flows flagged`} />
      </Grid>
      <Card title="Anomaly score distribution" note={`alert threshold ${num(m.threshold, 3)}`}>
        <ResponsiveContainer width="100%" height={260}>
          <AreaChart data={data}><defs><linearGradient id="gb" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={C.neutral} stopOpacity={0.5} /><stop offset="100%" stopColor={C.neutral} stopOpacity={0.04} /></linearGradient><linearGradient id="gk" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={C.accent} stopOpacity={0.7} /><stop offset="100%" stopColor={C.accent} stopOpacity={0.06} /></linearGradient></defs><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="x" type="number" domain={["dataMin", "dataMax"]} {...axis} tickFormatter={(v: number) => num(v, 2)} /><YAxis {...axis} width={56} scale="sqrt" tickFormatter={(v: number) => int(v)} />
            <Tooltip {...tip} labelFormatter={(l) => `score ${num(Number(l), 3)}`} formatter={(v) => int(Number(v))} />
            <Area type="stepAfter" dataKey="benign" stroke={C.neutral} fill="url(#gb)" name="Benign" />
            <Area type="stepAfter" dataKey="attack" stroke={C.accent} fill="url(#gk)" name="Attack-labelled" />
            <ReferenceLine x={m.threshold} stroke={C.warn} strokeDasharray="4 3" label={{ value: "threshold", fill: C.warn, fontSize: 11, position: "insideTopRight" }} /></AreaChart>
        </ResponsiveContainer>
      </Card>
      <Card title="Share of each true label that was flagged" note="for benign this is the false-positive rate">
        <Table head={["Label", "Flows", "Flagged"]} align={["l", "r", "r"]} rows={Object.entries(m.by_label as Record<string, { flows: number; flagged_rate: number }>).map(([k, v]) => [k, int(v.flows), pct(v.flagged_rate, 2)])} />
      </Card>
      <Card title="Most unusual flows" note="features furthest from benign behaviour">
        <Table head={["Time", "Score", "Flagged", "Dataset label", "Why unusual"]} align={["l", "r", "l", "l", "l"]}
          rows={(top.data ?? []).map((a) => [a.timestamp ? when(a.timestamp) : `row ${int(a.row)}`, num(a.score, 3), a.flagged ? "yes" : "no", a.label, <Why key="w" f={a.top_features} />])} />
      </Card>
    </>
  );
}
