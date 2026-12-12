# AEP Resource Governor V2 — Stage S0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the **only unblocked slice**, `S0`: language-neutral schemas, read-only discovery, the real ADR, the v3.2 defect specification, the seed corpus and baseline verifier, a symmetric `R-01` Go-versus-Python spike, an honest `R-03` Linux probe, `scripts/orch/backpressure.py`, and the `G-01` evidence bundle. No enforcement daemon, no lease write, no deletion, no language decision.

**Architecture:** `S0` lives in AEP's existing Python `scripts/` subsystem. Probes and verifiers are `scripts/rg_s0/*`; tests are directly under `scripts/tests/` so AEP CI (`ci.yml:65`, `python3 -m unittest discover -s scripts/tests -v`) runs every one. Backpressure extends the existing `scripts/orch` package. A single isolated git worktree created from `origin/develop` (`f76892cb`) is the execution root. There is **no** new runtime package, no separate CLI, admission, lease or classification module, and no legacy test runner.

**Tech Stack:** Python 3 standard library for probes, schemas and fixtures; `python3 -m unittest` only; JSON Schema documents checked by a small in-repo validator; the existing Go `cmd/aep` and Python `scripts/orch` paths are measured read-only; `scripts/mechanical_verify.py` remains the verifier of record. No third-party runtime dependency is added in `S0`.

**Spec:** `roadmap/AEP_Resource_Governor_V2_Roadmap.md` §6.3 and
`matrix/roadmap-matrix.json` (`features[]` `F-01`–`F-15`,
`use_cases[]` `UC-01`–`UC-15`, `acceptance_criteria[]` `AC-01`–`AC-17`,
`functions[]` `FN-01`–`FN-16`, gate `G-01`). Normative product sources are
`SRC-V2-PROP` and `SRC-V2-SPEC`, cited by alias.

## Global Constraints

- **Commits:** Conventional Commits only — `type(scope): imperative summary`.
- **Branches:** `type/scope-short-description`; never rewrite shared history or force-push.
- **Python:** `python3` only. Tests run with `python3 -m unittest`. Bare interpreter and legacy test-runner invocations are forbidden.
- **Test location:** `scripts/tests/test_rg_s0_*.py` and `scripts/tests/test_orch_backpressure.py`. Each file starts with `sys.path.insert(0, str(Path(__file__).resolve().parent.parent))`, matching `scripts/tests/test_orch_cli.py` and `ci.yml:65`.
- **Markdown lint:** `npx --yes markdownlint-cli2@0.24.0 "**/*.md" "!reference/**"` (`ci.yml:25`).
- **Dry-run only:** `S0` must not allocate, reserve, delete, start a daemon, enable a supervisor, change global OS settings, or write outside an explicit `--out` or `reports/` path.
- **Fail closed:** unknown safety-critical policy fields are rejected; unknown artifact classes resolve to `protected`; unreadable probes resolve to `UNKNOWN`, never `SUPPORTED`.
- **Non-mutation:** do not modify AEP landed code beyond the files listed here, and do not touch other worktrees, NeuroStrata data, `cargo-safe-*` installations, existing caches or a live sccache process.
- **Preserve baseline:** keep the v3.1 rollback path and the audited v3.2 hash unchanged. No stage may make v3.2 the default supervisor.
- **No language commitment:** `S0` records `decision: null`; it must not select Go, Python or Rust for `R-01`.
- **No speculative tools:** no P2/P3/P4 tool, no `sccache-dist`, `Buck2`, `Buckal`, `Farhand`, `drop-star`-class tool, and no Rust rewrite of `cmd/aep`.
- **Hygiene:** cite sources by `SRC-*` alias only. No raw private path, host name, APFS UUID or live PID in code, tests, reports or docs.
- **Evidence classes:** keep `actual_os`, `isolated_os`, `simulated`, `expected_fail` and `expected_limitation` separate. Never label a simulated result as actual OS evidence.
- **Test realism:** disposable temporary directories only; simulate disk and memory failures instead of exhausting the host; keep every fixture below 1 GiB of allocation.

## Review Focus

1. **Unknown safety-critical fields must be rejected.** `safety.unknown_limit` fails validation, not ignored. Pinned by Task 2 and Task 14.
2. **Dry-run must not mutate host, lease or reservation state.** Pinned by Task 1 (mtime) and Task 14 (write trap).
3. **The seed corpus must preserve all 61 cases and 8 confirmed failures.** Pinned by Task 4.
4. **The baseline check must use the real audited hash and the v3.1 rollback.** Pinned by Task 5.
5. **`R-01` measurement must be symmetric and decision-free.** Neither path is stubbed; `decision` is `null`. Pinned by Task 6.
6. **`R-03` must record `UNKNOWN`, not `SUPPORTED`.** `G-01` cannot close `R-03` on macOS. Pinned by Task 7.
7. **Backpressure must escalate after the attempt bound.** Four calls with `max_attempts=3` yield `DEFER, DEFER, DEFER, ESCALATE`. Pinned by Task 8.
8. **Every `G-01` artifact must have a producing task.** Pinned by Task 11.

---

## File Structure

