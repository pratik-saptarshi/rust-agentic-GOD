# ADR-0001 — Resource Governor V2 Architecture

**Status:** `Partially Decided (RG-R-01 Option A & RG-R-02 Updated Option A Ruled 2026-12-12; RG-R-03..RG-R-06 Open)`
**Date:** 2026-11-27
**Target location in AEP:** `docs/decisions/ADR-0001-resource-governor-v2-architecture.md`
**Milestone:** `RG-01` (architecture ADR)
**Deciders:** Human owner (gate rulings); architecture panel (recommendation)
**Related briefs:** `working-papers/03-decision-briefs.md` — `R-01`..`R-06`
**Supersedes:** none. This is the first architecture record for the V2 governor.
**Hygiene:** public-safe. `SRC-*` aliases only. Zero raw private paths, zero host identifiers.

---

## Owner Rulings & Amendment Changelog (2026-12-12)

| ID | Legacy | Topic | Status | Decision | Citation |
| --- | --- | --- | --- | --- | --- |
| `RG-R-01` | `R-01` | Control-plane language and CLI integration | **Decided** | Option A: hybrid. Go enforcement reusing `internal/platform/{process,lock,memory}` plus Python evidence; Python is not on the admission path; advisor output is `advisor: unavailable` when Python is absent; `S1` stays gated on `S0` gate `G-01` and a future versioned matrix amendment | Owner ruling 2026-12-12; `working-papers/07-baseline-update-2026-12-11.md` §4 |
| `RG-R-02` | `R-02` | `cargo-safe v3.2` historical evidence versus `v3.4.1` baseline | **Decided** | Updated Option A: freeze `cargo-safe v3.2` as historical evidence-only; anchor V2 on the deployed, pin-reconciled supervisor `v3.4.1` matching `7fe2f680…` | Owner ruling 2026-12-12; `working-papers/07-baseline-update-2026-12-11.md` §4 |
| `RG-R-03` | `R-03` | Linux host capabilities and cgroups v2 delegation | **Deferred/Open** | Not ruled | `working-papers/03-decision-briefs.md` §3 |
| `RG-R-04` | `R-04` | Destructive storage reclamation and `disk-triage` | **Deferred/Open** | Not ruled | `working-papers/03-decision-briefs.md` §4 |
| `RG-R-05` | `R-05` | Concurrency above one and shared writable cache | **Deferred/Open** | Not ruled | `working-papers/03-decision-briefs.md` §5 |
| `RG-R-06` | `R-06` | Remote worker fleet and P2 experimental toolchain | **Deferred/Open** | Not ruled | `working-papers/03-decision-briefs.md` §6 |

A decided row records an owner ruling; it does not by itself authorize code,
change a matrix or tracking register, or move a stage. `S1` remains gated on
`G-01` and a future versioned matrix amendment. Where earlier text in this ADR
still calls `RG-R-01` or `RG-R-02` open, this changelog supersedes that status
only; the surrounding analysis is unchanged.

---

## Context

### Two bodies of work must be joined

**V1 safety foundation** (`SRC-V2-PROP` §1–§10): admission, leases, supervisor,
descriptor provisioning, protected classification, retention policy, crash
reconciliation and P0 safety conformance. Its mandate is negative: prevent host
exhaustion and protect durable knowledge and source.

**V2 execution intelligence** (`SRC-V2-PROP` §11–§20): optimization advisor,
technology adoption tiers, worker placement, cache fabric, benchmark lab and
economics. Its mandate is positive: maximize verified changes per hour by reuse
before concurrency.

> "V2 extends, rather than replaces, the V1 safety foundation. Optimize verified
> changes per hour, not compiler speed in isolation." — `SRC-V2-PROP` §11
> "If a V2 recommendation conflicts with a V1 safety limit, the safety limit
> wins." — `SRC-V2-PROP` §11

### The repository is not greenfield

`SRC-AEP-REPO` `origin/develop` (`f76892cb`) already contains:

- a Go 1.27.4 runtime (`SRC-AEP-RUNTIME`, `#124` `6c98d713`) with `cmd/aep` verbs
  `version`, `info`, `boot`, `verify`, `supervisor`, `lock-test`;
- POSIX process-group containment with `Setpgid`, descendant cleanup and a
  bounded drain (`internal/platform/process/process_posix.go:28,41-61,68-95`);
- Windows Job Objects with `KILL_ON_JOB_CLOSE`, `CREATE_SUSPENDED` and
  `.cmd`/`.bat` wrapping (`process_windows.go:31,58-101`);
