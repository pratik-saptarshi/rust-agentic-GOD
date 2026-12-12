# Working Paper 04 — Disagreement, Re-Cut and Killed-Candidate Log

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 04 of 06 (Stage C judge adjudication)
**Prepared:** 2026-11-27
**Status:** ACCEPTED FOR SYNTHESIS — Stage C re-cut applied
**Normative skills:** `SRC-AEP-SKILLS` → `skills/product-roadmapping/SKILL.md` (Laws 1–7, Stages 2–8); `skills/planning-wringer/SKILL.md`
**Hygiene:** public-safe. Sources are cited by `SRC-*` alias only. No raw private paths or host identifiers appear in this paper.

---

## 1. Why this paper exists

`product-roadmapping` Law 1 forbids a silent re-cut: a roadmap that renames a field, re-cuts a phase or drops a feature while calling the result a "seed" is defective even when it reads better. This paper records every structural decision that changed the shape of the source plan, every disagreement the panel could not dissolve into a single row, and every candidate the run considered and killed.

The machine-readable counterpart is `matrix/roadmap-matrix.json`:

| Log element | Matrix field |
| --- | --- |
| Rulings and their blocked stages | `rulings[]`, `stages[].depends_on_ruling` |
| Considered-and-killed candidates | `killed_candidates[]` (`KILLED-01`..`KILLED-06`) |
| Source-ID copy-check | `source_catalog.families`, `source_catalog.all_source_ids` |
| Stage re-cut | `stages[].scope`, `stages[].scope_source_ids`, `stages[].notes` |
| Verification result | `matrix/lint-report.json` |

**Copy-check result:** 143 of 143 canonical source identifiers are mapped on capability or feature rows. Zero missing, zero invented. The linter re-declares the canonical set independently of the matrix, so the check is not self-referential.

---

## 2. Normative sources and the paraphrase boundary

| Alias | What it is normative for | What it is not |
| --- | --- | --- |
| `SRC-V2-PROP` | V1 intent, ARG/RG ranges, policy defaults, V2 AEX ranges, B01–B12 scenarios, advisory economics | Current-state fact; the proposal states no AEP repository audit or new benchmarks were performed |
| `SRC-V2-SPEC` | Mandatory constraints, required outputs, agent execution contract, nine-field workload manifest | A commitment to all later features |
| `SRC-AEP-REPO` | Landed repository structure at `origin/develop` `f76892cb` | A governor implementation |
| `SRC-AEP-RUNTIME` | Go locking, memory and process-group primitives, `cmd/aep` | A resource policy engine |
| `SRC-AEP-ORCH` | Stage-1 dry-run orchestrator | A Ralph scheduler with leases |
| `SRC-AEP-OPS` | Verifier of record, boot gate, operations kit, AGENTS.md conventions, CI discovery | A resource governor |
| `SRC-AEP-SKILLS` | Roadmap and plan structure | Product requirements |
| `SRC-CS-VAL-RPT` | Current validation facts: 44 pass, 8 confirmed fail, verdict `BLOCKED` | A performance forecast |
| `SRC-CS-FINDINGS` | Experiment history and defect root causes | Clean-build speedup proof |
| `SRC-ENV-MAC` | Point-in-time reference-host probes | A promise of future tool presence |

**Rule applied:** the source's own identifier and range are copied into `source_catalog` and into `source_ids`; the roadmap never substitutes a new identifier for a source identifier. Where the source gives a group of N items for N identifiers, the items are mapped in source order. Where the source gives fewer items than identifiers, the split is recorded in §3.2 rather than hidden.

---

## 3. Structural re-cut — from V1 windows, V2 AEX and v3.2 triage to S0–S6

### 3.1 Re-cut table

