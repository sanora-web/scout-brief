# AI-powered workflow: how this was built

This page records what was done by an AI agent, what was done with JetBrains tools, and what I reviewed or rejected. It only lists things that happened.

## Short version

The first scaffold (repo layout, parser written from the hackathon docs, synthetic fixture, first UI and tests) was drafted by a general AI coding agent, before registration and outside JetBrains tools. After the hackathon licence was activated, I used Junie CLI (26.12.1) for four review-and-fix sessions on that code. In each one I gave Junie a task, read its diff, and checked it against the real data build before committing. I kept all of Junie's changes. The log below lists what it found and what it left alone.

## Tools used

| Tool | Used for | Evidence |
|---|---|---|
| Junie CLI | Four sessions: parser review, deterministic output order, accessibility, docs check | Commits `69923ed`, `8f85784`, `51ae86f`, and the docs commit that follows; prompts and session ids below |
| JetBrains IDEs (PyCharm, WebStorm) | Not yet recorded here. Add only after real use, with screenshots | TODO |
| Other AI agent | First scaffold and the rest of the code before the Junie sessions, outside JetBrains tools | git history |

## Junie sessions (2026-12-10 KST)

All runs: `junie --trust-project --task "..."` from the project folder, non-interactive. Junie ran the tests itself and fixed failures before finishing. Junie was told not to read GRID data and to follow `.junie/guidelines.md`. An earlier attempt the same morning failed with `403 NO_LICENSE` and changed nothing; it worked once the hackathon AI licence was active.

### 1. Parser edge cases (session `session-261210-102501-i5s3`, commit `69923ed`)
- **Task:** review `pipeline/src/scout_brief/` for edge-case bugs (missing or null fields, empty series, duplicate or out-of-order events, malformed CSV rows, bad zst streams, non-numeric coordinates). Write a failing test with invented data first, then fix with the smallest change.
- **Junie did:** found and fixed problems in `grid_adapter.py`, `grid_schema.py`, `meta.py` and `zst.py`, and added three test files (Python tests went from 32 to 73).
- **My review:** I rebuilt the real VCT Americas aggregates (106 series) with the old and new code. The JSON is identical once player order is normalised, so the fixes did not change real results. I kept everything.
- **Left open (Junie's own notes):** arbitrarily reordered round transitions, non-adjacent duplicate events, duplicate metadata keys, and Operator weapon-delta precedence. Junie could not verify truncated zst files with a real backend. I tested a truncated file myself: it raises a JSON error. An empty file reads as zero rows.

### 2. Deterministic output order (commit `8f85784`)
- **Task:** I described the symptom only: two builds on the same input can write different order for tied entries. Junie had to find the places and fix them.
- **Junie did:** added explicit tie-breaks in `aggregate.py` and `cli.py`, and tests including a 16-hash-seed byte-for-byte comparison of the written JSON.
- **My review:** two real-data builds under different `PYTHONHASHSEED` values now give identical JSON. Hotspot picks among exact ties changed slightly, which is expected. I kept everything and deployed data from the deterministic build.
- **The bug itself** was found by me when comparing two real builds of the old code. Junie diagnosed and fixed it.

### 3. Legibility and accessibility (commit `51ae86f`)
- **Task:** make the page readable in a 1280x720 recording and on a 390px phone, plus basic accessibility.
- **Junie did:** larger text and 40px tap targets, focus styles, labels and pressed states, text summaries for the canvas heatmaps, reduced-motion support, and a fix for the hover tooltip position when the canvas is scaled down. It added tests for the summary text and the pointer maths.
- **My review:** I loaded the built page with Playwright at both sizes (no horizontal scroll, no console errors, summaries present), then redeployed. I kept everything.

### 4. Docs against code (commit after `51ae86f`)
- **Task:** compare README and the design notes with what the code actually does, and fix wrong statements.
- **Junie did:** corrected many statements (ranking by standard errors above the league rate, the evidence cap of 12, Node version, output file fields, orientation rules, and others) and removed claims it could not support.
- **My review:** partial. I spot-checked the evidence cap, the ranking method and the orientation threshold against the code and they match. I did not check every line. Historical real-data examples and the VOD-check examples were not re-verified by Junie or by me.

## What I did myself
- Chose the idea, read the rules, built the first version with another AI agent, ran the real-data builds and comparisons, reviewed every Junie diff, deployed, and made the commits.
- Real data cards have not been checked against VODs yet.

## What I would do differently
Start the Junie sessions earlier, before the scaffold grew. Each session found real problems, and the real-data comparison was what gave me confidence to keep its changes.
