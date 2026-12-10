# JetBrains tooling: plan and evidence

The rules need at least one JetBrains tool (IDE, Air or Junie), and the judges score "how thoroughly and skillfully" they were used. The goal is real use that leaves a trail, not a logo in the README. Nothing below has happened yet unless it says so.

## Status

| Item | State |
|---|---|
| Project scaffold, pipeline, UI | written on a Linux box with plain tooling (honest note: **before** any JetBrains tool was used) |
| `.idea/` folder | **not created by hand on purpose.** It will be committed after PyCharm / WebStorm generate it, so it is genuine |
| `.junie/` / `.air/` | `.junie/guidelines.md` is committed |
| Junie CLI | used for four sessions on 2026-12-10 (commits `69923ed`, `8f85784`, `51ae86f`, `58b6308`); see `AI_SHOWCASE.md` |
| PyCharm / WebStorm | not recorded yet; add only after real use, with screenshots |

## Plan

1. **PyCharm (free core edition, includes Jupyter) for `pipeline/`.** Open `pipeline/` as the project, configure the interpreter, run the unit tests from the IDE test runner, and use its debugger on the first real feed file to verify the assumptions in `docs/data-model.md`. Evidence: screenshots of the test run and debugger on a real event, `.idea/` run configurations (shared ones only).
2. **WebStorm (free for non-commercial use) for `web/`.** TypeScript type checking, the built-in dev-server run configuration, refactors. Evidence: `.idea/` run configs, screenshots.
3. **Junie / Air for agent work.** Use it for bounded tasks and keep the reviewable output:
   - an `.junie/guidelines.md` with this project's rules (never read or commit GRID data outside the clone, aggregate-only output, no Riot art);
   - tasks such as "map ability ids to categories from this list", "write tests for the side-swap fallback", "propose the landing-spot estimator" in Air sessions, with the diffs reviewed in the IDE;
   - Junie CLI can run headless on the box (`curl -fsSL https://junie.jetbrains.com/install.sh | bash`, auth token from junie.jetbrains.com/cli), which lets sessions be scripted and logged (`--log-prompt-usage`).
4. **Bonus prize (Best AI-Powered Workflow Story).** Keep a running `AI_SHOWCASE.md` in the repo as work happens: what was asked, what the agent got wrong, what I changed. Written as it goes so it isn't reconstructed from memory at the end.

## What needs the owner's JetBrains login

- A JetBrains account (free) to sign in to Air / Junie. Junie Lite is advertised as free for every account, no card; the pages disagree on whether it ends on 2026-12-31, so treat it as possibly ending then.
- Installing PyCharm / WebStorm with a GUI session (needs a desktop). The box has none, so either the owner runs the IDEs, or the box only runs Junie CLI headless.
- Activating the hackathon's trial codes (arrive by email after Devpost registration; optional, the free tiers are enough).
- Screen recordings of the IDEs in use for the demo video and the bonus entry.

## Costs

Nothing is bought. If a paid plan or credit pack would help, it gets flagged for approval first and is not used.
