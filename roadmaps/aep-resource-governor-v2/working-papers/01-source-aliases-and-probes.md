# Working Paper 01 — Canonical Source Aliases and Environment Probes

**Run:** AEP Resource Governor V2 roadmapping
**Prepared:** 2026-11-27
**Status:** ACCEPTED — Stage 1 baseline, Stage C hygiene re-cut
**Normative skill:** `SRC-AEP-SKILLS` → `skills/product-roadmapping/SKILL.md` (Stage 1)
**Hygiene:** public-safe. Every absolute path, hostname, UUID and live PID is a
placeholder. No file in this package contains a real host identifier.

---

## 1. Canonical Source Alias Table

This table is the run's single source of truth for citation. It matches the alias
set fixed for Stage A2. Every alias resolves to a location recorded in §2.

| Alias | Canonical identity | Scope / version | Public-output rule |
| --- | --- | --- | --- |
| `SRC-V2-PROP` | `AEP_Resource_Governor_V2_Proposal.docx` — extracted text | 280 lines, 20 sections, prepared 2026-11-27; V1 plus V2 extension | Cite alias plus section (`§11`–`§20` for V2) |
| `SRC-V2-SPEC` | `AEP_Resource_Governor_V2_Agent_Spec.md` | 408 lines; agent implementation mandate, constraints, required outputs, execution contract | Cite alias plus line/section |
| `SRC-AEP-REPO` | `pratik-saptarshi/autonomous-engineering-platform` — `origin/develop` | `f76892cb2c6dc5fea9c65b25cff4ff0ec9cbc946`; local `develop` at `50ffe2a01da40db32660b0088399f5f1540a2883`; `origin/main` at `7a18641bd512fddf9b6d4869613d33b55149dd68`; default branch `develop` | Cite alias plus `path:line` inside the tree |
| `SRC-AEP-RUNTIME` | Go 1.27.4 runtime and platform abstraction | `cmd/aep/main.go`, `internal/platform/{lock,memory,process}/`, `internal/verifier/runner/runner.go`, `Makefile`; landed in `#124` (`6c98d713`) | Cite alias plus `path:line` |
| `SRC-AEP-ORCH` | Python Stage-1 dry-run orchestrator | `scripts/orch/*`, `docs/orchestration-stage1-dryrun.md`; OTel instrumentation `#136` (`c9322583`) | Cite alias plus `path:line` |
| `SRC-AEP-OPS` | AEP Phase-0 hardening and operations kit | Phase-0 hardening `#163` (`f9dcd636`); `AGENTS.md`; MIT `LICENSE`; `docs/decisions/verifier-of-record.md`; `scripts/boot-gate.sh`; `ops/bin/*` (`#222`, `11ac333b`); `docs/daemon-lifecycle-contract.md`; `tools/ghg/` (`#219` `c410b0ad`, `#223` `4ec63302`); `.github/workflows/ci.yml` | Cite alias plus `path:line` |
| `SRC-AEP-SKILLS` | AEP skills on `origin/develop` | `product-roadmapping` (`#168` `d34bf263`), `writing-plans`, `planning-wringer`, `feature-pr-pipeline`, `disk-triage`, `adoption-evaluation`, `preregistered-pilot`, `governed-exception`, `ralph_loop` (`#210` `f011a8ab`), `neurostrata_memory` | Cite alias plus skill name plus section |
| `SRC-CS-VAL-RPT` | Extended Safety Validation Report | `validation-report-20261126-184705.json`; 61/61 tests; `CONFIRMED_PASS=44`, `CONFIRMED_FAIL=8`, `EXPECTED_FAIL=5`, `EXPECTED_LIMITATION=4`, `ERROR=0`; `verdict=BLOCKED`; bundle `cargo-safe-validation-bundle-v3.2.zip` SHA-256 `70dd4348d3d5f44c606468194ff5e09eb413425842032f3f4d9304e4be294b49` (re-verified 2026-11-27) | Cite alias plus section/gate/test ID |
| `SRC-CS-FINDINGS` | Extended Validation `EXPERIMENTAL_FINDINGS.md` and `ACCEPTANCE_CRITERIA.md` | Experiments `9A`–`10C3A` plus the 61-test authoritative run; 19-component profile; defect root causes | Cite alias plus experiment/section |
| `SRC-ENV-MAC` | Live macOS reference-host probe results | Probed live during this task, 2026-11-27, non-mutating; exact outputs in §3 | Cite alias plus probe ID (`P-01`..`P-15`) |

**Alias invariants:**

1. `SRC-AEP-REPO`, `SRC-AEP-RUNTIME`, `SRC-AEP-ORCH`, `SRC-AEP-OPS` and
   `SRC-AEP-SKILLS` all resolve inside the same commit `f76892cb…`. A citation
   that needs different content must name the local `develop` or `origin/main`
   SHA explicitly.
