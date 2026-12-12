# Acceptance — Tracking Package

These criteria are **machine-checkable**. Each `PAC-*` maps to one or more linter
checks in `validation-report.json`; the linter computes `PASS`/`FAIL` from the
generated files, not from prose. Run the commands below from this directory.

## Package acceptance criteria

| ID | Criterion | Machine check | Result source |
| --- | --- | --- | --- |
| `PAC-01` | Canonical hierarchy counts match the declared contract. | `L-31` | `validation-report.json` |
| `PAC-02` | Every one of the 235 matrix rows is represented exactly once. | `L-07`, `L-34` | `validation-report.json` |
| `PAC-03` | Seven stages and six OPEN rulings exist as first-class nodes. | `L-20`, `L-21` | `validation-report.json` |
| `PAC-04` | `S0` decomposes 15 features, 15 use cases, 16 functions, 16 tasks, 80 steps, 16 tests, 17 evals and 17 ACs, with exact plan commands and step titles. | `L-08`, `L-09`, `L-24`, `L-31`, `L-33` | `validation-report.json` |
| `PAC-05` | Every implementation step depends on its own test case and every linked acceptance-criterion contract, never on shared eval execution nodes. | `L-11`, `L-38` | `validation-report.json` |
| `PAC-06` | Every AC has exactly one eval with the matrix check, failure witness, `L2` level and a valid evidence class. | `L-10`, `L-25` | `validation-report.json` |
| `PAC-07` | Blocked stages inherit every ruling blocker and contain no implementation nodes. | `L-12`, `L-13`, `L-23` | `validation-report.json` |
| `PAC-08` | `G-01` carries all 16 artifacts and every artifact has its declared producer. | `L-14`, `L-26` | `validation-report.json` |
| `PAC-09` | JSON, CSV and JSONL are in field parity. | `L-15` | `validation-report.json` |
| `PAC-10` | Matrix version and source SHA-256 are recorded; evidence aliases are not invented. | `L-16`, `L-17` | `validation-report.json` |
| `PAC-11` | No private path, host name, PID, volume UUID, live endpoint or package cache artifact appears in a public artifact. | `L-18`, `L-30`, `L-36` | `validation-report.json` |
| `PAC-12` | The linter rejects every one of its deliberate mutations. | `SELF-TEST` | `validation-report.json` |
| `PAC-13` | The portable Beads import plan covers all 521 nodes, including artifacts, and is explicitly marked unprobed. | `L-37` | `validation-report.json` |
| `PAC-14` | Artifacts, evals and the gate have a transitive dependency closure through implementation, verification and all 16 commit steps. | `L-39` | `validation-report.json` |

`PAC-04` also depends on the exact counts in `beads.json`; `L-31` fails if any
node type count drifts. `PAC-12` fails unless all 26 mutations are rejected.

## Required commands

The consolidated entry point is:

```bash
./validate.sh
```

It exports `PYTHONDONTWRITEBYTECODE=1`, runs every command below, and uses
`python3 -B` throughout. Individual commands:

```bash
python3 -B build_beads.py
python3 -B lint_beads.py --report validation-report.json --markdown validation-report.md
python3 -B lint_beads.py --self-test
python3 -B -m unittest test_beads.py -v
python3 -B -m unittest test_sync_github.py -v
python3 -B ../matrix/lint_roadmap.py --report validation-parent-roadmap-report.json
python3 -B ../matrix/lint_roadmap.py --self-test
```

Expected results:

| Command | Expected |
| --- | --- |
| `./validate.sh` | all seven steps pass; `validation: PASS` |
| `build_beads.py` | `generated 521 beads, 1852 edges` |
| `lint_beads.py --report ...` | `bead lint: PASS`, exit 0, 39/39 checks, 14/14 PACs |
| `lint_beads.py --self-test` | `self-test: 26/26 mutations rejected`, exit 0 |
| `python3 -B -m unittest test_beads.py -v` | all 45 tests pass, exit 0 |
| `python3 -B -m unittest test_sync_github.py -v` | all 65 sync tests pass, exit 0 |
| parent `lint_roadmap.py` | `roadmap lint: PASS`, 34/34 checks, zero banned-token hits |
| parent `--self-test` | `self-test: 16/16 mutations rejected` |