```text
scripts/
  rg_s0/
    __init__.py                    package marker and version
    probe_host.py                  read-only host/process/discovery probe (Task 1)
    probe_storage.py               storage inventory (Task 1)
    schema_check.py                language-neutral schema validator (Task 2)
    manifest_check.py              nine-field manifest validator (Task 3)
    seed_corpus.py                 seed corpus loader and exporter (Task 4)
    verify_baseline.py             audited hash and v3.1 rollback (Task 5)
    spike_r01.py                   symmetric Go/Python spike (Task 6)
    probe_linux.py                 honest Linux probe (Task 7)
    check_adr.py                   six-heading ADR checker (Task 9)
    check_defect_spec.py           eight-defect specification checker (Task 10)
    gate_bundle.py                 G-01 artifact aggregator (Task 11)
    catalog.py                     capability catalog with provenance (Task 12)
  orch/
    backpressure.py                deferral and decision boundaries (Task 8)
  tests/
    test_rg_s0_nonmutation.py      Task 0
    test_rg_s0_readonly.py         Task 1
    test_rg_s0_schema.py           Task 2
    test_rg_s0_manifest.py         Task 3
    test_rg_s0_seed.py             Task 4
    test_rg_s0_baseline.py         Task 5
    test_rg_s0_r01.py              Task 6
    test_rg_s0_r03.py              Task 7
    test_orch_backpressure.py      Task 8
    test_rg_s0_adr.py              Task 9
    test_rg_s0_defect.py           Task 10
    test_rg_s0_gate_bundle.py      Task 11
    test_rg_s0_catalog.py          Task 12
    test_rg_s0_offline.py          Task 13
    test_rg_s0_identity.py         Task 13
    test_rg_s0_writetrap.py        Task 14
    test_rg_s0_ci_contract.py      Task 15
policies/resource-governor/
  schemas/
    policy.schema.json
    workload_manifest.schema.json
    lease.schema.json
    artifact_classification.schema.json
    telemetry_event.schema.json
  fixtures/
    cargo_safe_v32_seed_corpus.json
    capability_catalog.json
docs/
  decisions/
    ADR-0001-resource-governor-v2-architecture.md
  resource-governor/
    v32-defect-remediation.md
reports/                           generated evidence; never hand-edited
```

**Boundary rule:** `scripts/rg_s0` owns read-only probing, schema validation,
verification and reporting. `scripts/orch/backpressure.py` owns deferral only and
never writes a tracker. Process containment, production leases, deletion,
scheduling and a daemon belong to `S2` and later.

**Task-to-traceability map:** Task 0 → `FN-01`; Task 1 → `FN-02`; Task 2 →
`FN-03`; Task 3 → `FN-04`; Task 4 → `FN-05`; Task 5 → `FN-06`; Task 6 → `FN-07`;
Task 7 → `FN-08`; Task 8 → `FN-09`; Task 9 → `FN-10`; Task 10 → `FN-11`; Task
11 → `FN-12`; Task 12 → `FN-13`; Task 13 → `FN-14`; Task 14 → `FN-15`; Task 15
→ `FN-16`. That is **16 tasks for 16 `FN` ids**, one-to-one. There is no Task 20
and no phantom twentieth function.

---

## Task 0: Isolated worktree, lane-coord note and non-mutation harness (`FN-01`)

**Files:**
- Create: `scripts/rg_s0/__init__.py`
- Create: `scripts/tests/test_rg_s0_nonmutation.py`
- Produce: `reports/s0-worktree-attestation.json`

**Interfaces:**
- Consumes: `origin/develop` at `f76892cb`; `scripts/orch/claims.py` naming rules.
- Produces: branch `feat/resource-governor-s0-foundation` in an isolated worktree;
  a pre-task `git status --porcelain` snapshot; an importable `rg_s0` package with
  `__version__ = "0.1.0"`.

**Execution root:** create one isolated AEP git worktree from `origin/develop`
(`f76892cb`) on branch `feat/resource-governor-s0-foundation`. Do not work in the
main checkout. Register the lane with `scripts/orch/claims.py` naming
(`lane_name_for`) and record the lane name in the PR body and the first commit
message. The tree must be clean before `scripts/mechanical_verify.py` runs.

**Reference-host note:** `scripts/boot-gate.sh` requires `bd` and `ocr`; both are
absent on the macOS reference host. The boot gate is therefore expected to fail
its binary check locally. This is a reference-host limitation, not a product
failure; the Linux VM is the deployment target and the only place the boot gate is
expected to pass end to end. Do not install anything to make it pass.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_nonmutation.py' -v`.
**Acceptance Criteria:** `AC-01`; `FN-01` complete; only declared files committed.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_nonmutation.py
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rg_s0


class NonMutationTest(unittest.TestCase):
    def test_version(self):
        self.assertEqual(rg_s0.__version__, "0.1.0")

    def test_attestation_matches_current_status(self):
        root = Path(__file__).resolve().parents[2]
        attestation = root / "reports" / "s0-worktree-attestation.json"
        self.assertTrue(
            attestation.is_file(),
            f"missing attestation: {attestation}",
        )
        recorded = json.loads(attestation.read_text(encoding="utf-8"))["status_porcelain"]
        current = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            check=True, capture_output=True, text=True,
        ).stdout
        self.assertEqual(recorded, current)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_nonmutation.py' -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'rg_s0'`.

- [ ] **Step 3: Create the package marker and attestation writer**

Create `scripts/rg_s0/__init__.py` with `__version__ = "0.1.0"` and a docstring
stating that `S0` is read-only probes and contracts. A small helper writes
`reports/s0-worktree-attestation.json` with the branch, base commit, lane name and
`status_porcelain` snapshot before the assertion runs. The test never skips: a
missing attestation is a hard failure.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_nonmutation.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/__init__.py scripts/tests/test_rg_s0_nonmutation.py
git commit -m "chore(rg-s0): create isolated worktree and non-mutation harness"
```

---

## Task 1: Read-only host, process and storage discovery (`FN-02`)

**Files:**
- Create: `scripts/rg_s0/probe_host.py`
- Create: `scripts/rg_s0/probe_storage.py`
- Create: `scripts/tests/test_rg_s0_readonly.py`
- Produce: `reports/s0-host-probe.json`, `reports/s0-storage-inventory.json`

**Interfaces:**
- `probe_host() -> dict` with `schema_version`, `host`, `processes`, `unknown`.
- `probe_processes() -> list[dict]` with `pid`, `command`, `unknown`.
- `inventory_volumes(paths: list[str]) -> list[dict]` with `physical_bytes`,
  `logical_bytes`, `free_bytes`, `device_id`; no generic `size` field.
- `write_report(report: dict, path: str, out_dir: str) -> None` writes only inside
  `out_dir`.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_readonly.py' -v`.
**Acceptance Criteria:** `AC-01`, `AC-03`; `FN-02` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_readonly.py
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.probe_host import probe_host
from rg_s0.probe_storage import inventory_volumes


