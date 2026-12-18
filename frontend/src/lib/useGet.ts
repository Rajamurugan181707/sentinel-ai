import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";

export function useGet<T>(path: string | null, every?: number) {
  const [s, setS] = useState<{ data: T | null; error: ApiError | null; loading: boolean }>({ data: null, error: null, loading: !!path });
  const [n, setN] = useState(0);
  const reload = useCallback(() => setN((x) => x + 1), []);
  useEffect(() => {
    if (!path) return setS({ data: null, error: null, loading: false });
    let live = true;
    setS((p) => ({ ...p, loading: true }));
    api<T>(path)
      .then((data) => live && setS({ data, error: null, loading: false }))
      .catch((error: ApiError) => live && setS({ data: null, error, loading: false }));
    const timer = every ? setInterval(reload, every) : undefined;
    return () => { live = false; clearInterval(timer); };
  }, [path, n, every, reload]);
  return { ...s, reload };
}