The linter writes `validation-report.json` and `validation-report.md`. The parent
lint writes `validation-parent-roadmap-report.json` inside this directory. A `FAIL`
verdict is a package failure, not a warning.

## What each PAC proves

### Hierarchy and coverage

`PAC-01` proves the node tally. `PAC-02` proves no matrix row was dropped,
duplicated or invented. `L-34` independently checks source-row uniqueness so a
duplicate cannot hide behind a count.

### Decisions and blocking

`PAC-03` proves all seven stages and six rulings are present. `PAC-07` proves every
blocked node copies the stage's ruling list and carries `blocked_by` edges. It also
proves `S1`–`S6` contain no function, task, test, eval or acceptance criterion.

### Test-first and evals-first

`PAC-05` inspects every `STEP-S0-*-3` implementation step and requires its own
Step 2, own test case and every linked `ACC-*` contract. It rejects any shared
`EVAL-*`, foreign test or foreign step dependency. `PAC-06` compares every eval
field with the matrix row. A prose-only test plan cannot pass.

### Artifacts and evidence

`PAC-08` compares the gate's 16 artifact paths with the producer map and requires a
single `produces` edge per artifact. `PAC-10` recomputes the matrix SHA-256 and
rejects any `SRC-*` alias not registered in the matrix.

### Hygiene and portability

`PAC-11` scans every package-owned text file in this directory for private paths,
local host names, live PIDs, volume UUIDs, network endpoints and IPv4 literals.
`L-36` independently rejects any reappearing package bytecode or cache artifact
(`__pycache__`, `.pyc`, `.pyo`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`).
The internal design note `github-sync-design.md` is not generated here, is never
edited, and is included in the bead hygiene scan; the parent roadmap linter also
scans it. Generated paths are relative. The matrix path is
`matrix/roadmap-matrix.json`, never an absolute location.

### Mutation self-test

`PAC-12` runs 26 deliberate corruptions against an in-memory or copied package.
Each must be rejected. The mutation names and triggered check IDs are listed in
`validation-report.json` under `self_test.mutations`.

### Beads import plan

`PAC-13` requires `beads-import.json` to contain exactly the 521 canonical keys,
including all 16 artifact nodes. `L-37` verifies every external reference, metadata
block, parent/child relation, blocking dependency, label, type, priority,
status, projected edge and description content hash. It also requires
`validation.status: "UNPROBED"`, `live_validated: false` and `bd_called: false`.
No import shape is claimed as live-validated.

### Transitive closure

`PAC-14` requires every artifact to reach its producer's Step 4 and Step 5, every
eval to reach relevant Step 4 and test cases, and the gate to reach every artifact,
eval, implementation step, verification step and all 16 commit steps. `L-39`
computes the closure; a missing edge fails.

## Independent test coverage

`test_beads.py` duplicates the linter's critical invariants independently, so a
single bug in the linter cannot make both tools agree on a broken package. It
checks counts, coverage, hierarchy, acyclicity, test-first ordering, eval fidelity,
artifact producers, parity, status vocabulary, banned tokens, test-matrix parity,
offline payload, schema shape, determinism, docs, and the full linter verdict.

`test_sync_github.py` covers the GitHub Project projection without network
access. Its 65 tests use a fake GraphQL runner and check deterministic plans,
existing-project reuse and adoption gating, missing-project plans, duplicate
identity rejection, body-drift preservation, built-in `Status` avoidance,
pagination ceilings, batched mutation shape, partial-failure journal/resume,
rollback safety, artifact opt-in, blocked parity, dynamic edge classification, and
offline no-network planning. The consolidated validation runs both suites.

## Failure policy

A `FAIL` on any `PAC-*`, any linter check, the mutation self-test, or either unit
suite blocks use of this tracking package. Do not edit a generated file by hand;
fix the generator or the source matrix and regenerate.
