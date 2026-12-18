import { useEffect, useRef, useState, type FormEvent } from "react";
import { useGSAP } from "@gsap/react";
import { ShieldCheck } from "lucide-react";
import { api, type Status } from "../lib/api";
import { NO_MOTION, gsap, netBackground } from "../lib/motion";
import { useSession } from "../lib/session";

type Mode = "code" | "password" | "setup";

export default function Login() {
  const { signIn, acceptToken } = useSession();
  const [mode, setMode] = useState<Mode>("password");
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [canSetUp, setCanSetUp] = useState(false);
  const [emailLogin, setEmailLogin] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const bg = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!bg.current || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let fx: { destroy(): void } | undefined;
    let gone = false;
    netBackground(bg.current).then((f) => (gone ? f.destroy() : (fx = f))).catch(() => {});
    return () => { gone = true; fx?.destroy(); };
  }, []);

  useGSAP(() => {
    gsap.matchMedia().add(NO_MOTION, () => {
      gsap.timeline({ defaults: { ease: "power3.out" } })
        .from(".cube-scene", { y: -48, scale: 0.7, autoAlpha: 0, duration: 0.9 })
        .from("form", { y: 36, rotateX: -10, transformPerspective: 900, autoAlpha: 0, duration: 0.8 }, "-=0.5")
        .from("form > *", { y: 14, autoAlpha: 0, stagger: 0.06, duration: 0.5 }, "-=0.5");
    });
  }, { scope: root });

  useEffect(() => {
    api<Status>("/status").then((s) => { setCanSetUp(s.setup_open); setEmailLogin(s.email_login); if (s.email_login) setMode("code"); }).catch(() => {});
  }, []);

  const switchTo = (m: Mode) => { setMode(m); setStep("email"); setCode(""); setError(null); };

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "code" && step === "email") {
        await api("/auth/email/start", { method: "POST", json: { email } });
        setStep("code");
      } else if (mode === "code") {
        const r = await api<{ access_token: string }>("/auth/email/verify", { method: "POST", json: { email, code } });
        await acceptToken(r.access_token);
      } else {
        if (mode === "setup") await api("/auth/bootstrap", { method: "POST", json: { email, password } });
        await signIn(email, password);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const link = "mt-3 min-h-8 text-[13px] text-ink-2 underline underline-offset-4 transition-colors hover:text-ink";
  const heading = mode === "setup" ? "Create the first administrator account." : mode === "password" ? "Sign in with your password." : step === "email" ? "Enter your email and we will send you a 6-digit code." : `We sent a code to ${email}. It works for 10 minutes.`;
  return (
    <div ref={root} className="grid min-h-full place-items-center overflow-y-auto p-6">
      <div ref={bg} aria-hidden className="fixed inset-0" />
      <div className="relative flex flex-col items-center">
        <div className="cube-scene mb-14" aria-hidden>
          <div className="cube">{[0, 1, 2, 3, 4, 5].map((i) => <div key={i}><ShieldCheck size={34} strokeWidth={1.25} className="text-accent" /></div>)}</div>
        </div>
        <form onSubmit={submit} className="glass w-full max-w-sm rounded-2xl p-6">
          <div className="flex items-center gap-2 pb-5">
            <ShieldCheck size={22} strokeWidth={1.5} className="text-accent" aria-hidden />
            <h1 className="text-lg font-medium tracking-tight">SENTINEL AI</h1>
          </div>
          <p className="pb-4 text-sm text-ink-2" role="status">{heading}</p>

          {!(mode === "code" && step === "code") && (
            <>
              <label className="text-[13px] text-ink-2" htmlFor="email">Email</label>
              <input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} className="field mb-3 w-full" />
            </>
          )}
          {mode !== "code" && (
            <>
              <label className="text-[13px] text-ink-2" htmlFor="pw">Password{mode === "setup" && " (at least 12 characters)"}</label>
              <input id="pw" type="password" autoComplete={mode === "setup" ? "new-password" : "current-password"} required minLength={mode === "setup" ? 12 : 1} value={password} onChange={(e) => setPassword(e.target.value)} className="field mb-4 w-full" />
            </>
          )}
          {mode === "code" && step === "code" && (
            <>
              <label className="text-[13px] text-ink-2" htmlFor="code">6-digit code</label>
              <input id="code" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} required autoFocus value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className="field mb-4 w-full text-center font-mono text-lg tracking-[0.4em]" />
            </>
          )}

          {error && <p role="alert" className="mb-3 text-sm text-danger">{error}</p>}
          <button disabled={busy || (mode === "code" && step === "code" && code.length !== 6)} className="btn btn-primary w-full">
            {mode === "setup" ? "Create account" : mode === "code" ? (step === "email" ? "Email me a code" : "Sign in") : "Sign in"}
          </button>

          <div className="flex flex-col items-start">
            {mode === "code" && step === "code" && <button type="button" onClick={() => { setStep("email"); setCode(""); setError(null); }} className={link}>Use a different email</button>}
            {emailLogin && mode !== "code" && <button type="button" onClick={() => switchTo("code")} className={link}>Sign in with an email code instead</button>}
            {mode === "code" && step === "email" && <button type="button" onClick={() => switchTo("password")} className={link}>I have a password</button>}
            {canSetUp && mode !== "setup" && <button type="button" onClick={() => switchTo("setup")} className={link}>First time? Set up the administrator</button>}
            {mode === "setup" && <button type="button" onClick={() => switchTo(emailLogin ? "code" : "password")} className={link}>I already have an account</button>}
          </div>
          {mode === "code" && step === "email" && <p className="mt-4 text-[13px] text-ink-3">New addresses get a read-only account. Uploading, training and the AI analyst stay with administrators and analysts.</p>}
        </form>
      </div>
    </div>
  );
}