- `flock`-based file locks (`internal/platform/lock`);
- Linux, Darwin and Windows memory probes (`internal/platform/memory`);
- a **non-canonical** Go verification runner
  (`internal/verifier/runner/runner.go`), while `scripts/mechanical_verify.py` is
  the verifier of record (`docs/decisions/verifier-of-record.md:9,17`);
- a Python Stage-1 **dry-run** orchestrator (`SRC-AEP-ORCH`,
  `scripts/orch/cli.py:1-19`) and optional OTel (`#136`).

It also has a fail-closed boot gate (`scripts/boot-gate.sh:20,48,127`), an
operations kit (`#222`), a counted GitHub gateway (`#219`, `#223`) and MIT
licensing.

Therefore this ADR describes **capability boundaries and invariants**, not a new
file layout. The language and CLI binding is `R-01`.

### The authoritative baseline is a blocked validation, not a speedup

`SRC-CS-VAL-RPT` reports `verdict = BLOCKED` over 61 tests: `44` pass,
`8` confirmed fail, `5` expected fail, `4` expected limitation, `0` error. The
eight defects are design lessons the architecture encodes:

| Defect | Lesson adopted as an invariant |
| --- | --- |
| `REG-ENV-001`, `REG-ENV-002`, `FP-OS-001` | Never encode "unset" as an empty string on a safety or toolchain path; assert **byte identity**, not just exit status |
| `SIG-OS-004` (1889.7 ms stall) | Signal cancellation uses a **wakeup pipe / self-pipe**, never a blocking retry loop |
| `CACHE-OS-003` (`TZ=UTC` breaks `ps -o lstart=`) | Provenance timestamps are **epoch-based and `TZ=UTC`-normalised** at both write and read |
| `CACHE-SIM-003` (`lsof` error read as "no listener") | Unknown inspection results **fail closed**; never degrade to "absent" |
| `CACHE-SIM-006` (substring path match) | Ownership uses **exact resolved-path equality**, never substring |
| `PERF-OS-002` (286.5 / 339.2 ms versus 150 ms) | Preflight is **measured and budgeted**; repeated probes are cached or collapsed |

The proposal's `1.81 s` and `230 ms / 14.56%` comparison is **preliminary
historical proposal context** (`SRC-V2-PROP` §17) and is not used here as an
achieved result. Whether `v3.2` is remediated is `R-02`.

### Environment truth

The macOS reference host (`SRC-ENV-MAC`) includes Go 1.27.4, Python 3.15.2,
Cargo 1.100.0, sccache 0.20.1 with a live daemon, and an APFS Build volume with a
placeholder UUID. `bd`, `ocr`, `neurostrata-mcp`, `podman`, `cargo-nextest`,
`hyperfine`, `bacon`, `mold` and `lld` are **absent**.

Linux cgroups v2 delegation, `/proc` pressure and user D-Bus are `UNVERIFIED`
(`SRC-AEP-OPS` `README.md:120` records no user D-Bus). This ADR does **not**
assume hard Linux memory enforcement; that is `R-03`.

### Baseline policy table (verbatim values from `SRC-V2-PROP` §7)

| Policy parameter | Mac experimental baseline |
| --- | --- |
| Data admission / emergency | 40 / 30 GiB |
| Build admission / emergency | 20 / 10 GiB |
| Compiler cache | 10 GiB |
| Concurrency / jobs | 1 / 4 |
| Descriptor minimum | 16,384 |
| Poll / termination grace | 2 s / 5 s |
| Mode | Observe first; enforce after validation |

These are reference-host experimental values. Production budgets derive from
measured host and workload capacity; they are not universal defaults.

### Timezone provenance: two artefacts, opposite directions

`SRC-AEP-OPS` `docs/daemon-lifecycle-contract.md` §6 Gap 2 describes the
**deployed VM scripts**: the deployed watchdog pins `TZ=UTC`, and the deployed
reaper uses ambient `TZ`. The **repository** `ops/bin/` at `f76892cb` reverses
this: `watchdog-backup.sh:75` uses ambient `TZ`, while the retired
`idle-reaper.sh:41` pins `TZ=UTC`. Both statements are true of different
artefacts. The invariant is not "one script pins UTC"; it is that timezone
provenance must be explicit at both write and read.

---

## Decision

Adopt a **five-plane architecture** with a strict trust boundary:

1. **Control Plane** — deterministic policy, admission, leases, supervision,
   retention and telemetry.
2. **Knowledge Plane** — optional historical intelligence; never authoritative
   for safety.
3. **Workload Adapters** — translate a workload manifest into a managed command
   and classify its artifacts.
4. **Platform Adapters** — declare and enforce what the host can actually do
   (Linux, macOS, Windows, OCI, remote).
5. **Trust Boundary** — the rule set that separates "may request" from "may
   decide".

The control plane is the only component allowed to **decide** admission, lease
grant, termination or reclamation. Everything else **requests** or **observes**.

### Control plane

| Component | Responsibility | Authority |
| --- | --- | --- |
| Policy Engine | Load a versioned policy, validate schema, resolve effective limits per workload class | **Decides** allow, deny or advise |
| Capability Registry | Record what the host and adapters can enforce; expose `hard`, `advisory` or `unsupported` | **Decides** what a policy may claim |
| Admission | Evaluate request against policy, capacity and capability; atomically reserve or defer | **Decides** admit, defer, deny or escalate |
| Lease Store | Atomic lease records: owner, workload, resources, expiry, generation, status | **Decides** lease grant and expiry |
| Reservation Ledger | Account for physical bytes, logical size and free capacity separately; reconcile after crash | **Decides** capacity truth |
| Supervisor / Watchdog | Launch in a managed boundary, monitor, terminate the tree, reconcile | **Decides** terminate |
| Retention / Reclamation | Classify artifacts, plan, dry-run, execute only an approved plan | **Decides** reclaim only when authorized |
| Telemetry / Evidence | Emit structured events and evidence with policy version and source commit | **Observes** |

**Control-plane invariants:** no network call is required to admit, deny or
terminate; no LLM output is an input to a safety decision; a missing Knowledge
Plane degrades only advisory output; every decision emits a stable reason code
and a policy version.

### Knowledge plane

NeuroStrata provides historical profiles, incident history and prior decisions.
It is read-mostly and asynchronous. Events persist locally first and synchronize
idempotently when the backend returns (`SRC-V2-PROP` §6). Learned
recommendations may change estimates, never safety policy, without review. Use
supported database APIs; never manipulate WAL or index files with generic
cleanup. The local journal is authoritative for the current run.

### Workload adapters and the manifest

A workload adapter does four things and no more: validate a versioned manifest;
translate it to a managed command with an explicit environment; classify outputs
before retention sees them; and report measurements.

**Workload Manifest fields (verbatim from `SRC-V2-SPEC`):** commit, command argv, profile, target triple, trust domain, resource estimates, timeout, required capabilities and evidence destination. An unknown field whose name matches a safety-critical prefix (`limit`, `quota`, `lease`, `protect`, `delete`, `trust`, `credential`) is rejected, not ignored. Unknown non-safety fields are preserved as `unknown` and never acted on.

### Platform adapters

| Platform | Intended enforcement | Status in this ADR |
| --- | --- | --- |
| Linux | cgroups v2 when delegated; procfs, `flock`, filesystem identity; POSIX fallback without user systemd | **Deferred to `R-03`** — delegation `UNVERIFIED` |
| macOS | APFS volume identity, process groups, memory pressure; some limits advisory | **Reference platform**; process groups `VERIFIED` |
| Windows | Job Objects, volume GUID, native locks, handle accounting | **Code exists**; not validated on this run |
| OCI and remote | Runtime quotas, worker-local enforcement, authenticated leases, reconciliation | **Deferred to `R-06`** |
| POSIX rootless | `setpgid`, `prctl(PR_SET_PDEATHSIG)`, `flock`, procfs, advisory memory | **Fallback candidate** under `R-03` |

A platform adapter that cannot enforce a hard requirement reports `unsupported`;
admission denies workloads that require it. It never silently downgrades a hard
limit to advisory.

### Admission decisions and exit codes

The taxonomy is unified across CLI output, JSON evidence and tests:

| Decision | Exit code | Meaning |
| --- | --- | --- |
| `ADMIT` | `0` | Accepted; reservation or lease may be granted |
| `ESCALATE` | `2` | Validation or owner escalation required; not a silent success |
| `DENY` | `3` | Policy denial with a stable reason code |
| `DEFER` | `4` | Temporary resource pressure; retry or queue |
| — | `5` | Unsupported capability |
| — | `6` | Lease conflict |
| — | `7` | Protected artifact |
| — | `8` | Internal or probe failure |

