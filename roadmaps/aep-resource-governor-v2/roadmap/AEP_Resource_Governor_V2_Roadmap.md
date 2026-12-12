# AEP Resource Governor V2 — Integrated Product Roadmap

**Document:** `roadmap/AEP_Resource_Governor_V2_Roadmap.md`
**Matrix version:** `2026-11-27.3`
**Prepared:** 2026-11-27
**Status:** Stage C judge adjudication — `J-01`..`J-05` applied; gates are not yet ruled
**Decision requested:** approve the single unblocked `S0` slice, and rule `R-01`..`R-06` before any later stage
**Normative skills:** `SRC-AEP-SKILLS` → `product-roadmapping`, `writing-plans`
**Companion artefacts:** `matrix/roadmap-matrix.json`, `matrix/roadmap-matrix.csv`, `matrix/lint-report.json`, `roadmap/AEP_Resource_Governor_V2_Roadmap.html`, `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md`, `working-papers/05-wringer-panel-report.md`

This roadmap is a rendering of the machine-readable traceability matrix. Where
prose and matrix disagree, the matrix governs. Every source is cited by alias; no
raw private path or host identifier appears in this document.

---

## 1. Executive summary

The AEP Resource Governor V2 must make resource governance a deterministic
platform capability, independent of agent judgment and model availability. It
prevents host exhaustion, protects durable knowledge and source code, and
maximizes reuse before increasing concurrency.

The evidence base is mixed and must be read honestly:

- **Verified substrate exists.** AEP already ships cross-platform locking,
  bounded process-group supervision, memory probes, a canonical mechanical
  verifier, a dry-run orchestrator, a boot gate, operations tooling and GitHub
  load guards (`SRC-AEP-RUNTIME`, `SRC-AEP-ORCH`, `SRC-AEP-OPS`).
- **The proposed governor does not exist yet.** No `resource doctor`, policy
  engine, atomic lease store, artifact registry or benchmark lab is present in
  the repository.
- **The reference supervisor is blocked.** The authoritative validation run
  records 44 confirmed passes and **8 confirmed failures**, with
  `verdict: BLOCKED` (`SRC-CS-VAL-RPT`).
- **Warm rebuilds are not clean-build speedups.** The headline supervisor timing
  is a warm managed rebuild and a preliminary fixed-order comparison. The
  `230 ms / 14.56%` figures are preliminary historical proposal context, never
  live evidence (`SRC-CS-FINDINGS`, `SRC-V2-PROP` §1 and §17).
- **The measured preflight is over budget.** `PERF-OS-002` records `286.5 ms`
  cached preflight and `339.2 ms` full attributed work against a `150 ms` budget
  (`SRC-CS-VAL-RPT`).
- **Six rulings are load-bearing.** Language and CLI, `v3.2.1` versus freeze,
  Linux delegation, destructive reclamation, concurrency and shared cache, and
  remote/P2 scope block later stages.

Accordingly the roadmap starts with **one unblocked stage** — `S0` — and keeps
every later stage `BLOCKED-ON-RULING` at its graded depth. `S1` is module-level;
`S2`–`S6` are feature-level.

### 1.1 What is approved by this document

Nothing is approved for enforcement. This document recommends the first sprint
as a discovery and safety foundation, not a commitment to all later features. The
human owner rules the gates on named evidence.

---

## 2. Source aliases

| Alias | Canonical identity | Use in this roadmap |
| --- | --- | --- |
| `SRC-V2-PROP` | AEP Resource Governor V2 product proposal, V1 §1–10 and V2 §11–20 | Intent, ARG/RG/AEX ranges, policy defaults, B01–B12 scenarios, economics |
| `SRC-V2-SPEC` | AEP Resource Governor V2 agent implementation mandate | Mandatory constraints, required outputs, nine-field manifest, execution contract |
| `SRC-AEP-REPO` | AEP repository `origin/develop` at `f76892cb` | Current repository structure, read-only |
| `SRC-AEP-RUNTIME` | Go `cmd/aep`, `internal/platform/{lock,memory,process}` | Verified runtime primitives |
| `SRC-AEP-ORCH` | Python Stage-1 dry-run orchestrator `scripts/orch` | Verified orchestration surface and deferral contract |
| `SRC-AEP-OPS` | `AGENTS.md`, `scripts/mechanical_verify.py`, `scripts/boot-gate.sh`, `ops/bin`, `tools/ghg`, `docs/decisions`, `ci.yml` | Verifier of record, operations, conventions, CI discovery |
| `SRC-AEP-SKILLS` | `product-roadmapping`, `writing-plans`, `planning-wringer`, `ralph_loop`, `disk-triage` | Roadmap and plan laws |
| `SRC-CS-VAL-RPT` | cargo-safe v3.2 extended safety validation report | 61 tests, 44 pass, 8 confirmed fail, verdict `BLOCKED` |
| `SRC-CS-FINDINGS` | cargo-safe experimental findings and acceptance criteria | Experiment history, root causes, limitations |
| `SRC-ENV-MAC` | macOS reference-host probes, 2026-11-27 | Point-in-time environment facts only |

