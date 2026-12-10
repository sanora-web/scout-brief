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
    except ImportError:
        import zstandard as zstd  # type: ignore[import-not-found]

    return zstd.open(path, "rt", encoding="utf-8")


def read_jsonl_zst(path: str | Path) -> Iterator[dict]:
    with _open_text(Path(path)) as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if line:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError(f"line {line_no}: expected a JSON object")
                yield record
