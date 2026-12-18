from pathlib import Path

import pandas as pd

from app.ingestion.schema import FEATURES
from app.ingestion.storage import data_root
from app.preprocessing.clean import clean_chunk, finalize, parse_timestamps
from app.preprocessing.split import time_split

_CHUNK_ROWS = 500_000


def _dist(s: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in s.value_counts().items()}


def processed_dir(dataset_id: int) -> Path:
    d = data_root() / f"dataset_{dataset_id}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def preprocess(dataset_id: int, stored_name: str, mapping: dict[str, str]) -> dict:
    """Reads only the mapped columns in chunks, cleans, splits by time and writes train/test files."""
    kept, report = [], {"rows_read": 0, "dropped_missing_or_infinite": 0, "dropped_negative_counts": 0}
    text_cols = {src: "string" for src, canon in mapping.items() if canon in ("label", "timestamp")}
    reader = pd.read_csv(data_root() / stored_name, usecols=list(mapping), chunksize=_CHUNK_ROWS,
                         encoding="utf-8-sig", encoding_errors="replace", dtype=text_cols)
    for chunk in reader:  # one chunk in memory at a time; only cleaned float32 rows are kept
        chunk = chunk.rename(columns=mapping)
        if "timestamp" in chunk.columns:
            chunk["timestamp"] = parse_timestamps(chunk["timestamp"])
        n = len(chunk)
        chunk, r = clean_chunk(chunk)
        report["rows_read"] += n
        report["dropped_missing_or_infinite"] += r["dropped_missing_or_infinite"]
        report["dropped_negative_counts"] += r["dropped_negative_counts"]
        kept.append(chunk)
    if not kept:
        raise ValueError("The file has a header but no rows")
    df, report["dropped_duplicates"] = finalize(pd.concat(kept, ignore_index=True))
    report["rows_final"] = len(df)
    if len(df) < 100:
        raise ValueError(f"Only {len(df)} usable rows remain; at least 100 are needed")

    train, test, basis = time_split(df)
    out = processed_dir(dataset_id)
    train.to_csv(out / "train.csv.gz", index=False)
    test.to_csv(out / "test.csv.gz", index=False)

    span = lambda d: ([str(d["timestamp"].min()), str(d["timestamp"].max())] if "timestamp" in d.columns and len(d) else None)
    return {
        **report,
        "split_basis": basis,
        "features": [c for c in FEATURES if c in df.columns],
        "train": {"rows": len(train), "labels": _dist(train["label"]), "time_range": span(train)},
        "test": {"rows": len(test), "labels": _dist(test["label"]), "time_range": span(test)},
        "labels_only_in_test": sorted(set(test["label"]) - set(train["label"])),
    }
