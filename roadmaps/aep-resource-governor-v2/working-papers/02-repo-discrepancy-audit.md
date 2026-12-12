# Working Paper 02 — Repository Discrepancy Audit

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 02 of 06 (Stage 1 evidence)
**Prepared:** 2026-11-27
**Status:** COMPLETE — every discrepancy below was re-verified read-only against the cited source
**Hygiene:** public-safe. `SRC-*` aliases only. Zero raw private paths, zero host identifiers.
**Normative law:** `SRC-AEP-SKILLS` → `product-roadmapping` Law 1 (quote, never paraphrase) and Law 6 (probe, never assume).

---

## 0. Method and authority order

The proposal (`SRC-V2-PROP`, `SRC-V2-SPEC`) is a **design document**, not an audit. It says so itself:

> "No AEP repository audit or new benchmarks were performed." — `SRC-V2-PROP` §11
> "No repository edits, new tests or independent source verification in this proposal." — `SRC-V2-PROP` §20

The audit therefore compares **proposal intent** against **landed repository state** at `SRC-AEP-REPO` `origin/develop` = `f76892cb2c6dc5fea9c65b25cff4ff0ec9cbc946`, and against the authoritative validation report `SRC-CS-VAL-RPT`.

**Authority order used throughout the roadmap:**

1. Landed code at `f76892cb` — what exists.
2. `SRC-CS-VAL-RPT` — what was measured, including failures.
3. `SRC-AEP-OPS` decision records and operational contracts — what is governed.
4. `SRC-V2-PROP` and `SRC-V2-SPEC` — what is proposed.
5. Advisory material cited inside the proposal — motivation only.

Where (4) conflicts with (1)–(3), the roadmap records the conflict and does **not** silently adopt the proposal.

---

## 1. Repository state: local branch is stale and the default branch is `develop`

| Fact | Verified value | Evidence |
| --- | --- | --- |
| `origin/develop` | `f76892cb2c6dc5fea9c65b25cff4ff0ec9cbc946` | `SRC-AEP-REPO` |
| Local `develop` | `50ffe2a01da40db32660b0088399f5f1540a2883` | `SRC-AEP-REPO` |
| `origin/main` | `7a18641bd512fddf9b6d4869613d33b55149dd68` | `SRC-AEP-REPO` |
| Default branch | `develop` (`refs/remotes/origin/HEAD`) | `SRC-AEP-REPO` |
| Local `develop` behind | **75 commits** (`git rev-list --left-right --count develop...origin/develop` → `0	75`) | measured 2026-11-27 |
| Squash-merged PR subjects in that range | **73**, PR numbers `#94`–`#224` | measured 2026-11-27 |

**Discrepancy.** A roadmapping brief that cites "38 PRs ahead" understates the gap. The measured delta at `f76892cb` is 75 commits and 73 squash-merged PR subjects. Any plan built on local `develop` would reason about code dozens of changes old.

**Roadmap consequence.**

- All capability evidence cites `origin/develop` `f76892cb`, never local `develop` `50ffe2a0`.
- A stale local checkout is not evidence of "not implemented". Several items the proposal treats as future work are already merged (§3).
- The freshness rule applies: if implementation starts more than roughly 90 days after this roadmap, re-verify `origin/develop` and re-run the probes before elaborating the next stage.

---

## 2. The proposal assumes a Python greenfield build; the repository already has a Go runtime

### 2.1 Proposal's stated implementation posture

> "Use Python initially if compatible with repository conventions; profile before rewriting in Rust. Proposed modules: `resource-governor/{core,adapters,workloads,storage,cache,cli,tests}`, `integrations/{ralph,neurostrata,beads}`, `policies`, `benchmarks` and `validation`." — `SRC-V2-PROP` §10; `SRC-V2-SPEC:238`

The proposal's CLI is also greenfield:

| Proposed command family (`SRC-V2-PROP` §9) | Purpose |
| --- | --- |
| `resource doctor / inventory / status / top` | Discovery, capacity, attribution |
| `resource policy validate / forecast` | Schema validation and estimates |
| `run --profile … -- command` | Managed execution |
| `lease list / agent drain` | Reservation and backpressure |
| `cache status / storage scan / gc --dry-run` | Cache and reclamation preview |
| `benchmark run / validate safety` | Evidence and conformance |

### 2.2 What actually exists

`SRC-AEP-RUNTIME`, landed in `#124` (`6c98d713`):

- `go.mod:3` declares `go 1.27.4`.
- `cmd/aep/main.go:30-50` dispatches exactly six verbs: `version`, `info`, `boot`, `verify`, `supervisor`, `lock-test`.
- `internal/platform/process/process.go` defines a `ProcessGroup` contract: `Start`, `Wait`, `Kill`, `Pid`.
- `internal/platform/process/process_posix.go:28` **already** sets `Setpgid = true`.
- `process_posix.go:41-61` **already** implements descendant cleanup after normal leader exit and a **bounded drain** (`gracePeriod + 2s`) so a group escapee holding pipes cannot block `Wait` forever.
- `process_posix.go:68-95` **already** implements `terminateRemaining`: ESRCH fast path → SIGTERM → grace poll → SIGKILL.
- `process_windows.go:31` **already** routes `.cmd` and `.bat` through `batchWrap` (`launch.go`), and `process_windows.go:58-101` **already** creates a Job Object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, starts the child `CREATE_SUSPENDED`, assigns it to the job, then resumes.
- `internal/platform/lock/lock_posix.go` **already** implements `flock`-backed non-blocking and blocking locks; `internal/platform/memory/{memory_linux,memory_darwin,memory_windows}.go` **already** implement memory probes.
- `internal/verifier/runner/runner.go` **already** implements bounded verification with hash-chained receipts, tail caps, timeouts and memory floors.

### 2.3 The gap, stated precisely

| Area | Proposal assumption | Landed reality | Consequence |
| --- | --- | --- | --- |
| Language | Python first, modules under `resource-governor/` | Go 1.27.4 module with `cmd/aep` and `internal/platform/*` | `R-01`; a pure-Python control plane duplicates working, tested confinement code |
| Process containment | "process groups" as a future adapter | POSIX `Setpgid`, descendant cleanup and bounded drain; Windows Job Objects | The remaining gap is **supervision and policy**, not tree-kill |
| Locking | "atomic leases" as future work | `flock` file locks exist, but **no lease semantics**, no expiry, no ownership record | Lease layer is `DEFINED`, not `VERIFIED` |
| Memory | telemetry and admission future work | read-only memory probes exist; **no pressure telemetry, no reservations** | Admission remains `DEFINED` |
| CLI | six new command families | six unrelated verbs, no `resource` namespace | CLI integration is a real design decision, not a rename |
| Verifier | not addressed | Go runner exists but is **non-canonical** (§3.2) | Any new evidence path integrates with `scripts/mechanical_verify.py` |

**Roadmap consequence.** `R-01` is load-bearing. The roadmap does not assume "Python modules under `resource-governor/`" as a decided shape. It may assume the **capabilities** (process-group containment, job objects, file locks, memory probes) are `VERIFIED`, because the code exists and is cited. The control-plane **language and CLI integration** is `UNVERIFIED` until `R-01` lands.

**Law 1 note.** The proposal's module list is quoted verbatim. The roadmap must not present `resource-governor/{core,...}` as a discovered repository path; it does not exist at `f76892cb`.

### 2.4 Absence audit for later-stage packages

`SRC-AEP-REPO` `origin/develop` (`f76892cb`) has no `resource-governor/` tree and
no `cmd/aep` or `internal/` package for the later-stage capabilities. A read-only
tree search confirms the following negative results; keyword hits under
`reference/` are vendored reference projects, not AEP runtime code:

| Later-stage package | `git ls-tree -r --name-only origin/develop` result |
| --- | --- |
| Workload adapters, advisor, benchmark lab | No `internal/` or `cmd/aep` package; `benchmark*` hits are under `reference/` |
| Retention and reclamation | No `internal/` retention package; `retention*` hits are under `reference/` |
| Cache fabric | No capacity or trust-domain package; non-reference `cache` hits are test `__pycache__` files and a skill example |
| Remote workers and dashboard | No worker-fleet or dashboard package; the single `workerStatus` hit is under `reference/` |

This is the package-level absence half of Law 2 for the later-stage `DEFINED`
rows (`C-37`..`C-76`). It does not claim that no similarly named string exists;
it records that no landed AEP capability implements these packages.

---

## 3. Phase-0 and operations work has already landed

The proposal reads as if safety, verification and operations are greenfield. Several foundations are already merged on `origin/develop`.

### 3.1 MIT license

`LICENSE:1-3` is the MIT License, copyright 2026. Any adoption or provenance decision (`R-06`) inherits MIT-compatible obligations, not an unlicensed baseline.

### 3.2 Verifier of record is Python, not the Go runner

`docs/decisions/verifier-of-record.md:9`:

> "The canonical verifier for this repository is `scripts/mechanical_verify.py`."

`docs/decisions/verifier-of-record.md:17`:

> "`internal/verifier/runner/runner.go` is not canonical and must not be cited as the verifier of record."

**Discrepancy.** A roadmap that treats `internal/verifier/runner` as the verification substrate cites a non-canonical component. The Go runner is an execution primitive, not the repository's verifier of record.

**Roadmap consequence.** Gate evidence names `scripts/mechanical_verify.py` where repository verification is claimed. The Go runner is cited only as an execution or supervision primitive.

### 3.3 Boot gate is already fail-closed

`scripts/boot-gate.sh:20` states: "It never warns-and-continues." `:48` defines `fail()` to print `BOOT-GATE: <name> FAIL:` and exit 1 immediately. `:316-322` runs five checks in order: binaries, daemon, guards, gh-auth, policy. `:127` emits the machine-readable `BOOT-GATE-RESULT: POLICY-OK` token.

**Discrepancy.** The proposal's "fail closed on unknown safety-critical capabilities" aligns with existing practice, but the existing gate is **host-environment** gating (daemon, gh auth, policy blob), not **resource** gating. It can be reused as the pattern and wrapper (`ops/bin/cron-with-boot-gate.sh`), not as admission.

### 3.4 Operations and GitHub gateway

- `#222` (`11ac333b`) hardens ops scripts, adds crash evidence capture, wires the cron boot gate and fixes docs truth.
- `ops/bin/watchdog-backup.sh` exists as the canonical watchdog source; it never restarts the daemon itself.
- `#219` (`c410b0ad`) and `#223` (`4ec63302`) harden `tools/ghg` and add a sticky head-SHA PR comment.
- `#136` (`c9322583`) adds optional OpenTelemetry spans to `ghg` and `scripts/orch`, default-off and allowlist-only attributes.

**Roadmap consequence.** Telemetry plumbing (`SRC-AEP-OPS`, `SRC-AEP-ORCH`) is partially `VERIFIED`. The roadmap reuses the allowlist and opt-in pattern rather than inventing a new event bus. It does not claim a resource-event schema exists; none does.

---

## 4. Orchestration: `backlog.py` is absent, `scripts/orch` is a dry-run, and NeuroStrata is external-only

### 4.1 `backlog.py` is absent

Repo-wide tree search at `f76892cb` finds **no** `backlog.py`. The only `backlog*` matches are documentation (`docs/plan/aep-backlog-v1.1.*`, a vendored `reference/esf/docs/backlog/phase-2.md`).

`README.md:75` records the Ralph task-listing helper as **Absent**:

> "none — repo-wide filename search (including `reference/`) finds no such helper."

**Discrepancy.** `ralph_loop` documentation references `<HOME>/workspace/ralph/bin/backlog.py next` (`SRC-AEP-SKILLS` → `ralph_loop`). That helper is a **VM-side deployed artifact**, not repository code.

**Roadmap consequence.** The proposed `ARG-401..409` Ralph contract cannot integrate with a repository `backlog.py`. It must either define a new adapter contract against the deployed helper or integrate at the backlog-file boundary (`backlog.md`). This remains an open design point, not a decided integration.

### 4.2 `scripts/orch` is Stage-1 dry-run only

`scripts/orch/cli.py:1-19`:

> "Dry-run CLI for the orchestrator (Stage 1 verbs)."
> "Stage 1 spawns no agent and writes to no tracker: both adapters' write methods still raise."

`docs/orchestration-stage1-dryrun.md:1-6` calls it a "Stage 1 acceptance — dry-run record" and a pre-registered comparison.

**Discrepancy.** The proposal's orchestration layer ("Ralph, backlog, agent teams: submit resource requests") assumes a live scheduler. There is no live scheduler: `scripts/orch` selects and reports, but does not dispatch or write.

**Roadmap consequence.** `S5` does not claim a live admission integration point. The integration is `DEFINED` against the dry-run CLI's read-only boundary. A live dispatcher is future work gated by `R-05`.

### 4.3 `ralph_loop` has an interim no-inscription rule

`#210` (`f011a8ab`) adds an "interim no-inscription rule, verifier-only status law" to `ralph_loop`.

**Roadmap consequence.** Any roadmap step that couples resource outcomes to Ralph's durable memory must respect the interim rule. The rule is an operational constraint, not a proposal detail; it is cited if the roadmap claims Ralph will persist resource decisions.

### 4.4 NeuroStrata is external-only and absent on the reference host

`README.md:81` marks the NeuroStrata engine, memory store, model cache, beads, open-code-review, open-connector and scheduler **External-only**.

`SRC-ENV-MAC` `P-07` confirms `neurostrata-mcp` is **not** on the local PATH.

**Discrepancy.** The proposal's "Knowledge plane: NeuroStrata profiles..." reads as an available dependency. It is available only on the deployed Linux VM, and even there the daemon runs under `nohup` because there is no user D-Bus (`README.md:120`).

**Roadmap consequence.** The control plane must work with the knowledge plane absent — already a mandatory constraint (`SRC-V2-SPEC:9`). Any criterion that requires live NeuroStrata is `L3` at best and must name the deployed-VM precondition. Local development cannot depend on it.

---

## 5. The cargo-safe v3.2 performance baseline is invalidated by the authoritative run

### 5.1 What the proposal claims

`SRC-V2-PROP` §1 and §17 report:

- v3.1 median `1.58 s` versus v3.2 median `1.81 s`;
- "230 ms overhead";
- "three-run-per-version comparison with fixed ordering";
- "`1.58 → 1.81 s`, 14.56% slower; investigate; `<2 s` met".

The proposal itself labels the comparison **preliminary** (`SRC-V2-PROP` §17: "Fixed-order n=3 supervisor comparison is preliminary"). The `230 ms / 14.56%` figures are **preliminary historical proposal context**, never live evidence.

### 5.2 What the authoritative 61-test run found

`SRC-CS-VAL-RPT`:

- `verdict = BLOCKED`.
- `61` tests: `CONFIRMED_PASS=44`, `CONFIRMED_FAIL=8`, `EXPECTED_FAIL=5`, `EXPECTED_LIMITATION=4`, `ERROR=0`.
- 13 gates; blocker gates `GATE-ENV-FINGERPRINT` and `GATE-FINGERPRINT` fail.
- `profile_metrics` are measured over 5 iterations, not 3.
- Bundle SHA-256 `70dd4348d3d5f44c606468194ff5e09eb413425842032f3f4d9304e4be294b49` re-verified.

