import { useEffect, useRef, useState, type FormEvent } from "react";
import { Send } from "lucide-react";
import { api, DEMO } from "../lib/api";
import { useGet } from "../lib/useGet";
import { Card, NeedDataset, Page } from "../components/ui";

type Turn = { role: "user" | "assistant"; content: string; sources?: { tool: string }[]; error?: boolean };
const ideas = ["Summarise what happened in this dataset.", "Why were the top events rated high severity?", "How reliable is the forecast, and what are its limits?", "What should I investigate first?"];

export default function Analyst() {
  return (
    <Page title="AI security analyst" sub="Answers come only from this platform's own results, fetched with read-only tools. Each answer lists the tools it used.">
      <NeedDataset>{(id) => (DEMO ? <Recorded id={id} /> : <Chat id={id} />)}</NeedDataset>
    </Page>
  );
}

function Chat({ id }: { id: number }) {
  const st = useGet<{ configured: boolean; provider: string | null; model: string | null }>(`/datasets/${id}/analyst/status`);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  async function ask(text: string) {
    if (!text.trim() || busy) return;
    const history = turns.filter((t) => !t.error).slice(-10).map(({ role, content }) => ({ role, content }));
    setTurns((t) => [...t, { role: "user", content: text }]);
    setQ("");
    setBusy(true);
    try {
      const r = await api<{ answer: string; sources: { tool: string }[] }>(`/datasets/${id}/analyst/ask`, { method: "POST", json: { question: text, history } });
      setTurns((t) => [...t, { role: "assistant", content: r.answer, sources: r.sources }]);
    } catch (e) {
      setTurns((t) => [...t, { role: "assistant", content: (e as Error).message, error: true }]);
    } finally {
      setBusy(false);
      setTimeout(() => end.current?.scrollIntoView({ behavior: "smooth" }), 50);
    }
  }
  const submit = (e: FormEvent) => { e.preventDefault(); ask(q); };

  return (
    <Card>
      {st.data && !st.data.configured && (
        <p role="status" className="mb-4 rounded-lg border border-line bg-bg p-3 text-sm text-warn">
          The analyst is not configured. Add SENTINEL_ANTHROPIC_API_KEY or SENTINEL_GEMINI_API_KEY to backend/.env and restart the backend.
        </p>
      )}
      {st.data?.configured && <p className="mb-3 text-xs text-ink-3">Model: {st.data.model} ({st.data.provider})</p>}
      <div className="max-h-[55vh] min-h-48 space-y-4 overflow-y-auto pr-1" aria-live="polite">
        {turns.length === 0 && (
          <div className="flex flex-wrap gap-2">
            {ideas.map((i) => <button key={i} onClick={() => ask(i)} disabled={busy} className="rounded-lg border border-line px-3 py-2 text-left text-sm text-ink-2 transition-colors hover:border-accent hover:text-ink">{i}</button>)}
          </div>
        )}
        {turns.map((t, i) => (
          <div key={i} className={t.role === "user" ? "ml-auto max-w-[85%] rounded-xl bg-raised p-3 text-sm" : "max-w-[90%] text-sm"}>
            <p className={`whitespace-pre-wrap ${t.error ? "text-danger" : ""}`}>{t.content}</p>
            {t.sources && t.sources.length > 0 && (
              <p className="mt-2 text-xs text-ink-3">Used: {[...new Set(t.sources.map((s) => s.tool))].join(", ")}</p>
            )}
          </div>
        ))}
        {busy && <p className="text-sm text-ink-3" role="status">Reading the results…</p>}
        <div ref={end} />
      </div>
      <form onSubmit={submit} className="mt-4 flex gap-2">
        <label htmlFor="q" className="sr-only">Question</label>
        <input id="q" value={q} onChange={(e) => setQ(e.target.value)} maxLength={1000} placeholder="Ask about this dataset" className="h-10 flex-1 rounded-lg border border-line bg-bg px-3 text-sm" />
        <button disabled={busy || !q.trim()} className="inline-flex h-10 items-center gap-2 rounded-lg bg-ink px-4 text-sm font-medium text-bg disabled:opacity-50"><Send size={14} strokeWidth={1.5} aria-hidden />Ask</button>
      </form>
    </Card>
  );
}

type Saved = { recorded: string; answers: Record<string, { question: string; answer: string; tools: string[]; model: string }[]> };

function Recorded({ id }: { id: number }) {
  const [data, setData] = useState<Saved | null>(null);
  const [open, setOpen] = useState(0);
  useEffect(() => { fetch("/demo/analyst_answers.json").then((r) => r.json()).then(setData).catch(() => setData(null)); }, []);
  const list = data?.answers[String(id)] ?? [];
  const a = list[open];
  return (
    <Card>
      <p className="mb-4 text-sm text-ink-2">Live questions are off in this demo. These are real answers from the analyst, recorded on {data?.recorded ?? "…"} by {list[0]?.model ?? "the model"}, each written only from the tool results listed under it.</p>
      <div className="flex flex-wrap gap-2">
        {list.map((q, i) => <button key={q.question} onClick={() => setOpen(i)} aria-pressed={i === open} className={`rounded-lg border px-3 py-2 text-left text-sm transition-colors ${i === open ? "border-accent text-ink" : "border-line text-ink-2 hover:border-accent hover:text-ink"}`}>{q.question}</button>)}
      </div>
      {a && (
        <div className="mt-5 text-sm">
          <p className="whitespace-pre-wrap">{a.answer}</p>
          <p className="mt-3 text-xs text-ink-3">Used: {a.tools.join(", ")}</p>
        </div>
      )}
      {!data && <p className="text-sm text-ink-3">No recorded answers for this dataset.</p>}
    </Card>
  );
}
