import { useEffect, useState, type FormEvent } from "react";
import { api, type Dataset, type Job, type Schema } from "../lib/api";
import { useSession } from "../lib/session";
import { useGet } from "../lib/useGet";
import { int, when } from "../lib/format";
import { Card, Level, Page, Table } from "../components/ui";

const btn = "h-9 rounded-lg border border-line px-3 text-sm text-ink transition-colors hover:border-accent disabled:opacity-50";

export default function Datasets() {
  const { user, datasets, dataset, select, reloadDatasets } = useSession();
  const canWrite = user?.role !== "viewer";
  useEffect(() => {
    if (!datasets.some((d) => d.status === "processing")) return;
    const t = setInterval(reloadDatasets, 3000);
    return () => clearInterval(t);
  }, [datasets, reloadDatasets]);
  return (
    <Page title="Dataset management" sub="Upload a CICIDS2017 or CSE-CIC-IDS2018 CSV, check the column mapping, process it, then train the models. Training uses only the earlier part of each dataset.">
      {canWrite && <Upload onDone={(id) => { reloadDatasets(); select(id); }} />}
      <Card title="Datasets">
        <Table head={["", "Name", "Flows", "Status", "Uploaded"]} align={["l", "l", "r", "l", "l"]}
          rows={datasets.map((d) => [<input key="r" type="radio" name="ds" aria-label={`Select ${d.name}`} checked={dataset?.id === d.id} onChange={() => select(d.id)} />, d.name, int(d.rows), <Level key="s" v={d.status === "ready" ? "ready" : d.status} />, when(d.created_at)])} />
        {datasets.length === 0 && <p className="mt-3 text-sm text-ink-2">No datasets yet.</p>}
      </Card>
      {dataset && <Detail d={dataset} canWrite={canWrite} reload={reloadDatasets} />}
    </Page>
  );
}

function Upload({ onDone }: { onDone: (id: number) => void }) {
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function go(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true); setErr(null);
    const fd = new FormData();
    fd.set("name", name); fd.set("file", file);
    try { onDone((await api<Dataset>("/datasets", { method: "POST", body: fd })).id); setName(""); setFile(null); }
    catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  return (
    <Card title="Upload" note="CSV only, up to 512 MB. Files are stored as data and never executed.">
      <form onSubmit={go} className="flex flex-wrap items-end gap-3">
        <div><label htmlFor="n" className="block text-xs text-ink-3">Name</label><input id="n" required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} className="h-9 w-64 rounded-lg border border-line bg-bg px-3 text-sm" /></div>
        <div><label htmlFor="f" className="block text-xs text-ink-3">CSV file</label><input id="f" type="file" accept=".csv" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="h-9 text-sm text-ink-2 file:mr-3 file:h-9 file:rounded-lg file:border file:border-line file:bg-raised file:px-3 file:text-ink" /></div>
        <button disabled={busy || !file} className={btn}>{busy ? "Uploading…" : "Upload"}</button>
        {err && <p role="alert" className="w-full text-sm text-danger">{err}</p>}
      </form>
    </Card>
  );
}

