import { useEffect, useState, type FormEvent } from "react";
import { ShieldCheck } from "lucide-react";
import { api, type Status } from "../lib/api";
import { useSession } from "../lib/session";

export default function Login() {
  const { signIn } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [setup, setSetup] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [canSetUp, setCanSetUp] = useState(false);
  useEffect(() => { api<Status>("/status").then((s) => setCanSetUp(s.setup_open)).catch(() => {}); }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (setup) await api("/auth/bootstrap", { method: "POST", json: { email, password } });
      await signIn(email, password);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const input = "h-10 w-full rounded-lg border border-line bg-bg px-3 text-sm";
  return (
    <div className="grid h-full place-items-center p-6">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl border border-line bg-surface p-6">
        <div className="flex items-center gap-2 pb-5">
          <ShieldCheck size={22} strokeWidth={1.5} className="text-accent" aria-hidden />
          <h1 className="text-lg font-medium tracking-tight">SENTINEL AI</h1>
        </div>
        <p className="pb-4 text-sm text-ink-2">{setup ? "Create the first administrator account." : "Sign in to continue."}</p>
        <label className="text-xs text-ink-3" htmlFor="email">Email</label>
        <input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className={`${input} mb-3`} />
        <label className="text-xs text-ink-3" htmlFor="pw">Password{setup && " (at least 12 characters)"}</label>
        <input id="pw" type="password" autoComplete={setup ? "new-password" : "current-password"} required minLength={setup ? 12 : 1} value={password} onChange={(e) => setPassword(e.target.value)} className={`${input} mb-4`} />
        {error && <p role="alert" className="mb-3 text-sm text-danger">{error}</p>}
        <button disabled={busy} className="h-10 w-full rounded-lg bg-ink text-sm font-medium text-bg transition-opacity disabled:opacity-60">{setup ? "Create account" : "Sign in"}</button>
        {(canSetUp || setup) && <button type="button" onClick={() => { setSetup(!setup); setError(null); }} className="mt-4 text-xs text-ink-2 underline underline-offset-4">
          {setup ? "I already have an account" : "First time? Set up the administrator"}
        </button>}
      </form>
    </div>
  );
}
