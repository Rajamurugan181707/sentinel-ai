import pandas as pd

from app.cache import cached

from app.preprocessing.pipeline import processed_dir

_PROTOCOLS = {1: "ICMP", 6: "TCP", 17: "UDP"}
_MAX_POINTS = 120


def traffic_stats(dataset_id: int) -> dict:
    d = processed_dir(dataset_id)
    return cached(("stats", str(d)), [d / "train.csv.gz", d / "test.csv.gz"], lambda: _compute(d))


def _compute(d) -> dict:
    df = pd.concat([pd.read_csv(d / "train.csv.gz", parse_dates=["timestamp"] if _has_ts(d) else None),
                    pd.read_csv(d / "test.csv.gz", parse_dates=["timestamp"] if _has_ts(d) else None)], ignore_index=True)
    out = {
        "flows": len(df),
        "packets": {"forward": int(df["fwd_pkts"].sum()), "backward": int(df["bwd_pkts"].sum())},
        "bytes": {"forward": int(df["fwd_bytes"].sum()), "backward": int(df["bwd_bytes"].sum())},
        "duration_us": {"mean": float(df["duration"].mean()), "median": float(df["duration"].median()),
                        "p95": float(df["duration"].quantile(0.95))},
        "labels": {str(k): int(v) for k, v in df["label"].value_counts().items()},
        "attack_flows": int(df["is_attack"].sum()),
    }
    if "protocol" in df.columns:
        out["protocols"] = {_PROTOCOLS.get(int(k), str(int(k))): int(v) for k, v in df["protocol"].value_counts().items()}
    if "dst_port" in df.columns:
        out["top_ports"] = {str(int(k)): int(v) for k, v in df["dst_port"].value_counts().head(10).items()}
    if "timestamp" in df.columns:
        span = df["timestamp"].max() - df["timestamp"].min()
        step = max(span / _MAX_POINTS, pd.Timedelta(seconds=1))
        g = df.groupby(df["timestamp"].dt.floor(step)).agg(flows=("is_attack", "size"), attacks=("is_attack", "sum"))
        out["timeline"] = [{"t": str(t), "flows": int(r.flows), "attacks": int(r.attacks)} for t, r in g.iterrows()]
    return out


def _has_ts(d) -> bool:
    return "timestamp" in pd.read_csv(d / "train.csv.gz", nrows=0).columns