**Precedence:** where the proposal and the validation report disagree,
`SRC-CS-VAL-RPT` governs. Where the proposal assumes a capability,
`SRC-AEP-REPO` and `SRC-ENV-MAC` govern.

---

## 3. Repository and evidence discrepancies

The proposal deliberately states that it performed no AEP repository audit and no
new benchmarks (`SRC-V2-PROP` §11). The following discrepancies are therefore
expected, but they change the delivery plan.

| # | Discrepancy | Ground truth | Consequence |
| --- | --- | --- | --- |
| D-1 | Proposal proposes a resource-governor module tree | No such tree exists at `origin/develop` `f76892cb` | `S0` creates only neutral schemas, probes, fixtures and reports; no daemon and no new runtime package |
| D-2 | Proposal proposes `resource doctor / inventory / status / top` | `cmd/aep` exposes `version`, `info`, `boot`, `verify`, `supervisor`, `lock-test` | CLI reconciliation is a later `R-01` decision, not an assumption |
| D-3 | Two verifiers exist | `docs/decisions/verifier-of-record.md` names `scripts/mechanical_verify.py` canonical; `internal/verifier/runner` is non-canonical | Gate evidence cites the Python verifier only |
| D-4 | Proposal suggests Python first | The repository already ships Go containment, lock and memory primitives | `R-01` is open; `S0` measures a symmetric Go/Python spike with `decision: null` |
| D-5 | Proposal requests Linux-first | The only live validation evidence is on the macOS reference host | `R-03` is open; macOS is observe-only and Linux controls remain `UNVERIFIED` |
| D-6 | Proposal expects user systemd supervision | `SRC-AEP-OPS` records no user D-Bus; shipped user units are staged but inactive | Supervisor model must not assume user systemd |
| D-7 | Proposal cites warm rebuild improvement | `SRC-CS-FINDINGS` states warm rebuilds are not clean-build speedups | Cold and warm scenarios are separate (`B01`–`B08`) |
| D-8 | Proposal implies v3.2 progress | `SRC-CS-VAL-RPT` returns `BLOCKED` with 8 confirmed failures | v3.2 is non-default; `S2` encodes the defect lessons and offers an `R-02`-gated `v3.2.1` re-run |
| D-9 | Proposal cites ~212 GiB recovered | That is a historical experiment total, not an AEP production outcome | Economics are labelled illustrative; no realized saving is claimed |
| D-10 | Proposal cites external Blaze/Helix/cargo-accelerate/Buckal speedups | They are supplied claims, not independently reproduced | Listed as unverified; pilots only under `R-06` |

### 3.1 The eight confirmed failures

| Test id | Class | Effect | Remediation direction |
| --- | --- | --- | --- |
| `REG-ENV-001` | blocker | `environment()` injects empty `RUSTC_WORKSPACE_WRAPPER` | Unset the variable instead of assigning an empty string |
| `REG-ENV-002` | major | `environment()` injects empty `RUSTC_WRAPPER` | Remove the variable from the child environment |
| `FP-OS-001` | blocker | Empty wrapper variables change the Cargo fingerprint and rebuild the binary by +16 bytes | Unset, then assert byte identity |
| `SIG-OS-004` | major | SIGTERM delivery stalls 1889.7 ms | Interrupt the wait with a wakeup fd or self-pipe; terminate the group |
| `CACHE-OS-003` | major | `TZ` changes `ps lstart` and rejects a healthy daemon | Normalize time or use an epoch-based start time |
| `CACHE-SIM-003` | major | `lsof` error is read as "no daemon" | Accept return code 1 only with empty stderr; otherwise fail closed |
| `CACHE-SIM-006` | minor | Cache path check is a substring match | Compare resolved paths exactly |
| `PERF-OS-002` | major | Cached preflight 286.5 ms and full attributed 339.2 ms against a 150 ms budget | Remove duplicate volume probes, collapse inspect calls, combine `ps` fields |

`S0` specifies remediation for all eight and exports the seed corpus; `S2` closes
them inside the governor. No stage may weaken a threshold to make a failure
disappear.

### 3.2 Timezone provenance: deployed and repository scripts disagree

`SRC-AEP-OPS` `docs/daemon-lifecycle-contract.md` §6 Gap 2 describes the
**deployed VM scripts**: the watchdog pins `TZ=UTC` and the reaper uses ambient
`TZ`. The **repository** `ops/bin/` at `f76892cb` reverses this:
`watchdog-backup.sh:75` uses ambient `TZ`, while the retired `idle-reaper.sh:41`
pins `TZ=UTC`.

The invariant is not "one script pins UTC". It is that timezone provenance must
be explicit at both write and read, and that deployed and repository scripts are
not the same files. `CACHE-OS-003` is the same failure class in the reference
supervisor.

---

## 4. Capability map summary

The full map is `capabilities[]` in `matrix/roadmap-matrix.json`.