**The eight confirmed defects:**

| Test | Severity | Verified defect | Roadmap lesson |
| --- | --- | --- | --- |
| `REG-ENV-001` | blocker | `environment()` injects `RUSTC_WORKSPACE_WRAPPER` as an **empty string**; Cargo treats presence as a fingerprint input | Never set a safety/toolchain variable to `""` to mean "unset" |
| `REG-ENV-002` | major | `RUSTC_WRAPPER` is also injected empty | Same root cause; fix with `pop(..., None)` |
| `FP-OS-001` | blocker | Spurious rebuild and binary change **+16 bytes** (`190617424 → 190617440`) with a new SHA-256 under Cargo 1.100.0 | Identity-bearing evidence asserts **byte identity**, not "build succeeded" |
| `SIG-OS-004` | major | SIGTERM-to-exit stalled **1889.7 ms** because `p.wait(timeout=2.0)` is retried across the signal (PEP 475); target 500 ms | Signal cancellation uses a **wakeup pipe / self-pipe**, not a blocking retry loop |
| `CACHE-OS-003` | major | `TZ=UTC` rewrites `ps -o lstart=` and makes `cache_ready()` reject a healthy, unchanged daemon | Provenance timestamps are **epoch-based and `TZ=UTC`-normalised at both write and read** |
| `CACHE-SIM-003` | major | `lsof` `rc=1` with non-empty stderr is silently treated as "no listener"; `daemon_identity()` returns `None` | Unknown inspection results **fail closed**, never degrade to "absent" |
| `CACHE-SIM-006` | minor | Cache-path check accepts a foreign path that merely **contains** the managed path as a substring | Ownership checks use **exact resolved-path equality**, never substring |
| `PERF-OS-002` | major | Cached-build preflight **286.5 ms** (152.2 ms inspect delta + 134.2 ms cache verify), full attributed **339.2 ms**, against a **150 ms** budget | Preflight must be measured, cached and budgeted; repeated `diskutil`, `lsof` and `ps` calls dominate |

### 5.3 Why this matters to the roadmap

1. **The 1.81 s and 230 ms baseline cannot be used as evidence of acceptable overhead.** It compares warm runs and masks a blocker that forces a full rebuild on first invocation after a v3.1 build (`SRC-CS-FINDINGS` §2A.3, §2A.6).
2. **"<250 ms and ≤10% relative" is not met.** The authoritative cached preflight is `286.5 ms`; the full-build attribution is `339.2 ms`. The proposal's own release contract (`SRC-V2-PROP` §20) would fail.
3. **Eight defects are design lessons, not implementation trivia.** They map to **seven** ADR invariants: unset-versus-empty, byte identity, wakeup-pipe cancellation, epoch provenance, fail-closed inspection, exact-path ownership and preflight budget.
4. **`R-02` is a real fork in the road.** Either remediate to `v3.2.1` and re-run all 61 tests, or freeze `v3.2` as evidence-only and build the new control plane without claiming its performance. The roadmap cannot do both silently.

**Roadmap consequence.** Every performance criterion cites `SRC-CS-VAL-RPT` and states its execution mode (`ACTUAL_OS`, `ISOLATED_OS`, `SIMULATED`, `STATIC_AUDIT`). A simulated pass never counts as an actual-OS pass.

### 5.4 TZ asymmetry: deployed scripts and repository scripts disagree in opposite directions

The citation must not flatten two different artefacts:

- `SRC-AEP-OPS` `docs/daemon-lifecycle-contract.md` §6 Gap 2 describes the **deployed VM scripts**: the deployed watchdog pins `TZ=UTC`, and the deployed reaper uses ambient `TZ`.
- The **repository** `ops/bin/` at `f76892cb` reverses this: `watchdog-backup.sh:75` uses ambient `TZ`, while the retired `idle-reaper.sh:41` pins `TZ=UTC`.

