# Working Paper 05 — Wringer Panel Report and Stage C Adjudication

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 05 of 06 (Stage C)
**Prepared:** 2026-11-27
**Status:** COMPLETE — all P1/P2 findings adjudicated; `J-01`..`J-05` applied
**Normative skills:** `SRC-AEP-SKILLS` → `planning-wringer`, `product-roadmapping`
**Hygiene:** public-safe. No host identifier appears in this paper.

---

## 1. Panel verdicts

| Seat | Role | Verdict | P1 | P2 | P3 |
| --- | --- | --- | --- | --- | --- |
| B1 | Feasibility Analyst | `FEASIBLE-WITH-CHANGES` | 6 | 15 | 10 |
| B2 | Risk Assessor | `HOLD` | 7 | 7 | — |
| B3 | Devil's Advocate | `KILL` | 13 | 40 | 19 |

**Adjudication:** the roadmap is **not killed**. The panel was right that the
previous package mixed an unblocked `S1` into a language decision, shipped a
`governor/` runtime that AEP does not have, used `pytest` outside AEP CI
discovery, and named gate artifacts with no producers. The Stage C rewrite fixes
those defects rather than arguing with them. `S0` survives as a genuinely
unblocked, language-neutral, read-only slice.

---

## 2. B1 — Feasibility Analyst

**Verdict:** `FEASIBLE-WITH-CHANGES`.

### 2.1 P1 findings

| Id | Finding | Disposition |
| --- | --- | --- |
| `F-P1-01` | `S0` was too broad and bundled ADR, probes, seed corpus, backpressure and gate evidence without a single execution root | Split into 16 one-to-one tasks under one isolated worktree; `S0` remains broad in scope but each artifact has one producer |
| `F-P1-02` | A Python package layout was encoded before `R-01` | Removed `governor/`; all code lives in existing `scripts/rg_s0` and `scripts/orch`; no runtime choice is recorded |
| `F-P1-03` | `S1` was `UNBLOCKED` despite depending on the control-plane language | Re-cut: `S1` is `BLOCKED-ON-RULING: ["R-01"]`, module depth only, no `G-02` |
| `F-P1-04` | `G-01` named artifacts with no producing task | Added `FN-12` gate bundle and `produces_artifacts` on every `FN`; linter enforces one producer per artifact |
| `F-P1-05` | Baseline integrity relied on a raw home path | Resolves `Path.home()` or `CARGO_SAFE_V32_PATH`; no literal user path anywhere |
| `F-P1-06` | `R-03` could appear "closed" on a macOS `UNKNOWN` | `probe_linux.py` writes `UNKNOWN` plus `requires_linux_vm_execution: true`; the gate text states it cannot close `R-03` |

### 2.2 P2 findings

| Id | Finding | Disposition |
| --- | --- | --- |
| `F-P2-01` | Seed corpus split between `S0` and `S1` was ambiguous | `S0` exports the corpus and verifies the baseline; `S1` builds the dry-run runner after `R-01` |
| `F-P2-02` | `max_attempts` escalation was unreachable | `defer_decision` now takes explicit `attempt`; four calls yield `DEFER, DEFER, DEFER, ESCALATE` |
| `F-P2-03` | Schemas had no concrete required fields | All five schemas specify fields, `additionalProperties: false` and `policy_version` |
| `F-P2-04` | Classifier could mark scratch targets disposable without live state | Two-stage schema requires `git_dirty`, `active_lease`, `live_pid_descendants`, `volume_identity` |
| `F-P2-05` | ADR was not placed at the real AEP decision path | Target is `docs/decisions/ADR-0001-resource-governor-v2-architecture.md` |
| `F-P2-06` | Defect spec lived under generated `reports/` | Moved to `docs/resource-governor/v32-defect-remediation.md` |
| `F-P2-07` | New tests would not be discovered by AEP CI | Tests live directly in `scripts/tests/`; `ci.yml:65` discovers them |
| `F-P2-08` | `AEX-201` and `AEX-202` were mixed in `S0` | `AEX-201` is `S0`; `AEX-202` is `S3` |
| `F-P2-09` | `F-11` linked a later-stage capability | `F-11` links only `S0` `C-14`; linter enforces stage order |
| `F-P2-10` | `workload_manifest` had no explicit capability/feature rows | Added `C-09`/`F-09` in `S0` and `C-24`/`F-22` in `S1` |
| `F-P2-11` | Gate evidence paths carried parenthetical notes | All 15 paths are flat; linter rejects parentheses |
| `F-P2-12` | `R-01` spike was not symmetric or was stubbed | Measures both Go and Python paths, five samples each, `decision: null` |
| `F-P2-13` | `R-02` was absent from `S2` | Added `R-02` to `S2` and the `F-27`/`C-28` re-run feature |
| `F-P2-14` | NeuroStrata journal sync had no named capability | Added `C-ns-sync`/`F-ns-sync` in `S4` and the §6.7 heading |
| `F-P2-15` | `F-74` dashboard linked no real dashboard capability | `F-74` links `C-76` Dashboard |