| Status | Count | Meaning |
| --- | --- | --- |
| `VERIFIED` | 4 | Evidence exists and was opened |
| `DEFINED` | 73 | Design-first: the evidence proves the capability does not exist yet, and a named source authorizes it |
| `UNVERIFIED` | 4 | Claimed without evidence; listed only, never used to seed a feature |
| **Total** | **81** | |

### 4.1 Verified capabilities (`VERIFIED`)

| Id | Capability | Evidence |
| --- | --- | --- |
| `C-10` | cargo-safe v3.2 seed corpus | `SRC-CS-VAL-RPT` 61-test inventory; `SRC-CS-FINDINGS` |
| `C-17` | ADR and decision governance | `SRC-AEP-OPS` `docs/decisions/verifier-of-record.md`; `AGENTS.md:7-13` |
| `C-29` | Process containment enforcement | `SRC-AEP-RUNTIME` `internal/platform/process/process_posix.go:28,41-95` |
| `C-34` | Execution receipts and audit | `SRC-AEP-RUNTIME` `internal/verifier/runner/runner.go` (non-canonical primitive) |

`C-01` (host and process discovery) and `C-02` (storage inventory) are
`DEFINED`, not `VERIFIED`: the repository exposes host `info`, daemon status and
point-in-time storage probes, but no process enumeration or storage-inventory
capability. `S0` Task 1 builds `probe_processes()` and `probe_storage.py`.

`C-34` is deliberately narrow: the Go runner is an execution primitive, not the
verifier of record (`SRC-AEP-OPS` `docs/decisions/verifier-of-record.md:17`).

### 4.2 Defined capabilities by stage

| Stage | Ids | Domain | Count |
| --- | --- | --- | --- |
| `S0` | `C-01`–`C-19` | Discovery, inventory, policy, schemas, manifest, seed corpus, probes, backpressure, advisor, catalog, ADR, gate evidence | 19 |
| `S1` | `C-20`–`C-27` | Dry-run admission, lease, two-stage classifier, CLI, manifest, taxonomy, live state | 8 |
| `S2` | `C-28`–`C-36`, `C-77` | Enforcement, defect lessons, receipts, reconciliation, cgroup tier | 10 |
| `S3` | `C-37`–`C-50` | Adapters, advisor, benchmark lab, catalog versioning | 14 |
| `S4` | `C-51`–`C-55`, `C-ns-sync`, `C-78` | Computational and agentic memory, NeuroStrata journal, user systemd | 7 |
| `S5` | `C-56`–`C-66`, `C-79`, `C-80` | Orchestration, scheduling, worker fabric, cache fabric, concurrency | 13 |
| `S6` | `C-67`–`C-76` | Retention, P2 adoption, evidence promotion, CLI, conformance, dashboard, release | 10 |

### 4.3 Unverified claims — listed, never built on

| Id | Claim | Why it is unverified |
| --- | --- | --- |
| `C-77` | Delegated cgroup v2 enforcement | Delegation and controller availability were not observed on a Linux target |
| `C-78` | Linux user D-Bus and user systemd supervision | `SRC-AEP-OPS` records no user D-Bus |
| `C-79` | Rootless OCI runtime | No OCI runtime was validated |
| `C-80` | Remote worker fleet | No remote worker is configured or probed |

The linter enforces that **zero features** link to any `UNVERIFIED` capability
(`FEAT-LINK`, `L-04`).

---

## 5. Open rulings and decision briefs

Each ruling is structural: one or more stages carry it in `depends_on_ruling`,
and a blocked stage receives no acceptance criteria or gate criteria until the
ruling lands. The canonical options, recommendations, cheapest tests and blocked
stages are byte-identical in `matrix/roadmap-matrix.json` `rulings[]` and
`working-papers/03-decision-briefs.md`; the linter fails on drift (`L-12`).

| Id | Question | Recommendation | Cheapest empirical test | Blocks |
| --- | --- | --- | --- | --- |
| `R-01` | Control-plane language, CLI surface and reuse of AEP primitives | Option A (hybrid); Go owns enforcement, Python owns evidence, no Python on the admission path | Symmetric `S0` Go/Python spike in an isolated worktree with `SCCACHE_DISABLE=1` | `S1`, `S2`, `S3`, `S4`, `S5` |
| `R-02` | cargo-safe v3.2.1 remediation versus freeze | Option B, two-day box, fallback to Option A freeze | Re-run 61 tests on a disposable candidate; audited hash unchanged; v3.1 rollback present | `S2`, `S3` |
| `R-03` | Linux capabilities, cgroup delegation and privilege model | Option C (capability tiers), probe first | Linux VM execution of `probe_linux.py`; macOS `UNKNOWN` cannot decide it | `S2`, `S4` |
| `R-04` | Destructive reclamation approval | Option B (ruled `disk-triage` plan) | Disposable fixture: zero mutations in survey, one ruled deletion verified | `S6` |
| `R-05` | Concurrency above one and shared cache trust | Option B (concurrency 2 with isolated namespaces; shared cache later) | B11 two-agent lab with injected cache faults | `S5`, `S6` |
| `R-06` | Remote fleet and P2 toolchains | Option B (one-at-a-time pilots) | One Linux worker plus one pinned adoption evaluation | `S5`, `S6` |

