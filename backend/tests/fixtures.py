"""Builds small CSVs in the real column layouts. Used only by the pipeline tests, never for training."""
import numpy as np
import pandas as pd

LAYOUTS = {
    "cic2017": {"dst_port": " Destination Port", "protocol": " Protocol", "duration": " Flow Duration",
                "fwd_pkts": " Total Fwd Packets", "bwd_pkts": " Total Backward Packets",
                "fwd_bytes": "Total Length of Fwd Packets", "bwd_bytes": " Total Length of Bwd Packets",
                "bytes_per_s": "Flow Bytes/s", "pkts_per_s": " Flow Packets/s", "label": " Label", "timestamp": " Timestamp"},
    "cse2018": {"dst_port": "Dst Port", "protocol": "Protocol", "duration": "Flow Duration", "fwd_pkts": "Tot Fwd Pkts",
                "bwd_pkts": "Tot Bwd Pkts", "fwd_bytes": "TotLen Fwd Pkts", "bwd_bytes": "TotLen Bwd Pkts",
                "bytes_per_s": "Flow Byts/s", "pkts_per_s": "Flow Pkts/s", "label": "Label", "timestamp": "Timestamp"},
}


def make_frame(n=600, layout="cic2017", seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    attack = rng.random(n) < 0.25
    label = np.where(attack, rng.choice(["DoS Hulk", "PortScan"], n), "BENIGN")
    fwd = np.where(attack, rng.integers(1, 4, n), rng.integers(3, 40, n))
    df = pd.DataFrame({
        "dst_port": np.where(attack, rng.integers(1, 1024, n), rng.choice([80, 443, 53], n)),
        "protocol": rng.choice([6, 17], n), "duration": rng.integers(100, 5_000_000, n),
        "fwd_pkts": fwd, "bwd_pkts": rng.integers(0, 30, n), "fwd_bytes": fwd * rng.integers(40, 900, n),
        "bwd_bytes": rng.integers(0, 20_000, n), "bytes_per_s": rng.random(n) * 1e5, "pkts_per_s": rng.random(n) * 1e3,
        "label": label,
        "timestamp": pd.date_range("2017-07-07 08:00", periods=n, freq="30s").strftime("%m/%d/%Y %H:%M:%S"),
    })
    return df


def dirty(df: pd.DataFrame) -> pd.DataFrame:
    """Adds the faults real exports have: infinities, blanks, a negative duration and exact duplicates."""
    df = df.copy()
    df.loc[3, "bytes_per_s"] = np.inf
    df.loc[7, "pkts_per_s"] = -np.inf
    df.loc[11, "duration"] = np.nan
    df.loc[15, "duration"] = -5
    return pd.concat([df, df.iloc[20:25]], ignore_index=True)


def to_csv(path, df: pd.DataFrame, layout="cic2017"):
    df.rename(columns=LAYOUTS[layout]).to_csv(path, index=False)