| Source shape | Source window or section | New stage | Why the cut is legal |
| --- | --- | --- | --- |
| V1 discovery `ARG-001..006`, `RG-01..04`, `RG-07`, `RG-08`, `RG-10` | `SRC-V2-PROP` §3 W1, §10 | **S0** | Discovery, schemas, corpus export and backpressure are language-neutral and do not assume `R-01` or `R-03` |
| v3.2 defect triage (8 confirmed failures) | `SRC-CS-VAL-RPT` | **S0** specification, `S2` closure | S0 specifies remediation without enforcing; S2 closes the defects inside the governor |
| V1 safety foundation `ARG-101..110` | `SRC-V2-PROP` §3 W2–6 | **S2** | Enforcement depends on `R-01`, `R-02` and `R-03`; kept at feature depth only |
| Dry-run contracts `RG-05`, `RG-06`, `RG-09` | `SRC-V2-PROP` §9, §10 | **S1** | Even a dry-run CLI chooses a language and a module boundary; `R-01` blocks it |
| V1 workload adapters `ARG-201..210` | `SRC-V2-PROP` §3 W5–8 | **S3** | Adapters depend on the control-plane and supervisor rulings |
| V2 advisor `AEX-101` | `SRC-V2-PROP` §12 | **S0** | Read-only baseline; no enforcement and no compiler switch |
| V2 capability catalog `AEX-201` | `SRC-V2-PROP` §13 | **S0** | A read-only catalog is discovery evidence |
| V2 catalog versioning and provenance review `AEX-202` | `SRC-V2-PROP` §13 | **S3** | Versioned promotion follows verified measurement |
| V2 advisor `AEX-102..108`, `AEX-501..503`, `B01..B10` | `SRC-V2-PROP` §12, §16 | **S3** | Measurement and adoption follow verified containment |
| V1 memory `ARG-301..309` | `SRC-V2-PROP` §3 W6–9, §6 | **S4** | Pressure enforcement depends on `R-01` and `R-03` |
| V1 agentic memory `ARG-701..710` | `SRC-V2-PROP` §6 | **S4** | Same enforcement dependency; NeuroStrata stays off the admission path |
| V1 orchestration `ARG-401..409` | `SRC-V2-PROP` §4 W8–10 | **S5** | Dispatch depends on leases, concurrency and remote rulings |
| V1 scheduling `ARG-501..510` | `SRC-V2-PROP` §4 W9–12 | **S5** | Concurrency stays at one until `R-05` is ruled |
| V2 worker fabric `AEX-301..307` | `SRC-V2-PROP` §14 | **S5** | Remote workers depend on `R-05` and `R-06` |
| V2 cache fabric `AEX-401..407` | `SRC-V2-PROP` §15 | **S5** | Shared cache trust depends on `R-05` |
| V2 concurrency scenarios `B11..B12` | `SRC-V2-PROP` §16 | **S5** | Measured only after the single-workload path is stable |
| V1 retention `ARG-601..610` | `SRC-V2-PROP` §4 W10–13, §5 | **S6** | Destructive reclamation depends on `R-04` |
| V2 adoption `AEX-203..205` | `SRC-V2-PROP` §13 | **S6** | P2 pilots depend on `R-06` |
| V2 benchmark evidence `AEX-504..506` | `SRC-V2-PROP` §16 | **S6** | Promotion needs the full evidence chain |
| V2 experience `AEX-601..606` | `SRC-V2-PROP` §19 | **S6** | CLI and cost reporting follow the evidence |
| V1 portability W11–15 | `SRC-V2-PROP` §4 | **S6** | Conformance is a release-scope decision (`R-06`) |
| V1 release W14–16 | `SRC-V2-PROP` §4 | **S6** | Runbooks, rollback, dashboard and release review |

### 3.2 Source ranges with more identifiers than named items

Three ranges required an explicit split. Each split is recorded here because the source prose names fewer items than the identifier count; none is a silent drop.

| Range | Source prose | Split applied |
| --- | --- | --- |
| `ARG-001..006` (6 ids, 5 named items) | Host and process discovery, storage inventory, capabilities, policy schema, baseline telemetry | `ARG-001` host discovery; `ARG-002` process discovery; `ARG-003` storage inventory; `ARG-004` capabilities; `ARG-005` policy schema; `ARG-006` baseline telemetry |
| `ARG-501..510` (10 ids, 9 named items) | CPU tokens, memory and disk reservations, I/O coordination, priorities, fairness, affinity, job allocation, inference awareness, cancellation | `ARG-502` memory reservations; `ARG-503` disk reservations; the remaining eight map one-to-one in order |
| `AEX-101..108` (8 ids, 7 named actions) | Ingest Cargo timings, hyperfine, dependency graph and resource telemetry; classify critical path; recommend one reversible intervention; benchmark and record an ADR | `AEX-102` Cargo timings; `AEX-103` hyperfine and dependency graph; `AEX-104` resource telemetry; `AEX-105` classification; `AEX-106` recommendation; `AEX-107` benchmark; `AEX-108` ADR and confidence reporting |

