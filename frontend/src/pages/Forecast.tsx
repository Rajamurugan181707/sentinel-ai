import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Job } from "../lib/api";
import { useGet } from "../lib/useGet";
import { num, pct, when } from "../lib/format";
import { axis, C, Card, Empty, Grid, Level, Loading, NeedDataset, Page, Stat, tip } from "../components/ui";

export default function Forecast() {
  return (
    <Page title="Attack forecasting" sub="The expected share of suspicious flows shortly after the data ends. This is different from anomaly detection, which only flags flows that already happened.">
      <NeedDataset>{(id) => <Body id={id} />}</NeedDataset>
    </Page>
  );
}

function Body({ id }: { id: number }) {
  const { data: job, error, loading } = useGet<Job>(`/datasets/${id}/forecast`);
  if (loading) return <Loading />;
  if (!job) return <Empty error={error} />;
  if (job.status !== "ready") return <Empty>{job.status === "failed" ? `Forecast failed: ${job.error}` : "The forecast is still running."}</Empty>;
  const m = job.metrics as any;
  const f = m.forecast, mae = m.backtest_mae;
  const series = (m.series as { t: string; rate: number }[]).map((p) => ({ t: p.t, rate: p.rate }));
  const data = [...series, { t: f.for, forecast: f.rate, band: [f.lower, f.upper] }];
  const bt = (m.backtest as { t: string; actual: number; predicted: number }[]);
  return (
    <>
      <Grid>
        <Stat label="Current level" value={<Level v={m.current.level} />} sub={`${pct(m.current.rate)} suspicious in the last window${m.current.emerging ? ", rising" : ""}`} />
        <Stat label="Forecast level" value={<Level v={f.level} />} sub={`${pct(f.rate)} (${pct(f.lower, 0)} to ${pct(f.upper, 0)}) at ${when(f.for)}`} />
        <Stat label="Served model" value={job.params?.served} sub={`${job.params?.windows} windows of ${job.params?.window}`} />
        <Stat label="Beats 'same as now'?" value={mae.skill_vs_persistence > 0 ? "Yes" : "No"} sub={`Error ${num(mae.model, 3)} vs ${num(mae.persistence, 3)} (lower is better)`} />
      </Grid>
      <Card title="Suspicious-flow rate and forecast" note="grey line observed, cyan point forecast with its 80% band">
        <ResponsiveContainer width="100%" height={300}>
          <ComposedChart data={data}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="t" {...axis} tickFormatter={when} minTickGap={70} /><YAxis {...axis} width={48} tickFormatter={(v: number) => pct(v, 0)} domain={[0, 1]} />
            <Tooltip {...tip} labelFormatter={(l) => when(String(l))} formatter={(v) => (Array.isArray(v) ? `${pct(v[0])} to ${pct(v[1])}` : pct(Number(v)))} />
            <Area isAnimationActive={false} dataKey="band" stroke="none" fill={C.accent} fillOpacity={0.25} name="80% band" />
            <Line isAnimationActive={false} dataKey="rate" stroke={C.neutral} dot={false} strokeWidth={1.5} name="Observed" connectNulls={false} />
            <Line isAnimationActive={false} dataKey="forecast" stroke={C.accent} dot={{ r: 5, fill: C.accent }} name="Forecast" />
            {[m.thresholds.high, m.thresholds.critical].map((v: number, i: number) => <ReferenceLine key={i} y={v} stroke={i ? C.danger : C.warn} strokeDasharray="4 3" label={{ value: i ? "critical" : "high", fill: i ? C.danger : C.warn, fontSize: 11, position: "insideTopLeft" }} />)}</ComposedChart>
        </ResponsiveContainer>
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Backtest" note="walk-forward, each point predicted using only earlier data">
          <ResponsiveContainer width="100%" height={220}>
            <ComposedChart data={bt}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="t" {...axis} tickFormatter={when} minTickGap={70} /><YAxis {...axis} width={48} tickFormatter={(v: number) => pct(v, 0)} />
              <Tooltip {...tip} labelFormatter={(l) => when(String(l))} formatter={(v) => pct(Number(v))} />
              <Line isAnimationActive={false} dataKey="actual" stroke={C.neutral} dot={false} name="Actual" /><Line isAnimationActive={false} dataKey="predicted" stroke={C.accent} dot={false} name="Predicted" /></ComposedChart>
          </ResponsiveContainer>
          <p className="mt-3 text-xs text-ink-3">Mean error: model {num(mae.model, 3)}, same as now {num(mae.persistence, 3)}, moving average {num(mae.ewma, 3)}, series average {num(mae.series_mean, 3)}. Band coverage on held-out points: {pct(m.interval.held_out_coverage, 0)} (aim {pct(m.interval.nominal, 0)}).</p>
        </Card>
        <Card title="Limitations">
          <ul className="space-y-2 text-sm text-ink-2">{(m.limitations as string[]).map((l) => <li key={l}>{l}</li>)}</ul>
          <p className="mt-4 text-xs text-ink-3">Levels come from the first half of this dataset: high ≥ {pct(m.thresholds.high)}, critical ≥ {pct(m.thresholds.critical)} suspicious flows per window. {m.emerging_windows} windows were flagged as rising.</p>
        </Card>
      </div>
    </>
  );
}