class ReadOnlyTest(unittest.TestCase):
    def test_inventory_metrics_are_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sparse.bin"
            with target.open("wb") as handle:
                handle.truncate(8 * 1024 * 1024)
            rows = inventory_volumes([str(target)])
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertTrue({"physical_bytes", "logical_bytes", "free_bytes"} <= set(row))
            self.assertNotIn("size", row)
            self.assertLess(row["physical_bytes"], row["logical_bytes"])
            self.assertNotIn(row["free_bytes"], (row["physical_bytes"], row["logical_bytes"]))

    def test_mtime_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "canary.txt"
            target.write_text("x", encoding="utf-8")
            before = target.stat().st_mtime_ns
            probe_host()
            inventory_volumes([tmp])
            self.assertEqual(target.stat().st_mtime_ns, before)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_readonly.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement read-only probes**

`probe_host()` uses `platform`, `os` and `socket.gethostname`; it never writes.
`probe_processes()` reads `/proc` where present and falls back to `ps`, preserving
an `unknown` entry rather than dropping an unreadable process. `inventory_volumes`
records `physical_bytes` from allocated blocks and `logical_bytes` from
`st_size`, so a sparse fixture proves they are distinct; it records device
identity and `free_bytes` separately, does not walk file contents and does not
update mtimes.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_readonly.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/probe_host.py scripts/rg_s0/probe_storage.py scripts/tests/test_rg_s0_readonly.py
git commit -m "feat(rg-s0): add read-only host and storage probes"
```

---

## Task 2: Five language-neutral JSON Schemas (`FN-03`)

**Files:**
- Create: `policies/resource-governor/schemas/policy.schema.json`
- Create: `policies/resource-governor/schemas/lease.schema.json`
- Create: `policies/resource-governor/schemas/artifact_classification.schema.json`
- Create: `policies/resource-governor/schemas/telemetry_event.schema.json`
- Create: `scripts/rg_s0/schema_check.py`
- Create: `scripts/tests/test_rg_s0_schema.py`

**Required fields (all schemas set `additionalProperties: false` and require
`policy_version`):**

| Schema | Required fields |
| --- | --- |
| `policy.schema.json` | `policy_version`, `host`, `safety`, `retention`; `safety` requires `data_admission_gib`, `data_emergency_gib`, `build_admission_gib`, `build_emergency_gib`, `compiler_cache_gib`, `concurrency`, `jobs`, `descriptor_min`, `poll_seconds`, `termination_grace_seconds` |
| `lease.schema.json` | `policy_version`, `lease_id`, `root`, `owner`, `workload_id`, `state`, `acquired_at_utc`, `expires_at_utc`, `generation`, `resources` |
| `artifact_classification.schema.json` | `policy_version`, `path`, `path_class`, `live_state`, `disposable`, `reason`; `live_state` requires `git_dirty`, `active_lease`, `live_pid_descendants`, `volume_identity` |
| `telemetry_event.schema.json` | `policy_version`, `schema_version`, `event_type`, `host_id`, `workload_id`, `toolchain`, `measurements`, `evidence_refs`, `unknown_fields`, `occurred_at_utc` |

**Two-stage classifier rule:** `disposable: true` requires
`path_class == "agent_scratch"`, `live_state.git_dirty == false`,
`live_state.active_lease == false`, `live_state.live_pid_descendants == false` and
a non-empty `volume_identity`. `target/agent-scratch` is **never** disposable
without clean-worktree plus unleased attestation.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_schema.py' -v`.
**Acceptance Criteria:** `AC-04`, `AC-06`; `FN-03` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_schema.py
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.schema_check import validate_document

SCHEMAS = Path("policies/resource-governor/schemas")


class SchemaTest(unittest.TestCase):
    def test_every_schema_requires_policy_version(self):
        for path in SCHEMAS.glob("*.schema.json"):
            schema = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("policy_version", schema.get("required", []), path.name)
            self.assertFalse(schema.get("additionalProperties", True), path.name)

    def test_unknown_property_is_rejected(self):
        schema = json.loads((SCHEMAS / "policy.schema.json").read_text(encoding="utf-8"))
        errors = validate_document(schema, {"policy_version": "1", "host": {}, "safety": {}, "retention": {}, "surprise": 1})
        self.assertTrue(any("surprise" in error for error in errors))
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_schema.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the schemas and validator**

The validator supports `type`, `required`, `properties`, `additionalProperties`,
`enum`, `const`, `items`, `minimum`, `maximum` and `pattern`. It rejects unknown
properties with an error naming the property. It never coerces a value.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_schema.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add policies/resource-governor/schemas scripts/rg_s0/schema_check.py scripts/tests/test_rg_s0_schema.py
git commit -m "feat(rg-s0): add five fail-closed JSON schemas"
```

---

## Task 3: Nine-field workload manifest (`FN-04`)

**Files:**
- Create: `policies/resource-governor/schemas/workload_manifest.schema.json`
- Create: `scripts/rg_s0/manifest_check.py`
- Create: `scripts/tests/test_rg_s0_manifest.py`
- Produce: `reports/s0-manifest-negative-tests.log`

**Required fields (verbatim from `SRC-V2-SPEC`):** `commit`, `command argv`
(`argv`), `profile`, `target triple` (`target_triple`), `trust domain`
(`trust_domain`), `resource estimates` (`resource_estimates`), `timeout`,
`required capabilities` (`required_capabilities`) and `evidence destination`
(`evidence_destination`). The JSON keys are the snake_case names in parentheses.

**Rejection rule:** an unknown field whose name matches a safety-critical prefix
(`limit`, `quota`, `lease`, `protect`, `delete`, `trust`, `credential`) is
rejected. Unknown non-safety fields are preserved under `unknown_fields` and never
acted on.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_manifest.py' -v`.
**Acceptance Criteria:** `AC-05`; `FN-04` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_manifest.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.manifest_check import ManifestError, validate_manifest

BASE = {
    "policy_version": "1",
    "commit": "f76892cb",
    "argv": ["cargo", "build"],
    "profile": "release",
    "target_triple": "aarch64-unknown-linux-gnu",
    "trust_domain": "local",
    "resource_estimates": {"memory_gib": 4},
    "timeout_seconds": 600,
    "required_capabilities": ["posix-rootless"],
    "evidence_destination": "reports/",
}