function Detail({ d, canWrite, reload }: { d: Dataset; canWrite: boolean; reload: () => void }) {
  const [msg, setMsg] = useState<string | null>(null);
  const run = (path: string) => api(path, { method: "POST" }).then(() => { setMsg(null); reload(); }).catch((e: Error) => setMsg(e.message));
  const s = d.summary;
  return (
    <Card title={d.name} note={d.filename}>
      {d.status === "needs_mapping" && <Mapping id={d.id} reload={reload} />}
      {d.error && <p role="alert" className="mb-3 text-sm text-danger">{d.error}</p>}
      {msg && <p role="alert" className="mb-3 text-sm text-danger">{msg}</p>}
      {canWrite && ["uploaded", "ready", "failed"].includes(d.status) && <button className={`${btn} mb-5`} onClick={() => run(`/datasets/${d.id}/preprocess`)}>{d.status === "ready" ? "Process again" : "Clean and split"}</button>}
      {d.status === "processing" && <p className="mb-4 text-sm text-ink-2" role="status">Cleaning and splitting. Large files take a minute or two.</p>}
      {s && (
        <div className="mb-6 grid gap-4 text-sm lg:grid-cols-2">
          <div>
            <p className="text-ink-2">Rows read {int(s.rows_read)} → kept {int(s.rows_final)}</p>
            <p className="text-ink-3">Dropped: {int(s.dropped_missing_or_infinite)} missing or infinite · {int(s.dropped_negative_counts)} negative counts · {int(s.dropped_duplicates)} duplicates</p>
            <p className="mt-2 text-ink-2">Split by {s.split_basis === "timestamp" ? "time" : "file order (no timestamps)"}: training {int(s.train.rows)} flows, test {int(s.test.rows)} flows</p>
            {s.test.time_range && <p className="text-ink-3">Test period {when(s.test.time_range[0])} to {when(s.test.time_range[1])}</p>}
            {s.labels_only_in_test.length > 0 && <p className="text-ink-3">Only in the test period: {s.labels_only_in_test.join(", ")}</p>}
          </div>
          <div className="grid grid-cols-2 gap-4 text-xs text-ink-2">
            {([["Training labels", s.train.labels], ["Test labels", s.test.labels]] as const).map(([t, o]) => (
              <div key={t}><p className="mb-1 text-ink-3">{t}</p>{Object.entries(o).map(([k, v]) => <p key={k} className="flex justify-between gap-2"><span>{k}</span><span className="font-mono tabular-nums">{int(v)}</span></p>)}</div>
            ))}
          </div>
        </div>
      )}
      {d.status === "ready" && (
        <div className="space-y-3">
          {([["Anomaly detector", "detector/train", "detector"], ["Threat classifier", "classifier/train", "classifier"], ["Forecast", "forecast/run", "forecast"]] as const).map(([label, post, get]) => (
            <JobRow key={get} label={label} id={d.id} post={post} get={get} canWrite={canWrite} />
          ))}
        </div>
      )}
    </Card>
  );
}

function JobRow({ label, id, post, get, canWrite }: { label: string; id: number; post: string; get: string; canWrite: boolean }) {
  const [poll, setPoll] = useState<number | undefined>();
  const { data, error, reload } = useGet<Job>(`/datasets/${id}/${get}`, poll);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => setPoll(data?.status === "training" ? 3000 : undefined), [data?.status]);
  const start = () => api(`/datasets/${id}/${post}`, { method: "POST" }).then(() => { setErr(null); reload(); }).catch((e: Error) => setErr(e.message));
  const status = data ? (data.status === "ready" ? "ready" : data.status === "failed" ? "failed" : "training") : error?.status === 404 ? "not trained" : "…";
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg border border-line bg-bg px-4 py-3 text-sm">
      <span className="w-40 font-medium">{label}</span>
      <Level v={status} />
      {data?.error && <span className="text-danger">{data.error}</span>}
      {err && <span role="alert" className="text-danger">{err}</span>}
      {canWrite && data?.status !== "training" && <button className={`${btn} ml-auto`} onClick={start}>{data ? "Run again" : "Run"}</button>}
    </div>
  );
}

function Mapping({ id, reload }: { id: number; reload: () => void }) {
  const { data } = useGet<Schema>(`/datasets/${id}/schema`);
  const [pick, setPick] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  if (!data) return null;
  const save = () => {
    const mapping = { ...data.mapping };
    for (const [canon, src] of Object.entries(pick)) if (src) mapping[src] = canon;
    api(`/datasets/${id}/mapping`, { method: "POST", json: { mapping } }).then(reload).catch((e: Error) => setErr(e.message));
  };
  return (
    <div className="mb-5 rounded-lg border border-line bg-bg p-4 text-sm">
      <p className="mb-3 text-warn">These required columns were not recognised. Choose the matching column from your file.</p>
      {data.missing_required.map((c) => (
        <div key={c} className="mb-2 flex items-center gap-3"><label htmlFor={c} className="w-28 font-mono text-xs text-ink-2">{c}</label>
          <select id={c} value={pick[c] ?? ""} onChange={(e) => setPick({ ...pick, [c]: e.target.value })} className="h-9 rounded-lg border border-line bg-surface px-2"><option value="">Choose a column</option>{data.columns.map((x) => <option key={x}>{x}</option>)}</select></div>
      ))}
      {err && <p role="alert" className="text-danger">{err}</p>}
      <button className={`${btn} mt-2`} onClick={save}>Save mapping</button>
    </div>
  );
}