---

## 3. B2 — Risk Assessor

**Verdict:** `HOLD`.

### 3.1 P1 findings

| Id | Finding | Disposition |
| --- | --- | --- |
| `RK-01` | Stage status and ruling lifecycle could disagree | `L-03` checks status, deps and `blocks_stages` bidirectionally |
| `RK-02` | Blocked `C`/`F`/`MOD` rows did not propagate ruling dependencies | `L-02` requires exact stage deps on every such row |
| `RK-03` | A gate could link a blocked stage | `L-07` rejects blocked stage links |
| `RK-04` | AC checks could be prose, not runnable | `L-05` requires length, a runner token and no placeholder |
| `RK-05` | Safety-bearing ACs could sit below `L2` | `L-06` enforces the floor; all 17 ACs are `L2` |
| `RK-06` | Baseline integrity could fail open | `AC-12` requires the real audited hash plus a wrong-hash negative and v3.1 presence |
| `RK-07` | `R-03` probe could report `SUPPORTED` without evidence | `AC-11` requires `UNKNOWN` on non-Linux and rejects a mutated `SUPPORTED` |

### 3.2 P2 findings

| Id | Finding | Disposition |
| --- | --- | --- |
| `RK-08` | CSV exported only ids, not fields | `L-09` compares every row and every column field-for-field |
| `RK-09` | Catalog count and `matrix_version` were not enforced | `L-08` checks `count == 143`, family equality and version presence |
| `RK-10` | WP03 rulings could drift from the matrix | `L-12` compares the canonical block byte-for-byte after parsing |
| `RK-11` | Depth counts were prose-only | `L-10` hard-codes exact per-stage counts |
| `RK-12` | Killed count was a minimum, not exact | `L-11` requires exactly six |
| `RK-13` | Host identifiers existed in WP01 and the ADR | All files redacted; `L-01` scans 100% of files with no exclusions |
| `RK-14` | Duplicate capability rows and a late-stage `F-11` link | Removed duplicates; `C-07..C-10` are distinct; `F-11` is `S0` only |

### 3.3 Linter holes `L-01`..`L-12`

| Hole | Was | Now |
| --- | --- | --- |
| `L-01` | Hygiene scan excluded Working Paper 01 | Scans every file; patterns for UUID, live PID, `.local` hostnames, short-home, absolute home and volume paths, and Homebrew |
| `L-02` | No `depends_on_ruling` propagation | Enforced on all blocked-stage `C`/`F`/`MOD` rows |
| `L-03` | No stage-to-ruling lifecycle | Enforced bidirectionally |
| `L-04` | No `F → C` stage compatibility | Feature may link only same-or-earlier stage capabilities |
| `L-05` | AC check could be trivial | Requires a concrete runner token and minimum length |
| `L-06` | Witness could be tautological; no L2 floor | Tautology markers, observable markers and L2/L3 floor |
| `L-07` | Gate artifacts had no producers | Every artifact must appear on an `FN` `produces_artifacts`; no blocked links; no parentheses |
| `L-08` | Count and version unchecked | `source_catalog.count == 143`, families exact, `matrix_version` non-empty |
| `L-09` | CSV ids only | Full row and column parity |
| `L-10` | No exact depth counts | Exact counts per stage per row type |
| `L-11` | Killed count was `>= 3` | Exact six |
| `L-12` | No WP03 parity or legend check | Canonical block equality; no competing stage legend |

---

## 4. B3 — Devil's Advocate