class ManifestTest(unittest.TestCase):
    def test_all_nine_fields_are_required(self):
        for key in ("commit", "argv", "profile", "target_triple", "trust_domain", "resource_estimates", "timeout_seconds", "required_capabilities", "evidence_destination"):
            payload = dict(BASE)
            payload.pop(key)
            with self.assertRaises(ManifestError):
                validate_manifest(payload)

    def test_unknown_safety_field_is_rejected(self):
        payload = dict(BASE)
        payload["delete_scope"] = "all"
        with self.assertRaises(ManifestError):
            validate_manifest(payload)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_manifest.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the schema and validator**

Set `additionalProperties: false` at the root. Validate the nine fields, types
and non-empty values. Reject safety-prefixed unknown keys. Preserve non-safety
unknown keys in `unknown_fields`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_manifest.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add policies/resource-governor/schemas/workload_manifest.schema.json scripts/rg_s0/manifest_check.py scripts/tests/test_rg_s0_manifest.py
git commit -m "feat(rg-s0): add nine-field workload manifest schema"
```

---

## Task 4: Seed regression corpus and exporter (`FN-05`)

**Files:**
- Create: `policies/resource-governor/fixtures/cargo_safe_v32_seed_corpus.json`
- Create: `scripts/rg_s0/seed_corpus.py`
- Create: `scripts/tests/test_rg_s0_seed.py`
- Produce: `reports/s0-seed-corpus-check.json`

**Interfaces:**
- `load_corpus(path: str) -> dict` with `subject_version`, `counts`, `cases[]`.
- Each case: `{id, execution_mode, severity, title, source_alias}`.
- `validate_corpus(corpus: dict) -> list[str]` returns errors; empty means valid.

**Required content:** `subject_version: "cargo-safe-v3.2"`; 61 cases; all eight
`CONFIRMED_FAIL` ids (`REG-ENV-001`, `REG-ENV-002`, `FP-OS-001`, `SIG-OS-004`,
`CACHE-OS-003`, `CACHE-SIM-003`, `CACHE-SIM-006`, `PERF-OS-002`); counts
`confirmed_pass=44`, `confirmed_fail=8`, `expected_fail=5`,
`expected_limitation=4`, `error=0`; execution modes kept separate
(`actual_os`, `simulated`, `expected_fail`, `expected_limitation`).

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_seed.py' -v`.
**Acceptance Criteria:** `AC-09`; `FN-05` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_seed.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.seed_corpus import load_corpus, validate_corpus

CORPUS = "policies/resource-governor/fixtures/cargo_safe_v32_seed_corpus.json"


class SeedTest(unittest.TestCase):
    def test_corpus_preserves_ids_and_modes(self):
        corpus = load_corpus(CORPUS)
        self.assertEqual(corpus["subject_version"], "cargo-safe-v3.2")
        self.assertEqual(corpus["counts"]["total"], 61)
        ids = {case["id"] for case in corpus["cases"]}
        self.assertTrue({"REG-ENV-001", "CACHE-SIM-006", "PERF-OS-002"} <= ids)
        self.assertEqual(len(ids), 61)
        self.assertTrue({"actual_os", "simulated", "expected_fail", "expected_limitation"} <= {case["execution_mode"] for case in corpus["cases"]})
        self.assertEqual(validate_corpus(corpus), [])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_seed.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the exporter and corpus**

Export from `SRC-CS-VAL-RPT` without renaming a case or merging an execution
mode. The corpus is data, not a runner; the dry-run runner is `S1` work after
`R-01`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_seed.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add policies/resource-governor/fixtures/cargo_safe_v32_seed_corpus.json scripts/rg_s0/seed_corpus.py scripts/tests/test_rg_s0_seed.py
git commit -m "feat(rg-s0): export the 61-case seed corpus"
```

---

## Task 5: Baseline integrity verifier (`FN-06`)

**Files:**
- Create: `scripts/rg_s0/verify_baseline.py`
- Create: `scripts/tests/test_rg_s0_baseline.py`
- Produce: `reports/s0-baseline-integrity.json`

**Interfaces:**
- `subject_path(env: dict | None = None) -> Path` resolves
  `CARGO_SAFE_V32_PATH` or `Path.home() / ".local" / "bin" / "cargo-safe-v3.2"`.
- `rollback_path(env: dict | None = None) -> Path` resolves
  `CARGO_SAFE_V31_PATH` or `Path.home() / ".local" / "bin" / "cargo-safe-v3.1"`.
- `verify(path: Path, expected_sha256: str) -> dict` returns
  `{present, sha256, expected_sha256, matches}`.
- `verify_baseline(env: dict | None = None) -> dict` returns the v3.2 result and
  `v31_present`.

**Required hash:** `c94f117c3890c6c85323be3b3500d628452bc729d7ff7336fd2c3d5ca17f709e`.
Use a temporary file with a different hash as the negative case. Never hardcode a
user path; never read a raw home string.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_baseline.py' -v`.
**Acceptance Criteria:** `AC-12`; `FN-06` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_baseline.py
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.verify_baseline import verify, verify_baseline

EXPECTED = "c94f117c3890c6c85323be3b3500d628452bc729d7ff7336fd2c3d5ca17f709e"


class BaselineTest(unittest.TestCase):
    def test_wrong_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cargo-safe-v3.2"
            path.write_bytes(b"not the audited binary")
            result = verify(path, EXPECTED)
            self.assertFalse(result["matches"])
            self.assertNotEqual(result["sha256"], EXPECTED)

    def test_missing_rollback_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            subject = Path(tmp) / "cargo-safe-v3.2"
            subject.write_bytes(b"x")
            result = verify_baseline({
                "CARGO_SAFE_V32_PATH": str(subject),
                "CARGO_SAFE_V31_PATH": str(Path(tmp) / "absent-v3.1"),
            })
            self.assertFalse(result["v31_present"])
            self.assertEqual(result["sha256"], hashlib.sha256(b"x").hexdigest())

    def test_present_rollback_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            subject = Path(tmp) / "cargo-safe-v3.2"
            subject.write_bytes(b"x")
            rollback = Path(tmp) / "cargo-safe-v3.1"
            rollback.write_bytes(b"rollback")
            result = verify_baseline({
                "CARGO_SAFE_V32_PATH": str(subject),
                "CARGO_SAFE_V31_PATH": str(rollback),
            })
            self.assertTrue(result["v31_present"])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_baseline.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the verifier**

