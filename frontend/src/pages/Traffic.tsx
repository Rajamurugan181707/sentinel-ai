import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Stats } from "../lib/api";
import { useGet } from "../lib/useGet";
import { bytes, hms, int, pct, when } from "../lib/format";
import { axis, C, Card, Empty, Grid, Loading, NeedDataset, Page, Stat, tip } from "../components/ui";

export default function Traffic() {
  return <Page title="Network traffic" sub="Flow volume and composition for the selected dataset, after cleaning."><NeedDataset>{(id) => <Body id={id} />}</NeedDataset></Page>;
}

function Body({ id }: { id: number }) {
  const { data: s, error, loading } = useGet<Stats>(`/datasets/${id}/stats`);
  if (loading) return <Loading />;
  if (!s) return <Empty error={error} what="traffic statistics" />;
  const tl = (s.timeline ?? []).map((p) => ({ t: p.t, normal: p.flows - p.attacks, labelled: p.attacks }));
  const bars = (o?: Record<string, number>) => Object.entries(o ?? {}).map(([name, v]) => ({ name, v }));
  return (
    <>
      <Grid>
        <Stat label="Flows" value={int(s.flows)} />
        <Stat label="Attack-labelled" value={pct(s.attack_flows / s.flows)} sub={`${int(s.attack_flows)} flows, from the dataset's own labels`} />
        <Stat label="Data moved" value={bytes(s.bytes.forward + s.bytes.backward)} sub={`${int(s.packets.forward + s.packets.backward)} packets`} />
        <Stat label="Median flow duration" value={hms(s.duration_us.median)} sub={`95th percentile ${hms(s.duration_us.p95)}`} />
      </Grid>
      {tl.length > 0 && (
        <Card title="Flows over time" note="grey: not labelled attack · accent: labelled attack">
          <ResponsiveContainer width="100%" height={260}>
            <AreaChart data={tl}><CartesianGrid stroke={C.grid} vertical={false} /><XAxis dataKey="t" {...axis} tickFormatter={when} minTickGap={60} /><YAxis {...axis} width={56} tickFormatter={(v: number) => int(v)} />
              <Tooltip {...tip} labelFormatter={(l) => when(String(l))} formatter={(v) => int(Number(v))} />
              <Area dataKey="normal" stackId="a" stroke={C.neutral} fill={C.neutral} fillOpacity={0.35} name="Other" />
              <Area dataKey="labelled" stackId="a" stroke={C.accent} fill={C.accent} fillOpacity={0.5} name="Attack-labelled" /></AreaChart>
          </ResponsiveContainer>
        </Card>
      )}
      <div className="grid gap-6 lg:grid-cols-3">
        {([["Labels", s.labels], ["Protocols", s.protocols], ["Top destination ports", s.top_ports]] as const).map(([title, o]) => (
          <Card key={title} title={title}>
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={bars(o)} layout="vertical"><CartesianGrid stroke={C.grid} horizontal={false} /><XAxis type="number" {...axis} tickFormatter={(v: number) => int(v)} /><YAxis type="category" dataKey="name" {...axis} width={title === "Labels" ? 130 : 56} />
                <Tooltip {...tip} formatter={(v) => int(Number(v))} /><Bar dataKey="v" fill={C.neutral} radius={[0, 4, 4, 0]} /></BarChart>
            </ResponsiveContainer>
          </Card>
        ))}
      </div>
    </>
  );
}