**Verdict:** `KILL` on the previous package. The Stage C rewrite does not defend
the previous package; it replaces it.

### 4.1 P1 findings

| Id | Finding | Disposition |
| --- | --- | --- |
| `P1-1` | Invented a `governor/` runtime that AEP does not have | Removed; only `scripts/rg_s0` and `scripts/orch` |
| `P1-2` | Called `S1` unblocked while it chose a language | `S1` is blocked on `R-01`, module depth only |
| `P1-3` | Used `pytest` and bare `python`, outside AEP CI | `python3 -m unittest` only; tests in `scripts/tests/` |
| `P1-4` | `G-01` had missing producers | Every artifact has one `FN` producer; `FN-12` aggregates |
| `P1-5` | `R-01` neutrality was violated by a Python-first layout | Symmetric spike, `decision: null`, no runtime package |
| `P1-6` | `R-03` `UNKNOWN` was treated as closure | Explicit "cannot close `R-03`" text in the ADR, roadmap and gate |
| `P1-7` | Backpressure `max_attempts` was unreachable | Explicit attempt state and a four-call test |
| `P1-8` | Baseline check used a fake or raw path | Real audited hash, `Path.home()`, env override, negative test |
| `P1-9` | Classifier could mark scratch disposable without live state | Two-stage live-state attestation is mandatory |
| `P1-10` | ADR and defect spec were in `reports/` | Real docs paths; `reports/` is generated only |
| `P1-11` | 230 ms / 14.56% was cited as live | Labelled preliminary historical proposal context everywhere |
| `P1-12` | `REG-ENV-002` severity drifted across papers | Fixed to `major` exactly as the report records |
| `P1-13` | TZ asymmetry was flattened into one claim | Documented deployed versus repository reversal explicitly |

### 4.2 P2 findings

| Id | Finding | Disposition |
| --- | --- | --- |
| `P2-01` | ADR invariant count overstated | Seven invariants, stated as seven |
| `P2-02` | "Five ADR invariants" contradicted the list | Corrected to seven |
| `P2-03` | Probe count was inconsistent (`P-01..P-14` versus 15) | `P-01..P-15` everywhere |
| `P2-04` | README said 310 rows | 235 rows |
| `P2-05` | README said 146 capabilities | 81 capabilities |
| `P2-06` | README said 20 acceptance criteria | 17 |
| `P2-07` | README said 12/8 features for `S0`/`S1` | 15/10 |
| `P2-08` | Verified list cited non-existent `C-136` | Lists `C-10`, `C-17`, `C-29`, `C-34`; `C-01`/`C-02` moved to `DEFINED` in the post-review closure |
| `P2-09` | "38 PRs ahead" understated the gap | 75 commits / 73 PR subjects |
| `P2-10` | `F-27` was duplicated or misplaced | `F-27` is the `S2` `R-02`-gated re-run |
| `P2-11` | `C-28` had the wrong stage | `C-28` is `S2` |
| `P2-12` | `AEX-202` appeared in `S0` | Moved to `S3` |
| `P2-13` | `KILLED-03` citation was imprecise | Cites §13 tier names and §18 out-of-scope rule |
| `P2-14` | `D-09` was deferred instead of resolved | Deleted the competing legend; linter enforces one legend |
| `P2-15` | `D-02` was inaccurate about the spike | States symmetric measurement and `decision: null` |
| `P2-16` | `AEX-201`/`AEX-101` stage placement was unclear | `AEX-101` and `AEX-201` in `S0`; `AEX-202` in `S3` |
| `P2-17` | `S2` lacked the eight defect lessons | `F-32`..`F-37` encode them |
| `P2-18` | `S6` release contract was an active gate | Moved to Informative Appendix A |
| `P2-19` | `F-74` dashboard was unlinked | Links `C-76` |
| `P2-20` | `S4` had no NeuroStrata heading | Added §6.7 and `C-ns-sync`/`F-ns-sync` |
| `P2-21` | `S5` scope omitted cache fabric | Includes `AEX-401..407` |
| `P2-22` | `S3` scope omitted `AEX-202` | Included |
| `P2-23` | `G-01` listed too few artifacts | 15 flat artifacts |
| `P2-24` | `G-01` used a `governor/reports` path | Flat `reports/` paths |
| `P2-25` | No gate bundle artifact | `reports/s0-gate-bundle.json` |
| `P2-26` | Offline test covered only telemetry | Covers probes, schema validation and backpressure |
| `P2-27` | Unknown identity could admit | `identity_decision(None)` returns `DENY` |
| `P2-28` | `additionalProperties: false` was absent | Present on all five schemas |
| `P2-29` | `policy_version` was optional | Required in every schema and example |
| `P2-30` | Unknown safety-critical manifest fields were accepted | Rejected by prefix and by schema |
| `P2-31` | Corpus merged execution modes | Modes kept separate |
| `P2-32` | Corpus omitted confirmed failures | All eight present |
| `P2-33` | `R-01` spike measured one path | Both Go and Python measured |
| `P2-34` | `R-01` spike recorded a decision | `decision: null`; writer refuses a decision |
| `P2-35` | `R-03` probe omitted `cgroup_v2` | Explicit `UNKNOWN` and mutation test |
| `P2-36` | Fourth backpressure call still deferred | Returns `ESCALATE` |
| `P2-37` | No `engine.py` integration note | Documented hook; engine not modified |
| `P2-38` | Catalog provenance was optional | Required on every row |
| `P2-39` | ADR check ran against a fixture | Runs against the real ADR |
| `P2-40` | Defect check ran against a fixture | Runs against the real spec |