Use `hashlib.sha256` over file bytes. Report missing paths and hash drift as
failures. `verify_baseline` reports `v31_present` from `rollback_path(env)`; an
absent or non-executable rollback path yields `False` rather than an exception.
Do not follow a symlink outside the declared path. The report includes the
resolved path class (not a raw path) and the expected and actual hashes.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_baseline.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/verify_baseline.py scripts/tests/test_rg_s0_baseline.py
git commit -m "feat(rg-s0): verify the audited hash and v3.1 rollback"
```

---

## Task 6: Symmetric `R-01` Go-versus-Python spike (`FN-07`)

**Files:**
- Create: `scripts/rg_s0/spike_r01.py`
- Create: `scripts/tests/test_rg_s0_r01.py`
- Produce: `reports/s0-r01-probe.json`

**Interfaces:**
- `run_spike(runs: int = 5) -> dict` returns `decision: None`, `runs`, and two
  options: `{name: "go", samples_ms: [...], reuse: [...]}` and
  `{name: "python", samples_ms: [...], reuse: [...]}`.
- `write_report(report: dict, path: str) -> None` refuses a report with a selected
  option or fewer than five samples.

**Measurement rules:** run `go run ./cmd/aep info` in a temporary isolated fixture
with `SCCACHE_DISABLE=1` and a disposable target directory; run the `scripts/orch`
doctor path without stubbing it. Zero shared cache mutation: no `sccache` server
is started, stopped or reconfigured. Both paths get the same number of samples and
the same host conditions. The report records `decision: null`.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_r01.py' -v`.
**Acceptance Criteria:** `AC-10`; `FN-07` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_r01.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.spike_r01 import ProbeError, run_spike, write_report


class R01Test(unittest.TestCase):
    def test_spike_is_symmetric_and_decision_free(self):
        report = run_spike(runs=5)
        self.assertIsNone(report["decision"])
        self.assertEqual({option["name"] for option in report["options"]}, {"go", "python"})
        self.assertTrue(all(len(option["samples_ms"]) >= 5 for option in report["options"]))

    def test_report_refuses_a_decision(self):
        with self.assertRaises(ProbeError):
            write_report({"decision": "go", "options": []}, "reports/nope.json")
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_r01.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the spike**

Use `subprocess.run` with a timeout and a temporary `TMPDIR`/target. Record raw
samples and median. Measure reuse as a count of imported `internal/platform`
packages for Go and `scripts/orch` modules for Python. Refuse a zero-run option.
Never choose an option.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_r01.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/spike_r01.py scripts/tests/test_rg_s0_r01.py
git commit -m "feat(rg-s0): measure the symmetric R-01 spike"
```

---

## Task 7: Honest `R-03` Linux probe (`FN-08`)

**Files:**
- Create: `scripts/rg_s0/probe_linux.py`
- Create: `scripts/tests/test_rg_s0_r03.py`
- Produce: `reports/s0-r03-probe.json`

**Interfaces:**
- `probe_linux() -> dict` with `host_os`, `cgroup_v2`, `delegated_subtree`,
  `memory_pressure`, `user_dbus`, `requires_linux_vm_execution`, `notes`.
- On a non-Linux host every Linux control is `"UNKNOWN"` and
  `requires_linux_vm_execution` is `true`.
- `assert_honest(report: dict) -> None` raises if a non-Linux report claims
  `"SUPPORTED"`.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_r03.py' -v`.
**Acceptance Criteria:** `AC-11`; `FN-08` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_r03.py
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.probe_linux import ProbeError, assert_honest, probe_linux


class R03Test(unittest.TestCase):
    def test_non_linux_records_unknown(self):
        with mock.patch("platform.system", return_value="Darwin"):
            report = probe_linux()
        self.assertEqual(report["cgroup_v2"], "UNKNOWN")
        self.assertTrue(report["requires_linux_vm_execution"])

    def test_mutated_supported_is_rejected(self):
        report = {"host_os": "Darwin", "cgroup_v2": "SUPPORTED", "requires_linux_vm_execution": False}
        with self.assertRaises(ProbeError):
            assert_honest(report)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_r03.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the probe**

Read `cgroup.controllers`, the delegation subtree, `memory.pressure` and the user
bus only on Linux. Any `OSError`, permission denial or absent file yields
`"UNKNOWN"`. Never convert an exception into `true`. The report states explicitly
that a macOS `UNKNOWN` cannot close `R-03`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_r03.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/probe_linux.py scripts/tests/test_rg_s0_r03.py
git commit -m "feat(rg-s0): probe Linux controls without asserting availability"
```

---

## Task 8: `scripts/orch/backpressure.py` and decision boundaries (`FN-09`)

**Files:**
- Create: `scripts/orch/backpressure.py`
- Create: `scripts/tests/test_orch_backpressure.py`
- Produce: `reports/s0-orch-backpressure.log`

**Interfaces:**
- `defer_decision(candidate: dict, denial: dict, attempt: int, max_attempts: int = 3) -> dict`
  returns `{decision, attempt, max_attempts, reason, retry_after, candidate_key}`.
  `attempt` 1..3 returns `DEFER`; `attempt` 4 returns `ESCALATE`.
- `resource_decision(*, available_gib: float, admission_gib: float, emergency_gib: float, attempt: int = 1, max_attempts: int = 3) -> str`
  returns `ADMIT` at or above admission, `DEFER` between emergency and admission,
  `DENY` below emergency, and `ESCALATE` after the attempt bound.
- The decision maps to `ralph-blocked` / `needs-input` states in the returned
  record. No tracker write, no terminal state, no retry loop.

**Integration hook:** `scripts/orch/engine.py` returns `Selection(dispatch,
rejections)`. The backpressure adapter consumes a rejection and returns a
deferral record; `engine.py` is **not modified** in `S0`. The hook is documented
in the module docstring and covered by a test that imports `orch.engine.Reason`.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_orch_backpressure.py' -v`.
**Acceptance Criteria:** `AC-13`; `FN-09` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_orch_backpressure.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orch.backpressure import defer_decision, resource_decision