### 3.3 Depth grading after the re-cut

| Stage | Horizon | Depth | Why |
| --- | --- | --- | --- |
| `S0` | Next stage | Full `C → F → UC → AC → FN` plus `G-01` | Discovery, schemas and probes are the only executable slice that does not pre-judge a ruling |
| `S1` | Stage after next | `C`, `F` and `MOD` only | The module interfaces are stable enough to name; task detail would encode `R-01` |
| `S2` | Later | `C` and `F` only | Enforcement and `R-02` re-run are feature-level until the rulings land |
| `S3`–`S6` | Later | `C` and `F` only | Mapping is deferred until each stage becomes "next" and landed code is ground truth |

The linter enforces exact counts: `S0` has 19 C, 15 F, 15 UC, 17 AC, 16 FN and 1 G; `S1` has 8 C, 10 F and 8 MOD; `S2`–`S6` have features only.

---

## 4. Stage C re-cuts and their reasons

### D-01 — The source phase names are not the delivery stages

**Disagreement:** the V1 document names W1, W2–6, W5–8, W6–9, W8–10, W9–12, W10–13, W11–15 and W14–16; the V2 document names a second overlapping set. Copying those windows literally would produce a matrix whose stages overlap in time and whose blocked work is indistinguishable from unblocked work.

**Ruling:** the windows are preserved as *scope provenance* in `stages[].scope` and `source_ids`, while delivery is re-cut into dependency-ordered stages `S0`–`S6`. The re-cut is logged in §3.1, not attributed to the source.

### D-02 — Python first versus Go runtime reuse (kept accurate)

**Disagreement:** `SRC-V2-PROP` §10 says "Use Python initially if compatible with repository conventions; profile before rewriting in Rust." `SRC-AEP-RUNTIME` already ships Go process-group, lock and memory primitives. A Python-first control plane would duplicate containment semantics; a Go-first control plane would contradict the proposal's suggested starting point.

**Ruling:** this is **`R-01`**, deliberately left open. `S0` runs a **symmetric measured spike** of the Go `cmd/aep` path and the Python `scripts/orch` path. The spike records measurements and `decision: null`. No S0 task records a language decision, and `S1` is blocked on `R-01`, so no dry-run module encodes one either. This is the accurate statement; the spike is evidence, not a decision.

### D-03 — Linux-first versus macOS reference

**Disagreement:** the proposal requests "Linux-first with macOS as the experimental reference platform", but the only live validation evidence is on the macOS reference host. `SRC-AEP-OPS` records no user D-Bus, so user systemd units are staged but inactive.

**Ruling:** this is **`R-03`**. `S0` ships `scripts/rg_s0/probe_linux.py` and records `cgroup_v2: UNKNOWN` plus `requires_linux_vm_execution: true` on a non-Linux host. `G-01` cannot close `R-03` on a macOS-only `UNKNOWN`; Linux VM execution is required. macOS remains observe-only.

### D-04 — Enforcement in Sprint 1 versus dry-run only

**Disagreement:** the V1 sprint table assigns `RG-05` storage admission and `RG-06` execution leases to the first sprint. A literal reading would put enforcement in W1–W2, before the language and Linux rulings.

**Ruling:** `S1` is **`BLOCKED-ON-RULING` (`R-01`)** and carries module interfaces only: `RG-05`, `RG-06`, `RG-09` and the `F-21` dry-run CLI. It contains no UC, AC, FN or gate. Hard enforcement starts in `S2`. This is a logged re-cut (Law 1), not a silent weakening.

### D-05 — cargo-safe v3.2 promotion

**Disagreement:** the proposal treats the supervisor comparison as promising; `SRC-CS-VAL-RPT` returns `verdict: BLOCKED` with eight confirmed failures and 44 passes.

**Ruling:** the validation report outranks the proposal. v3.2 is not a default supervisor. **`R-02`** decides between freeze and a `v3.2.1` candidate. `S2` encodes all eight defect lessons inside the governor and includes `F-27`/`C-28`, the optional `R-02`-gated 61-test re-run. No stage may make v3.2 default while a confirmed failure remains open.

