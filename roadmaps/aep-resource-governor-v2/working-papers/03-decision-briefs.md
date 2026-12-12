# Working Paper 03 — Law 5 Decision Briefs for `R-01`..`R-06`

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 03 of 06 (Stage 3)
**Prepared:** 2026-11-27
**Status:** SIX BRIEFS — all rulings `OPEN — BLOCKING`
**Hygiene:** public-safe. `SRC-*` aliases only. Zero raw private paths, zero host identifiers.
**Normative law:** `SRC-AEP-SKILLS` → `product-roadmapping` Law 5 (decision briefs outrank elaboration).

This paper uses exactly the canonical delivery stages `S0`–`S6` defined in
`matrix/roadmap-matrix.json`. There is no second stage legend anywhere in this
package. A ruling amount is not a stage, and a brief is not a delivery slice.

---

## 0. Canonical stage register

| Stage | Scope | Ruling dependency | Depth |
| --- | --- | --- | --- |
| `S0` | Neutral schemas, read-only discovery, ADR, defect spec, seed corpus, symmetric probes, backpressure, gate evidence | None — `UNBLOCKED` | Full `C → F → UC → AC → FN` plus `G-01` |
| `S1` | Dry-run admission, lease, two-stage classifier, seed-corpus runner and CLI surface | `R-01` | `MOD` only |
| `S2` | P0 enforcement, defect-lesson controls and R-02-gated re-run | `R-01`, `R-02`, `R-03` | `F` only |
| `S3` | Adapters, advisor and benchmark lab | `R-01`, `R-02` | `F` only |
| `S4` | Computational and agentic memory plus NeuroStrata journal sync | `R-01`, `R-03` | `F` only |
| `S5` | Orchestration, scheduling, worker and cache fabric | `R-01`, `R-05`, `R-06` | `F` only |
| `S6` | Retention, conformance, P2 pilots and release | `R-04`, `R-05`, `R-06` | `F` only |

**Law 3 rule applied:** a stage carrying any ruling is `BLOCKED-ON-RULING` and is
elaborated only to its graded depth. `S0` is the single unblocked stage.

### 0.1 Canonical ruling register

| Ruling | Title | Blocks | Brief |
| --- | --- | --- | --- |
| `R-01` | Control-plane language, CLI surface and reuse of AEP runtime primitives | `S1`, `S2`, `S3`, `S4`, `S5` | §1 |
| `R-02` | `cargo-safe v3.2.1` remediation versus freeze `v3.2` as evidence-only | `S2`, `S3` | §2 |
| `R-03` | Linux host capabilities, cgroup delegation and supervisor privilege model | `S2`, `S4` | §3 |
| `R-04` | Destructive storage reclamation approval and `disk-triage` contract | `S6` | §4 |
| `R-05` | Concurrency above one and shared writable cache trust-domain promotion | `S5`, `S6` | §5 |
| `R-06` | Remote worker fleet and P2 experimental toolchain authorization | `S5`, `S6` | §6 |

### 0.2 Standing constraints on every option

Any answer to any brief must preserve these, because they are decided by the V2
spec, not open:

- Enforcement is deterministic and works with NeuroStrata and any LLM **absent** (`SRC-V2-SPEC:9`).
- Unknown safety-critical capabilities **fail closed**; advisory limits are labelled advisory (`SRC-V2-SPEC:10`).
- Leases and reservations are atomic (`SRC-V2-SPEC:11`).
- Initial release performs **no automatic destructive cleanup**; dry-run only until explicit policy approval (`SRC-V2-SPEC:12`).
- Tests use disposable fixtures; disk and memory failures are simulated, never produced by exhausting the host (`SRC-V2-SPEC:13`).
- Failing tests are not concealed and checks are not weakened for performance (`SRC-V2-SPEC:14`).

---