The full briefs, options and kill conditions are in
`matrix/roadmap-matrix.json` `rulings[]` and `working-papers/03-decision-briefs.md`.

---

## 6. The seven-stage roadmap

### 6.1 Stage register

| Stage | Window | Title | Status | Depends on ruling | Depth | Gate |
| --- | --- | --- | --- | --- | --- | --- |
| `S0` | W1 | Discovery, neutral schemas, symmetric probes and gate evidence | `UNBLOCKED` | — | Full `C→F→UC→AC→FN` | `G-01` |
| `S1` | W2 | Dry-run admission, lease, two-stage classifier and CLI surface | `BLOCKED-ON-RULING` | `R-01` | `C`/`F`/`MOD` | Not drafted |
| `S2` | W3–W6 | P0 enforcement, defect-lesson controls and `R-02`-gated re-run | `BLOCKED-ON-RULING` | `R-01`, `R-02`, `R-03` | `C`/`F` | Not drafted |
| `S3` | W5–W8 | Adapters, optimization advisor and benchmark lab | `BLOCKED-ON-RULING` | `R-01`, `R-02` | `C`/`F` | Not drafted |
| `S4` | W6–W9 | Computational memory, agentic memory and NeuroStrata journal sync | `BLOCKED-ON-RULING` | `R-01`, `R-03` | `C`/`F` | Not drafted |
| `S5` | W8–W12 | Orchestration, scheduling, worker and cache fabric | `BLOCKED-ON-RULING` | `R-01`, `R-05`, `R-06` | `C`/`F` | Not drafted |
| `S6` | W10–W16 | Retention, conformance, P2 pilots and release | `BLOCKED-ON-RULING` | `R-04`, `R-05`, `R-06` | `C`/`F` | Not drafted |

> **Single legend:** `S0`–`S6` are the only delivery stages in this package.
> Working Paper 03 uses the same canonical register; the old "briefing" legend is
> deleted. `S1` is blocked because a dry-run module boundary is still a language
> decision.

### 6.2 Dependency graph

```mermaid
graph TD
    R01["R-01 Runtime and CLI"]:::ruling
    R02["R-02 v3.2.1 vs freeze"]:::ruling
    R03["R-03 Linux delegation"]:::ruling
    R04["R-04 Reclamation"]:::ruling
    R05["R-05 Concurrency and cache"]:::ruling
    R06["R-06 Platform and P2 scope"]:::ruling

    S0["S0 Discovery and neutral evidence<br/>UNBLOCKED"]:::unblocked
    S1["S1 Dry-run contracts<br/>BLOCKED on R-01"]:::blocked
    S2["S2 Enforcement<br/>BLOCKED"]:::blocked
    S3["S3 Adapters and benchmark lab<br/>BLOCKED"]:::blocked
    S4["S4 Memory and journal sync<br/>BLOCKED"]:::blocked
    S5["S5 Orchestration and fabric<br/>BLOCKED"]:::blocked
    S6["S6 Retention and release<br/>BLOCKED"]:::blocked

    S0 --> S1
    S1 --> S2
    S2 --> S3
    S2 --> S4
    S3 --> S5
    S4 --> S6
    S5 --> S6

    R01 --> S1
    R01 --> S2
    R02 --> S2
    R03 --> S2
    R01 --> S3
    R02 --> S3
    R01 --> S4
    R03 --> S4
    R01 --> S5
    R05 --> S5
    R06 --> S5
    R04 --> S6
    R05 --> S6
    R06 --> S6

    classDef ruling fill:#fff4d6,stroke:#b7791f,color:#3d2b00
    classDef unblocked fill:#e6ffed,stroke:#2f855a,color:#10351f
    classDef blocked fill:#ffe8e8,stroke:#c53032,color:#4a0f0f
```

### 6.3 `S0` — Discovery, neutral schemas, symmetric probes and gate evidence

**Status:** `UNBLOCKED`. **Window:** W1. **Gate:** `G-01`.

**Scope:** `ARG-001..006`, `RG-01..04`, `RG-07`, `RG-08`, `RG-10`, `AEX-101`,
`AEX-201`, the eight defect ids; strict language-neutral schemas, read-only
discovery, ADR, defect spec, seed corpus, baseline verifier, symmetric `R-01`
spike, honest `R-03` probe, `scripts/orch/backpressure.py`, gate evidence.

**What S0 delivers**

1. An isolated AEP git worktree from `origin/develop` (`f76892cb`) on branch
   `feat/resource-governor-s0-foundation`, registered with `lane-coord`, with a
   clean tree for `scripts/mechanical_verify.py` (`F-01`, `FN-01`).
2. Read-only host and process discovery plus storage inventory, with physical,
   logical and free bytes kept distinct (`F-01`, `F-02`, `C-01`, `C-02`).