### D-06 — NeuroStrata on the critical path

**Disagreement:** the knowledge plane is valuable for historical estimates, but the proposal also asks for memory-aware execution.

**Ruling:** NeuroStrata is a knowledge plane, never an admission dependency. Enforcement must work with the memory backend offline. This is both a mandatory constraint in `SRC-V2-SPEC` and a killed candidate (`KILLED-04`). `S4` adds the dedicated `C-ns-sync` and `F-ns-sync` local-journal and idempotent-sync capability.

### D-07 — Verifier of record

**Disagreement:** two verifiers exist in AEP. `internal/verifier/runner` is implemented in Go; `scripts/mechanical_verify.py` is the accepted canonical verifier.

**Ruling:** `SRC-AEP-OPS` `docs/decisions/verifier-of-record.md` governs. Gate evidence cites `scripts/mechanical_verify.py`. The Go runner is not promoted (`KILLED-05`).

### D-08 — Warm rebuild as acceleration proof

**Disagreement:** the headline 1.81 s result is attractive, but it is a warm managed rebuild and a preliminary fixed-order comparison with `230 ms / 14.56%`, not a clean-build speedup.

**Ruling:** warm and cold measurements are separate scenarios (`B01`–`B08`). No roadmap row may combine them or multiply them (`KILLED-01`). The `230 ms / 14.56%` figures are labelled **preliminary historical proposal context** everywhere.

### D-09 — Brief-stage legend versus delivery-stage IDs (RESOLVED, not deferred)

**Disagreement (old):** Working Paper 03 §0.1 used `S0`–`S6` as a *briefing sequence* with a scope different from the delivery stages. Two legends with the same labels is a defect, not a style choice.

**Resolution:** the second legend is **deleted**. Working Paper 03 now uses only the canonical delivery stages, with the same dependencies and depth as `matrix/roadmap-matrix.json`. The linter fails if WP03 reintroduces a "Stage legend" or a canonical-block drift (`L-12`). No "briefing stage" citation remains.

### D-10 — Only `S0` is unblocked (re-cut)

**Disagreement (old):** both `S0` and `S1` were `UNBLOCKED`, and `S1` carried a full `C → F → UC → AC → FN` chain plus `G-02`.

**Resolution:** `S1` is a language and module-boundary decision. Keeping it unblocked would let the plan choose Python package layout before `R-01`. It is now `BLOCKED-ON-RULING: ["R-01"]` with module depth only, and **no `G-02` gate is drafted**. `S0` is the sole unblocked stage.

### D-11 — `RG-08` split and `RG-10` moved into `S0`

**Resolution:** `RG-08` is split honestly. `S0` exports the language-neutral seed corpus JSON (`subject_version: cargo-safe-v3.2`, all 61 cases, all 8 `CONFIRMED_FAIL` ids, separated execution modes) and verifies the real baseline hash; `S1` builds the dry-run runner against that corpus **after `R-01`**, folded into `F-21` (dry-run CLI surface and seed-corpus runner). `RG-10` (`scripts/orch/backpressure.py`) moves into `S0` because it extends the existing Python `scripts/orch` subsystem and does not need a language ruling.

### D-12 — `AEX-201` in `S0`, `AEX-202` in `S3` (corrected)

**Resolution:** the old package placed `AEX-201` in `S0` but also drafted an `AEX-202` row in `S0`. The corrected mapping is: `AEX-201` is the read-only capability catalog in `S0`; `AEX-202` is catalog versioning and provenance review in `S3`. No `AEX-202` row appears in `S0`.

### D-13 — `KILLED-03` citation corrected

**Resolution:** the old citation blended a paraphrase with a section number. `KILLED-03` now cites `SRC-V2-PROP` §13 for the P2/P3/P4 tier names and §18 for the explicit out-of-scope statement, and it quotes the out-of-scope rule rather than asserting it. The candidate is unchanged; only the citation is corrected.

### D-14 — Duplicate capability rows removed

**Resolution:** the old `C-07..C-10` rows repeated `C-02..C-05` scopes. The clean matrix assigns distinct meanings: `C-07` workload identity attestation, `C-08` language-neutral schema set, `C-09` workload manifest contract and `C-10` cargo-safe v3.2 seed corpus. `F-11` links only `S0` capabilities (`C-14`), and `workload_manifest` has explicit capability and feature rows in both `S0` (`C-09`/`F-09`) and `S1` (`C-24`/`F-22`).

