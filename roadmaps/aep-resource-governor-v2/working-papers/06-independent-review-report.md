# Working Paper 06 — Phase 4 Independent Review Report

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 06 of 06 (Phase 4 independent review)
**Prepared:** 2026-11-27
**Reviewer:** fresh independent reviewer, zero prior authoring context
**Normative skills:** `SRC-AEP-SKILLS` → `product-roadmapping` (Law 4, Stage 8 semantic half), `planning-wringer` (Phase 4)
**Hygiene:** public-safe. `SRC-*` aliases and symbolic placeholders only. No raw private path, volume path, package-manager prefix, mDNS host name, APFS UUID or live PID appears in this paper.

---

## 1. Independent verdict

**`APPROVED-WITH-CHANGES`**

The package is structurally sound and the `S0` slice is genuinely unblocked. The
linter independently re-declares the source set, the ruling lifecycle, depth
counts, gate provenance, CSV parity and hygiene; it passes, and its 16 mutation
self-tests all bite. The HTML is a valid standalone rendering of the same matrix.
The repository, the reference binaries and the live cache daemon were not mutated.

The changes required are semantic, not structural:

1. Two `VERIFIED` capability rows (`C-01`, `C-02`) overclaim what the cited
   repository evidence actually proves. Both can be fixed by narrowing the title
   or moving the row to `DEFINED`; neither change unblocks or blocks a stage,
   because `DEFINED` capabilities may still seed features.
