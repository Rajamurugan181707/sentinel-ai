const KEY = "sentinel_token";
export const token = {
  get: () => sessionStorage.getItem(KEY),
  set: (t: string) => sessionStorage.setItem(KEY, t),
  clear: () => sessionStorage.removeItem(KEY),
};

// A read-only demo build serves recorded responses from /demo/*.json instead of calling a backend.
export const DEMO = import.meta.env.VITE_DEMO === "true";
const slug = (p: string) => p.replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Init = Omit<RequestInit, "body"> & { json?: unknown; body?: BodyInit };

async function recorded<T>(path: string, init: Init): Promise<T> {
  if (init.method && init.method !== "GET") throw new ApiError(405, "This is a read-only demo of recorded results.");
  if (path === "/auth/me") return { id: 0, email: "demo, read-only", role: "viewer" } as T;
  if (path.endsWith("/analyst/status")) return { configured: false, provider: null, model: null } as T;
  const r = await fetch(`/demo/${slug(decodeURIComponent(path))}.json`);
  const body = r.ok ? await r.json().catch(() => null) : null; // a missing file falls back to the app shell, which is not JSON
  if (body === null) throw new ApiError(404, "This view is not part of the demo.");
  return body;
}

export async function api<T>(path: string, init: Init = {}): Promise<T> {
  if (DEMO) return recorded<T>(path, init);
  const headers = new Headers(init.headers);
  const t = token.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  const r = await fetch("/api/v1" + path, { ...init, headers, body });
  if (!r.ok) {
    const j = await r.json().catch(() => null);
    const d = j?.detail;
    const msg = typeof d === "string" ? d : Array.isArray(d) ? d.map((x: { msg: string }) => x.msg).join("; ") : `Request failed (${r.status})`;
    if (r.status === 401 && t) {
      token.clear();
      window.dispatchEvent(new Event("sentinel:logout"));
    }
    throw new ApiError(r.status, msg);
  }
  return r.json();
}

export type Module = { key: string; label: string; phase: number; status: "ready" | "not_implemented" | "not_configured" | "unavailable" };
export type Status = { setup_open: boolean; email_login: boolean; name: string; version: string; modules: Module[]; counts: Record<"datasets" | "flows" | "anomalies" | "models", number | null> };
export type User = { id: number; email: string; role: "admin" | "analyst" | "viewer" };
export type Dataset = { id: number; name: string; filename: string; rows: number; status: string; error: string | null; created_at: string; summary: Summary | null };
export type Summary = {
  split_basis: string; rows_read: number; rows_final: number; dropped_missing_or_infinite: number; dropped_negative_counts: number; dropped_duplicates: number;
  train: Part; test: Part; labels_only_in_test: string[];
};
export type Part = { rows: number; labels: Record<string, number>; time_range: [string, string] | null };
export type Job<M = Record<string, any>> = { id: number; dataset_id: number; status: "training" | "ready" | "failed"; error: string | null; params: Record<string, any> | null; metrics: M | null };
export type Schema = { columns: string[]; mapping: Record<string, string>; missing_required: string[] };
export type Stats = {
  flows: number; attack_flows: number; packets: { forward: number; backward: number }; bytes: { forward: number; backward: number };
  duration_us: { mean: number; median: number; p95: number }; labels: Record<string, number>; protocols?: Record<string, number>;
  top_ports?: Record<string, number>; timeline?: { t: string; flows: number; attacks: number }[];
};
export type Hist = { edges: number[]; benign: number[]; attack: number[] };
export type Driver = { feature: string; value: number; benign_median?: number; effect?: number; deviation?: number };
export type IEvent = { row: number; severity: string; category: string | null; timestamp: string | null; dataset_label: string; reasons: string[]; drivers: Driver[] | null };
export type Summ = {
  signals: Record<"classifier" | "detector" | "forecast", boolean>; flows: number; by_severity: Record<string, number>;
  detector_only: number; by_category?: Record<string, number>;
  forecast?: { current: { rate: number; level: string; emerging: boolean }; next: { rate: number; level: string; for: string } };
};
export type Anomaly = { row: number; score: number; flagged: boolean; label: string; timestamp: string | null; dst_port: number | null; top_features: Driver[] };
export type Prediction = { row: number; true_label: string; predicted: string; confidence: number; probabilities: Record<string, number>; top_features: Driver[] };