3. A capability record where an unreadable control stays `UNKNOWN` (`F-03`, `C-03`).
4. Five language-neutral JSON Schemas under `policies/resource-governor/schemas/`:
   `policy.schema.json`, `workload_manifest.schema.json`, `lease.schema.json`,
   `artifact_classification.schema.json`, `telemetry_event.schema.json`. All set
   `additionalProperties: false` and require `policy_version`. The manifest
   requires all nine `SRC-V2-SPEC` fields and rejects unknown safety-critical
   fields (`F-04`, `F-09`, `C-04`, `C-08`, `C-09`).
5. A two-stage classification schema: path class plus required live state
   (`git_dirty`, `active_lease`, `live_pid_descendants`, `volume_identity`).
   `target/agent-scratch` is never disposable without clean-worktree and
   unleased attestation (`F-04`, `C-08`).
6. The language-neutral seed corpus at
   `policies/resource-governor/fixtures/cargo_safe_v32_seed_corpus.json`, tagged
   `subject_version: cargo-safe-v3.2`, exporting all 61 cases, all 8
   `CONFIRMED_FAIL` ids and separated `execution_mode`s (`F-08`, `C-10`).
7. A baseline integrity verifier at `scripts/rg_s0/verify_baseline.py` that
   checks the real audited `cargo-safe-v3.2` SHA-256
   `c94f117c3890c6c85323be3b3500d628452bc729d7ff7336fd2c3d5ca17f709e` and the
   `cargo-safe-v3.1` rollback presence, with `CARGO_SAFE_V32_PATH` and
   `CARGO_SAFE_V31_PATH` overrides for CI fixtures (`F-10`, `C-11`).
8. A symmetric `R-01` spike at `scripts/rg_s0/spike_r01.py` that measures the Go
   `cmd/aep` path and the Python `scripts/orch` path in an isolated fixture with
   `SCCACHE_DISABLE=1` and a disposable target, and writes `decision: null`
   (`F-13`, `C-12`).
9. An honest `R-03` probe at `scripts/rg_s0/probe_linux.py` that writes
   `cgroup_v2: UNKNOWN` and `requires_linux_vm_execution: true` on non-Linux
   hosts. `G-01` cannot close `R-03` on a macOS-only `UNKNOWN` (`F-14`, `C-13`).
10. `scripts/orch/backpressure.py` and `scripts/tests/test_orch_backpressure.py`.
    `defer_decision` carries `attempt: int` and `max_attempts: int = 3`, so the
    four-call sequence `DEFER → DEFER → DEFER → ESCALATE` is reachable and
    tested. The module documents its integration hook with `scripts/orch/engine.py`
    without writing to a tracker (`F-11`, `C-14`).
11. The real `ADR-0001` at
    `docs/decisions/ADR-0001-resource-governor-v2-architecture.md` with
    `Context`, `Decision`, `Alternatives`, `Evidence`, `Rollback` and `Next Gate`,
    the verbatim Mac baseline policy table, the nine manifest fields and the
    unified `ADMIT`/`DEFER`/`DENY`/`ESCALATE` taxonomy (`F-12`, `C-17`).
12. The defect remediation spec at
    `docs/resource-governor/v32-defect-remediation.md` (not in `reports/`, which
    is generated evidence only) (`F-12`, `C-18`).
13. A gate evidence aggregator, `scripts/rg_s0/gate_bundle.py`, producing every
    `G-01` artifact with zero missing producers (`F-12`, `C-19`).

**What S0 explicitly does not do:** select a language, select a Linux privilege
model, enable v3.2, enforce a limit, delete an artifact, create a lease, or claim
a clean-build speedup.

**Gate `G-01` evidence:** `reports/s0-gate-bundle.json`,
`reports/s0-worktree-attestation.json`, `reports/s0-host-probe.json`,
`reports/s0-storage-inventory.json`, `reports/s0-r01-probe.json`,
`reports/s0-r03-probe.json`, `reports/s0-orch-backpressure.log`,
`reports/s0-baseline-integrity.json`, `reports/s0-seed-corpus-check.json`,
`reports/s0-adr-check.json`, `reports/s0-defect-spec-check.json`,
`reports/s0-catalog-provenance.json`, `reports/s0-offline-identity.log`,
`reports/s0-write-trap.log`, `reports/s0-manifest-negative-tests.log`,
`reports/s0-ci-lint.log`. The human owner rules on these named artifacts.

### 6.4 `S1` — Dry-run admission, lease, classifier and CLI surface

**Status:** `BLOCKED-ON-RULING` (`R-01`). **Depth:** module only. **Gate:** none.

**Scope:** `RG-05`, `RG-06`, `RG-08` (the dry-run runner against the `S0`
corpus), `RG-09` and `F-21`.

| Feature | Capability | Module interface |
| --- | --- | --- |
| `F-18` Dry-run admission engine | `C-20`, `C-25` | `MOD-01` admission interface; `MOD-06` decision taxonomy |
| `F-19` Lease manager state machine | `C-21`, `C-26` | `MOD-02` lease interface; `MOD-08` crash reconciliation |
| `F-20` Two-stage protected artifact classifier | `C-22`, `C-27` | `MOD-03` classifier interface; `MOD-07` live-state attestation |
| `F-21` Dry-run CLI surface and seed-corpus runner | `C-23` | `MOD-04` command interface |
| `F-22` Workload manifest validation | `C-24` | `MOD-05` manifest validation |

