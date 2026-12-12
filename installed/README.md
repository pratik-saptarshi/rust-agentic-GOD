# Installed tooling snapshot

Verbatim copies of the host governance tooling that runs on this machine, kept
for reference and review. These files are **not** the enforcement path and must
not be executed from this repository. The installed copies under
`~/.local/bin`, `/Volumes/Build/rust/tools` and `~/.local/state/cargo-watchdog`
remain authoritative.

| Path | Installed component |
|---|---|
| `agent-safe/agent-safe` | Governed agent launcher |
| `cargo-safe/cargo-safe` | Managed Cargo router (Bash) |
| `cargo-safe/dispatcher-v2/cargo` | Cargo dispatcher v2.0.0-candidate |
| `cargo-safe/supervisor-v3.4.1/cargo-supervisor-v3.4.1-runtime-candidate` | Runtime supervisor v3.4.1 |
| `cargo-watchdog/watchdog-v1.1.1.py` | Resource watchdog v1.1.1 |
| `cargo-watchdog/service-runner.py` | Watchdog and observer service runner |
| `cargo-watchdog/launchd/*.plist` | launchd jobs for the watchdog and heartbeat observer |
| `SHA256SUMS` | SHA-256 of every file in this snapshot |

The full provenance table, pin verification and refresh procedure are in
[`docs/INSTALLED_TOOLING.md`](../docs/INSTALLED_TOOLING.md).

These copies contain host-specific paths, fingerprints and launchd labels.
They were published deliberately, by owner decision, in a public repository.
Do not treat the values in them as reusable configuration for another host.