2. `SRC-V2-PROP` is a **proposal**, not an audit: it states "No AEP repository
   audit or new benchmarks were performed" (`SRC-V2-PROP` §11). It is normative
   for intent, not for current-state fact.
3. `SRC-CS-VAL-RPT` outranks the proposal's performance claims. Where they
   disagree, the report's `BLOCKED` verdict governs.
4. `SRC-ENV-MAC` is point-in-time. Tool presence is not a promise of future
   presence.

---

## 2. Resolution registry (redacted)

All AEP reads are strictly read-only: `git show` and `git ls-tree` against the
object database. No checkout, pull, fetch or clean was performed.

| Alias | Resolver / location template |
| --- | --- |
| `SRC-V2-PROP` | `<ATTACHMENTS>/<proposal-extraction>.txt` |
| `SRC-V2-SPEC` | `<ATTACHMENTS>/<agent-mandate>.md` |
| `SRC-AEP-REPO` | `git -C <WORKSPACE>/autonomous-engineering-platform show origin/develop:<path>` |
| `SRC-AEP-RUNTIME` | `origin/develop:cmd/aep/main.go`, `origin/develop:internal/platform/{lock,memory,process}/`, `origin/develop:internal/verifier/runner/runner.go`, `origin/develop:Makefile`, `origin/develop:go.mod` |
| `SRC-AEP-ORCH` | `origin/develop:scripts/orch/`, `origin/develop:docs/orchestration-stage1-dryrun.md` |
| `SRC-AEP-OPS` | `origin/develop:AGENTS.md`, `:LICENSE`, `:docs/decisions/verifier-of-record.md`, `:scripts/boot-gate.sh`, `:ops/bin/`, `:docs/daemon-lifecycle-contract.md`, `:tools/ghg/`, `:.github/workflows/ci.yml` |
| `SRC-AEP-SKILLS` | `origin/develop:skills/<name>/SKILL.md` |
| `SRC-CS-VAL-RPT` | `<WORKSPACE>/cargo-safe-validation/reports/validation-report-20261126-184705.json` |
| `SRC-CS-FINDINGS` | `<WORKSPACE>/cargo-safe-validation/docs/EXPERIMENTAL_FINDINGS.md`; `<WORKSPACE>/cargo-safe-validation/docs/ACCEPTANCE_CRITERIA.md` |
| `SRC-ENV-MAC` | Live probes executed from a non-mutating shell on `<REF_HOST>`, 2026-11-27 (see §3) |

**Bundle hash check (2026-11-27):**

```text
70dd4348d3d5f44c606468194ff5e09eb413425842032f3f4d9304e4be294b49  cargo-safe-validation-bundle-v3.2.zip
```

Matches the hash recorded in `SRC-CS-VAL-RPT`. The bundle is not modified by this
run.

---

## 3. Live environment probes — `SRC-ENV-MAC`

Host identity (placeholder): `<REF_HOST>`, `Darwin 27.2.0`, `arm64`, macOS 27.2.1.

All probes below are read-only. No installation, no service start or stop, no
deletion, no reconfiguration.