### 4.3 P3 themes (19)

The P3 set was stylistic: heading order, table width, badge wording, Mermaid
class names, README link text, margin and emphasis. All are folded into the clean
rewrite; none changes a decision. No P3 is left as a caveat.

---

## 5. Judge rulings applied

### `J-01` — True `R-01` neutrality and exact Stage 6 depth

- `S0` is the only `UNBLOCKED` stage, with full `C → F → UC → AC → FN` and
  `G-01`.
- Removed `governor/cli.py`, `admission.py`, `lease.py`, `classification.py`,
  `pytest`, bare `python` and the `governor/` tree.
- S0 uses `python3 -m unittest`, tests in `scripts/tests/`, and existing
  `scripts/orch` for backpressure.
- `S1` is `BLOCKED-ON-RULING: ["R-01"]`, module depth only, zero `UC`/`AC`/`FN`,
  no `G-02`.
- `S2` has `R-01`, `R-02`, `R-03`, ten ARG features, defect lessons and
  `F-27`/`C-28`.
- `S3`–`S6` are feature-only with the exact scope and rulings in the matrix.
- `RG-08` split: `S0` corpus plus baseline verifier; `S1` runner after `R-01`.
- `RG-10` (`scripts/orch/backpressure.py`) moved to `S0` with explicit attempt
  state and a documented `engine.py` hook.
- Real ADR path, real defect-spec path, five schemas, 16 `G-01` artifacts with
  one producer each.

### `J-02` — One canonical ruling register and complete Law 1 coverage

- WP03's competing stage legend is deleted; `S0`–`S6` are canonical everywhere.
- WP03 contains a canonical JSON block that is byte-identical to
  `matrix/roadmap-matrix.json` `rulings[]`; `L-12` fails on drift.
- `C-07..C-10` are distinct; `F-11` links only `S0`; `FN` evidence carries an
  `SRC-*` alias plus a separate `target_path`; `workload_manifest` has `C`/`F`
  rows in `S0` and `S1`.
- WP04 records D-09 resolution, `AEX-201`/`AEX-202`, `KILLED-03`, the `S0`-only
  unblocked re-cut, and a corrected D-02.

### `J-03` — Real L2 checks and corrected evidence

- Every AC is `safety_bearing: true` and `eval_level: "L2"`.
- Each `L2` check has a concrete negative: write trap, mtime, socket block,
  `Cargo.toml` hash, real audited hash plus wrong-hash witness, `cgroup_v2`
  mutation, catalog provenance, four decision boundaries, `max_attempts`
  escalation, and `check_adr.py` against the real ADR.
- Fixed README counts, WP01 probe count, WP02 `REG-ENV-002` severity (`major`),
  seven-invariant count, performance citations and TZ asymmetry.
- The plan uses `npx --yes markdownlint-cli2@0.24.0`, Task 0 commits, no phantom
  files, and 16 tasks for 16 `FN` ids.

### `J-04` — Zero host identifiers and PII