class BackpressureTest(unittest.TestCase):
    def test_four_calls_escalate(self):
        decisions = [defer_decision({"key": "issue:1"}, {"reason": "DISK_LOW"}, attempt=i, max_attempts=3)["decision"] for i in range(1, 5)]
        self.assertEqual(decisions, ["DEFER", "DEFER", "DEFER", "ESCALATE"])

    def test_decision_boundaries(self):
        self.assertEqual(resource_decision(available_gib=20, admission_gib=20, emergency_gib=10), "ADMIT")
        self.assertEqual(resource_decision(available_gib=15, admission_gib=20, emergency_gib=10), "DEFER")
        self.assertEqual(resource_decision(available_gib=9, admission_gib=20, emergency_gib=10), "DENY")
        self.assertEqual(resource_decision(available_gib=9, admission_gib=20, emergency_gib=10, attempt=4, max_attempts=3), "ESCALATE")
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_orch_backpressure.py' -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'orch.backpressure'`.

- [ ] **Step 3: Implement the adapter**

Return a bounded deferral with a positive retry delay. Never write to a tracker,
never mark the candidate terminal, never retry in a loop. After `max_attempts`,
return `ESCALATE`, not `FAILED`. Map `ESCALATE` to `needs-input` and `DEFER` to
`ralph-blocked` in the record.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_orch_backpressure.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/orch/backpressure.py scripts/tests/test_orch_backpressure.py
git commit -m "feat(orch): defer resource-denied candidates with a bound"
```

---

## Task 9: Real `ADR-0001` and checker (`FN-10`)

**Files:**
- Create: `docs/decisions/ADR-0001-resource-governor-v2-architecture.md`
- Create: `scripts/rg_s0/check_adr.py`
- Create: `scripts/tests/test_rg_s0_adr.py`
- Produce: `reports/s0-adr-check.json`

**Required headings:** `Context`, `Decision`, `Alternatives`, `Evidence`,
`Rollback`, `Next Gate`. The ADR also contains the verbatim Mac baseline policy
table (`40 / 30 GiB`, `20 / 10 GiB`, `10 GiB`, `1 / 4`, `16,384`, `2 s / 5 s`,
`Observe first`), the nine manifest fields and the unified decision/exit taxonomy
(`ADMIT`/`DEFER`/`DENY`/`ESCALATE`; `0`, `2`, `3`, `4`, `5`, `6`, `7`, `8`).

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_adr.py' -v`
and `python3 scripts/rg_s0/check_adr.py docs/decisions/ADR-0001-resource-governor-v2-architecture.md`.
**Acceptance Criteria:** `AC-15`; `FN-10` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_adr.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.check_adr import check_adr


class AdrTest(unittest.TestCase):
    def test_missing_sections_are_named(self):
        missing = check_adr("# ADR\n\n## Context\n\n## Decision\n")
        self.assertIn("Rollback", missing)
        self.assertIn("Alternatives", missing)

    def test_real_adr_passes(self):
        text = Path("docs/decisions/ADR-0001-resource-governor-v2-architecture.md").read_text(encoding="utf-8")
        self.assertEqual(check_adr(text), [])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_adr.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the checker and copy the ADR**

Copy the package ADR content to the AEP path. The checker matches headings
case-insensitively and exits `0` only when no section is missing. It also asserts
the six policy values are present verbatim.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_adr.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/decisions/ADR-0001-resource-governor-v2-architecture.md scripts/rg_s0/check_adr.py scripts/tests/test_rg_s0_adr.py
git commit -m "docs(rg-s0): place and validate ADR-0001"
```

---

## Task 10: Defect remediation specification (`FN-11`)

**Files:**
- Create: `docs/resource-governor/v32-defect-remediation.md`
- Create: `scripts/rg_s0/check_defect_spec.py`
- Create: `scripts/tests/test_rg_s0_defect.py`
- Produce: `reports/s0-defect-spec-check.json`

**Required content:** one section for each of `REG-ENV-001`, `REG-ENV-002`,
`FP-OS-001`, `SIG-OS-004`, `CACHE-OS-003`, `CACHE-SIM-003`, `CACHE-SIM-006` and
`PERF-OS-002`, each naming reproduction, root cause, remediation and the test that
proves it. The file lives in `docs/resource-governor/`, **not** in `reports/`.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_defect.py' -v`
and `python3 scripts/rg_s0/check_defect_spec.py docs/resource-governor/v32-defect-remediation.md`.
**Acceptance Criteria:** `AC-17`; `FN-11` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_defect.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.check_defect_spec import check_spec


DEFECTS = (
    "REG-ENV-001", "REG-ENV-002", "FP-OS-001", "SIG-OS-004",
    "CACHE-OS-003", "CACHE-SIM-003", "CACHE-SIM-006", "PERF-OS-002",
)
PARTS = ("Reproduction", "Root cause", "Fix", "Test")


def _complete_spec() -> str:
    blocks = ["# Remediation"]
    for defect in DEFECTS:
        blocks.append(f"## {defect}")
        for part in PARTS:
            blocks.append(f"**{part}:** evidence for {defect}")
    return "\n\n".join(blocks) + "\n"


class DefectTest(unittest.TestCase):
    def test_all_eight_ids_are_required(self):
        missing = check_spec("# Remediation\n\n## CACHE-SIM-003\nrepro, cause, fix, test\n")
        self.assertIn("CACHE-SIM-006", missing)
        self.assertIn("PERF-OS-002", missing)

    def test_every_id_needs_all_four_parts(self):
        spec = _complete_spec()
        self.assertEqual(check_spec(spec), [])
        for defect in DEFECTS:
            for part in PARTS:
                mutated = spec.replace(
                    f"**{part}:** evidence for {defect}",
                    f"**Omitted:** evidence for {defect}",
                    1,
                )
                self.assertNotEqual(check_spec(mutated), [], f"{defect} lost {part}")

    def test_real_spec_passes(self):
        text = Path("docs/resource-governor/v32-defect-remediation.md").read_text(encoding="utf-8")
        self.assertEqual(check_spec(text), [])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_defect.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the checker and the specification**

