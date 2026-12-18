import numpy as np
import pandas as pd


def time_split(df: pd.DataFrame, train_fraction: float = 0.7) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Train is the past, test is the future. No row of one side shares a timestamp with the other.
    Without timestamps it falls back to file order and says so."""
    if "timestamp" in df.columns and df["timestamp"].notna().all():
        df = df.sort_values("timestamp", kind="stable").reset_index(drop=True)
        cut = int(len(df) * train_fraction)
        if 0 < cut < len(df):
            cut = int(np.searchsorted(df["timestamp"].to_numpy(), df["timestamp"].iloc[cut], side="left"))
        basis = "timestamp"
    else:
        cut, basis = int(len(df) * train_fraction), "file_order"
    return df.iloc[:cut].reset_index(drop=True), df.iloc[cut:].reset_index(drop=True), basis
