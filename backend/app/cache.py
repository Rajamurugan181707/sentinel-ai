"""Remembers results computed from files, and recomputes when a file changes."""
from collections import OrderedDict
from pathlib import Path

_store: OrderedDict = OrderedDict()
_MAX = 3  # each entry for a big dataset can hold several hundred MB, and a small host has about 2 GB  # shortcut: a few entries in one process; a shared cache would be needed with several workers


def cached(key: tuple, paths: list[Path], fn):
    stamp = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in paths)
    hit = _store.get(key)
    if hit and hit[0] == stamp:
        _store.move_to_end(key)
        return hit[1]
    value = fn()
    _store[key] = (stamp, value)
    while len(_store) > _MAX:
        _store.popitem(last=False)
    return value