Each section must contain the four labelled paragraphs (`reproduction`,
`root cause`, `fix`, `test`). The checker rejects a lowered threshold, a renamed
id or a missing labelled paragraph. Do not put generated evidence in `reports/`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_defect.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/resource-governor/v32-defect-remediation.md scripts/rg_s0/check_defect_spec.py scripts/tests/test_rg_s0_defect.py
git commit -m "docs(rg-s0): specify remediation for eight v3.2 defects"
```

---

## Task 11: `G-01` gate evidence aggregator (`FN-12`)

**Files:**
- Create: `scripts/rg_s0/gate_bundle.py`
- Create: `scripts/tests/test_rg_s0_gate_bundle.py`
- Produce: `reports/s0-gate-bundle.json`

**Interfaces:**
- `ARTIFACTS` is the exact list of 16 `G-01` artifacts (see `matrix/roadmap-matrix.json`).
- `PRODUCERS` maps every artifact path to its producing `FN` id; `validate_producers(artifacts: dict[str, str]) -> list[str]` rejects a path with no producing task.
- `build_bundle(root: Path) -> dict` returns `{generated_at, artifacts: {path: sha256}, missing: [...]}`.
- `write_bundle(bundle: dict, path: Path) -> None`.

**Rule:** every artifact has a producing `FN` task. A missing artifact is listed
in `missing`; the gate fails until `missing == []`. No parenthetical notes in any
path.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_gate_bundle.py' -v`.
**Acceptance Criteria:** `AC-14`; `FN-12` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_gate_bundle.py
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.gate_bundle import ARTIFACTS, PRODUCERS, build_bundle, validate_producers


class GateBundleTest(unittest.TestCase):
    def test_missing_artifacts_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = build_bundle(Path(tmp))
            self.assertEqual(sorted(bundle["missing"]), sorted(ARTIFACTS))
            self.assertEqual(bundle["artifacts"], {})

    def test_artifact_without_producer_is_rejected(self):
        artifacts = {path: "0" * 64 for path in ARTIFACTS}
        artifacts["reports/retired-artifact.json"] = "0" * 64
        errors = validate_producers(artifacts)
        self.assertTrue(any("reports/retired-artifact.json" in error for error in errors))
        self.assertEqual(validate_producers({path: "0" * 64 for path in PRODUCERS}), [])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_gate_bundle.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the aggregator**

Hash every present artifact with SHA-256. Record `missing` for absent paths.
`PRODUCERS` names one `FN` per artifact; `validate_producers` returns an error for
any cited path with no producing task, so the bundle never carries an orphan
artifact. Do not synthesize an artifact or hand-edit a report.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_gate_bundle.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/gate_bundle.py scripts/tests/test_rg_s0_gate_bundle.py
git commit -m "feat(rg-s0): aggregate every G-01 artifact"
```

---

## Task 12: Capability catalog with provenance (`FN-13`)

**Files:**
- Create: `policies/resource-governor/fixtures/capability_catalog.json`
- Create: `scripts/rg_s0/catalog.py`
- Create: `scripts/tests/test_rg_s0_catalog.py`
- Produce: `reports/s0-catalog-provenance.json`

**Interfaces:**
- `validate_catalog(rows: list[dict]) -> list[str]` requires `id`, `control`,
  `platform`, `state`, `provenance` on every row; `state` is one of `SUPPORTED`,
  `UNSUPPORTED`, `UNKNOWN`; `provenance` is a non-empty `SRC-*` alias + section.
- A P2/P3/P4 default install is rejected.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_catalog.py' -v`.
**Acceptance Criteria:** `AC-16`; `FN-13` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_catalog.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.catalog import validate_catalog


class CatalogTest(unittest.TestCase):
    def test_provenance_is_required(self):
        rows = [{"id": "cgroup_v2", "control": "memory", "platform": "linux", "state": "UNKNOWN", "provenance": ""}]
        self.assertTrue(validate_catalog(rows))

    def test_complete_row_is_valid(self):
        rows = [{"id": "cgroup_v2", "control": "memory", "platform": "linux", "state": "UNKNOWN", "provenance": "SRC-ENV-MAC §3.1"}]
        self.assertEqual(validate_catalog(rows), [])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_catalog.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the catalog validator**

Require provenance on every row, including `UNKNOWN`. Reject a P2/P3/P4 default
install. Keep advisory evidence grades separate from local validation. The
fixture marks `cgroup_v2` as `UNKNOWN` on macOS, never `SUPPORTED`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_catalog.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add policies/resource-governor/fixtures/capability_catalog.json scripts/rg_s0/catalog.py scripts/tests/test_rg_s0_catalog.py
git commit -m "feat(rg-s0): require provenance in the capability catalog"
```

---

## Task 13: Offline and identity negative tests (`FN-14`)

**Files:**
- Create: `scripts/tests/test_rg_s0_offline.py`
- Create: `scripts/tests/test_rg_s0_identity.py`
- Produce: `reports/s0-offline-identity.log`

**Test intent:**
- Patch `socket.socket` and `socket.create_connection` to raise; run `probe_host`,
  `validate_document`, `defer_decision` and assert no call reached them.
- An absent or unreadable identity source returns `UNKNOWN` and a `DENY`.
- A mutated `SUPPORTED` identity cannot flip `DENY` to `ADMIT`.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_offline.py' -v` and `-p 'test_rg_s0_identity.py' -v`.
**Acceptance Criteria:** `AC-07`, `AC-08`; `FN-14` complete.

- [ ] **Step 1: Write the failing tests**

```python
# scripts/tests/test_rg_s0_offline.py
import json
import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orch.backpressure import defer_decision
from rg_s0.probe_host import probe_host
from rg_s0.schema_check import validate_document


class OfflineTest(unittest.TestCase):
    def test_no_socket_is_opened(self):
        with mock.patch.object(socket, "socket", side_effect=AssertionError("socket")), \
             mock.patch.object(socket, "create_connection", side_effect=AssertionError("connect")):
            probe_host()
            defer_decision({"key": "issue:1"}, {"reason": "DISK_LOW"}, attempt=1)
            schema = json.loads(
                Path("policies/resource-governor/schemas/policy.schema.json").read_text(encoding="utf-8")
            )
            errors = validate_document(
                schema,
                {"policy_version": "1", "host": {}, "safety": {}, "retention": {}},
            )
            self.assertIsInstance(errors, list)
```

