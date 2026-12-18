"""Joins day files (given in time order) into one CSV with only the columns SENTINEL uses.
Usage: python scripts/prepare_days.py out.csv day1.csv day2.csv ..."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.ingestion.schema import detect_mapping  # noqa: E402

out, files = Path(sys.argv[1]), sys.argv[2:]
first, total = True, 0
for f in files:
    mapping = detect_mapping(list(pd.read_csv(f, nrows=0, encoding_errors="replace").columns))
    text = {k: "string" for k, v in mapping.items() if v in ("label", "timestamp")}
    for chunk in pd.read_csv(f, usecols=list(mapping), chunksize=250_000, encoding_errors="replace", dtype=text):
        chunk.rename(columns=mapping).to_csv(out, mode="w" if first else "a", header=first, index=False)
        first, total = False, total + len(chunk)
    print(Path(f).name, "done", flush=True)
print("rows", total, "->", out)
