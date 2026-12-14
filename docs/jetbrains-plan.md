# JetBrains tooling: what was used

The rules need at least one JetBrains tool (a JetBrains IDE, JetBrains Air or Junie). This project used Junie CLI.

## What was used

| Item | State |
|---|---|
| Project scaffold, pipeline, UI | Written before any JetBrains tool was used, with another AI coding agent outside JetBrains tools. |
| Junie CLI (26.12.1) | Used for four review-and-fix sessions on 2026-12-10 KST. Each session is one commit: parser edge cases (\`69923ed\`), deterministic output order (\`8f85784\`), legibility and accessibility (\`51ae86f\`), docs against code (\`58b6308\`). What was asked, what Junie changed and how I checked it is in [\`AI_SHOWCASE.md\`](../AI_SHOWCASE.md). |
| \`.junie/\` | \`.junie/guidelines.md\` is committed. |
| PyCharm / WebStorm | Not used in this project. |
| \`.idea/\` folder | Not present, because no JetBrains IDE was used. |
| JetBrains Air | Not used in this project. |

## Bonus prize (Best AI-Powered Workflow Story)

The write-up of the Junie CLI sessions is [\`AI_SHOWCASE.md\`](../AI_SHOWCASE.md).
