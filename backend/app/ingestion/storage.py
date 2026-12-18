"""Stores an upload as inert data: random name, size-capped, never executed."""
import uuid
from pathlib import Path
from typing import BinaryIO

import pandas as pd
from fastapi import HTTPException

from app.config import settings

MAX_COLUMNS = 300
_CHUNK = 1024 * 1024


def data_root() -> Path:
    root = Path(settings.data_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload(filename: str, stream: BinaryIO) -> tuple[str, int]:
    """Returns (stored_name, bytes). Raises HTTPException on a bad type, size or content."""
    if not filename.lower().endswith(settings.upload_extensions):
        raise HTTPException(400, f"Only {', '.join(settings.upload_extensions)} files are accepted")
    limit = settings.upload_max_mb * 1024 * 1024
    stored = uuid.uuid4().hex + ".csv"
    path = data_root() / stored
    size = 0
    try:
        with path.open("wb") as out:
            while chunk := stream.read(_CHUNK):
                if size == 0 and (b"\x00" in chunk[:8192] or b"\n" not in chunk[:65536]):
                    raise HTTPException(400, "This does not look like a CSV text file")
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"File is larger than {settings.upload_max_mb} MB")
                out.write(chunk)
        if size == 0:
            raise HTTPException(400, "The file is empty")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return stored, size


def read_header(stored: str) -> list[str]:
    try:
        cols = list(pd.read_csv(data_root() / stored, nrows=0, encoding="utf-8-sig", encoding_errors="replace").columns)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError) as e:
        raise HTTPException(400, f"Could not read the CSV header: {e}")
    if not 2 <= len(cols) <= MAX_COLUMNS:
        raise HTTPException(400, f"Expected between 2 and {MAX_COLUMNS} columns, found {len(cols)}")
    return cols