`RG-06` must cover `Acquire`, `Release`, `Expire`,
`ParentExit-with-live-descendants` and `CrashReconcile`. `RG-09` must never mark
`target/agent-scratch` disposable without clean-worktree plus unleased
attestation.

`S1` has **zero** use cases, acceptance criteria, tasks and gates. There is no
stage-two gate. That is correct depth grading, not an omission: a dry-run module
boundary is a language decision.

### 6.5 `S2` — P0 enforcement and defect-lesson controls

**Status:** `BLOCKED-ON-RULING` (`R-01`, `R-02`, `R-03`). **Depth:** feature only.

**Scope:** `ARG-101..110`, all eight defect lessons, and the optional
`R-02`-gated `v3.2.1` 61-test re-run (`F-27`, `C-28`).

Feature groups: admission enforcement; process containment; lease enforcement;
supervisor and parent-exit handling; crash reconciliation; unset-versus-empty
environment control; byte-identity receipts; wakeup-pipe cancellation; epoch
provenance and preflight budget; fail-closed inspection and exact-path ownership.
`F-27` is present only as an `R-02`-gated feature; it is not a gate.

### 6.6 `S3` — Workload adapters, optimization advisor and benchmark lab

**Status:** `BLOCKED-ON-RULING` (`R-01`, `R-02`). **Depth:** feature only.

**Scope:** `ARG-201..210`, `AEX-102..108`, `AEX-202`, `AEX-501..503`, `B01..B10`.

Feature groups: Rust, Node, Python and generic adapters; target affinity and cache
keys; quotas and trust domains; advisor ingestion and classification; reversible
intervention loop; `AEX-202` catalog versioning and provenance review; benchmark
manifests, fixtures and trials; compile, edit, test and release scenarios.

### 6.7 `S4` — Computational memory, agentic memory and NeuroStrata journal sync

**Status:** `BLOCKED-ON-RULING` (`R-01`, `R-03`). **Depth:** feature only.

**Scope:** `ARG-301..309`, `ARG-701..710`, plus the dedicated
`C-ns-sync` capability and `F-ns-sync` feature.

Feature groups: memory telemetry and pressure; reservations and adaptive
admission; swap, inference and shared-memory accounting; emergency response and
history; context budgets and retrieval prioritization; checkpoints,
deduplication and provenance; embedding compatibility and WAL telemetry;
compaction, retention and verified restore.

**NeuroStrata Local Journal and Idempotent Sync (`C-ns-sync` / `F-ns-sync`):**
events persist locally first and synchronize idempotently when the memory service
returns. NeuroStrata is a knowledge plane, never on the admission path. Local
journal is authoritative for the current run; supported database APIs only; no
generic WAL or index GC.

### 6.8 `S5` — Orchestration, scheduling, worker and cache fabric

**Status:** `BLOCKED-ON-RULING` (`R-01`, `R-05`, `R-06`). **Depth:** feature only.

**Scope:** `ARG-401..409`, `ARG-501..510`, `AEX-301..307`, `AEX-401..407`,
`B11..B12`.

Feature groups: manifests and backlog selection; leases, attribution and
backpressure; escalation, verification, release and approval; CPU, memory and disk
tokens; I/O, priorities, fairness and affinity; job allocation, inference
awareness and cancellation; worker registration and discovery; atomic reservation
and selection; immutable dispatch, lease monitoring and reconciliation;
target-affinity and local cache; shared cache, namespacing and trust; cache
provenance and hit evidence; multi-agent and fresh-VM scenarios.

Concurrency remains one until `R-05` lands and the two-agent scenario passes
without correctness or containment regression.

### 6.9 `S6` — Retention, conformance, pilots and release

**Status:** `BLOCKED-ON-RULING` (`R-04`, `R-05`, `R-06`). **Depth:** feature only.

**Scope:** `ARG-601..610`, `AEX-203..205`, `AEX-504..506`, `AEX-601..606`,
cross-platform conformance, dashboard, release and rollback.

Feature groups: registry and retention leases; dry-run reclamation, watermarks
and cost-aware eviction; protection, worktree awareness and byte verification;
audit and backups; plugin adapter and experiment isolation; promotion registry;
evidence storage and comparison; promotion gate; comparison, recommendation,
worker list, execution plan, evidence export and cost report CLI; conformance; P2
pilots; runbooks, rollback and release review.

`F-74` **Dashboard** links the real `C-76` Dashboard capability. Dry-run
retention remains the default until `R-04` is ruled. Source-contract and
release-DoD material is in **Informative Appendix A**, not in an active gate.

---

## 7. Depth grading (Stage 6)