2. All 17 acceptance criteria share one generic evidence pointer that does not say
   what the individual criterion claims (Law 4's evidence half).
3. Two acceptance criteria have a failure witness that the `S0` plan's own test
   does not actually bite (`AC-01` can skip; `AC-12`'s v3.1 branch is untested).

No `BLOCKER` was found. `G-01` should not be ruled until the five `MAJOR` findings
in §6 are fixed or explicitly overruled in writing by the synthesizer.

---

## 2. Ground truth re-opened (never the authoring summaries)

| Alias | What was re-opened | Method |
| --- | --- | --- |
| `SRC-V2-PROP` | Full proposal extraction, V1 §1–10 and V2 §11–20 | Read end to end |
| `SRC-V2-SPEC` | Full agent implementation mandate, lines 1–408 | Read end to end, line-addressed |
| `SRC-AEP-REPO` | `origin/develop` at `f76892cb` | Read-only `git show` / `git ls-tree` |
| `SRC-AEP-RUNTIME` | `cmd/aep/main.go`, `internal/platform/{process,lock,memory}`, `internal/verifier/runner/runner.go`, `go.mod` | Line-addressed `git show` |
| `SRC-AEP-ORCH` | `scripts/orch/{cli,engine,claims,telemetry}.py` | Line-addressed `git show` |
| `SRC-AEP-OPS` | `AGENTS.md`, `docs/decisions/verifier-of-record.md`, `scripts/boot-gate.sh`, `scripts/mechanical_verify.py`, `ops/bin/*`, `docs/daemon-lifecycle-contract.md`, `.github/workflows/ci.yml`, `README.md` | Line-addressed `git show` |
| `SRC-CS-VAL-RPT` | `reports/validation-report-20261126-184705.json` | Parsed counts, results, gates, deficiencies, profile metrics |
| `SRC-CS-FINDINGS` | Findings / acceptance criteria documents | Opened on disk |
| `SRC-ENV-MAC` | Probe record `P-01`..`P-15` | Re-read against the live host |
| Package | All 15 files under the package root | Read before this paper was written |

The reference supervisor is still `verdict: BLOCKED` with `44` confirmed passes,
`8` confirmed failures, `5` expected failures, `4` expected limitations and `0`
errors. The audited v3.2 subject still hashes to
`c94f117c3890c6c85323be3b3500d628452bc729d7ff7336fd2c3d5ca17f709e`, and the v3.1
rollback binary is still present.

---

## 3. Semantic sample ledger

### 3.1 Capability rows — 100% (81/81)

Every row below was re-read against its cited source. `P` = status and evidence
pass; all `DEFINED` rows also rely on the package-level absence-proof note in
§3.1.1. `F1` = `M-01`, `F2` = `M-02`, `n1` = the `SRC-V2-SPEC:15` finding in §6.

| ID | Stage | Status | Verdict |
| --- | --- | --- | --- |
| `C-01` | S0 | VERIFIED | F1 |
| `C-02` | S0 | VERIFIED | F2 |
| `C-03` | S0 | DEFINED | P |
| `C-04` | S0 | DEFINED | P |
| `C-05` | S0 | DEFINED | P |
| `C-06` | S0 | DEFINED | P |
| `C-07` | S0 | DEFINED | P |
| `C-08` | S0 | DEFINED | P |
| `C-09` | S0 | DEFINED | P |
| `C-10` | S0 | VERIFIED | P |
| `C-11` | S0 | DEFINED | n1 |
| `C-12` | S0 | DEFINED | P |
| `C-13` | S0 | DEFINED | P |
| `C-14` | S0 | DEFINED | P |
| `C-15` | S0 | DEFINED | P |
| `C-16` | S0 | DEFINED | P |
| `C-17` | S0 | VERIFIED | P |
| `C-18` | S0 | DEFINED | P |
| `C-19` | S0 | DEFINED | n1 |
| `C-20` | S1 | DEFINED | P |
| `C-21` | S1 | DEFINED | P |
| `C-22` | S1 | DEFINED | P |
| `C-23` | S1 | DEFINED | P |
| `C-24` | S1 | DEFINED | P |
| `C-25` | S1 | DEFINED | P |
| `C-26` | S1 | DEFINED | P |
| `C-27` | S1 | DEFINED | P |
| `C-28` | S2 | DEFINED | P |
| `C-29` | S2 | VERIFIED | P |
| `C-30` | S2 | DEFINED | P |
| `C-31` | S2 | DEFINED | P |
| `C-32` | S2 | DEFINED | P |
| `C-33` | S2 | DEFINED | P |
| `C-34` | S2 | VERIFIED | P |
| `C-35` | S2 | DEFINED | P |
| `C-36` | S2 | DEFINED | P |
| `C-77` | S2 | UNVERIFIED | P |
| `C-37` | S3 | DEFINED | P |
| `C-38` | S3 | DEFINED | P |
| `C-39` | S3 | DEFINED | P |
| `C-40` | S3 | DEFINED | P |
| `C-41` | S3 | DEFINED | P |
| `C-42` | S3 | DEFINED | P |
| `C-43` | S3 | DEFINED | P |
| `C-44` | S3 | DEFINED | P |
| `C-45` | S3 | DEFINED | P |
| `C-46` | S3 | DEFINED | P |
| `C-47` | S3 | DEFINED | P |
| `C-48` | S3 | DEFINED | P |
| `C-49` | S3 | DEFINED | P |
| `C-50` | S3 | DEFINED | P |
| `C-51` | S4 | DEFINED | P |
| `C-52` | S4 | DEFINED | P |
| `C-53` | S4 | DEFINED | P |
| `C-54` | S4 | DEFINED | P |
| `C-55` | S4 | DEFINED | P |
| `C-ns-sync` | S4 | DEFINED | P |
| `C-78` | S4 | UNVERIFIED | P |
| `C-56` | S5 | DEFINED | P |
| `C-57` | S5 | DEFINED | P |
| `C-58` | S5 | DEFINED | P |
| `C-59` | S5 | DEFINED | P |
| `C-60` | S5 | DEFINED | P |
| `C-61` | S5 | DEFINED | P |
| `C-62` | S5 | DEFINED | P |
| `C-63` | S5 | DEFINED | P |
| `C-64` | S5 | DEFINED | P |
| `C-65` | S5 | DEFINED | P |
| `C-66` | S5 | DEFINED | P |
| `C-79` | S5 | UNVERIFIED | P |
| `C-80` | S5 | UNVERIFIED | P |
| `C-67` | S6 | DEFINED | P |
| `C-68` | S6 | DEFINED | P |
| `C-69` | S6 | DEFINED | P |
| `C-70` | S6 | DEFINED | P |
| `C-71` | S6 | DEFINED | P |
| `C-72` | S6 | DEFINED | P |
| `C-73` | S6 | DEFINED | P |
| `C-74` | S6 | DEFINED | P |
| `C-75` | S6 | DEFINED | P |
| `C-76` | S6 | DEFINED | P |

**Status tally:** 6 `VERIFIED`, 71 `DEFINED`, 4 `UNVERIFIED`, 81 total. Matches the
matrix and `README.md` §Verification.

**No feature links an `UNVERIFIED` capability.** Independently re-checked: `C-77`,
`C-78`, `C-79` and `C-80` appear in no `features[].links`. The lint's
`FEAT-UNVERIFIED` check also passes.

**Verified rows opened directly:**

- `C-10` — the 61-case corpus is real: `counts.total=61`,
  `CONFIRMED_PASS=44`, `CONFIRMED_FAIL=8`, `EXPECTED_FAIL=5`,
  `EXPECTED_LIMITATION=4`, `ERROR=0`.
- `C-17` — `docs/decisions/verifier-of-record.md:9` names
  `scripts/mechanical_verify.py` canonical; the Go runner is non-canonical at
  `:17`. `AGENTS.md:7-13` carries the commit/branch/identity rules.
- `C-29` — `internal/platform/process/process_posix.go:28` sets `Setpgid = true`;
  `:41-61` implements bounded descendant cleanup; `:68-95` implements
  SIGTERM → grace → SIGKILL. `process_windows.go:31,58-101` implements the Job
  Object path.
- `C-34` — `internal/verifier/runner/runner.go:27-45,265-275` implements
  hash-chained `CommandReceipt` records.

#### 3.1.1 Cross-cutting note on `DEFINED` rows

For the 71 `DEFINED` rows, the design authority is present (the named
`SRC-V2-PROP` section, `SRC-V2-SPEC:396`, or `SRC-AEP-SKILLS`). The *absence*
half of Law 2's `DEFINED` definition is proved at package level in
`working-papers/02-repo-discrepancy-audit.md` §2.2–§2.3 for the runtime,
containment, locking, memory, CLI and verifier, but it is not repeated on each
row. That is a documentation weakness, not a status error, because `DEFINED`
remains a legal seeding state. Recorded as `m-10`.

### 3.2 Identity/Safety-bearing rows — 100% of `AC-*`, `G-01`, `R-01`..`R-06`

All 17 acceptance criteria are `safety_bearing: true` and `eval_level: L2`, which
satisfies the Stage 5 floor. Every witness is observable in principle. The last
column is the part lints cannot see: whether the `S0` plan's own test actually
bites it.

| AC | Safety / eval | Witness observable | Bitten by plan task | Note |
| --- | --- | --- | --- | --- |
| `AC-01` | true / L2 | Yes | **No** | Test skips when the attestation is absent (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:164-175`, skip at `:168`) |
| `AC-02` | true / L2 | Yes | Yes | `test_rg_s0_writetrap.py:1210-1224` |
| `AC-03` | true / L2 | Yes | Yes | `test_rg_s0_readonly.py:246-253` |
| `AC-04` | true / L2 | Yes | Yes | `test_rg_s0_schema.py:335-338` |
| `AC-05` | true / L2 | Yes | Yes | `test_rg_s0_manifest.py:415-426` |
| `AC-06` | true / L2 | Yes | Yes | `test_rg_s0_schema.py:329-333` |
| `AC-07` | true / L2 | Yes | Partial | Offline test exercises probes and backpressure but not `validate_document` (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:1127-1133`) |
| `AC-08` | true / L2 | Yes | Yes | `test_rg_s0_identity.py:1146-1149` |
| `AC-09` | true / L2 | Yes | Yes | `test_rg_s0_seed.py:493-501` |
| `AC-10` | true / L2 | Yes | Yes | `test_rg_s0_r01.py:649-657` |
| `AC-11` | true / L2 | Yes | Yes | `test_rg_s0_r03.py:718-728` |
| `AC-12` | true / L2 | Yes | **Partial** | Wrong-hash branch bites; v3.1 rollback branch is never asserted (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:579-584`) |
| `AC-13` | true / L2 | Yes | Yes | `test_orch_backpressure.py:795-804` |
| `AC-14` | true / L2 | Yes | Partial | Missing-artifact branch bites; "no producing task" branch is not tested (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:999-1003`), though `L-07` covers the matrix |
| `AC-15` | true / L2 | Yes | Yes | `test_rg_s0_adr.py:864-872`; the `check_adr.py` command also runs on the real ADR |
| `AC-16` | true / L2 | Yes | Yes | `test_rg_s0_catalog.py:1060-1067` |
| `AC-17` | true / L2 | Yes | Partial | ID presence bites; the per-defect "reproduction / root cause / fix / test" branch is not tested (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:931-938`) |

**`G-01` gate row.** Verified directly:

- `G-01` links `S0`, `FN-12` and 11 of the 17 ACs. It omits `AC-02`, `AC-03`,
  `AC-06`, `AC-07`, `AC-08` and `AC-16` even though its 15 named artifacts
  include the write-trap, host-probe, offline/identity and catalog evidence
  (`matrix/roadmap-matrix.json:4305-4329`). Recorded as `m-09`.
- All 15 `evidence_artifacts` have an explicit `FN` producer, one producer per
  artifact:

| Artifact | Producer |
| --- | --- |
| `reports/s0-gate-bundle.json` | `FN-12` |
| `reports/s0-host-probe.json` | `FN-02` |
| `reports/s0-storage-inventory.json` | `FN-02` |
| `reports/s0-r01-probe.json` | `FN-07` |
| `reports/s0-r03-probe.json` | `FN-08` |
| `reports/s0-orch-backpressure.log` | `FN-09` |
| `reports/s0-baseline-integrity.json` | `FN-06` |
| `reports/s0-seed-corpus-check.json` | `FN-05` |
| `reports/s0-adr-check.json` | `FN-10` |
| `reports/s0-defect-spec-check.json` | `FN-11` |
| `reports/s0-catalog-provenance.json` | `FN-13` |
| `reports/s0-offline-identity.log` | `FN-14` |
| `reports/s0-write-trap.log` | `FN-15` |
| `reports/s0-manifest-negative-tests.log` | `FN-04` |
| `reports/s0-ci-lint.log` | `FN-16` |

(`FN-01` additionally produces `reports/s0-worktree-attestation.json`, which is
not in the gate list. It is the witness for `AC-01`, so the gate does not
independently verify `AC-01`. Folded into `m-09`.)

**Rulings `R-01`..`R-06` parity.**

| Ruling | Matrix `status` / `blocks_stages` | WP03 canonical block | Roadmap §5 | ADR-0001 |
| --- | --- | --- | --- | --- |
| `R-01` | `OPEN` / S1,S2,S3,S4,S5 | identical | identical | named; deferred (`:56, :75, :247, :346`) |
| `R-02` | `OPEN` / S2,S3 | identical | identical | named (`:75`) |
| `R-03` | `OPEN` / S2,S4 | identical | identical | named; deferred (`:86, :172`) |
| `R-04` | `OPEN` / S6 | identical | identical | carried by the `R-01..R-06` range; not individually named |
| `R-05` | `OPEN` / S5,S6 | identical | identical | carried by the range; not individually named |
| `R-06` | `OPEN` / S5,S6 | identical | identical | named; deferred (`:175`) |

The WP03 embedded block is byte-equal after JSON parsing (`L-12` passes). The
roadmap §5 titles, recommendation letters and blocked-stage lists match the
matrix. `ADR-0001` does not restate per-ruling options by design; it carries the
same six IDs and the same `OPEN` status. No contradiction was found. The absence
of individual `R-04`/`R-05` discussion in the ADR is recorded as `m-06`.

### 3.3 Verifier-selected sample of remaining rows — 45/123 = 36.6%

The remaining population is `78 F + 8 MOD + 15 UC + 16 FN + 6 KILLED = 123`
rows. I selected **45** rows, spread across `S0`..`S6` and `GLOBAL`, for a sample
rate of **36.6%**, above Law 4's 25% floor. Selection was made by the reviewer,
not taken from the authoring papers.

| Stage | Sampled IDs | Count |
| --- | --- | --- |
| `S0` | `F-01`, `F-04`, `F-06`, `F-09`, `F-11`, `F-13`, `F-15`; `UC-01`, `UC-06`, `UC-11`, `UC-14`; `FN-01`, `FN-05`, `FN-09`, `FN-12`, `FN-16` | 16 |
| `S1` | `F-17`, `F-20`, `F-23`; `MOD-01`, `MOD-04`, `MOD-08` | 6 |
| `S2` | `F-27`, `F-30`, `F-34`, `F-37` | 4 |
| `S3` | `F-38`, `F-42`, `F-45`, `F-49`, `F-51` | 5 |
| `S4` | `F-52`, `F-55`, `F-ns-sync` | 3 |
| `S5` | `F-57`, `F-61`, `F-65`, `F-67` | 4 |
| `S6` | `F-68`, `F-71`, `F-74`, `F-76` | 4 |
| `GLOBAL` | `KILLED-01`, `KILLED-04`, `KILLED-05` | 3 |
| **Total** | | **45** |

Per family: features 30/78, modules 3/8, use cases 4/15, functions 5/16, killed
3/6.

**Sample findings.**

- `F-01` repeats the `C-01` "process discovery" overclaim; the cited
  `cmd/aep/main.go:30-50` is command dispatch plus host `info`, and
  `scripts/boot-gate.sh` checks a daemon through `neurostrata-mcp status`, not a
  process listing. See `M-01`.
- `F-23` claims the unified `ADMIT`/`DEFER`/`DENY`/`ESCALATE` taxonomy and the
  `0/2/3/4/5/6/7/8` exit codes. `SRC-V2-SPEC:10-12` does not define that
  taxonomy; `ADR-0001:182-200` does. The row cites the spec, not the design
  authority. See `m-07`.
- `UC-01`, `UC-06`, `UC-11` and `UC-14` all carry the same generic pointer. For
  `UC-11` the pointer omits `SRC-V2-PROP` §4, the only section that discusses
  deferral and bounded retries. For `UC-14` it omits `SRC-AEP-OPS`
  `README.md:120` and `SRC-ENV-MAC` §3.1. See `m-01`.
- `FN-01` cites `SRC-V2-SPEC:15`, which is a blank line in the spec; the
  "Required outputs per milestone" text is at `:17`. It also cites
  `scripts/orch/claims.py:1-60`, but `lane_name_for` begins at `:61`. See
  `n1` and `m-08`.
- `FN-12` repeats the `SRC-V2-SPEC:15` blank-line pointer. See `n1`.
- `F-20`'s "two-stage" classifier is a design construct authorized by `RG-09`
  and the ADR, not a phrase in `SRC-V2-PROP` §5. The row is `DEFINED`, so this
  is acceptable; no change required.
- `F-11` maps `RG-10` ("Ralph contract") to the deferral contract. This is a
  defensible reading of the 3-point story, and `scripts/orch/engine.py` exposes
  the `Selection`/`Reason` boundary the adapter consumes. No change required.
- All sampled `S2`..`S6` feature rows cite the correct proposal section for
  their workload range, and all sampled `KILLED-*` rows state a consumer, a kill
  criterion and a reopen condition. `KILLED-05` correctly cites
  `verifier-of-record.md:9,17`.

---

## 4. The three review questions lints cannot ask

### (a) Does any `S0` row, `UC`, `AC`, `FN`, ADR or plan task assume an open ruling's answer without naming it?

**No material assumption. `R-01` is genuinely undecided in `S0`.**

Evidence re-opened directly:

- `S0` is `UNBLOCKED` with `depends_on_ruling: []`; `S1` is
  `BLOCKED-ON-RULING: ["R-01"]` and has zero `UC`/`AC`/`FN`/`G`
  (`matrix/roadmap-matrix.json` stages block).
- `F-13`/`C-12` are the symmetric spike; `AC-10` requires both the Go and Python
  options to have at least five samples and `decision: null`
  (`roadmap-matrix.json` `AC-10`). Task 6's `write_report` refuses any selected
  option (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:644-657`).
- The plan's Global Constraints say explicitly: "No language commitment: `S0`
  records `decision: null`; it must not select Go, Python or Rust for `R-01`"
  (`NEXT_STAGE_IMPLEMENTATION_PLAN.md:28`).
- `S0`'s own tooling is Python under `scripts/rg_s0`, but that is evidence
  harness code, not the control-plane admission path. It does not decide
  `R-01`; the plan says so, and the spike measures both substrates.
- No `S0` AC assumes `R-02`, `R-03`, `R-04`, `R-05` or `R-06`:
  `AC-12` checks the audited v3.2 hash and v3.1 rollback (consistent with either
  R-02 answer), `AC-11` records `UNKNOWN` rather than a Linux tier, `AC-02`/`AC-14`
  perform no deletion, and nothing in `S0` raises concurrency or authorizes a
  remote worker.

**One soft spot, `m-06`:** `ADR-0001:225-240` labels "Pure Python" and "Pure Go"
alternatives "Rejected because" while `R-01` is still open. The ADR names `R-01`
in its status and Context and says the language/CLI binding is `R-01`, so this is
not a silent assumption. But the rejection language reads as a decision. Recommended
change: preface the alternatives with "rejected for the recommended hybrid option,
subject to the owner's `R-01` ruling", or move them under a "Recommendation
(not a decision)" heading.

`S0` therefore leaves `R-01` Go vs Python vs Hybrid truly undecided, as the
prompt specifically asked to check.

### (b) Does any evidence pointer fail to say what its row claims, or misstate repo vs deployed scripts, performance numbers or v3.2 findings?

**Yes, three classes of evidence defect; the repository/deployed-script and
performance claims themselves are correct.**

1. **All 17 AC rows share one generic pointer** —
   `SRC-V2-SPEC:9-17; SRC-AEP-OPS ci.yml:65; SRC-CS-VAL-RPT` — repeated 17 times
   (`matrix/roadmap-matrix.json:3799-4039`). It names no criterion-specific
   section. For example, `AC-13` is the backpressure escalation criterion; the
   spec constraints at `:9-17` and the cargo-safe report say nothing about
   `defer_decision`, `max_attempts` or `ESCALATE`. The check column is specific
   and runnable, but the evidence column is not. This is the largest Law 4
   evidence gap in the package. See `M-03`.
2. **All 15 UC rows share one generic pointer** —
   `SRC-V2-PROP` §3, §7, §9, §12, §13; `SRC-V2-SPEC:396` — repeated 15 times
   (`matrix/roadmap-matrix.json:3602-3784`). `UC-11` (backpressure) does not cite
   §4; `UC-14` (Linux probe) does not cite the actual probe record
   (`SRC-AEP-OPS` `README.md:120`, `SRC-ENV-MAC` §3.1). See `m-01`.
3. **`SRC-V2-SPEC:15` resolves to a blank line.** It is used by `C-11`, `C-19`,
   `F-12`, `FN-01`, `FN-10`, `FN-12` and `G-01`
   (`matrix/roadmap-matrix.json:930,1033,2282,4056,4199,4231,4324`). The
   "Required outputs per milestone" content is at `:17`. See `n1`.

**Claims that were checked and found accurate:**

- **Repo vs deployed scripts.** The package does not flatten them. The deployed
  VM watchdog pins `TZ=UTC` and the deployed reaper uses ambient `TZ`
  (`docs/daemon-lifecycle-contract.md` §6 Gap 2). The repository at `f76892cb`
  reverses this: `ops/bin/watchdog-backup.sh` contains no `TZ` assignment (its
  `:75` `date` call is ambient), while the retired `ops/bin/idle-reaper.sh:41`
  pins `export TZ=UTC`. This matches
  `working-papers/02-repo-discrepancy-audit.md:231-238`, the roadmap §3.2 and the
  ADR §Context.
- **Performance numbers.** `286.5 ms` cached preflight, `339.2 ms` full attributed
  work and the `150 ms` budget match
  `results[PERF-OS-002].details.{cached_preflight_overhead_ms,attributed_full_build_overhead_ms,budget_ms}`.
  `1889.7 ms` matches `results[SIG-OS-004].details.observed.latency_ms`. The
  `+16 bytes` (`190617424 → 190617440`) matches `FP-OS-001`. The
  `44/8/5/4/0` counts match `counts.by_outcome`.
- **v3.2 findings.** The eight defect ids, their root causes and remediations
  match `known_deficiencies[]` and `results[]`. The roadmap's `REG-ENV-002`
  severity is `major`, which matches `results[].severity`; the report's separate
  `known_deficiencies[].impact` calls it `blocker`, so the source report is
  internally inconsistent. The roadmap picked the per-test severity and is
  defensible. `SRC-CS-VAL-RPT`'s own `known_deficiencies` summary says PERF is
  "~220 ms observed" while its `details` say 286.5 ms; the roadmap correctly
  cites the detailed number.

### (c) Is every AC's failure witness observable, and actually bitten by its plan task? Does the ADR pass `check_adr`? Do all `G-01` artifacts have explicit `FN` producers?

**Observability: 17/17 pass.** Every witness names a concrete observable:
`git status --porcelain`, a created file, `st_mtime_ns`, a schema error naming a
property, a nonzero exit with a field-specific error, a reached socket, an
`UNKNOWN` plus denial, a dropped case id, a stubbed path, a `SUPPORTED` mutation,
a wrong SHA-256, a fourth `DEFER`, a missing bundle key, a missing ADR heading, an
empty provenance field, or a missing defect section. None is tautological.

**Bite: 12/17 fully bitten, 5 partial.** The partials are `AC-01` (the test
`skipTest`s when the attestation is missing, so a missing artifact produces a
green suite), `AC-07` (the offline test never calls `validate_document`),
`AC-12` (the v3.1 rollback branch is never asserted), `AC-14` (the
"no producing task" branch is untested; `L-07` covers the matrix), and `AC-17`
(the per-defect four-part requirement is untested). `AC-01` and `AC-12` are
`MAJOR`; the other three are `MINOR`. See `M-04`, `M-05`, `m-03`, `m-04`, `m-05`.

**`ADR-0001` and `check_adr`.** The plan's ADR task is Task 9, not Task 6 (Task 6
is the `R-01` spike). Checked against the checker's stated requirements:

- Six headings present: `Context`, `Decision`, `Alternatives`, `Evidence`,
  `Rollback`, `Next Gate` (`adrs/ADR-0001-resource-governor-v2-architecture-draft.md:14,115,223,266,292,315`).
- The seven Mac baseline values are present verbatim: `40 / 30 GiB`,
  `20 / 10 GiB`, `10 GiB`, `1 / 4`, `16,384`, `2 s / 5 s`, `Observe first`
  (`:90-98`).
- All nine manifest fields are present (`:166`).
- The unified taxonomy and exit codes are present (`:184-200`).

`ADR-0001` would pass the six-heading check. One caveat: Task 9's unit test only
tests missing headings and the real ADR; it does not independently assert the
seven values, the nine fields or the exit codes. The `check_adr.py` command in
the task's Test Plan does assert them, so the requirement is covered at the
command level, not the unit-test level. No finding beyond `m-06`.

**`G-01` producers: 15/15 pass.** Table in §3.2; `L-07` also passes. The gate's
AC links are incomplete (`m-09`), but every artifact has a producer.

---

## 5. Check outputs

All commands were run from the package root. The report was written **before**
the final lint pass, so the post-write result below includes this paper.

### 5.1 `--self-test`

```text
roadmap lint self-test
  [OK]   matrix_version removed: rejected by L-08, SRC-MATRIX-VERSION
  [OK]   source id removed: rejected by L-08, SRC-CATALOG-ALL, SRC-CATALOG-COUNT
  [OK]   S1 status inconsistent: rejected by GATE-COVERAGE, L-03, L-09
  [OK]   S2 feature drops R-02: rejected by L-02, L-09
  [OK]   S3 feature links S6 capability: rejected by L-04, L-09
  [OK]   AC check shortened: rejected by L-05, L-09
  [OK]   AC witness tautology: rejected by L-06, L-09
  [OK]   gate links blocked stage: rejected by L-07, L-09
  [OK]   gate artifact has no producer: rejected by L-07, L-09
  [OK]   CSV cell drift: rejected by L-09
  [OK]   banned token injected: rejected by L-01
  [OK]   WP03 ruling drift: rejected by L-12
  [OK]   extra S0 feature: rejected by F-UC, L-09, L-10
  [OK]   killed candidate removed: rejected by L-09, L-11
  [OK]   competing stage legend: rejected by L-12
  [OK]   blocked stage loses deps: rejected by GATE-COVERAGE, L-03, L-09

self-test: 16/16 mutations rejected
exit=0
```

### 5.2 Full lint after writing this paper

`--report` was pointed at a temporary path outside the package and removed
afterwards, so no tracked package file changed. The in-package
`matrix/lint-report.json` was not rewritten by this review.

```text
roadmap lint: PASS
  [PASS] SCHEMA-SECTIONS:
  [PASS] SCHEMA-ROWS: 235 rows
  [PASS] SRC-COUNT: expected=143
  [PASS] SRC-CATALOG-ALL: catalog=143 canonical=143
  [PASS] SRC-CATALOG-COUNT: count=143 catalog=143 canonical=143
  [PASS] SRC-MATRIX-VERSION: matrix_version='2026-11-27.2'
  [PASS] L-08: count=143 version='2026-11-27.2'
  [PASS] SRC-CATALOG-FAMILIES:
  [PASS] SRC-COVERAGE: 0 missing
  [PASS] SRC-NO-INVENTED: 0 unknown
  [PASS] SRC-SCOPE:
  [PASS] RULINGS-PRESENT: found ['R-01', 'R-02', 'R-03', 'R-04', 'R-05', 'R-06']
  [PASS] STAGES-PRESENT: found ['S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6']
  [PASS] L-03: S0 unblocked; S1-S6 blocked
  [PASS] L-02:
  [PASS] STAGE-DEPTH-LABEL: bad: []
  [PASS] L-10: S0 full, S1 module, S2-S6 feature
  [PASS] L-11: found 6
  [PASS] CAP-STATUS: bad: []
  [PASS] FEAT-LINK: 78 features
  [PASS] L-04:
  [PASS] UC-LINK: 15 use cases
  [PASS] F-UC: orphans: []
  [PASS] UC-AC: orphans: []
  [PASS] AC-FN: orphans: []
  [PASS] UC-STAGE:
  [PASS] AC-STAGE: bad: []
  [PASS] FN-STAGE: bad: []
  [PASS] L-05: 17 criteria
  [PASS] L-06:
  [PASS] L-07: 1 gate(s)
  [PASS] L-09: 235 rows, 36 columns
  [PASS] L-01: 0 hits
  [PASS] L-12: 6 rulings
```

Result: **PASS, 34/34 checks, exit 0, 0 banned-token hits**.

### 5.3 HTML rendering

- One `<script>` block, one closing tag; `node --check` reports no syntax error.
- HTML tag balance: zero unclosed elements, zero mismatched end tags.
- Embedded `STAGES`: 7 rows; statuses `UNBLOCKED` for `S0`, `BLOCKED-ON-RULING`
  for `S1`..`S6`; ruling dependencies exactly match `roadmap-matrix.json`.
- Embedded `RULINGS`: 6 rows (`R-01`..`R-06`).
- Embedded `ROWS`: 222 rows, exactly the 235 matrix rows minus the 7 stage rows
  and 6 ruling rows; IDs are in the same order as the matrix.
- Explorer type counts: 81 capability, 78 feature, 17 acceptance criterion,
  16 function, 15 use case, 8 module, 6 killed candidate, 1 gate.
- Zero banned tokens in the HTML.

### 5.4 Host non-mutation proof

| Check | Observed |
| --- | --- |
| AEP `git status --porcelain` at `<WORKSPACE>` | Only the three pre-existing untracked paths (`docs/superpowers/plans/2026-11-16-aep-phase0-hardening.md`, `scripts/__pycache__/`, `scripts/tests/__pycache__/`); zero modified tracked files |
| `shasum -a 256` on the audited v3.2 binary | `c94f117c3890c6c85323be3b3500d628452bc729d7ff7336fd2c3d5ca17f709e` — unchanged |
| `shasum -a 256` on the v3.1 rollback binary | Present; hash `0eb275fbbe53573f6c7ce6a4581ce0e72171a82be1ed5c5c692686eb5cfd12c5` |
| `pgrep -fl sccache` | One live daemon, `<LIVE_SCCACHE_PID>`, Homebrew prefix; not signalled, stopped or reconfigured |
| Package write scope | Only `working-papers/06-independent-review-report.md` was created; no other package file was edited |

The APFS Build volume identity was not touched; its UUID is referred to only as
`<APFS_BUILD_UUID>`.

---

## 6. Remaining findings

### `BLOCKER`

None.

### `MAJOR`

| ID | Finding | Exact citation | Required change |
| --- | --- | --- | --- |
| `M-01` | `C-01` is `VERIFIED` as "Host and process discovery", but the cited evidence proves only host information and CLI dispatch. `cmd/aep/main.go:30-50` switches on `version/info/boot/verify/supervisor/lock-test`; `runInfo` prints OS/arch, CPUs, memory and tier. `scripts/boot-gate.sh` checks the daemon through `neurostrata-mcp status` (`:65-72`), not a process listing. No process-enumeration code exists in `cmd/aep` or `internal/platform`; `S0` Task 1 creates `probe_processes()` as new work. | `matrix/roadmap-matrix.json:787-800`; `roadmap/AEP_Resource_Governor_V2_Roadmap.md:146`; `README.md:16`; `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:212-214` | Narrow the title to "Host discovery" or move `C-01` to `DEFINED`; correct the roadmap §4.1 table and the README "six verified" claim. `F-01` may keep its feature title because it builds the missing probe. |
| `M-02` | `C-02` is `VERIFIED` as "Storage inventory", but `SRC-AEP-OPS ops/bin` contains no inventory capability. The only `df` call is `watchdog-backup.sh:308-309` inside crash-evidence capture. The real evidence is the one-time `SRC-ENV-MAC` `P-11`/`P-12` probe, and `S0` Task 1 builds `probe_storage.py` new. | `matrix/roadmap-matrix.json:801-813`; `roadmap/AEP_Resource_Governor_V2_Roadmap.md:147`; `README.md:16` | Move `C-02` to `DEFINED` with the design authority (the S0 storage-inventory contract), or relabel the evidence as a point-in-time probe and narrow the claim. |
| `M-03` | All 17 AC rows carry the identical evidence string `SRC-V2-SPEC:9-17; SRC-AEP-OPS ci.yml:65; SRC-CS-VAL-RPT`. The pointer is technically resolvable but does not say what each criterion claims. `AC-13` (backpressure escalation) is the clearest failure: neither the spec constraints nor the cargo-safe report defines `defer_decision` or `max_attempts`. This is exactly the Law 4 evidence check that a `SRC-` presence lint cannot perform. | `matrix/roadmap-matrix.json:3799-4039` (17 identical occurrences); for `AC-13` see its row at `:3972-3985` | Replace the shared pointer with per-AC evidence: the `SRC-V2-PROP` section or `SRC-V2-SPEC` bullet that authorizes the criterion, plus the ADR invariant/test design where the criterion is invented. `AC-01`..`AC-17` all need this. |
| `M-04` | `AC-01`'s only planned test skips itself when `reports/s0-worktree-attestation.json` is absent. A missing attestation therefore yields a green suite, so the non-mutation witness is not guaranteed to bite. This matters because `AC-01` is the repository/worktree non-mutation criterion. | `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:164-175` (skip at `:168`) | Make the test fail when the attestation is absent, or have the test write the attestation in `setUp` from the current `git status --porcelain` and compare on the next call. Add the attestation to the `G-01` artifact list or explicitly exempt it. |
| `M-05` | `AC-12`'s v3.1 rollback branch is not tested. `test_missing_rollback_is_reported` creates a v3.2 file, calls `verify(path, sha256(b"x"))` and asserts `matches is True`; it never calls `verify_baseline` and never asserts `v31_present is False`. The test name promises the branch the AC witness depends on. | `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:579-584`; `AC-12` witness at `matrix/roadmap-matrix.json:3957-3970` | Add a test that points `CARGO_SAFE_V31_PATH` at an absent path and asserts `verify_baseline(...)["v31_present"] is False` (or equivalent), and one that asserts the real v3.1 path is present. |

### `MINOR`

| ID | Finding | Exact citation | Required change |
| --- | --- | --- | --- |
| `m-01` | All 15 UC rows share one generic pointer. `UC-11` (backpressure) omits `SRC-V2-PROP` §4; `UC-14` (Linux probe) omits `SRC-AEP-OPS README.md:120` and `SRC-ENV-MAC` §3.1. | `matrix/roadmap-matrix.json:3602-3784` | Per-UC evidence, at minimum for `UC-11` and `UC-14`. |
| `n1` | `SRC-V2-SPEC:15` is a blank line. It is used by `C-11`, `C-19`, `F-12`, `FN-01`, `FN-10`, `FN-12` and `G-01`. The "Required outputs per milestone" text is at `:17`. | `matrix/roadmap-matrix.json:930,1033,2282,4056,4199,4231,4324`; `SRC-V2-SPEC` lines 15–17 | Change `:15` to `:16-17` (or `:17`). |
| `m-03` | `AC-17`'s witness includes "any of the eight ids lacks reproduction, root cause, fix or test", but Task 10's test only checks id presence. A spec with all eight headings and empty bodies would pass. | `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:931-938` | Add a negative fixture with an id but a missing labelled paragraph and assert `check_spec` names it. |
| `m-04` | `AC-07`'s offline test exercises `probe_host` and `defer_decision` but not `validate_document`, although the test intent says to run it and `WP05` P2-26 claims schema validation is covered. | `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:1102-1133`; `working-papers/05-wringer-panel-report.md:165` | Add `validate_document(<policy schema>, {...})` inside the socket-patched block. |
| `m-05` | `AC-14`'s "bundle cites a file with no producing task" branch is not tested; Task 11 only tests an empty directory. `L-07` covers the matrix, so the residual risk is low. | `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:999-1003` | Add a fixture artifact with no producer and assert the bundle rejects it. |
| `m-06` | `ADR-0001` rejects "Pure Python" and "Pure Go" alternatives while `R-01` is open. It names `R-01` in the status and Context, so this is not silent, but the word "Rejected" reads as a decision. It also does not individually discuss `R-04`/`R-05`. | `adrs/ADR-0001-resource-governor-v2-architecture-draft.md:225-240`; status at `:3`, deferral at `:56` | Retitle the section "Recommendation (subject to `R-01`)" or add "rejected for the recommended hybrid option, not decided". Add one line each for `R-04` and `R-05`. |
| `m-07` | `F-23`'s `ADMIT`/`DEFER`/`DENY`/`ESCALATE` taxonomy and `0/2/3/4/5/6/7/8` exit codes are not in `SRC-V2-SPEC:10-12`; they are defined by `ADR-0001:182-200`. | `matrix/roadmap-matrix.json` `F-23` block; `adrs/ADR-0001...:182-200` | Cite `ADR-0001` as the design authority for the taxonomy, with the spec for the fail-closed constraint. |
| `m-08` | `FN-01` cites `scripts/orch/claims.py:1-60`, but `lane_name_for` starts at `:61`. | `matrix/roadmap-matrix.json:4056`; `SRC-AEP-ORCH scripts/orch/claims.py:61` | Change to `:61-86` (or the exact function range). |
| `m-09` | `G-01` links 11 of the 17 ACs whose artifacts it consumes; it omits `AC-02`, `AC-03`, `AC-06`, `AC-07`, `AC-08`, `AC-16`. `AC-01`'s witness artifact (`reports/s0-worktree-attestation.json`) is not in the gate list. | `matrix/roadmap-matrix.json:4305-4329` | Link all 17 ACs or state the partial-link rule; add the attestation artifact if `AC-01` is to be gated. |
| `m-10` | `DEFINED` status is design-authorised, but the absence half of Law 2 is proved only at package level (`WP02` §2.3 for runtime/containment/locking/memory/CLI/verifier), not per row for adapters, advisor, retention, benchmark, cache, workers and dashboard. | `matrix/roadmap-matrix.json` `C-37`..`C-76`; `working-papers/02-repo-discrepancy-audit.md:85-98` | Add one absence-audit reference (`SRC-AEP-REPO` tree search) to the DEFINED rows, or add a package-level "absence audit" section covering the later-stage packages. |
| `m-11` | `test_inventory_metrics_are_distinct` asserts only that the three keys exist and `size` is absent; it does not assert that physical, logical and free bytes are distinct or correctly derived. The test name overclaims. | `roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:239-244` | Assert a known fixture's values (or at least that `physical_bytes != logical_bytes` for a sparse/duplicated fixture) and that `free_bytes` is not a copy of either. |

---

## 7. Gate recommendation and hand-off

- **`G-01` is not yet ruleable.** Fix `M-01`..`M-05` (or have the synthesizer
  overrule each in writing with a ground-truth citation) and re-run the full
  lint. The gate can then be ruled by the human owner on the 15 named artifacts.
- **`R-01`..`R-06` remain open.** `S0` does not assume any of their answers; the
  one wording risk is `m-06` in the ADR.
- **No enforcement, lease, deletion, concurrency increase or remote worker is
  authorized by this package.** The only legal next action is the `S0` slice.
- **Hygiene and non-mutation are clean.** Zero banned tokens in 100% of package
  files, including this paper; the repository, the audited binaries and the live
  cache daemon were untouched.

**Verdict: `APPROVED-WITH-CHANGES`.**

---

## Post-Review Closure Addendum

**Closure run:** 2026-11-27 (Stage E) · **matrix_version:** `2026-11-27.3`
**Scope:** closes `M-01`–`M-05` and every `§6` minor (`m-01`, `n1`, `m-03`–`m-11`;
§6 defines no `m-02`). The independent review text above is preserved verbatim;
this addendum records only the closure edits and re-run checks.

### Major findings

| ID | Closure edit | Verification |
| --- | --- | --- |
| `M-01` | `C-01` moved `VERIFIED` → `DEFINED` (`matrix/roadmap-matrix.json:787-800`). Evidence now states the partial seed exactly: host `info` and CLI dispatch only, daemon status but no process listing, no process-enumeration code, and `probe_processes()` as new `S0` work. README "six verified" corrected (`README.md:16`); roadmap §4 counts and §4.1 table corrected (`roadmap/AEP_Resource_Governor_V2_Roadmap.md:135-155`); HTML row regenerated. | `CAP-STATUS` PASS; row evidence re-read against `SRC-AEP-RUNTIME cmd/aep/main.go:30-50` and `SRC-AEP-OPS scripts/boot-gate.sh:65-74`. |
| `M-02` | `C-02` moved `VERIFIED` → `DEFINED` (`matrix/roadmap-matrix.json:801-813`). Evidence now records the one-time `SRC-ENV-MAC` `P-11`/`P-12` probe and the `df` call at `watchdog-backup.sh:308`, and states that no storage-inventory capability exists and `probe_storage.py` is new work. README and roadmap §4 corrected with `M-01`. | `CAP-STATUS` PASS; `watchdog-backup.sh:308` re-read read-only. |
| `M-03` | All 17 `AC-01`–`AC-17` evidence strings replaced with criterion-specific pointers (`matrix/roadmap-matrix.json:3792-4046`). Every pointer cites an exact `SRC-V2-SPEC` line or line set verified against the 408-line mandate (for example `AC-05` → `:396`, `AC-07` → `:9,78,152`, `AC-13` → `:70,101,109,113`, `AC-16` → `:279`); `AC-13` no longer relies on the generic constraints block. All 17 strings are now distinct. | 17 unique AC evidence strings; `SCHEMA-EVIDENCE` PASS; every cited spec line re-read. |
| `M-04` | `test_attestation_matches_current_status` no longer calls `skipTest`; a missing `reports/s0-worktree-attestation.json` now fails with `missing attestation: …` (`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:164-176`). The attestation is also added to the `G-01` artifact list, so `AC-01` is gated. | Test block reviewed; negative branch is a direct assertion failure. |
| `M-05` | `test_missing_rollback_is_reported` now calls `verify_baseline`, points `CARGO_SAFE_V31_PATH` at an absent path and asserts `v31_present is False`; `test_present_rollback_is_reported` asserts `True` for a present path (`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:587-608`). The old hash-only assertion is removed. | Both v3.1 branches are now exercised. |

### Section 6 minors

| ID | Closure edit | Verification |
| --- | --- | --- |
| `m-01` | All 15 `UC` rows replaced with per-use-case pointers (`matrix/roadmap-matrix.json:3595-3790`). `UC-11` now cites `SRC-V2-PROP §4` plus `SRC-V2-SPEC:70,101,109,113`; `UC-14` cites `SRC-AEP-OPS README.md:120`, `SRC-ENV-MAC §3.1` and `SRC-V2-SPEC:178`. | 15 unique UC evidence strings. |
| `n1` | Every `SRC-V2-SPEC:15` (blank line) replaced with `:17`: `C-11` at `:930`, `C-19` at `:1033`, `F-12` at `:2282`, `FN-01` at `:4056`, `FN-10` at `:4199`, `FN-12` at `:4231`, `G-01` at `:4330`. | Zero `SPEC:15` occurrences remain in matrix evidence. |
| `m-03` | `AC-17` test now builds a complete eight-id/four-part fixture, asserts it passes, then removes each of `Reproduction`, `Root cause`, `Fix` and `Test` for each id and asserts `check_spec` rejects it (`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:976-994`). | Mutating or omitting any one part now fails. |
| `m-04` | `AC-07` offline test imports `validate_document`, loads `policy.schema.json` and calls it inside the socket-patched block (`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:1176-1206`). | `validate_document` is directly exercised with sockets blocked. |
| `m-05` | `AC-14` test adds `validate_producers` plus a `reports/retired-artifact.json` fixture with no producer and asserts rejection (`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:1058-1065`); interfaces updated at `:1025-1029`. | The "no producing task" branch now bites. |
| `m-06` | ADR Alternatives prefaced "These are recommendations, not decisions"; all `Rejected` labels changed to `Not recommended`; one explicit open line each for `R-04` and `R-05` (`adrs/ADR-0001-resource-governor-v2-architecture-draft.md:223-272`). | No premature `Rejected` status remains in the `R-01` alternatives. |
| `m-07` | `F-23` evidence now cites `ADR-0001:184-200` as the taxonomy/exit-code authority plus `SRC-V2-SPEC:10` for the fail-closed constraint (`matrix/roadmap-matrix.json:2438-2450`). | Row evidence matches the ADR table. |
| `m-08` | `FN-01` claims pointer changed from `:1-60` to `:61-86`, the actual `lane_name_for` range (`matrix/roadmap-matrix.json:4056`). | Verified with `git show origin/develop:scripts/orch/claims.py`. |
| `m-09` | `G-01` now links `S0`, `FN-12` and all 17 ACs (`matrix/roadmap-matrix.json:4305-4329`), and `reports/s0-worktree-attestation.json` is added to its 16 artifacts. Roadmap §6.3/§10.2, ADR Next Gate, plan Task 11 and WP05 updated to 16. | `L-07` PASS; 19 links, 16 artifacts, every artifact has a producer. |
| `m-10` | Added package-level absence audit for later-stage packages (`working-papers/02-repo-discrepancy-audit.md:100-120`) covering adapters/advisor/benchmark, retention, cache fabric and workers/dashboard, with read-only `git ls-tree` results. | The absence half of Law 2 is now documented at package level for `C-37`–`C-76`. |
| `m-11` | `test_inventory_metrics_are_distinct` now creates an 8 MiB sparse file and asserts `physical_bytes < logical_bytes`, `free_bytes` differs from both, and `size` is absent (`roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md:241-251`). | The test name now matches the assertions. |

### Derived artifacts and version bump

- `matrix_version` bumped to `2026-11-27.3` in `matrix/roadmap-matrix.json:3`,
  `README.md:178`, `roadmap/AEP_Resource_Governor_V2_Roadmap.md:4`, the HTML
  header, and regenerated `matrix/lint-report.json`.
- `matrix/roadmap-matrix.csv` regenerated from the JSON: 235 rows, 36 columns,
  field-for-field parity (`L-09` PASS).
- `roadmap/AEP_Resource_Governor_V2_Roadmap.html` regenerated from the JSON:
  222 `ROWS` (235 minus 7 stages and 6 rulings), one inline `<script>`,
  `C-01`/`C-02` badges `DEFINED`, all 17 AC evidence pointers and the expanded
  `G-01` links reflected in the explorer.
- Capability tally after closure: **4 `VERIFIED`, 73 `DEFINED`, 4 `UNVERIFIED`,
  81 total**. README, roadmap §4/§13, WP02, WP04 and WP05 are consistent.

### Post-closure check outputs

`python3 matrix/lint_roadmap.py --self-test`:

```text
self-test: 16/16 mutations rejected
exit=0
```

`python3 matrix/lint_roadmap.py --report matrix/lint-report.json`:

```text
roadmap lint: PASS
  [PASS] SRC-MATRIX-VERSION: matrix_version='2026-11-27.3'
  [PASS] CAP-STATUS: bad: []
  [PASS] L-05: 17 criteria
  [PASS] L-06:
  [PASS] L-07: 1 gate(s)
  [PASS] L-09: 235 rows, 36 columns
  [PASS] L-01: 0 hits
  [PASS] L-12: 6 rulings
```

Result: **PASS, 34/34 checks, 0 failed, 0 banned-token hits, exit 0**
(`matrix/lint-report.json` `summary`: `checks=34`, `passed=34`, `failed=0`,
`banned_token_hits=0`).

HTML inline-script extraction and syntax check:

```text
script blocks: 1
ROWS: 222
node --check: OK
```

Host non-mutation after closure:

| Check | Observed |
| --- | --- |
| AEP `git status --short` | Only the three pre-existing untracked paths (`docs/superpowers/plans/2026-11-16-aep-phase0-hardening.md`, `scripts/__pycache__/`, `scripts/tests/__pycache__/`); zero modified tracked files |
| Audited v3.2 SHA-256 | `c94f117c3890c6c85323be3b3500d628452bc729d7ff7336fd2c3d5ca17f709e` — unchanged |
| v3.1 rollback SHA-256 | `0eb275fbbe53573f6c7ce6a4581ce0e72171a82be1ed5c5c692686eb5cfd12c5` — unchanged |
| Live cache daemon | Not signalled, stopped or reconfigured |

**Closure verdict:** all five `MAJOR` findings and all `§6` minors are closed;
`G-01` may now be ruled by the human owner on the 16 named artifacts.