<!-- canonical-rulings:start -->
```json
[
  {
    "id": "R-01",
    "row_type": "ruling",
    "stage": "GLOBAL",
    "title": "Control-plane language, CLI surface and reuse of AEP runtime primitives",
    "links": [],
    "depends_on_ruling": [],
    "status": "OPEN",
    "evidence": "SRC-V2-PROP §9, §10; SRC-AEP-RUNTIME internal/platform/*; SRC-AEP-ORCH scripts/orch/*; SRC-AEP-REPO AGENTS.md",
    "options": [
      "A — Hybrid: Go enforcement and supervision reusing internal/platform/{process,lock,memory}; Python orchestration, advisor and benchmarks; no Python on the admission path",
      "B — Pure Python control plane extending scripts/orch with OS-delegated containment",
      "C — Pure Go rewrite of orchestration, advisor and benchmarks",
      "D — Deferred Rust rewrite of the control plane after a measured profile; not eligible before R-01 evidence exists"
    ],
    "recommendation": "Option A — hybrid. Go owns enforcement and the aep resource CLI; Python owns orchestration, advisor and benchmark evidence, and never computes an allow or deny decision.",
    "cheapest_test": "Symmetric S0 spike: scripts/rg_s0/spike_r01.py measures the Go cmd/aep path and the Python scripts/orch path in an isolated worktree with SCCACHE_DISABLE=1 and a disposable target; compare reuse, median startup, test setup and boot-gate compatibility.",
    "blocks_stages": [
      "S1",
      "S2",
      "S3",
      "S4",
      "S5"
    ],
    "owner_question": "Do you approve Option A (hybrid, no Python on the admission path), Option B (pure Python), Option C (pure Go) or Option D (deferred Rust rewrite)?"
  },
  {
    "id": "R-02",
    "row_type": "ruling",
    "stage": "GLOBAL",
    "title": "cargo-safe v3.2.1 remediation versus freezing the reference supervisor",
    "links": [],
    "depends_on_ruling": [],
    "status": "OPEN",
    "evidence": "SRC-CS-VAL-RPT verdict BLOCKED and known_deficiencies; SRC-CS-FINDINGS defect root causes; SRC-V2-PROP §8",
    "options": [
      "A — Freeze cargo-safe v3.2 as evidence-only and close the eight defects only inside the governor",
      "B — Publish a v3.2.1 candidate with only the eight fixes and re-run all 61 tests before any default",
      "C — Retain v3.1 as default and treat v3.2 as an experimental adapter"
    ],
    "recommendation": "Option B with a hard two-day box and a written fallback to Option A. Patch only the eight named defects, re-run all 61 tests, and publish the diff; never promote on warm-build evidence.",
    "cheapest_test": "Re-run the 61-test suite against a disposable v3.2.1 candidate; require zero confirmed failures, the audited subject hash unchanged and v3.1 rollback present.",
    "blocks_stages": [
      "S2",
      "S3"
    ],
    "owner_question": "Do you authorize a time-boxed v3.2.1 remediation with a fallback to freeze, or freeze v3.2 now as evidence-only?"
  },
  {
    "id": "R-03",
    "row_type": "ruling",
    "stage": "GLOBAL",
    "title": "Linux host capabilities, cgroup delegation and supervisor privilege model",
    "links": [],
    "depends_on_ruling": [],
    "status": "OPEN",
    "evidence": "SRC-V2-PROP §7 platform matrix; SRC-AEP-OPS README.md known limitations; SRC-ENV-MAC Linux status",
    "options": [
      "A — Delegated cgroups v2 only; fail closed when delegation is absent",
      "B — Rootless POSIX fallback only; memory limits advisory",
      "C — Capability-tiered: probe, prefer delegated cgroups v2, declare POSIX fallback and deny workloads whose hard requirements the tier cannot enforce"
    ],
    "recommendation": "Option C — capability-tiered and probe-first. Never assume cgroups and never present POSIX as equivalent; a workload above the declared tier is denied with a stable reason code.",
    "cheapest_test": "Execute scripts/rg_s0/probe_linux.py on a disposable Linux VM; record cgroup.controllers, delegation writability, memory.pressure and user D-Bus. G-01 cannot close R-03 on macOS UNKNOWN.",
    "blocks_stages": [
      "S2",
      "S4"
    ],
    "owner_question": "Do you approve Option C (capability tiers), Option A (delegated cgroups only) or Option B (POSIX fallback only)?"
  },
  {
    "id": "R-04",
    "row_type": "ruling",
    "stage": "GLOBAL",
    "title": "Destructive storage reclamation approval and disk-triage contract",
    "links": [],
    "depends_on_ruling": [],
    "status": "OPEN",
    "evidence": "SRC-V2-PROP §5 artifact lifecycle; SRC-V2-SPEC:12; SRC-AEP-SKILLS disk-triage",
    "options": [
      "A — Permanently dry-run only; deletion stays an operator action outside the product",
      "B — Dry-run in M0; destructive execution only as an owner-ruled disk-triage plan with identity, lease, protection and byte checks",
      "C — Policy-driven automatic eviction once watermarks are crossed"
    ],
    "recommendation": "Option B. Keep M0 dry-run only; authorize destructive execution later as a plan-and-ruling transaction integrated with disk-triage, never as automatic watermark eviction.",
    "cheapest_test": "Run the dry-run planner against a fixture with protected, unknown and disposable paths; assert zero deletion syscalls, then apply one ruled deletion and verify bytes and audit.",
    "blocks_stages": [
      "S6"
    ],
    "owner_question": "Do you approve Option B (ruled disk-triage plan), Option A (never delete) or Option C (automatic eviction)?"
  },
  {
    "id": "R-05",
    "row_type": "ruling",
    "stage": "GLOBAL",
    "title": "Concurrency above one and shared writable cache trust-domain promotion",
    "links": [],
    "depends_on_ruling": [],
    "status": "OPEN",
    "evidence": "SRC-V2-PROP §3, §4, §15; SRC-CS-VAL-RPT CACHE-OS-003, CACHE-SIM-003, CACHE-SIM-006",
    "options": [
      "A — Stay at concurrency 1 indefinitely",
      "B — Raise concurrency to 2 with per-workload cache namespaces; promote a shared writable cache only after separate poisoning evidence",
      "C — Raise concurrency to 4+ and a shared writable cache immediately"
    ],
    "recommendation": "Option B. Concurrency 1 to 2 with isolated cache namespaces first; shared writable cache is a separate later promotion requiring exact-path ownership, TZ-stable provenance, fail-closed inspection and L2 poisoning tests.",
    "cheapest_test": "Run the B11 two-agent lab with per-workload cache namespaces; inject a foreign path, symlink, stale daemon, TZ switch and lsof failure; require fail-closed or uncached fallback.",
    "blocks_stages": [
      "S5",
      "S6"
    ],
    "owner_question": "Do you approve Option B (concurrency 2 with isolated namespaces, separate shared-cache ruling), Option A (stay at 1) or Option C (4+ and shared cache now)?"
  },
  {
    "id": "R-06",
    "row_type": "ruling",
    "stage": "GLOBAL",
    "title": "Remote worker fleet and P2 experimental toolchain authorization",
    "links": [],
    "depends_on_ruling": [],
    "status": "OPEN",
    "evidence": "SRC-V2-PROP §13, §14, §18; SRC-AEP-SKILLS adoption-evaluation, preregistered-pilot",
    "options": [
      "A — Defer all remote and P2 work",
      "B — One remote worker and one P2 toolchain pilot at a time through adoption-evaluation and preregistered-pilot",
      "C — Authorize the broad fleet and all P2 tools now"
    ],
    "recommendation": "Option B. One authenticated remote worker and one P2 toolchain pilot at a time, each with frozen criteria and a kill condition; promotion only by recorded ADR.",
    "cheapest_test": "One disposable Linux worker with one immutable commit dispatch and one P2 adoption-evaluation at a pinned HEAD; kill the channel mid-build and verify lease reconciliation.",
    "blocks_stages": [
      "S5",
      "S6"
    ],
    "owner_question": "Do you approve Option B (one-at-a-time pilots), Option A (defer all) or Option C (broad fleet and all P2 tools now)?"
  }
]
```
<!-- canonical-rulings:end -->

