import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, DEMO, token, type Dataset, type User } from "./api";
import { useGet } from "./useGet";

type Ctx = {
  user: User | null; ready: boolean; signIn: (email: string, password: string) => Promise<void>; acceptToken: (token: string) => Promise<void>; signOut: () => void;
  datasets: Dataset[]; dataset: Dataset | null; select: (id: number) => void; reloadDatasets: () => void;
};
const C = createContext<Ctx>(null!);
export const useSession = () => useContext(C);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(!DEMO && !token.get());
  const [pick, setPick] = useState<number | null>(() => Number(sessionStorage.getItem("sentinel_ds")) || null);

  useEffect(() => {
    if (DEMO || token.get()) api<User>("/auth/me").then(setUser).catch(() => token.clear()).finally(() => setReady(true));
    const out = () => setUser(null);
    window.addEventListener("sentinel:logout", out);
    return () => window.removeEventListener("sentinel:logout", out);
  }, []);

  const list = useGet<Dataset[]>(user ? "/datasets" : null);
  const datasets = useMemo(() => list.data ?? [], [list.data]);
  const dataset = datasets.find((d) => d.id === pick) ?? datasets[0] ?? null;

  const signIn = useCallback(async (email: string, password: string) => {
    const r = await api<{ access_token: string }>("/auth/login", { method: "POST", body: new URLSearchParams({ username: email, password }) });
    token.set(r.access_token);
    setUser(await api<User>("/auth/me"));
  }, []);
  const acceptToken = useCallback(async (t: string) => {
    token.set(t);
    setUser(await api<User>("/auth/me"));
  }, []);
  const signOut = useCallback(() => { token.clear(); setUser(null); }, []);
  const select = useCallback((id: number) => { sessionStorage.setItem("sentinel_ds", String(id)); setPick(id); }, []);

  const value = useMemo(() => ({ user, ready, signIn, acceptToken, signOut, datasets, dataset, select, reloadDatasets: list.reload }), [user, ready, signIn, acceptToken, signOut, datasets, dataset, select, list.reload]);
  return <C.Provider value={value}>{children}</C.Provider>;
}