- Redacted every `/Users`-style path, volume path, Homebrew prefix, host name,
  APFS UUID and live PID from **every** file, including WP01.
- Baseline integrity resolves `Path.home()` or `CARGO_SAFE_V32_PATH`.
- `L-01` scans 100% of files in the package.

### `J-05` — Mutation-proven linter, complete CSV, wringer report, HTML

- `lint_roadmap.py` implements `L-01`..`L-12`, full-file hygiene, exact depth and
  killed counts, CSV parity, gate provenance and WP03 parity.
- `--self-test` runs 16 deliberate mutations and requires every one to fail.
- `roadmap-matrix.csv` exports all 36 fields for all 235 rows.
- WP05 (this paper) records the panel and the changes.
- `AEP_Resource_Governor_V2_Roadmap.html` is generated from the matrix with a
  stage timeline, blocked badges, filterable explorer, ruling briefs and the
  61-test snapshot.

---

## 6. Exact changes applied

| Artefact | Change |
| --- | --- |
| `matrix/roadmap-matrix.json` | Full `re0` rewrite: 6 rulings, 7 stages, 81 capabilities, 78 features, 8 modules, 15 use cases, 17 ACs, 16 functions, 1 gate, 6 killed candidates |
| `matrix/roadmap-matrix.csv` | Regenerated with all 36 fields and 235 rows |
| `matrix/lint_roadmap.py` | Rewritten: `L-01`..`L-12`, exact counts, CSV parity, WP03 parity, 16 mutation self-tests |
| `matrix/lint-report.json` | Regenerated: `PASS`, 34/34 checks, 0 banned tokens |
| `roadmap/AEP_Resource_Governor_V2_Roadmap.md` | Rewritten for the single unblocked `S0`, exact depths, 15 gate artifacts, Informative Appendix A |
| `roadmap/AEP_Resource_Governor_V2_Roadmap.html` | New standalone interactive roadmap |
| `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md` | Rewritten: Task 0–15 one-to-one with `FN-01`–`FN-16`, `python3 -m unittest` only, no `pytest`, no `governor/` |
| `adrs/ADR-0001-resource-governor-v2-architecture-draft.md` | Rewritten with six required headings, verbatim policy table, nine manifest fields, decision/exit taxonomy, seven invariants |
| `working-papers/00-stage0-scope-and-budget.md` | Stage C mode, one unblocked stage, host-identifier ban |
| `working-papers/01-source-aliases-and-probes.md` | Fully redacted; 15 probes; placeholder registry |
| `working-papers/02-repo-discrepancy-audit.md` | Fixed severities, performance citations, TZ asymmetry, seven invariants |
| `working-papers/03-decision-briefs.md` | Competing legend removed; canonical ruling block added |
| `working-papers/04-disagreement-and-killed-log.md` | D-09 resolved; `AEX-201`/`AEX-202`, `KILLED-03`, `S0`-only re-cut, D-02, duplicate rows |
| `working-papers/05-wringer-panel-report.md` | New: this report |
| `README.md` | Corrected counts, verified list, WP02 description, stage table, HTML link |

---

## 7. Verification

| Check | Command | Result |
| --- | --- | --- |
| Structural lint | `python3 matrix/lint_roadmap.py --report matrix/lint-report.json` | `PASS`, 34/34 checks, 235 rows, 0 banned tokens |
| Mutation self-test | `python3 matrix/lint_roadmap.py --self-test` | `16/16 mutations rejected` |
| Source coverage | `SRC-COVERAGE`, `SRC-NO-INVENTED` | 143/143, 0 missing, 0 invented |
| Depth | `L-10` | `S0` full; `S1` module; `S2`–`S6` feature |
| Lifecycle | `L-03` | `S0` unblocked; `S1`–`S6` blocked; `blocks_stages` bidirectional |
| CSV | `L-09` | 235 rows, 36 columns, field-for-field |
| WP03 | `L-12` | 6 rulings identical; one legend |
| Hygiene | `L-01` | 0 hits across every file |

**Non-mutation:** the AEP repository, every `aep-*` worktree, NeuroStrata,
`cargo-safe-v3.2`, `cargo-safe-validation`, the installed `cargo-safe` binaries
and the live sccache process were not modified. The package rewrite wrote only
under `aep-resource-governor-roadmap/`.