---

## 1. `R-01` — Control-Plane Implementation Language and CLI Integration

**Status:** `OPEN — BLOCKING`
**Blocks:** `S1`, `S2`, `S3`, `S4`, `S5`

### Context and ground truth

The proposal recommends Python first:

> "Use Python initially if compatible with repository conventions; profile before rewriting in Rust." — `SRC-V2-PROP` §10

But the target repository already contains a Go 1.27.4 runtime (`SRC-AEP-RUNTIME`):

- `cmd/aep/main.go:30-50` dispatches `version`, `info`, `boot`, `verify`, `supervisor`, `lock-test`.
- `internal/platform/process/process_posix.go:28` sets `Setpgid`; `:41-61` implements descendant cleanup and a bounded drain; `:68-95` implements SIGTERM to SIGKILL group termination.
- `internal/platform/process/process_windows.go:31,58-101` implements `batchWrap` and Job Objects with `KILL_ON_JOB_CLOSE`.
- `internal/platform/lock` implements `flock`; `internal/platform/memory` implements Linux, Darwin and Windows probes.
- `internal/verifier/runner/runner.go` implements bounded execution with hash-chained receipts but is **not** the canonical verifier (`SRC-AEP-OPS` `docs/decisions/verifier-of-record.md:17`).

The Python side is real but narrow: `scripts/orch/*` is a Stage-1 dry-run that
spawns no agent and writes to no tracker (`SRC-AEP-ORCH` `scripts/orch/cli.py:18-19`).