| Probe | Command | Exact observed output | Interpretation |
| --- | --- | --- | --- |
| `P-01` | `go version` | `go version go1.27.4 darwin/arm64` | Go toolchain present and matches `SRC-AEP-REPO` `go.mod:3` |
| `P-02` | `python3 --version` | `Python 3.15.2` | Python present; no stdlib penalty assumed without measurement |
| `P-03` | `cargo --version` | `cargo 1.100.0 (3acc79c0c 2026-11-05)` | Matches the Cargo version that exposed `FP-OS-001` |
| `P-04` | `<HOMEBREW_PREFIX>/bin/sccache --version` | `sccache 0.20.1` | Managed cache binary present |
| `P-05` | `which bd` | `bd not found` (exit 1) | **ABSENT** — `SRC-AEP-OPS` boot gate requires it on the Linux VM |
| `P-06` | `which ocr` | `ocr not found` (exit 1) | **ABSENT** |
| `P-07` | `which neurostrata-mcp` | `neurostrata-mcp not found` (exit 1) | **ABSENT** — memory backend is external-only, not local |
| `P-08` | `which docker podman` | `docker -> <HOMEBREW_PREFIX>/bin/docker`; `podman not found` | Docker CLI present; Podman absent; neither is a validated Linux target |
| `P-09` | `which cargo-nextest hyperfine bacon mold lld` | each `not found` | **ALL ABSENT** — V2 P0/P1 toolchain claims are not locally verifiable yet |
| `P-10` | `which rg` | `<HOMEBREW_PREFIX>/bin/rg` | Ripgrep present |
| `P-11` | `diskutil info <BUILD_VOLUME>` | `File System Personality: APFS`; `Volume UUID: <APFS_BUILD_UUID>`; `Disk Size: 80.0 GB (79991021568 Bytes)`; `Mounted: Yes` | APFS Build container matches the validation profile's expected UUID |
| `P-12` | `df -h <DATA_VOLUME> <BUILD_VOLUME>` | `<DATA_DEVICE> 386Gi 177Gi 186Gi 49% <DATA_VOLUME>`; `<BUILD_DEVICE> 74Gi 5.6Gi 69Gi 8% <BUILD_VOLUME>` | Data volume 49% used; Build volume 8% used. `du` is not `df` (`SRC-V2-PROP` §3) |
| `P-13` | `pgrep -fl sccache` | `<LIVE_SCCACHE_PID> <HOMEBREW_PREFIX>/bin/sccache` | **One live cache daemon. Not signalled, not restarted, not reconfigured.** |
| `P-14` | `ulimit -Sn` / `ulimit -Hn` | `soft=1048576`; `hard=unlimited` | Current shell already exceeds the 16,384 descriptor floor; this does **not** prove child or daemon inheritance |
| `P-15` | `uname -a` | `Darwin <REF_HOST> 27.2.0 ... RELEASE_ARM64_T6031 arm64` | Apple Silicon reference host |

### 3.1 Linux target status — `UNVERIFIED`

The Linux VM was **not** probed by this delegate. The following are therefore
`UNVERIFIED`, not assumed:

| Capability | Status | Why it matters | Resolves under |
| --- | --- | --- | --- |
| cgroups v2 availability | `UNVERIFIED` | Hard memory and CPU enforcement path | `R-03` |
| Delegated cgroup subtree writability | `UNVERIFIED` | Whether enforcement works rootless or needs privilege | `R-03` |
| systemd user session / user D-Bus | `UNVERIFIED`; `SRC-AEP-OPS` `README.md:120` records **no user D-Bus**, so shipped user units are staged but inactive | Supervisor lifecycle model | `R-03` |
| `/proc` pressure and `memory.pressure` | `UNVERIFIED` | Pressure telemetry and adaptive admission | `R-03` |
| Descriptor inheritance under the VM supervisor | `UNVERIFIED` | The 16,384-floor claim is host-local only | `R-03` |
| Podman/rootless OCI runtime | `UNVERIFIED`; Podman absent on macOS | OCI adapter pilot | `R-06` |

**Rule:** no stage criterion may assert a Linux capability until `R-03` records a
probe result. `G-01` closes on a macOS `UNKNOWN` only as an honest non-result; it
cannot close `R-03`. Linux VM execution of `scripts/rg_s0/probe_linux.py` is
required to decide `R-03`.

---

## 4. Probe-to-alias map used by later papers

| Fact cited later | Alias | Probe / section |
| --- | --- | --- |
| Go 1.27.4 runtime | `SRC-ENV-MAC`, `SRC-AEP-RUNTIME` | `P-01`, `go.mod:3` |
| Python 3.15.2 available | `SRC-ENV-MAC` | `P-02` |
| Cargo 1.100.0 | `SRC-ENV-MAC` | `P-03` |
| sccache 0.20.1, live daemon | `SRC-ENV-MAC` | `P-04`, `P-13` |
| `bd`, `ocr` and `neurostrata-mcp` absent locally | `SRC-ENV-MAC` | `P-05`–`P-07` |
| `nextest`, `hyperfine`, `bacon`, `mold` and `lld` absent | `SRC-ENV-MAC` | `P-09` |
| APFS Build UUID | `SRC-ENV-MAC` | `P-11` |
| Capacity split Data/Build | `SRC-ENV-MAC` | `P-12` |
| Descriptor soft/hard | `SRC-ENV-MAC` | `P-14` |
| Linux cgroups and D-Bus unverified | `SRC-ENV-MAC`, `SRC-AEP-OPS` | §3.1, `README.md:120` |

---

## 5. Stage 1 exit check

| Requirement | Status |
| --- | --- |
| Every source has a unique alias | PASS — 10 aliases, `SRC-V2-PROP` to `SRC-ENV-MAC` |
| Every alias resolves to a location | PASS — §2 uses placeholders only |
| Environment probes recorded, not asserted | PASS — §3, 15 probes with exact output |
| Hygiene rule fixed | PASS — `SRC-*` aliases required everywhere; banned-token lint scans every file |
| Host identifiers quarantined | PASS — zero real paths, UUIDs, hostnames or PIDs in any package file |
