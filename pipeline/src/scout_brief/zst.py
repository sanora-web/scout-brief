"""Stream .jsonl.zst without writing the decompressed data to disk.

Python 3.14+: standard-library `compression.zstd`. Older: `pip install zstandard`.
The licensed data is 50-150x larger uncompressed, so we always stream.
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path


def _open_text(path: Path):
    try:
        from compression import zstd  # type: ignore[import-not-found]  # Python 3.14+

        return zstd.open(path, "rt", encoding="utf-8")
    except ImportError:
        import zstandard  # type: ignore[import-not-found]

        return zstandard.open(path, "rt", encoding="utf-8")


def read_jsonl_zst(path: str | Path) -> Iterator[dict]:
    with _open_text(Path(path)) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)
