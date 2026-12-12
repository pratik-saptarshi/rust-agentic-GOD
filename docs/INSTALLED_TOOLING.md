# Installed governance tooling snapshot

Snapshot date: 2026-12-11 (host clock). Source host: macOS arm64, `/Users/neo`.

This document records the verbatim copies of the installed governance scripts
that live under [`installed/`](../installed/). It is reference material. The
installed scripts under `~/.local/bin`, `/Volumes/Build/rust/tools` and
`~/.local/state/cargo-watchdog` remain the only enforcement path, and their
hashes are pinned. Nothing in this snapshot replaces, edits or deploys them.

## 1. Why the snapshot exists

The reference ports in `god_governance/` and `src/` reproduce policy decisions
from these scripts. Reviewers could previously read only the ports and the
analysis in [`ANALYSIS_INSTALLED_SCRIPTS.md`](ANALYSIS_INSTALLED_SCRIPTS.md).
This snapshot puts the original source next to the ports so a reviewer can
compare them line by line without host access.

The copies are verbatim. Host paths, SHA-256 fingerprints, the Build volume
UUID and launchd labels are preserved on purpose, by owner decision. They are
not secrets, but they are host-specific. Do not reuse them as configuration
for another machine.

## 2. What is included

| Snapshot path | Installed path | Version or role | Lines | Bytes | SHA-256 |
|---|---|---|---:|---:|---|
| `agent-safe/agent-safe` | `~/.local/bin/agent-safe` | admission launcher | 281 | 6,744 | `e02edeb3…654e` |
| `cargo-safe/cargo-safe` | `~/.local/bin/cargo-safe` | Cargo router (Bash) | 165 | 3,728 | `a44ad810…5f8e` |
| `cargo-safe/dispatcher-v2/cargo` | `/Volumes/Build/rust/tools/cargo-dispatcher-v2/cargo` | dispatcher v2.0.0-candidate | 505 | 11,460 | `8979eab0…cda2` |
| `cargo-safe/supervisor-v3.4.1/cargo-supervisor-v3.4.1-runtime-candidate` | `/Volumes/Build/rust/tools/cargo-supervisor-v3.4.1-runtime-candidate` | runtime supervisor v3.4.1 | 1,491 | 40,922 | `7fe2f680…7536` |
| `cargo-watchdog/watchdog-v1.1.1.py` | `~/.local/state/cargo-watchdog/v1.1.1/watchdog-v1.1.1.py` | resource watchdog v1.1.1 | 849 | 16,807 | `db620ed8…6dcb` |
| `cargo-watchdog/service-runner.py` | `~/.local/state/cargo-watchdog/deployment-v1/service-runner.py` | watchdog and observer runner | 262 | 6,334 | `5fa9187b…c956` |
| `cargo-watchdog/launchd/com.local.cargo-watchdog.plist` | `~/Library/LaunchAgents/com.local.cargo-watchdog.plist` | watchdog job, 30 s interval | — | 1,121 | `4bf15328…710a` |
| `cargo-watchdog/launchd/com.local.cargo-watchdog-heartbeat.plist` | `~/Library/LaunchAgents/com.local.cargo-watchdog-heartbeat.plist` | observer job, 60 s interval | — | 1,131 | `bb2e6ab7…5cd9` |

Full hashes are in [`installed/SHA256SUMS`](../installed/SHA256SUMS). Verify a
copy with:

```sh
shasum -a 256 -c installed/SHA256SUMS   # macOS
sha256sum -c installed/SHA256SUMS       # Linux, also used by CI
```

The CI `hygiene` job runs the Linux form, so a changed byte in any snapshot
file fails the build.

## 3. How the chain fits together

```text
agent or shell
  → agent-safe                  admission and environment
  → dispatcher v2 (cargo)       argument, routing and category policy
  → supervisor v3.4.1           volume, lock, cache, lifecycle and receipts
  → cargo-safe router           workspace target key and Cargo environment
  → native Cargo and rustc      workspace-specific managed target

independent watchdog and heartbeat observer run under launchd
```

### 3.1 `agent-safe` (launcher)

Runs a preflight before it starts anything:

- refuses root and a home other than `/Users/neo`;
- verifies the SHA-256 of the dispatcher, supervisor, router, watchdog and
  service runner;
- refuses to start while `active-execution.json` or `lifecycle-hold.json` is
  present;
- requires fresh `NORMAL` heartbeat and observer records from the same boot;
- requires both launchd jobs to be registered;
- restricts the working directory to `~/Git-SCM` or `~/Build`, and refuses the
  protected roots inside them;
- checks that `/Volumes/Build` is mounted and that free space clears the
  admission thresholds.

It then strips conflicting Cargo environment variables, puts the dispatcher
first on `PATH`, sets four jobs, standard mode, no cache and offline mode, and
`execve`s the requested command. `--status` prints `PASS: Governed agent
admission` without starting anything.