| Horizon | Stage | Required depth | Matrix count |
| --- | --- | --- | --- |
| Next stage | `S0` | `C → F → UC → AC → FN` plus `G-01` | 19 C, 15 F, 15 UC, 17 AC, 16 FN, 1 G |
| Stage after next | `S1` | `C`/`F`/`MOD` only | 8 C, 10 F, 8 MOD, 0 UC/AC/FN/G |
| Later | `S2` | `C`/`F` only | 10 C, 12 F, 0 MOD/UC/AC/FN/G |
| Later | `S3` | `C`/`F` only | 14 C, 14 F, 0 MOD/UC/AC/FN/G |
| Later | `S4` | `C`/`F` only | 7 C, 6 F, 0 MOD/UC/AC/FN/G |
| Later | `S5` | `C`/`F` only | 13 C, 11 F, 0 MOD/UC/AC/FN/G |
| Later | `S6` | `C`/`F` only | 10 C, 10 F, 0 MOD/UC/AC/FN/G |

A task list for a non-next stage is a finding, not thoroughness. The linter
enforces these exact counts (`L-10`).

---

## 8. Acceptance criteria and eval levels

All 17 acceptance criteria live in `S0`. Each carries:

- an exact runnable check (command, test id or threshold);
- an observable **failure witness** — the condition that would fail it;
- one eval level (`L0`–`L3`);
- a `safety_bearing` flag.

**Floor rule:** safety-bearing criteria are `L2` or `L3`. All 17 criteria are
`L2` and safety-bearing. The linter rejects any safety-bearing criterion below
`L2` (`L-06`).

| Level | Meaning | Used for |
| --- | --- | --- |
| `L0` | Conformance or unit proof | ADR checklist |
| `L1` | Integration behaviour | Not used in `S0` |
| `L2` | Adversarial or property proof | Non-mutation, write trap, mtime, schemas, manifest, offline, identity, corpus, spikes, baseline, backpressure, gate bundle, ADR, catalog, defect spec |
| `L3` | Field or pilot | Reserved for later supervised pilots |

Every `L2` test has a concrete negative assertion. Examples: a write-trap outside
`--out`; a read-only mtime check; a socket block under `--offline`; a
`Cargo.toml` SHA-256 unchanged check; the real audited `cargo-safe-v3.2` hash plus
a temporary wrong-hash negative; `cgroup_v2 == "UNKNOWN"` plus a mutated
`"SUPPORTED"` failure; separate `ADMIT`/`DEFER`/`DENY`/`ESCALATE` boundaries and a
four-call `max_attempts` escalation; and `check_adr.py` run against the real ADR.

---

## 9. Considered and killed

| Id | Killed candidate | Reason | Reopen condition |
| --- | --- | --- | --- |
| `KILLED-01` | Warm `10C2` as clean-build speedup proof | Warm rebuilds are not cold builds; combining them overstates the product | Pre-registered cold-build experiment with pinned commit, lockfile, toolchain, flags, host and cache state |
| `KILLED-02` | Auto-enabling v3.2 as default before remediation | Eight confirmed failures; `verdict: BLOCKED` | All eight pass at L2 or better, audited hash unchanged, non-`BLOCKED` verdict |
| `KILLED-03` | P3/P4 speculative tools or `cmd/aep` Rust rewrite in the initial horizon | No validated consumer or measured benefit; §18 excludes P3/P4 | Scale trigger, named workload and reversible pilot approved by the owner |
| `KILLED-04` | NeuroStrata/LLM on the admission path, or generic WAL/index GC | Enforcement must work offline; generic GC risks durable knowledge | Advisory asynchronous lookup plus supported maintenance API with verified restore |
| `KILLED-05` | `internal/verifier/runner` as canonical verifier | Verifier-of-record decision names `scripts/mechanical_verify.py` | Superseding ADR that updates the repository decision |
| `KILLED-06` | Re-implementing process groups/Job Objects, or unguarded `ps lstart` | Existing AEP primitive owns containment; `ps lstart` caused `CACHE-OS-003` | `R-01` selects a non-Go runtime and a parity test proves the primitive cannot be reused |

Full detail, including the three discovery legs and kill criterion for each
candidate, is in `working-papers/04-disagreement-and-killed-log.md` §5.

---

## 10. Promotion gates and release boundary

### 10.1 Gate law

An exit gate passes only when its named evidence artifacts **exist and are
cited**. Narrative, status meetings and lint output alone do not pass a gate. The
human owner rules; the synthesizer recommends. No role grades its own output.

### 10.2 Current gate register

| Gate | Stage | Named evidence | Eval floor | Owner |
| --- | --- | --- | --- | --- |
| `G-01` | `S0` | The 16 artifacts in §6.3, including `reports/s0-gate-bundle.json` | `L2` for every safety-bearing criterion | Human owner |

**Blocked stages have no drafted gates.** `S1` has no stage-two gate; `S2`–`S6` have no
gate criteria. Their briefs, not gate criteria, are the highest-value artifact
until the rulings land.

### 10.3 Release contract and definition of done

Moved to **Informative Appendix A (Source Contract — Blocked on S6)**. It is not
an active gate and cannot discharge one.

---

## 11. Illustrative economics (non-realized)

These are planning scenarios, not achieved results. They exclude implementation,
infrastructure, maintenance, transfer and cache-operation costs, and they are not
labor or calendar savings.

