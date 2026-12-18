import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Job } from "../lib/api";
import { useGet } from "../lib/useGet";
import { int, num, pct } from "../lib/format";
import { axis, C, Card, Empty, GaugeTile, Grid, Loading, NeedDataset, Page, Table, tip, toneFor } from "../components/ui";

export default function Models() {
  return <Page title="Model performance" sub="Measured on data the models did not train on. Nothing here is estimated or typed in."><NeedDataset>{(id) => <Body id={id} />}</NeedDataset></Page>;
}

function Body({ id }: { id: number }) {
  const det = useGet<Job>(`/datasets/${id}/detector`);
  const cls = useGet<Job>(`/datasets/${id}/classifier`);
  if (det.loading || cls.loading) return <Loading />;
  return (
    <>
      {cls.data?.metrics ? <Classifier job={cls.data} /> : <Empty error={cls.error}>The classifier has not been trained for this dataset.</Empty>}
      {det.data?.metrics ? <Detector job={det.data} /> : <Empty error={det.error}>The anomaly detector has not been trained for this dataset.</Empty>}
    </>
  );
}

function Classifier({ job }: { job: Job }) {
  const t = job.metrics!.test, v = job.metrics!.validation, ab = t.attack_vs_benign;
  const classes: string[] = t.classes;
  const cm: number[][] = t.confusion_matrix;
  const imp = (job.metrics!.feature_importance as { feature: string; importance: number }[]).slice(0, 10);
  return (
    <>
      <h2 className="text-lg font-medium">Threat classifier</h2>
      <Grid>
        <GaugeTile label="Accuracy, later period" value={t.accuracy} tone={toneFor(t.accuracy)} sub={`${int(t.rows)} flows it never trained on`} />
        <GaugeTile label="Macro F1, later period" value={t.macro_f1} tone={toneFor(t.macro_f1)} sub="Average over categories present" />
        <GaugeTile label="Attack recall" value={ab.recall} tone={toneFor(ab.recall)} sub={`False-positive rate ${pct(ab.false_positive_rate, 2)}`} />
        <GaugeTile label="ROC-AUC, attack vs benign" value={ab.roc_auc} tone={toneFor(ab.roc_auc)} sub={t.unseen_in_training.length ? `Never seen in training: ${t.unseen_in_training.join(", ")}` : "Every category was seen in training"} />
      </Grid>
      <Card title="Per category" note="validation: later 20% of each category in the training period, test: later days">
        <Table head={["Category", "Test flows", "Test precision", "Test recall", "Test F1", "Validation recall"]} align={["l", "r", "r", "r", "r", "r"]}
          rows={classes.filter((c) => t.per_class[c].support > 0 || v.per_class[c]?.support > 0).map((c) => [c, int(t.per_class[c].support), t.per_class[c].support ? pct(t.per_class[c].precision) : "—", t.per_class[c].support ? pct(t.per_class[c].recall) : "—", t.per_class[c].support ? num(t.per_class[c].f1, 3) : "—", v.per_class[c]?.support ? pct(v.per_class[c].recall) : "—"])} />
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Confusion matrix, later period" note="rows: true category, columns: predicted, shade: share of the row">
          <div className="overflow-x-auto">
            <table className="text-xs">
              <thead><tr><th className="p-1" />{classes.map((c) => <th key={c} className="p-1 font-normal text-ink-3">{c}</th>)}</tr></thead>
              <tbody>{cm.map((row, i) => {
                const sum = row.reduce((a, b) => a + b, 0);
                if (!sum) return null;
                return <tr key={classes[i]}><th className="whitespace-nowrap p-1 pr-3 text-left font-normal text-ink-2">{classes[i]}</th>{row.map((n, j) => (
                  <td key={j} className="border border-bg p-2 text-center font-mono tabular-nums" style={{ background: `rgba(255,157,61,${(n / sum) * 0.7})` }} title={pct(n / sum)}>{int(n)}</td>))}</tr>;
              })}</tbody>
            </table>
          </div>
        </Card>
        <Card title="Most important features">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={imp} layout="vertical"><CartesianGrid stroke={C.grid} horizontal={false} /><XAxis type="number" {...axis} tickFormatter={(x: number) => num(x, 2)} /><YAxis type="category" dataKey="feature" {...axis} width={110} />
              <Tooltip {...tip} formatter={(x) => num(Number(x), 3)} /><Bar dataKey="importance" fill={C.neutral} radius={[0, 4, 4, 0]} /></BarChart>
          </ResponsiveContainer>
        </Card>
      </div>
      <Card title="Where each true label was predicted" note="shows how attacks outside the training categories are named">
        <Table head={["True label", "Predicted as"]} rows={Object.entries(t.predicted_as as Record<string, Record<string, number>>).map(([k, o]) => [k, Object.entries(o).map(([p, n]) => `${p} ${int(n)}`).join(", ")])} />
      </Card>
    </>
  );
}

function Detector({ job }: { job: Job }) {
  const m = job.metrics!;
  const cm = m.confusion_matrix;
  return (
    <>
      <h2 className="pt-4 text-lg font-medium">Anomaly detector</h2>
      <Grid>
        <GaugeTile label="ROC-AUC" value={m.roc_auc} tone={toneFor(m.roc_auc)} sub="0.5 is random" />
        <GaugeTile label="Recall" value={m.recall} tone={toneFor(m.recall)} sub="Share of attacks flagged" />
        <GaugeTile label="Precision" value={m.precision} tone={toneFor(m.precision)} sub="Share of flags that were attacks" />
        <GaugeTile label="False-positive rate" value={m.false_positive_rate} tone={toneFor(m.false_positive_rate, true)} sub={`Target ${pct(job.params?.target_fpr, 0)}`} />
      </Grid>
      <Card title="Confusion matrix" note="at the alert threshold chosen on held-out benign flows">
        <Table head={["", "Flagged", "Not flagged"]} align={["l", "r", "r"]} rows={[["Attack-labelled", int(cm.tp), int(cm.fn)], ["Benign", int(cm.fp), int(cm.tn)]]} />
        <p className="mt-3 text-xs text-ink-3">Trained on {int(job.params?.fit_rows)} benign flows only; threshold set on {int(job.params?.threshold_rows)} further benign flows.</p>
      </Card>
    </>
  );
}
