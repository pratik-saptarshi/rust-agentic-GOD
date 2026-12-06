# rust-agentic-GOD

GOD: Governance Optimization Director.

Documentation-first repository for the host governance stack: agent admission (`agent-safe`), managed Cargo execution (`cargo-safe`: dispatcher, router, supervisor, cache, watchdog) and the RG sync of the AEP Resource Governor bead graph to GitHub Projects V2.

Nothing here is deployed software. `docs/GOVERNANCE_PLAN.md` describes what exists on the host today as a plan → capability → feature → function → task → outcome → acceptance-criteria tree, with a basis tag on each statement and an honest PASS / FAIL / UNTESTED status on each criterion.

## Contents

| Path | Purpose |
|---|---|
| `docs/GOVERNANCE_PLAN.md` | the plan, capability tree, gap register and evidence log |
| `docs/BOARD.md` | the GitHub Projects V2 board that mirrors the plan, and how to sync it |
| `tools/plan_to_project.py` | dry-run-first sync of the plan to the board (stdlib only) |
| `tools/github-activity-viz/` | reusable account & repository GitHub activity exporter and HTML dashboard (stdlib only) |
| `tests/` | offline tests for the parser and batch builders |
| `AGENTS.md` | the standing instruction for agents working in this repo |

## Status

Phase P0 (baseline and documentation). See section 1.4 of the plan for the phases and exit gates.