### 11.1 V1 illustrative model

`100 builds/day × 22 days × 45 seconds × 40% reduction = 11 hours/month` of
execution time. At an assumed `$100/hour`, gross time value is `$1,100/month` or
`$13,200/year`. This is **not** realized labor savings; implementation and
infrastructure costs are excluded.

### 11.2 V2 aggregate scenario

Basis: `4 agents × 20 builds/day × 22 days × 90 s = 44 aggregate job-hours/month`.

| Scenario | Reduction | Monthly aggregate hours saved |
| --- | --- | --- |
| Pessimistic | 10% | 4.4 h |
| Modest | 25% | 11 h |
| Optimistic | 50% | 22 h |
| Aggressive | 75% | 33 h |

Net savings = actual billable hours avoided × marginal rate − incremental cost.
Not labor or calendar savings. No hardware purchase before benchmarking existing
nodes.

### 11.3 What must be true before an economic claim is promoted

1. A pre-registered benchmark with pinned commit, lockfile, toolchain, flags, features, target, host and cache state.
2. At least five counterbalanced repetitions for routine comparisons; larger samples for p95.
3. Cold and warm scenarios reported separately.
4. CI invoices, transfer, cache operations and maintenance tracked.
5. An approved ADR that records the observed effect and its rollback.

---

## 12. Maintenance and freshness

- **Versioning:** the matrix carries `matrix_version`; amendments are new versions with a changelog of row-level diffs (added, changed or retired and why). No silent edits.
- **Amendment trigger:** when a stage lands differently than mapped, amend the matrix **before** the next stage is elaborated. Downstream depth grading always re-derives from landed reality.
- **Freshness rule:** if a stage starts more than roughly 90 days after the matrix version that mapped it, or after any intervening stage landed, re-verify its capability evidence and environment probes before elaborating it.
- **Probe decay:** `SRC-ENV-MAC` is point-in-time. Tool presence is not a promise of future presence. Re-probe before relying on it.
- **Killed items:** stay killed until their stated reopen condition is met and the owner rules.
- **Gate ownership:** the human owner rules; the panel recommends with adversarial verdicts attached.

---

## 13. Verification status

| Check | Result |
| --- | --- |
| Source-ID copy-check | 143/143 present; 0 missing; 0 invented |
| Capability statuses | 73 `DEFINED`, 4 `VERIFIED`, 4 `UNVERIFIED` (81 total) |
| Features linked to `UNVERIFIED` capabilities | 0 |
| Blocked stages with `UC`/`AC`/`FN`/`G` | 0 |
| Depth grading | `S0` full; `S1` `C`/`F`/`MOD`; `S2`–`S6` `C`/`F` only |
| Safety-bearing ACs below `L2` | 0 |
| Killed candidates | 6 |
| Banned-token hits | 0 across every package file |
| Matrix rows | 235 |
| CSV parity | 235 rows, 36 columns, field-for-field |
| Linter verdict | `PASS` |
| Self-test | 16/16 mutations rejected |

The machine-readable result is `matrix/lint-report.json`. The linter commands are:

```bash
python3 matrix/lint_roadmap.py --report matrix/lint-report.json
python3 matrix/lint_roadmap.py --self-test
```

The structural half is necessary but not sufficient. Semantic re-verification by
a non-author — re-opening each cited source and confirming the row says what it
claims — remains required by Law 4 before any gate is ruled.

---

## Appendix A — Informative Appendix A (Source Contract — Blocked on S6)

**Status:** informative only. This appendix records the source release contract
and definition of done so they are not lost, but it is **not** an active gate and
**cannot** close `G-01` or any later gate. It is blocked on `S6`, and `S6` is
blocked on `R-04`, `R-05` and `R-06`.

### A.1 Release contract (proposed, not achieved)

| Metric | Proposed gate | Disposition |
| --- | --- | --- |
| Local feedback | ≥20% time reduction | Adopt only if equivalence holds |
| Warm-cache CI | ≥30% reduction | Include cache overhead |
| Remote offload | ≥25% reduction | Include queue and transfer |
| Experimental compiler | ≥25% reduction | Stable verification required |
| VM overhead | 10–15% target | Comparable native workload |
| Multi-agent throughput | ≥30% improvement | No correctness regression |
| Supervisor overhead | <250 ms **and** ≤10% relative, or approved exception | `PERF-OS-002` measures 286.5/339.2 ms against 150 ms; investigate, do not promote |

### A.2 Definition of done for the initial release

- All applicable P0 tests pass for the declared platform capability set.
- Unsupported controls are documented, not implied away.
- No protected deletion occurred; dry-run remains the default until `R-04`.
- Heavy native workload succeeds; rollback and restore are exercised.
- Performance exceptions are reviewed and approved.
- v3.1 rollback and existing caches are preserved.

**Why this is informative:** it describes the eventual source release, not the
`S0` slice. Treating it as an active gate would let a blocked `S6` contract grade
an unblocked `S0` artifact, which Law 7 forbids.