Both statements are true of different artefacts. The lesson is not "watchdog pins UTC"; it is that **timezone provenance must be explicit at both write and read, and the deployed and repository scripts are not the same files**. `CACHE-OS-003` is the same failure class in the cargo-safe supervisor.

---

## 6. Host and Linux environment reality

`SRC-ENV-MAC` (2026-11-27):

| Capability | State | Consequence |
| --- | --- | --- |
| Go 1.27.4 | present | Go runtime path is buildable |
| Python 3.15.2 | present | Python path is buildable |
| Cargo 1.100.0 | present | The fingerprint defect is reproducible |
| sccache 0.20.1 | present, live daemon | Cache provenance tests can run; do not disturb |
| `bd` | **absent** | Boot-gate binary check cannot pass locally |
| `ocr` | **absent** | Review tooling is external-only |
| `neurostrata-mcp` | **absent** | Knowledge plane cannot be exercised locally |
| `podman` | **absent** | Rootless OCI path unproven |
| `cargo-nextest` | **absent** | V2 P0 test-execution recommendation is not installed |
| `hyperfine` | **absent** | Benchmark harness recommendation is not installed |
| `bacon` | **absent** | Native developer loop recommendation is not installed |
| `mold`, `lld` | **absent** | Linux linker recommendation is unproven locally |
| Docker CLI | present | CLI presence is not a validated runtime |
| APFS Build volume | present, UUID placeholder | Matches the validation profile expectation |
| Descriptor soft/hard | `1048576` / `unlimited` | Current shell exceeds 16,384; child inheritance is still unproven |

**Linux target:** cgroups v2, delegated subtree, `/proc` pressure and systemd/user D-Bus are all `UNVERIFIED`. `README.md:120` records no user D-Bus on the deployed VM. The proposal's "Linux cgroups v2 where delegated" is therefore an **intended** enforcement path, not a verified one.

**Roadmap consequence.** `R-03` must probe before any Linux criterion is written. Tool-presence gaps also mean V2 P0/P1 recommendations (`nextest`, `hyperfine`, `bacon`, `mold`, `lld`) are **adoption candidates**, not baseline capabilities. They belong to `R-06` or adoption evaluation, not to a "P0 baseline" row that assumes installation.

---

## 7. `AGENTS.md` governance rules bind the implementation

`SRC-AEP-OPS` → `AGENTS.md:7-13`:

| Rule | Exact requirement | Roadmap consequence |
| --- | --- | --- |
| Conventional Commits | `type(scope): imperative summary` for every commit and PR title | Every implementation task's commit message is constrained |
| Branch naming | `type/scope-short-description`, matching commit type and scope | Worktrees and branches in the plan follow it |
| Own identity | Commit with your own identity; bots use configured `user.name` and `user.email`; **no** hardcoded address | No shared bot identity |
| Loop guards | Plans that change autonomous-loop guards (iterations, strikes, leases) must change **code plus tests, not prompts alone** | Lease and supervision work is code plus tests; a prompt-only change is non-compliant |
| Signatures | Every PR body and every review or issue comment ends with a local name, or the configured fallback | All generated PR and comment text is signed |
| Focus | Keep changes focused; do not rewrite shared history; never bypass branch protection | Roadmap tasks must be small and reviewable |

**Discrepancy.** The proposal's agent contract asks for "ADR, small patch, tests, raw evidence, rollback" but does not mention the repository's identity, signature or branch rules. A roadmap that omits them produces non-mergeable work.

**Roadmap consequence.** Every implementation stage's definition of done includes: Conventional Commit, compliant branch name, own identity, signed PR or comment, code plus tests for guard changes, no history rewrite.

---

## 8. Summary table