**Ground-truth tension:** the safety-critical primitives are Go and already
tested. The orchestration and benchmark harnesses are Python and already useful.
A language decision that ignores either duplicates working code or discards a
working harness.

### Options

#### Option A — Hybrid: Go enforcement and Python evidence (RECOMMENDED)

Go owns the control plane and the safety path as subcommands of the existing
`cmd/aep`, reusing `internal/platform/{process,lock,memory}` and adding
`internal/resource/*`. Python owns the optimization advisor, benchmark
orchestration and report generation under the existing `scripts/orch` boundary,
invoked as a subprocess or through JSON files.

**Pros:** reuses the strongest code on both sides; no interpreter on the
admission path; a static binary is deployable to the Linux VM; the existing
`aep` verbs are not broken.

**Cons:** two languages and two test styles; a stable JSON contract is required;
logic can drift into Python unless a boundary test fails closed.

#### Option B — Pure Python

Implement policy, admission, leases, supervisor and CLI in Python, extending
`scripts/orch`.

**Pros:** closest to the proposal; one language; fastest to prototype; matches
the validation harness.

**Cons:** discards or reimplements working Go containment; adds interpreter
startup to the admission path; packaging a hardened Python supervisor is harder
than a static binary; creates two sources of truth for confinement.

#### Option C — Pure Go rewrite

Move orchestration, advisor and benchmarks into Go and retire Python.

**Pros:** one language, one binary, one test toolchain; maximum reuse of
`internal/platform`; easiest to make deterministic end to end.

**Cons:** rewrites working Python before proving value; slower to the read-only
milestone; Go is a poor fit for the exploratory benchmark layer; largest cost
with no safety benefit over Option A.

#### Option D — Deferred Rust rewrite

Rewrite the control plane in Rust after a measured profile.

**Pros:** memory safety and a single static artifact if the team is Rust-first.

**Cons:** no measured need exists; it discards both existing substrates; it is
not eligible before `R-01` evidence exists and adds a second rewrite risk.

### Recommendation

**Option A — hybrid.** Go owns enforcement and the `aep resource` CLI; Python
owns orchestration, advisor and benchmark evidence, and never computes an allow
or deny decision.

**Boundary rule for the ADR:** the Go admission path must never call Python to
decide allow or deny. Python may request a reservation and receive a decision;
it may not compute one. If Python is absent, `aep resource` still enforces policy
and reports `advisor: unavailable`, never `allow`.

### Cheapest empirical test to decide

A symmetric two-day spike, not a benchmark of hypothetical code:

1. Go branch: `scripts/rg_s0/spike_r01.py` drives `go run ./cmd/aep info` in a
   temporary isolated fixture with `SCCACHE_DISABLE=1` and a disposable target.
2. Python branch: the same harness drives the `scripts/orch` doctor path without
   stubbing either side.
3. Score reuse of existing packages, median startup over five runs, test setup
   cost, and compatibility with `scripts/boot-gate.sh`.
4. **Pass for A:** Go reuses at least two `internal/platform` packages and starts
   under 50 ms; Python cannot match that reuse without reimplementation. **Pass
   for B:** Python is materially simpler and the Go containment code is not
   needed for `doctor`.

The spike is disposable and must not merge.

### Exact owner decision question

> **Do you approve Option A (hybrid, no Python on the admission path), Option B
> (pure Python), Option C (pure Go) or Option D (deferred Rust rewrite)?**

---

## 2. `R-02` — `cargo-safe v3.2.1` Remediation versus Freeze `v3.2` as Evidence-Only