### D-15 — Gate evidence has one producer per artifact

**Resolution:** the old `G-01` named artifacts such as `governor/reports/...` with no producing task and with parenthetical notes. The new gate lists 15 flat artifact paths; every path is a `produces_artifacts` entry on an `FN` task, and `FN-12` aggregates them into `reports/s0-gate-bundle.json`. The linter rejects any gate artifact without a producer (`L-07`).

---

## 5. Considered and killed

Every candidate below has all three discovery legs: a named consumer, an evidence pointer, and a kill criterion stated up front. They are retained in the matrix as `killed_candidates` so the roadmap shows its negative space.

### KILLED-01 — Warm-build `10C2` as clean-build speedup proof

- **Candidate:** cite the warm managed rebuild result as evidence of clean-build acceleration.
- **Consumer that would have used it:** the performance narrative and the promotion gate.
- **Evidence:** `SRC-CS-FINDINGS` experiments 9A–10C3A; `SRC-V2-PROP` §1 evidence limitations and §17.
- **Reason killed:** warm no-op and warm rebuilds measure cache and target reuse, not cold compile time. Using them as clean-build proof overstates the product and violates the source's own limitation.
- **Kill criterion:** reject any claim that compares a warm no-op to a cold build, or multiplies speedups across incompatible workloads.
- **Reopen only if:** a pre-registered cold-build experiment with the same commit, lockfile, toolchain, flags, host and cache state produces a measured reduction.

### KILLED-02 — Auto-enabling cargo-safe v3.2 as default supervisor in S0/S1

- **Candidate:** make v3.2 the default supervisor so later stages start from the newest implementation.
- **Consumer:** S2 supervisor and cache containment.
- **Evidence:** `SRC-CS-VAL-RPT` `verdict: BLOCKED`; confirmed failures `REG-ENV-001`, `REG-ENV-002`, `FP-OS-001`, `SIG-OS-004`, `CACHE-OS-003`, `CACHE-SIM-003`, `CACHE-SIM-006`, `PERF-OS-002`.
- **Reason killed:** environment fingerprint and rebuild instability are blocker-class; signal latency, cache provenance, path containment and preflight overhead are major-class. Promotion before remediation would conceal failing tests.
- **Kill criterion:** reject any change that makes v3.2 default while any of the eight confirmed failures remains open.
- **Reopen only if:** all eight pass at L2 or better, the audited subject hash is unchanged and `SRC-CS-VAL-RPT` returns a non-`BLOCKED` verdict.

### KILLED-03 — P3/P4 speculative tools and a `cmd/aep` Rust rewrite in the initial horizon

- **Candidate:** build `Farhand`, `sccache-dist`, `Buckal`, `Buck2`, `drop-point`, `rstash`, `cargo-slicer`, unverified schedulers, or rewrite `cmd/aep` in Rust.
- **Consumer:** none with a validated workload in this horizon.
- **Evidence:** `SRC-V2-PROP` §13 P2/P3/P4 tier names and §18, which states the out-of-scope rule; `SRC-V2-SPEC` mandatory constraints. The citation is corrected to name both sections rather than assert a paraphrase.
- **Reason killed:** no named consumer, no measured benefit and no provenance; the initial horizon needs containment, not a speculative tool portfolio.
- **Kill criterion:** reject any S0–S6 feature that depends on a P3/P4 tool or a full CLI rewrite without a separate ruling and measured business case.
- **Reopen only if:** a scale trigger, a named workload and a reversible pilot with a kill criterion are approved by the owner.

### KILLED-04 — NeuroStrata or LLM queries on the critical admission path, or generic WAL/index GC

- **Candidate:** consult the memory service or an LLM before admitting work; reclaim database, WAL or index files through a generic cleanup command.
- **Consumer:** admission and retention.
- **Evidence:** `SRC-V2-PROP` §6 NeuroStrata integration and mandatory constraints; `SRC-V2-SPEC`.
- **Reason killed:** enforcement must remain deterministic when the memory backend is unavailable; generic GC of durable knowledge risks irreversible loss.
- **Kill criterion:** reject any admission decision that requires NeuroStrata availability, or any cleanup that manipulates WAL or index files outside supported APIs.
- **Reopen only if:** the memory lookup becomes advisory and asynchronous, and the database exposes a supported maintenance API with verified restore.