| # | Discrepancy | Severity for roadmap | Ruling / stage affected |
| --- | --- | --- | --- |
| 1 | Local `develop` 75 commits behind `origin/develop`; default branch `develop` | High — stale evidence | All stages; freshness rule |
| 2 | Proposal assumes Python greenfield; Go runtime and containment already exist | High — architecture fork | `R-01`; `S1`–`S5` |
| 3 | Phase-0 and ops already landed; verifier-of-record is Python, not the Go runner | Medium — avoid duplicate work | `S1`, `S2` gates |
| 4 | `backlog.py` absent; `scripts/orch` dry-run only; NeuroStrata external-only | High — integration assumptions | `S5`; `R-05` |
| 5 | cargo-safe baseline `BLOCKED`; 8 defects; 286.5/339.2 ms versus 150 ms | Blocker — invalid performance claim | `R-02`; `S3`, `S4` |
| 6 | Tool gaps and Linux capabilities unverified | High — criteria would be fiction | `R-03`, `R-06`; `S2`, `S4` |
| 7 | `AGENTS.md` identity, branch, commit and signature rules | Medium — mergeability | Every implementation task |
| 8 | "212 GiB recovered" and advisory speedups are not independently re-verified | Medium — evidence grade | Motivation only; never a gate |

**Claims deliberately not promoted to evidence:**

- `~212 GiB` recovered and `19 targets / 97.36 GiB` — prior terminal experiments, not re-measured in `SRC-CS-VAL-RPT`.
- Blaze/Helix, mold/Chromium, Tuist/Codex and Cranelift percentages — explicitly marked unverified or supplied (`SRC-V2-PROP` §17).
- "≥95% attribution", "≥90% reduction" and "≥30% throughput" — product targets, not achieved results (`SRC-V2-PROP` §9).

These may motivate a pilot; they may not discharge a gate.

---

## 9. Read-only verification log

All commands below were executed against the object database; no checkout, pull or clean was performed. `$AEP` is a shell variable resolving to the repository root and is not reproduced here.

| Check | Command | Observed |
| --- | --- | --- |
| Ref SHAs | `git -C "$AEP" rev-parse origin/develop develop origin/main` | `f76892cb…`, `50ffe2a0…`, `7a18641b…` |
| Default branch | `git -C "$AEP" symbolic-ref refs/remotes/origin/HEAD` | `refs/remotes/origin/develop` |
| Ahead/behind | `git -C "$AEP" rev-list --left-right --count develop...origin/develop` | `0	75` |
| PR subjects in range | `git -C "$AEP" log --format=%s develop..origin/develop \| grep -cE '\(#[0-9]+\)$'` | `73` |
| Go version | `git -C "$AEP" show origin/develop:go.mod` | `go 1.27.4` |
| Verifier of record | `git -C "$AEP" show origin/develop:docs/decisions/verifier-of-record.md` | canonical = `scripts/mechanical_verify.py`; runner non-canonical at `:17` |
| `backlog.py` absence | `git -C "$AEP" ls-tree -r --name-only origin/develop \| grep -E 'backlog\.py'` | no match |
| Orchestrator scope | `git -C "$AEP" show origin/develop:scripts/orch/cli.py` | `:18-19` "spawns no agent and writes to no tracker" |
| Ops commit | `git -C "$AEP" log -1 --format='%h %s' 11ac333b` | `#222` ops hardening |
| Phase-0 commit | `git -C "$AEP" log -1 --format='%h %s' f9dcd636` | `#163` Phase-0 week-1 slice |
| Validation verdict | parse `SRC-CS-VAL-RPT` | `BLOCKED`, 44/8/5/4/0 |
| Bundle digest | `shasum -a 256` on the bundle | `70dd4348…294b49` |
| Live cache daemon | `pgrep -fl sccache` | one daemon, PID placeholder, unchanged |

**Non-mutation confirmation:** the AEP worktree HEAD remained `50ffe2a0`; `origin/develop` remained `f76892cb`; the pre-existing untracked files in the AEP worktree were unchanged; the live cache daemon was not signalled, restarted or reconfigured.