**Status:** `OPEN — BLOCKING`
**Blocks:** `S2`, `S3`

### Context and ground truth

The proposal treats `v3.2` as the reference supervisor and cites a `1.81 s`
median and `230 ms` overhead (`SRC-V2-PROP` §1, §17). The authoritative 61-test
run says otherwise (`SRC-CS-VAL-RPT`):

- `verdict = BLOCKED`; `CONFIRMED_PASS=44`, `CONFIRMED_FAIL=8`,
  `EXPECTED_FAIL=5`, `EXPECTED_LIMITATION=4`, `ERROR=0`.
- Two blocker gates fail: `GATE-ENV-FINGERPRINT` and `GATE-FINGERPRINT`.
- `FP-OS-001` changes the binary by `+16 bytes` and changes its SHA-256.
- `PERF-OS-002` measures `286.5 ms` cached preflight and `339.2 ms` full
  attributed work against a `150 ms` budget.
- `SIG-OS-004` stalls `1889.7 ms` because a blocking wait is retried across a
  signal (PEP 475).
- `CACHE-OS-003`, `CACHE-SIM-003` and `CACHE-SIM-006` expose provenance,
  fail-open inspection and substring ownership defects.

The proposal's `230 ms / 14.56%` figures are **preliminary historical proposal
context**, never live evidence. The report's `BLOCKED` verdict governs.

**TZ asymmetry, stated precisely:** `SRC-AEP-OPS`
`docs/daemon-lifecycle-contract.md` §6 Gap 2 describes the **deployed VM
scripts**, where the watchdog pins `TZ=UTC` and the reaper uses ambient `TZ`. The
**repository** `ops/bin/` at `f76892cb` reverses this: `watchdog-backup.sh:75`
uses ambient `TZ`, while the retired `idle-reaper.sh:41` pins `TZ=UTC`. Both
statements are true of different artefacts. `CACHE-OS-003` is the same failure
class: timezone provenance must be explicit at write and read.

### Options

#### Option A — Freeze `v3.2` as evidence-only

Declare `v3.2` a documented failure, keep its report as evidence, and build V2
without reference parity.

**Pros:** zero time on a legacy artifact; maximally honest; forces the new
design to stand on its own tests; avoids a maintained fork.

**Cons:** loses a working supervisor reference; loses the performance baseline;
the eight defects remain unfixed in an artifact the team may still run.

#### Option B — Remediate to `v3.2.1`, time-boxed, then re-run all 61 tests (RECOMMENDED)

Apply only the report's remediations: `pop(..., None)` instead of empty strings;
assert byte identity; a wakeup-pipe self-pipe; epoch-based `TZ=UTC` provenance;
fail-closed `lsof`; exact resolved-path equality; one volume call and collapsed
`ps` fields. Re-run `--mode all --profile-iterations 5` and promote only if all
blocker and major gates pass.

**Pros:** converts the only empirical baseline from `BLOCKED` to usable;
exercises the exact lessons the governor must encode; the suite is the oracle.

**Cons:** consumes two to four days; scope creep risk; a green suite still does
not prove heavy native workloads or daemon descriptor ceilings.

#### Option C — Replace the reference with a new minimal supervisor

Write a fresh supervisor in the chosen control-plane language and retire `v3.2`.

**Pros:** clean design; can adopt the invariants from day one; one artifact.

**Cons:** largest cost; duplicates working tests before proving the replacement;
delays `S2`; high risk of losing edge-case coverage.

### Recommendation

**Option B with a hard two-day box and a written fallback to Option A.** Patch
only the eight named defects, re-run all 61 tests, and publish the diff; never
promote on warm-build evidence.

### Cheapest empirical test to decide

Apply the four root-cause fixes on a disposable copy and run the existing suite.
**Pass:** the blocker gates and the major gates pass and only documented
`EXPECTED_LIMITATION` rows remain. **Fail:** any blocker remains or
`PERF-OS-002` stays above `150 ms`.

### Exact owner decision question

> **Do you authorize a time-boxed `v3.2.1` remediation with a fallback to freeze,
> or freeze `v3.2` now as evidence-only?**

---

## 3. `R-03` — Target Linux Host Capabilities and cgroups v2 Delegation

**Status:** `OPEN — BLOCKING`
**Blocks:** `S2`, `S4`

### Context and ground truth