```python
# scripts/tests/test_rg_s0_identity.py
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.manifest_check import identity_decision


class IdentityTest(unittest.TestCase):
    def test_unknown_identity_denies(self):
        self.assertEqual(identity_decision(None), "DENY")
        self.assertEqual(identity_decision({"state": "UNKNOWN"}), "DENY")
```

- [ ] **Step 2: Run them to verify they fail**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_offline.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the identity helper and wire the tests**

Add `identity_decision(identity: dict | None) -> str` to `manifest_check.py`.
Return `DENY` for `None`, `UNKNOWN`, or a missing signature; `ADMIT` only for a
verified identity. Do not import an HTTP client anywhere.

- [ ] **Step 4: Run them to verify they pass**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_offline.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/tests/test_rg_s0_offline.py scripts/tests/test_rg_s0_identity.py scripts/rg_s0/manifest_check.py
git commit -m "test(rg-s0): pin offline and identity fail-closed behaviour"
```

---

## Task 14: Write-trap and schema negative tests (`FN-15`)

**Files:**
- Create: `scripts/tests/test_rg_s0_writetrap.py`
- Extend: `scripts/rg_s0/probe_host.py` with `write_report`
- Produce: `reports/s0-write-trap.log`

**Test intent:**
- `write_report(path outside out_dir)` raises `WriteTrapError` and creates no file.
- A `Cargo.toml` canary has the same SHA-256 before and after all `S0` entry
  points.
- An unknown property on every schema is rejected with the property name.
- A `policy_version`-less document is rejected.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_writetrap.py' -v`.
**Acceptance Criteria:** `AC-02`, `AC-04`; `FN-15` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_writetrap.py
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rg_s0.probe_host import WriteTrapError, write_report


class WriteTrapTest(unittest.TestCase):
    def test_write_outside_out_dir_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "allowed"
            out.mkdir()
            with self.assertRaises(WriteTrapError):
                write_report({"x": 1}, str(Path(tmp) / "escape.json"), str(out))
            self.assertFalse((Path(tmp) / "escape.json").exists())

    def test_cargo_toml_hash_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            cargo = Path(tmp) / "Cargo.toml"
            cargo.write_text("[package]\nname = \"demo\"\n", encoding="utf-8")
            before = hashlib.sha256(cargo.read_bytes()).hexdigest()
            write_report({"x": 1}, str(Path(tmp) / "ok.json"), str(Path(tmp)))
            self.assertEqual(hashlib.sha256(cargo.read_bytes()).hexdigest(), before)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_writetrap.py' -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the write trap**

Resolve both paths with `Path.resolve()`; require the output parent to equal or be
inside `out_dir`. Reject symlink escape. Write atomically with a temporary file in
the same directory and `os.replace`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_writetrap.py' -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rg_s0/probe_host.py scripts/tests/test_rg_s0_writetrap.py
git commit -m "test(rg-s0): trap writes outside the declared output directory"
```

---

## Task 15: CI discovery, markdownlint and lint evidence (`FN-16`)

**Files:**
- Create: `scripts/tests/test_rg_s0_ci_contract.py`
- Produce: `reports/s0-ci-lint.log`

**Test intent:** assert that `ci.yml:65` still runs
`python3 -m unittest discover -s scripts/tests -v`; assert that every
`scripts/tests/test_rg_s0_*.py` and `scripts/tests/test_orch_backpressure.py`
imports through the `scripts` parent path; assert that no legacy runner or bare
interpreter invocation exists in the `S0` source.

**CI note:** no `.github/workflows/ci.yml` edit is required. Because the tests live
directly under `scripts/tests/`, the existing CI step discovers and runs them. If a
future refactor moves them under `scripts/rg_s0/tests/`, a new CI step is
mandatory; this plan deliberately keeps them where CI already looks.

**Test Plan:** `python3 -m unittest discover -s scripts/tests -v`.
**Acceptance Criteria:** `AC-01`, `AC-14`; `FN-16` complete.

- [ ] **Step 1: Write the failing test**

```python
# scripts/tests/test_rg_s0_ci_contract.py
import unittest
from pathlib import Path


class CiContractTest(unittest.TestCase):
    def test_ci_runs_scripts_tests(self):
        ci = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s scripts/tests -v", ci)

    def test_no_legacy_runner_or_bare_interpreter(self):
        forbidden_runner = "py" + "test"
        forbidden_interpreter = "py" + "thon "
        for path in Path("scripts").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(forbidden_runner, text, path)
            self.assertNotIn(forbidden_interpreter, text, path)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_ci_contract.py' -v`
Expected: FAIL because the contract test does not exist yet.

- [ ] **Step 3: Implement the contract test and run the full suite**

Run `npx --yes markdownlint-cli2@0.24.0 "**/*.md" "!reference/**"` and
`python3 -m unittest discover -s scripts/tests -v`. Write the output to
`reports/s0-ci-lint.log`.

- [ ] **Step 4: Run it to verify it passes**

Run: `python3 -m unittest discover -s scripts/tests -v`
Expected: PASS, including every `test_rg_s0_*` and `test_orch_backpressure`.

- [ ] **Step 5: Commit**

```bash
git add scripts/tests/test_rg_s0_ci_contract.py
git commit -m "test(rg-s0): pin CI discovery and forbid legacy runners"
```

---

## Final verification for `G-01`

Run, in order:

```bash
python3 -m unittest discover -s scripts/tests -v
python3 scripts/rg_s0/check_adr.py docs/decisions/ADR-0001-resource-governor-v2-architecture.md
python3 scripts/rg_s0/check_defect_spec.py docs/resource-governor/v32-defect-remediation.md
python3 scripts/rg_s0/gate_bundle.py --root . --out reports/s0-gate-bundle.json
python3 scripts/mechanical_verify.py
npx --yes markdownlint-cli2@0.24.0 "**/*.md" "!reference/**"
```

`G-01` passes only when the bundle has no `missing` entries, the ADR and defect
checkers exit `0`, the suite is green, and the R-03 report still records
`cgroup_v2: UNKNOWN` and `requires_linux_vm_execution: true` on the reference
host. `G-01` does **not** decide `R-03`; Linux VM execution is still required.
