import numpy as np
import pandas as pd

from app.ingestion.schema import FEATURES

BENIGN = "benign"
_COUNTS = ("dropped_missing_or_infinite", "dropped_negative_counts")
_TS_FORMATS = ["%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%d/%m/%Y %H:%M"]


def parse_timestamps(raw: pd.Series) -> pd.Series:
    """Tries each known format and keeps the one that parses the most rows.
    shortcut: day/month vs month/day is ambiguous; ties go to the format with the shorter time span."""
    best, best_key = pd.Series(pd.NaT, index=raw.index), (-1, 0.0)
    for fmt in _TS_FORMATS:
        parsed = pd.to_datetime(raw, format=fmt, errors="coerce")
        n = int(parsed.notna().sum())
        span = (parsed.max() - parsed.min()).total_seconds() if n else 0.0
        if (n, -span) > (best_key[0], -best_key[1]):
            best, best_key = parsed, (n, span)
    return best


def clean_chunk(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Row-wise cleaning, safe to run chunk by chunk. Input uses canonical column names."""
    feats = [c for c in FEATURES if c in df.columns]
    for c in feats:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df[feats] = df[feats].replace([np.inf, -np.inf], np.nan)
    # CIC-IDS2017 labels hold a cp1252 dash (0x96) that is not valid UTF-8; decoding with replacement leaves U+FFFD.
    df["label"] = df["label"].astype("string").str.replace("\ufffd", "-", regex=False).str.strip()

    bad = df[feats].isna().any(axis=1) | df["label"].isna() | (df["label"] == "")
    df = df[~bad]
    counts = [c for c in ("duration", "fwd_pkts", "bwd_pkts", "fwd_bytes", "bwd_bytes") if c in feats]
    invalid = (df[counts] < 0).any(axis=1)
    df = df[~invalid].copy()
    df[feats] = df[feats].astype("float32")
    return df, {"rows_read": len(bad), "dropped_missing_or_infinite": int(bad.sum()), "dropped_negative_counts": int(invalid.sum())}


def finalize(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Whole-table steps: duplicates go before the split, so a copy can never sit on both sides."""
    before = len(df)
    df = df.drop_duplicates()
    df["is_attack"] = (df["label"].str.lower() != BENIGN).astype("int8")
    return df.reset_index(drop=True), before - len(df)


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df, report = clean_chunk(df)
    df, dups = finalize(df)
    report.update(dropped_duplicates=dups, rows_final=len(df))
    return df, report