The proposal's Linux path is conditional: "cgroups v2 where delegated; procfs,
flock, filesystem identity; fallback without user systemd" (`SRC-V2-PROP` §7).
The deployed VM has no user D-Bus, so user systemd units are staged but inactive
(`SRC-AEP-OPS` `README.md:120`).

The macOS reference host did **not** probe Linux. cgroups v2 availability,
delegated subtree writability, `memory.max`, `memory.pressure`, rootless
`PR_SET_PDEATHSIG` and descriptor inheritance are all `UNVERIFIED`.

**Honesty rule:** `G-01` cannot close `R-03` on a macOS-only `UNKNOWN`. The Linux
VM must execute `scripts/rg_s0/probe_linux.py` before this ruling can be decided.

### Options

#### Option A — Require delegated cgroups v2; fail closed if absent

**Pros:** strongest kernel-enforced isolation; clear `memory.max`, `cpu.max`,
`io.max` and `memory.pressure` semantics.

**Cons:** may be unavailable on the target VM; rootless delegation often needs
user systemd or privilege; fails closed so hard the product may be unusable on
the only host.

#### Option B — Rootless POSIX fallback only

**Pros:** works on the known VM; reuses `Setpgid`, `PR_SET_PDEATHSIG`, `flock`
and procfs; no privileged setup.

**Cons:** no hard memory ceiling; process groups can be escaped with `setsid`;
weaker than the "prevent host exhaustion" mandate; needs rigorous capability
reporting.

#### Option C — Capability-tiered: probe, prefer delegated cgroups, declare fallback (RECOMMENDED)

Publish one of four tiers: `cgroup-v2-delegated`, `cgroup-v2-root`,
`posix-rootless`, `unsupported`. The policy engine reads the tier and applies a
matching rule set. A workload whose hard requirement exceeds the tier is denied.

**Pros:** matches "where delegated"; works on the known VM; fail-closed at the
workload boundary; produces the exact capability evidence the roadmap needs.

**Cons:** three rule sets and contract tests; tier sprawl risk; the probe itself
must be tested and must not lie.

### Recommendation

**Option C — capability-tiered, probe-first.** Do not assume cgroups. Do not
present POSIX as equivalent. A workload above the declared tier is denied with a
stable reason code.

### Cheapest empirical test to decide

One disposable Linux VM, one read-only probe, no product code: read
`cgroup.controllers`, attempt a delegated subtree, write `memory.max`, confirm an
OOM kill is contained, check user D-Bus, test `PR_SET_PDEATHSIG` with and without
`setsid`, and record descriptor inheritance. **Decision matrix:** delegated
subtree works → `cgroup-v2-delegated`; only root-writable → `cgroup-v2-root`; no
cgroup but POSIX steps pass → `posix-rootless`; process-group containment fails →
`unsupported`.

### Exact owner decision question

> **Do you approve Option C (capability tiers), Option A (delegated cgroups only)
> or Option B (POSIX fallback only)?**

---

## 4. `R-04` — Destructive Storage Reclamation (`ARG-601..610`) and `disk-triage`

**Status:** `OPEN — BLOCKING`
**Blocks:** `S6`

### Context and ground truth

The spec is unambiguous: "No automatic destructive cleanup in initial release.
Dry-run only until explicit policy approval." (`SRC-V2-SPEC:12`).

The proposal defines a governed transaction, not a delete command: revalidate
path identity and lease ownership immediately before deletion; reject symlinks
and traversal; record an audit event (`SRC-V2-PROP` §5). The repository already
has `disk-triage`, which surveys read-only, categorizes candidates, deletes only
under an owner ruling, and never treats uncommitted work as a deletion candidate.

### Options

#### Option A — Permanently dry-run only; never delete

**Pros:** maximum safety; trivial to review; fully satisfies the initial-release
constraint.

**Cons:** does not deliver the epic; disk pressure remains a manual run; a
permanently unfinished row.

#### Option B — Dry-run default; destructive path only after a per-run owner ruling (RECOMMENDED)

M0 ships dry-run only. A later authorized mode executes a plan the owner ruled
on, with exact resolved-path identity, volume UUID, symlink and traversal
rejection, lease-status check, protected-class exclusion, byte verification and
an audit event per path. A kill switch returns to dry-run.

