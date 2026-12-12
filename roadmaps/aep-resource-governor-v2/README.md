# AEP Resource Governor V2 — Roadmap and Traceability Package

A gated, evidence-linked roadmap for making resource governance a deterministic platform capability in the Autonomous Engineering Platform (AEP), extending the V1 safety foundation with V2 execution intelligence.

**Status:** Stage C judge adjudication complete. The clean `re0` rewrite applies rulings `J-01`..`J-05`. `S0` is the **only unblocked stage**; `S1`–`S6` are `BLOCKED-ON-RULING`. Nothing in this package enables enforcement.

**Read this first:** [Executive summary](roadmap/AEP_Resource_Governor_V2_Roadmap.md#1-executive-summary) → [Open rulings](roadmap/AEP_Resource_Governor_V2_Roadmap.md#5-open-rulings-and-decision-briefs) → [Stage S0 plan](roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md) → [Interactive roadmap](roadmap/AEP_Resource_Governor_V2_Roadmap.html).

---

## What this package answers

| Question | Answer |
| --- | --- |
| What is being proposed? | A deterministic resource governor with admission, atomic leases, containment, retention, benchmark lab and execution intelligence |
| What already exists? | Four verified capabilities: the cargo-safe v3.2 seed corpus, ADR governance, Go process containment primitives and execution receipts. Host discovery and storage inventory remain `DEFINED`: the repository exposes host `info`, daemon status and point-in-time storage probes, but no process enumeration or storage-inventory capability; the `S0` probes are new work |
| What is blocked? | `S1` on `R-01`; `S2` on `R-01`/`R-02`/`R-03`; `S3` on `R-01`/`R-02`; `S4` on `R-01`/`R-03`; `S5` on `R-01`/`R-05`/`R-06`; `S6` on `R-04`/`R-05`/`R-06` |
| What can start now? | Only `S0`: neutral schemas, read-only probes, ADR, defect spec, seed corpus, symmetric `R-01` spike, honest `R-03` probe, backpressure and gate evidence |
| How many source requirements are covered? | 143 of 143 canonical identifiers, zero missing, zero invented |
| What was rejected? | Six candidates, including warm-build-as-speedup, early v3.2 default, P3/P4 tools, NeuroStrata on the admission path, the wrong verifier and duplicate process containment |

---

## Package map

### Traceability matrix (machine-readable product)

| Artefact | Purpose |
| --- | --- |
| [`matrix/roadmap-matrix.json`](matrix/roadmap-matrix.json) | Canonical matrix: rulings, stages, capabilities, features, modules, use cases, acceptance criteria, functions, gates, killed candidates, source catalog |
| [`matrix/roadmap-matrix.csv`](matrix/roadmap-matrix.csv) | Full-field CSV rendering: 235 rows, 36 columns, row and column parity checked by `L-09` |
| [`matrix/lint_roadmap.py`](matrix/lint_roadmap.py) | Independent structural, lifecycle and hygiene linter with 16 mutation self-tests |
| [`matrix/lint-report.json`](matrix/lint-report.json) | Latest lint result; `verdict: PASS`, zero banned-token hits |

### Roadmap and plan (human-readable renderings)

| Artefact | Purpose |
| --- | --- |
| [`roadmap/AEP_Resource_Governor_V2_Roadmap.md`](roadmap/AEP_Resource_Governor_V2_Roadmap.md) | Authoritative product roadmap: source aliases, discrepancies, capability map, ruling briefs, `S0`–`S6`, Mermaid graph, gates, economics, maintenance, Informative Appendix A |
| [`roadmap/AEP_Resource_Governor_V2_Roadmap.html`](roadmap/AEP_Resource_Governor_V2_Roadmap.html) | Standalone interactive roadmap generated from the matrix: stage timeline, blocked badges, filterable traceability explorer, ruling briefs, 61-test summary |
| [`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md`](roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md) | `writing-plans`-compliant plan for `S0`, with Task 0–15 mapped one-to-one to `FN-01`–`FN-16` |

### Working papers

| Artefact | Owner | Purpose |
| --- | --- | --- |
| [`working-papers/00-stage0-scope-and-budget.md`](working-papers/00-stage0-scope-and-budget.md) | Stage A1 | Run scope, panel, budget and round-gated mode |
| [`working-papers/01-source-aliases-and-probes.md`](working-papers/01-source-aliases-and-probes.md) | Stage A1 | Canonical alias registry and 15 environment probes, fully redacted |
| [`working-papers/02-repo-discrepancy-audit.md`](working-papers/02-repo-discrepancy-audit.md) | Stage A1 | Repository discrepancy audit, exact severities, performance citations and TZ asymmetry |
| [`working-papers/03-decision-briefs.md`](working-papers/03-decision-briefs.md) | Stage A1 | Ruling briefs `R-01`–`R-06` with a machine-checked canonical block |
| [`working-papers/04-disagreement-and-killed-log.md`](working-papers/04-disagreement-and-killed-log.md) | Stage C | Structural re-cuts, disagreements, killed candidates and amendment protocol |
| [`working-papers/05-wringer-panel-report.md`](working-papers/05-wringer-panel-report.md) | Stage C | Adversarial panel report: B1/B2/B3 verdicts, findings, `J-01`..`J-05`, exact changes |

### Decisions

| Artefact | Owner | Purpose |
| --- | --- | --- |
| [`adrs/ADR-0001-resource-governor-v2-architecture-draft.md`](adrs/ADR-0001-resource-governor-v2-architecture-draft.md) | Stage A1, re-cut in Stage C | Architecture decision record placed at `docs/decisions/ADR-0001-resource-governor-v2-architecture.md` in AEP; all six required headings |

---

## How to read the matrix

Every row carries `id`, `row_type`, `stage`, `title`, `links`, `evidence` and `depends_on_ruling`.

| Prefix | Meaning | Depth rule |
| --- | --- | --- |
| `R-nn` | Ruling / decision brief | Cross-stage |
| `S0`–`S6` | Delivery stage | Seven stages, dependency ordered |
| `C-nn` | Capability | Status is `VERIFIED`, `DEFINED` or `UNVERIFIED` |
| `F-nn` | Feature | Links only to stage-compatible `VERIFIED` or `DEFINED` capabilities |
| `MOD-nn` | Module interface | `S1` only |
| `UC-nn` | Use case | `S0` only |
| `AC-nn` | Acceptance criterion | `S0` only; carries check, failure witness, eval level and safety flag |
| `FN-nn` | Function/task | `S0` only; carries `target_path` and `produces_artifacts` |
| `G-nn` | Exit gate | `S0` only (`G-01`) |
| `KILLED-nn` | Considered and killed | Negative space; reopen conditions recorded |

**Depth grading:** `S0` is fully mapped (`C → F → UC → AC → FN` plus `G-01`). `S1` is `C`/`F`/`MOD` only. `S2`–`S6` are `C`/`F` only. A task list for a later stage is a finding, not thoroughness.

**Safety floor:** any AC with `safety_bearing: true` must be `L2` or `L3`. All 17 ACs are `L2`. The linter rejects anything lower.

---

## Verification

Run the linter from the package root:

```bash
python3 matrix/lint_roadmap.py --report matrix/lint-report.json
python3 matrix/lint_roadmap.py --self-test
```

Expected: `roadmap lint: PASS`, exit code `0`; and `self-test: 16/16 mutations rejected`, exit code `0`.

Current result:

| Check | Result |
| --- | --- |
| Source-ID copy-check | 143/143 present, 0 missing, 0 invented |
| Capability statuses | 73 `DEFINED`, 4 `VERIFIED`, 4 `UNVERIFIED` (81 total) |
| Features linked to `UNVERIFIED` capabilities | 0 |
| Blocked stages with `UC`/`AC`/`FN`/`G` | 0 |
| Depth counts | `S0` 19 C / 15 F / 15 UC / 17 AC / 16 FN / 1 G; `S1` 8 C / 10 F / 8 MOD; `S2`–`S6` feature-level |
| Safety-bearing ACs below `L2` | 0 |
| Killed candidates | 6 |
| Banned-token hits | 0 across 100% of package files |
| Matrix rows | 235 |
| CSV parity | 235 rows, 36 columns, field-for-field |
| Self-test | 16/16 deliberate mutations rejected |

The structural linter is necessary but not sufficient. Before any gate is ruled, a non-author must re-open the cited evidence and confirm that each capability and safety-bearing row says what it claims (semantic verification).

---

## Stage summary

| Stage | Status | Scope | Exit |
| --- | --- | --- | --- |
| `S0` Discovery, neutral schemas and probes | `UNBLOCKED` | `ARG-001..006`, `RG-01..04`, `RG-07`, `RG-08`, `RG-10`, `AEX-101`, `AEX-201`; eight-defect remediation spec; seed corpus; baseline verifier; `R-01` spike; `R-03` probe; backpressure; gate evidence | `G-01` |
| `S1` Dry-run admission, lease, classifier and CLI | `BLOCKED-ON-RULING` (`R-01`) | `RG-05`, `RG-06`, `RG-08` runner, `RG-09`, `F-21`; `MOD-01..MOD-08`; zero `UC`/`AC`/`FN`; no stage-two gate | Not drafted |
| `S2` Enforcement and defect-lesson controls | `BLOCKED-ON-RULING` (`R-01`, `R-02`, `R-03`) | `ARG-101..110`; eight defect lessons; `F-27`/`C-28` `R-02`-gated `v3.2.1` re-run | Not drafted |
| `S3` Adapters, advisor and benchmark lab | `BLOCKED-ON-RULING` (`R-01`, `R-02`) | `ARG-201..210`, `AEX-102..108`, `AEX-202`, `AEX-501..503`, `B01..B10` | Not drafted |
| `S4` Memory and NeuroStrata journal sync | `BLOCKED-ON-RULING` (`R-01`, `R-03`) | `ARG-301..309`, `ARG-701..710`, `C-ns-sync`/`F-ns-sync` | Not drafted |
| `S5` Orchestration and fabric | `BLOCKED-ON-RULING` (`R-01`, `R-05`, `R-06`) | `ARG-401..409`, `ARG-501..510`, `AEX-301..307`, `AEX-401..407`, `B11..B12` | Not drafted |
| `S6` Retention, conformance and release | `BLOCKED-ON-RULING` (`R-04`, `R-05`, `R-06`) | `ARG-601..610`, `AEX-203..205`, `AEX-504..506`, `AEX-601..606`, conformance, pilots, release | Not drafted |

> **Stage-ID note:** `S0`–`S6` are the only stage legend in this package. Working Paper 03 uses the same canonical register; it has no competing "briefing" stages. `S0` is the sole unblocked stage, and `S1` is blocked on `R-01` because a dry-run module boundary is still a language decision.

---

## Source aliases

Cite sources by alias, never by private path or host identifier.

| Alias | Source |
| --- | --- |
| `SRC-V2-PROP` | V2 product proposal, V1 §1–10 and V2 §11–20 |
| `SRC-V2-SPEC` | V2 agent implementation mandate |
| `SRC-AEP-REPO` | AEP repository `origin/develop` at `f76892cb` |
| `SRC-AEP-RUNTIME` | Go `cmd/aep` and `internal/platform/{lock,memory,process}` |
| `SRC-AEP-ORCH` | Python `scripts/orch` dry-run orchestrator |
| `SRC-AEP-OPS` | Verifier of record, boot gate, `ops/bin`, `tools/ghg`, `AGENTS.md`, `ci.yml` |
| `SRC-AEP-SKILLS` | `product-roadmapping`, `writing-plans`, `planning-wringer`, `ralph_loop`, `disk-triage` |
| `SRC-CS-VAL-RPT` | cargo-safe v3.2 validation report: 61 tests, 44 pass, 8 confirmed fail, `BLOCKED` |
| `SRC-CS-FINDINGS` | cargo-safe experimental findings and acceptance criteria |
| `SRC-ENV-MAC` | macOS reference-host probes, point-in-time |

The full registry is in `working-papers/01-source-aliases-and-probes.md`; every path there is a placeholder.

---

## Non-goals and invariants

- This package does not enable enforcement, create leases, delete artifacts, change OS settings, or promote a supervisor.
- `S0` does not choose a control-plane language. `R-01` stays open until the symmetric measured spike is ruled.
- Warm rebuilds are never presented as clean-build speedups. The `230 ms / 14.56%` proposal figures are preliminary historical context, not live evidence.
- NeuroStrata and LLM queries are never on the critical admission path.
- `scripts/mechanical_verify.py` remains the verifier of record.
- v3.1 rollback and existing caches are preserved; the live cache daemon is never signalled.
- No P3/P4 speculative tool enters the initial horizon.
- `S1` is not unblocked and has no stage-two gate.

---

## Ownership and hygiene

- **Stage A1** owns working papers `00`–`03` and `adrs/*`.
- **Stage A2/Stage C** owns `matrix/*`, `working-papers/04-*`, `working-papers/05-*`, `roadmap/*` and this README.
- Every public artefact is cited by `SRC-*` alias. No file in the package contains a real `/Users`-style path, volume path, host name, APFS UUID or live PID.
- The linter scans **every file** in the package for banned tokens and reports zero hits.
- The baseline verifier resolves `Path.home() / ".local" / "bin" / "cargo-safe-v3.2"` or `CARGO_SAFE_V32_PATH`, and never hardcodes a user path.

---

## Amendment and freshness

The matrix is versioned (`2026-11-27.3`). Amendments are new versions with row-level changelog entries; no silent edits. If a stage starts more than roughly 90 days after the version that mapped it, or after an intervening stage lands, re-verify its capability evidence and environment probes before elaborating it. Killed candidates stay killed until their stated reopen condition is met and the human owner rules.

Gate rulings belong to the human owner. The panel recommends; it does not grade its own output.