### 3.2 Dispatcher v2

Validates the real Cargo identity and the pinned launcher and supervisor,
enforces the protected workspace boundary and the recovery interlock, then
applies the dispatch policy: command allowlist, target and manifest overrides,
workload category, jobs ceiling and environment markers. It hands the workload
to the supervisor.

### 3.3 Supervisor v3.4.1

Checks the Build volume UUID, storage admission, the global execution lock and
the sccache endpoint. It sets process limits, records an execution intent and
journal, supervises the process group, and writes a terminal receipt. It
reconciles its own process group on faults.

### 3.4 `cargo-safe` router

Resolves the workspace manifest, derives a stable target key from the workspace
path, selects the workload category, applies the mode and optional cache
environment, prints the preflight block, and `exec`s the native Cargo binary.

### 3.5 Watchdog, service runner and launchd jobs

The watchdog samples disk capacity and growth, classifies host state, writes
JSONL observations and a heartbeat, and keeps its log budget bounded. The
service runner is the entry point used by both launchd jobs: `watchdog` for the
30-second sampler and `observer` for the 60-second heartbeat check.

## 4. Pin verification

The `HASHES` table inside `agent-safe` pins five files. All five installed
files matched when the snapshot was taken:

| Pinned file | Expected prefix | Observed |
|---|---|---|
| dispatcher v2 | `8979eab0` | match |
| supervisor v3.4.1 | `7fe2f680` | match |
| `cargo-safe` router | `a44ad810` | match |
| watchdog v1.1.1 | `db620ed8` | match |
| service runner | `5fa9187b` | match |

The two launchd plists and `agent-safe` itself are not in that table, so their
hashes are recorded in `SHA256SUMS` only.

## 5. What is not included

| Excluded | Why |
|---|---|
| `cargo-safe-v3`, `-v3.1`, `-v3.2` | legacy supervisors, not on the live path |
| supervisor v3.3 and v3.4 candidate variants, `.bak` files | historical builds |
| `cargo-dispatcher-v1` | superseded |
| `reclaim-artifacts-v1.py` | a cleanup tool that can delete files; not vendored |
| runtime state, journals, receipts, `__pycache__` | generated data, not tooling |
| `config/host.local.json` and any real pin file | stays git-ignored by repo rule |

## 6. Refreshing the snapshot

From the repository root:

```sh
cp -p ~/.local/bin/agent-safe installed/agent-safe/agent-safe
cp -p ~/.local/bin/cargo-safe installed/cargo-safe/cargo-safe
cp -p /Volumes/Build/rust/tools/cargo-dispatcher-v2/cargo installed/cargo-safe/dispatcher-v2/cargo
cp -p /Volumes/Build/rust/tools/cargo-supervisor-v3.4.1-runtime-candidate \
      installed/cargo-safe/supervisor-v3.4.1/cargo-supervisor-v3.4.1-runtime-candidate
cp -p ~/.local/state/cargo-watchdog/v1.1.1/watchdog-v1.1.1.py installed/cargo-watchdog/watchdog-v1.1.1.py
cp -p ~/.local/state/cargo-watchdog/deployment-v1/service-runner.py installed/cargo-watchdog/service-runner.py
cp -p ~/Library/LaunchAgents/com.local.cargo-watchdog*.plist installed/cargo-watchdog/launchd/
shasum -a 256 installed/agent-safe/agent-safe installed/cargo-safe/cargo-safe \
  installed/cargo-safe/dispatcher-v2/cargo \
  installed/cargo-safe/supervisor-v3.4.1/cargo-supervisor-v3.4.1-runtime-candidate \
  installed/cargo-watchdog/watchdog-v1.1.1.py installed/cargo-watchdog/service-runner.py \
  installed/cargo-watchdog/launchd/*.plist > installed/SHA256SUMS
```

Then update this document, the table in `installed/README.md`, and
[`ANALYSIS_INSTALLED_SCRIPTS.md`](ANALYSIS_INSTALLED_SCRIPTS.md) if a change
affects the reference ports. A pin change is an owner-approved action; do not
edit the installed scripts or their pins from this repository.

## 7. Verification performed for this snapshot

| Check | Result |
|---|---|
| `shasum -a 256 -c installed/SHA256SUMS` | all files OK |
| Pin table in `agent-safe` versus installed files | five of five match |
| Trailing whitespace in every snapshot file | none |
| `python3 -B -m unittest discover -s tests` | repo suite passes |
| Byte-compile of every Python file | passes |
| `hygiene` | CI runs `sha256sum -c installed/SHA256SUMS`, so any edit to a snapshot file fails the job |

## 8. Lint scope

The vendored scripts are third-party-style snapshots, not code maintained in
this repository. `pyproject.toml` adds `installed` to ruff's
`extend-exclude` so the lint job checks the repository's own code and not the
snapshot. The snapshot is still byte-compiled by CI, and its hashes are
verified by `SHA256SUMS`.