**Pros:** matches the spec and `disk-triage`; every deletion is attributable;
reuses an owner-trusted procedure.

**Cons:** needs a plan and approval artifact; human ruling limits throughput;
path-identity tests remain mandatory.

#### Option C — Policy-driven automatic eviction

**Pros:** highest automation; directly addresses disk pressure.

**Cons:** violates the spec's initial-release constraint; highest protected-data
risk; requires trust in lease and identity that is not yet validated.

### Recommendation

**Option B.** Keep M0 dry-run only. Authorize destructive execution later as a
plan-and-ruling transaction integrated with `disk-triage`, never as automatic
watermark eviction.

### Cheapest empirical test to decide

Create a disposable fixture with a regenerable target, a duplicate, an ambiguous
log set, a protected canary, a symlink to the canary, a hardlink, a superstring
path and a fake active lease. **Pass:** zero mutations in the survey; every
candidate classified; canary and leased path excluded; symlink and traversal
rejected; `du` versus `df` reconciliation printed. Then apply one ruled deletion
and verify exactly that path, the bytes, the audit event and idempotence.

### Exact owner decision question

> **Do you approve Option B (ruled `disk-triage` plan), Option A (never delete)
> or Option C (automatic eviction)?**

---

## 5. `R-05` — Concurrency Above One and Shared Writable Cache Trust Promotion

**Status:** `OPEN — BLOCKING`
**Blocks:** `S5`, `S6`

### Context and ground truth

The proposal is deliberately conservative: "Actual managed concurrency remains
one until validated" (`SRC-V2-PROP` §3); "Untrusted jobs cannot write trusted
cache" (`SRC-V2-PROP` §15). The validation run shows why: `CACHE-OS-003` rejects a
healthy daemon after a TZ change; `CACHE-SIM-003` reads an `lsof` error as "no
listener"; `CACHE-SIM-006` accepts a foreign cache by substring. `GATE-CONCURRENCY-LOCK`
passes, but a single managed lock is not evidence for multi-agent fairness.

### Options

#### Option A — Stay at concurrency 1 indefinitely

**Pros:** maximum safety; simplest reasoning; no shared-cache trust problem.

**Cons:** no throughput improvement; queue latency may worsen; the fabric is
never exercised.

#### Option B — Promote in stages: 2 workloads with isolated cache namespaces, then shared cache after poisoning tests (RECOMMENDED)

Stage B1: two managed workloads, each with an exclusive target and a per-workload
cache namespace; admission uses atomic reservations; a global lock protects the
reservation store, not the builds. Stage B2: promote a shared cache to a trusted
domain only after exact path and volume checks, TZ-stable provenance, fail-closed
listener inspection, L2 poisoning tests and an L3 pilot with correct hit
attribution.

**Pros:** matches one-to-validated-to-more; delivers measurable throughput at
concurrency 2 without shared-cache risk; each promotion has evidence and a
rollback.

**Cons:** two promotions and two gate sets; concurrency 2 still needs fairness,
aging and reconciliation; early wins are limited.

#### Option C — Concurrency 4+ and a shared writable cache immediately

**Pros:** fastest path to the throughput target; exercises the fabric early.

**Cons:** violates the proposal's own rule; shared writable cache without
poisoning evidence is a supply-chain risk; the known cache defects make
cross-trust contamination plausible.

### Recommendation

**Option B.** Concurrency 1 to 2 with isolated namespaces first; shared writable
cache is a separate later promotion requiring exact-path ownership, TZ-stable
provenance, fail-closed inspection and L2 poisoning tests.

### Cheapest empirical test to decide

Seed two isolated targets and two cache namespaces. Submit two ten-iteration
builds concurrently; inject a foreign superstring path, a symlinked cache, a
stale daemon marker, a mid-run `TZ=UTC` switch and an `lsof` failure. **Pass for
concurrency 2:** both builds complete, no cross-namespace hit, no lease overlap,
no protected path touched, and a third workload is denied cleanly. **Pass for
shared cache:** every injected case fails closed or falls back to uncached.

### Exact owner decision question

> **Do you approve Option B (concurrency 2 with isolated namespaces, separate
> shared-cache ruling), Option A (stay at 1) or Option C (4+ and shared cache
> now)?**

---

## 6. `R-06` — Remote Worker Fleet and P2 Experimental Toolchain Authorization

