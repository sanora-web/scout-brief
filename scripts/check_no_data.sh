#!/usr/bin/env bash
# Run before every push. Prints offending paths and exits 1 if licensed data could be tracked.
set -u
cd "$(git rev-parse --show-toplevel)"
bad=$(git ls-files | grep -Ei '\.(zst|jsonl|parquet|sqlite3?|duckdb|csv)$|stl-hackathon-2026-grid-starter|(^|/)data/raw/' || true)
if [ -n "$bad" ]; then
  echo "Refusing: these tracked files look like licensed GRID data:"; echo "$bad"; exit 1
fi
# also look at staged + untracked-but-not-ignored files
bad2=$(git ls-files --others --exclude-standard | grep -Ei '\.(zst|jsonl|parquet|sqlite3?|duckdb|csv)$|stl-hackathon-2026-grid-starter|(^|/)data/raw/' || true)
if [ -n "$bad2" ]; then
  echo "Refusing: untracked, un-ignored files that look like GRID data:"; echo "$bad2"; exit 1
fi
echo "ok: no GRID data paths tracked"