`0` is success, `2` is validation or escalation, `3` is policy denial, `4` is
deferral, `5` is an unsupported capability, `6` is a lease conflict, `7` is a
protected artifact and `8` is an internal or probe failure. Callers never parse
prose to recover a decision.

### Non-negotiable invariants

| ID | Invariant | Source or lesson |
| --- | --- | --- |
| `I-01` | Enforcement is deterministic and independent of NeuroStrata, any LLM or network availability | `SRC-V2-SPEC:9` |
| `I-02` | Unknown safety-critical fields or capabilities fail closed; advisory limits are labelled | `SRC-V2-SPEC:10` |
| `I-03` | Computational memory, physical storage and agentic memory are accounted separately | `SRC-V2-PROP` §2 |
| `I-04` | Initial release performs no automatic destructive cleanup; dry-run is the default | `SRC-V2-SPEC:12` |
| `I-05` | Leases and reservations are atomic | `SRC-V2-SPEC:11` |
| `I-06` | Provenance timestamps are epoch-based and `TZ=UTC`-normalised at write and read | `CACHE-OS-003`; daemon contract Gap 2 |
| `I-07` | Signal cancellation uses a wakeup pipe; a blocking wait is never retried across a signal | `SIG-OS-004` |
| `I-08` | "Unset" is absence, never an empty string, on toolchain or safety paths | `REG-ENV-001/002`, `FP-OS-001` |
| `I-09` | Ownership uses exact resolved-path equality and volume identity; symlinks and traversal are rejected | `CACHE-SIM-006` |
| `I-10` | Inspection errors fail closed; `rc=1` with stderr is an error, not "absent" | `CACHE-SIM-003` |
| `I-11` | Identity-bearing evidence asserts byte identity, not merely exit status | `FP-OS-001` |
| `I-12` | A parent exit never proves descendants are gone; release requires reconciliation | `SRC-V2-PROP` §4 |
| `I-13` | Source, worktrees, DB/WAL, pinned models, evidence and backups are never silently deleted | `SRC-V2-PROP` §5 |
| `I-14` | Every decision and reclamation emits an audit event with policy version and source commit | `SRC-V2-SPEC:17` |

---

## Alternatives

> **These are recommendations, not decisions.** `R-01` remains open. "Not
> recommended" below means not recommended for the hybrid option; it does not
> pre-empt the owner's ruling.

- **`R-04` (destructive reclamation) is open.** This ADR recommends dry-run only
  and no automatic eviction, but the owner rules `R-04` before `S6`.
- **`R-05` (concurrency and shared cache) is open.** This ADR recommends
  concurrency 1 and isolated namespaces, but the owner rules `R-05` before `S5`.

### Alternative A — Pure Python control plane

Implement policy, admission, leases and supervisor in Python under a new package.

**Not recommended because:** it discards working Go containment, job objects and locks,
or reimplements them with weaker Windows support; it adds interpreter startup to
the admission path that `PERF-OS-002` already shows is expensive; and packaging a
hardened Python supervisor is harder than a static binary.

### Alternative B — Pure Go rewrite of every plane

Move orchestration, advisor and benchmarks into Go and retire Python.

**Not recommended because:** it rewrites working Python before proving value, delays the
read-only milestone, and Go is a poor fit for the exploratory benchmark and
report layer. It is a larger cost with no safety benefit over the hybrid.

### Alternative C — Deferred Rust rewrite

Profile first, then rewrite the control plane in Rust.

**Not recommended as premature:** no measured need exists, and it discards both existing
substrates. It is retained only as `R-01` Option D, not as a decision.

### Alternative D — Enforce before the language and Linux rulings land

Ship admission and leases in the first sprint, as the V1 sprint table suggests.

**Not recommended because:** it would encode `R-01` and `R-03` by accident. `S1` is
module-level only and blocked on `R-01`; `S2` is blocked on `R-01`, `R-02` and
`R-03`.

### Alternative E — Automatic destructive eviction

Let the governor delete artifacts when watermarks are crossed.

**Not recommended because:** it violates `SRC-V2-SPEC:12` and creates the highest
protected-data risk before identity and lease evidence exists.

---

## Evidence

This ADR is supported by named artifacts and point-in-time probes, not narrative:

| Evidence | What it establishes | Limits |
| --- | --- | --- |
| `SRC-AEP-REPO` `f76892cb` | The runtime, verifier decision, boot gate, ops kit and CI discovery exist | Read-only; no checkout was performed |
| `SRC-AEP-RUNTIME` | Process groups, job objects, locks and memory probes exist and are tested | Non-canonical verifier; no lease semantics |
| `SRC-AEP-ORCH` | A dry-run orchestrator exists with a read-only boundary | It does not dispatch or write |
| `SRC-AEP-OPS` | Verifier of record, boot gate, `AGENTS.md`, CI `python3 -m unittest discover -s scripts/tests -v` | Host-environment gating, not resource gating |
| `SRC-CS-VAL-RPT` | 61 tests, 44 pass, 8 confirmed fail, `BLOCKED`; exact defect evidence | Reference supervisor only |
| `SRC-CS-FINDINGS` | Root causes and experiment history | Warm results are not clean-build proof |
| `SRC-ENV-MAC` | 15 probes with exact output | Point-in-time; Linux remains `UNVERIFIED` |
| `matrix/lint-report.json` | 143/143 source coverage, exact depth counts, zero banned tokens | Structural, not semantic |

**Execution modes are never merged.** An `ACTUAL_OS` result is not a
`SIMULATED` result; an `EXPECTED_FAIL` is not a pass; an `EXPECTED_LIMITATION`
is not a clean run.

**What this ADR does not prove:** it does not prove that cgroups v2 are
available, that a shared cache is safe, that concurrency above one is fair, that
`v3.2.1` will exist, or that any performance target is met. Those are rulings and
future evidence.

---

## Rollback

1. **Policy is versioned and digest-pinned.** A bad policy rolls back to the
   last-known-good version; the boot gate refuses an uncommitted policy blob.
2. **Profiles are independently reversible.** Native, agent/VM and CI profiles
   roll back separately; no profile change forces a cache purge.
3. **Worker and cache admission is independently reversible.** Disabling a
   remote worker or shared cache returns to local or uncached execution without
   deleting either.
4. **Feature flags gate every promotion.** Concurrency above one, destructive
   reclamation, shared cache, remote workers and P2 toolchains each have an off
   switch that restores prior behavior.
5. **`v3.1` rollback is preserved.** The baseline verifier asserts the v3.1
   binary is present and the audited v3.2 hash is unchanged.
6. **No rollback deletes durable data.** Rolling back a policy, profile or
   adapter never removes source, worktrees, caches, models, evidence or backups.
7. **Leases expire and reconcile.** A crashed supervisor does not leave a
   permanent reservation; expiry plus reconciliation restores capacity.
8. **Dry-run is the only enabled reclamation mode in M0.** No automatic
   destructive cleanup.

---

## Next Gate

**`G-01` — S0 gate.** The gate passes only when every named artifact exists and
is cited:

- `reports/s0-gate-bundle.json`
- `reports/s0-worktree-attestation.json`
- `reports/s0-host-probe.json`
- `reports/s0-storage-inventory.json`
- `reports/s0-r01-probe.json`
- `reports/s0-r03-probe.json`
- `reports/s0-orch-backpressure.log`
- `reports/s0-baseline-integrity.json`
- `reports/s0-seed-corpus-check.json`
- `reports/s0-adr-check.json`
- `reports/s0-defect-spec-check.json`
- `reports/s0-catalog-provenance.json`
- `reports/s0-offline-identity.log`
- `reports/s0-write-trap.log`
- `reports/s0-manifest-negative-tests.log`
- `reports/s0-ci-lint.log`

**Additional pass conditions:** `python3 -m unittest discover -s scripts/tests -v`
is green; the ADR passes `scripts/rg_s0/check_adr.py`; the defect specification
passes `scripts/rg_s0/check_defect_spec.py`; the R-03 report records
`cgroup_v2: UNKNOWN` and `requires_linux_vm_execution: true` on a non-Linux host.

**`R-03` remains open after `G-01` on a macOS-only run.** The gate can accept an
honest `UNKNOWN`; it cannot accept a fabricated `SUPPORTED`, and it cannot decide
`R-03`. Linux VM execution of `scripts/rg_s0/probe_linux.py` is required.

**Amendment trigger:** amend this ADR, with a changelog, when any of
`R-01`..`R-06` lands; when `origin/develop` changes the runtime, verifier or boot
gate; when the Linux probe returns a tier; when a `v3.2.1` report is published;
when a pilot produces L3 evidence; or when the 90-day freshness rule elapses.

**A ruling is not landed until this ADR's deferred table moves to a decided row
with a citation to the owner's decision.** Until then, no downstream criterion
may assume its answer.