**Status:** `OPEN — BLOCKING`
**Blocks:** `S5`, `S6`

### Context and ground truth

The proposal places P2 technologies behind a separate opt-in pilot: "P2 | Blaze,
Tuist, Cranelift, parallel frontend, wild, cargo-faster | Separate opt-in pilot"
(`SRC-V2-PROP` §13). Remote workers are gated too: authenticated registration,
immutable commit dispatch, atomic capacity reservation, lease monitoring and
disconnect reconciliation (`SRC-V2-PROP` §14). "Never network-share active
targets."

The repository already defines the procedure: `adoption-evaluation` (pinned HEAD,
license and provenance review, re-measured runtime feasibility, fixed taxonomy)
and `preregistered-pilot` (census-first selection, frozen success and kill
criteria, owner-gated stages). Host reality: no remote worker is configured, and
Linux capabilities remain `UNVERIFIED`.

### Options

#### Option A — Defer all remote and P2 work

**Pros:** smallest safety surface; no cross-host trust problem; no license work.

**Cons:** leaves the execution-intelligence half absent; no path to offload.

#### Option B — One-at-a-time, evidence-gated pilots (RECOMMENDED)

Authorize one remote worker and one P2 toolchain pilot at a time, each with
`adoption-evaluation` at a pinned HEAD and a `preregistered-pilot` written before
the run. The first worker is a single Linux ARM64 worker for cross-arch
verification or a cache/Git mirror; the first P2 toolchain follows `R-01` and
`R-03`. Promotion only by a recorded ADR; rejection is a valid outcome.

**Pros:** exactly the repository's governance model; bounded blast radius;
comparable evidence; prevents fleet-by-default and tool accretion.

**Cons:** slow; one pilot at a time; ceremony; some candidates may fail for host
reasons unrelated to merit.

#### Option C — Broad fleet and all P2 tools now

**Pros:** fastest coverage; lots of data quickly.

**Cons:** violates "separate opt-in pilot"; unverified licenses and provenance;
no authenticated worker or quota enforcement exists; likely uninterpretable.

### Recommendation

**Option B.** One authenticated remote worker and one P2 toolchain pilot at a
time, each with frozen criteria and a kill condition; promotion only by recorded
ADR.

### Cheapest empirical test to decide

**Remote worker:** one disposable Linux VM, one authenticated channel, one
immutable commit dispatch, one bounded build with worker-local quotas, then kill
the channel mid-build. **Pass:** no orphaned workload, no shared writable target,
evidence tied to the commit SHA, lease expires and reconciles.
**P2 toolchain:** `adoption-evaluation` on one candidate at a pinned HEAD with
license texts and a re-measured feasibility check. **Pass:** a verdict from the
fixed taxonomy plus a null-hypothesis test; no installation.

### Exact owner decision question

> **Do you approve Option B (one-at-a-time pilots), Option A (defer all) or
> Option C (broad fleet and all P2 tools now)?**

---

## 7. Brief completeness check (Stage 3 exit)

| Ruling | Status | Blocks named | Options | Recommendation | Cheapest test | Owner question |
| --- | --- | --- | --- | --- | --- | --- |
| `R-01` | OPEN — BLOCKING | `S1`,`S2`,`S3`,`S4`,`S5` | A/B/C/D | A (hybrid) | Symmetric S0 spike | Yes |
| `R-02` | OPEN — BLOCKING | `S2`,`S3` | A/B/C | B (time-boxed) → A fallback | 61-test rerun | Yes |
| `R-03` | OPEN — BLOCKING | `S2`,`S4` | A/B/C | C (capability tiers) | Linux VM probe | Yes |
| `R-04` | OPEN — BLOCKING | `S6` | A/B/C | B (ruled plan) | Disposable fixture | Yes |
| `R-05` | OPEN — BLOCKING | `S5`,`S6` | A/B/C | B (staged) | Two-agent lab | Yes |
| `R-06` | OPEN — BLOCKING | `S5`,`S6` | A/B/C | B (one-at-a-time) | Worker plus adoption eval | Yes |

**No blocked stage may carry acceptance criteria or gate criteria until its
ruling lands.** The briefs are the deliverable at this point, not more detail
around the block. The machine-checked block above is byte-identical to
`matrix/roadmap-matrix.json` `rulings[]`; the linter fails if they diverge.