### KILLED-05 — Promoting `internal/verifier/runner` as canonical

- **Candidate:** cite the Go verifier runner as the verifier of record because it is implemented in the repository.
- **Consumer:** every gate and evidence bundle.
- **Evidence:** `SRC-AEP-OPS` `docs/decisions/verifier-of-record.md` names `scripts/mechanical_verify.py` canonical and the Go runner explicitly non-canonical.
- **Reason killed:** the repository decision is normative; promoting the alternative would create two verification truths.
- **Kill criterion:** reject any gate or workflow that cites the Go runner as the verifier of record.
- **Reopen only if:** a superseding ADR changes the decision and updates the repository.

### KILLED-06 — Re-implementing process containment or keeping unguarded `ps lstart` provenance

- **Candidate:** write a second POSIX process-group or Windows Job Object implementation in the new control plane, or keep locale-dependent `ps -o lstart=` identity.
- **Consumer:** supervisor, watchdog and cache provenance.
- **Evidence:** `SRC-AEP-RUNTIME` `internal/platform/process`; `SRC-CS-VAL-RPT` `CACHE-OS-003` confirmed failure.
- **Reason killed:** AEP already owns cross-platform containment; duplicate implementations diverge on descendant termination. `ps lstart` changes with `TZ` and caused a confirmed false daemon rejection.
- **Kill criterion:** reject any design that duplicates process-group or job-object containment in a second language, or derives identity from unnormalized `ps lstart` output.
- **Reopen only if:** `R-01` selects a non-Go runtime and the probe proves the existing primitive cannot be called across the boundary, with an ADR and a parity test.

---

## 6. What the panel did not resolve

| Item | State | Owner |
| --- | --- | --- |
| Control-plane language and CLI | `R-01` open; S0 spike only, `decision: null` | Human owner |
| v3.2.1 versus freeze | `R-02` open; v3.2 non-default | Human owner |
| Linux cgroup delegation and supervisor model | `R-03` open; S0 probe records `UNKNOWN`; Linux VM required | Human owner |
| Destructive reclamation approval | `R-04` open; dry-run only | Human owner |
| Concurrency and shared-cache trust | `R-05` open; concurrency one | Human owner |
| Remote, Windows/OCI and P2 scope | `R-06` open; experimental only | Human owner |

These are structural dependencies, not prose caveats. Each blocked stage carries them in `depends_on_ruling`, and the linter rejects any `UC`, `AC`, `FN` or `G` row inside a blocked stage.

---

## 7. Amendment protocol

1. **No silent edits.** Every row-level change is a new matrix version with a changelog entry: added, changed or retired, and why.
2. **No re-cut without a log entry.** A phase move, rename or split is appended to §3 or §4 with its source citation.
3. **No gate by narrative.** A gate passes only when its named artifacts exist and are cited (Law 7). The human owner rules; the synthesizer recommends.
4. **Freshness.** If a stage starts more than roughly 90 days after the matrix version that mapped it, or after any intervening stage lands, re-verify its capability evidence and environment probes before elaborating it. Evidence rots.
5. **Killed items stay killed until reopened.** Reopening requires the stated reopen condition, a new evidence pointer and an owner ruling.

---

## 8. Attestation

- Source-ID copy-check: **143/143 present, 0 missing, 0 invented** (`matrix/lint-report.json`, `SRC-COVERAGE` and `SRC-NO-INVENTED`).
- Capability statuses: **73 `DEFINED`, 4 `VERIFIED`, 4 `UNVERIFIED`** (81 total).
- Features building on `UNVERIFIED` capabilities: **0** (`FEAT-LINK`, `L-04`).
- Blocked stages carrying `UC`, `AC`, `FN` or `G`: **0** (`L-10`).
- Depth grading: `S0` full; `S1` `C`/`F`/`MOD`; `S2`–`S6` `C`/`F` only (`L-10`).
- Killed candidates: **6** (`L-11`).
- Matrix rows: **235**.
- Banned-token hits: **0** (`L-01`), scanning every file in the package.
