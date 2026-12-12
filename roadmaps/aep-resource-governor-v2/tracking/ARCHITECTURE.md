# Architecture — Roadmap-to-Beads Tracking Layer

## Design intent

The tracking layer turns the frozen 235-row roadmap matrix into an executable,
auditable bead graph without inventing scope. It is a **derived view**: the matrix
remains authoritative, and every bead points back to a matrix row or source ID.

Three rules govern every generated node:

1. **No invented scope.** A bead exists only because a matrix row, a plan task, or
   a documented decomposition rule produces it.
2. **No false completion.** Status describes readiness, never implementation
   success. `DONE` is reserved and unused.
3. **No hidden ordering.** Test and eval prerequisites are explicit `depends_on`
   edges, not prose in a task description.

## Graph model

`beads.json` contains two arrays: `nodes` and `edges`. Every node has one
`node_type`, one numeric `level`, one `status`, one optional `parent_id`, and a
non-empty `source_refs` list. Every edge is a directed triple:

```json
{"from": "STEP-S0-00-3", "to": "TC-S0-00", "type": "depends_on"}
```

Edge direction is consistent: `from` is the dependent, child, producer, tester,
evaluator or satisfier; `to` is the prerequisite, parent, capability, artifact,
tested unit or criterion.

| Edge | Direction | Meaning |
| --- | --- | --- |
| `parent` | child -> parent | Structural containment in the hierarchy |
| `implements` | lower -> higher | Feature implements capability; module implements feature; function implements behavior; task implements function; step implements task |
| `tests` | test -> unit | Test case exercises a plan task and its function |
| `evaluates` | eval -> AC | Eval checks one acceptance criterion |
| `satisfies` | behavior/function/task -> AC | The implementation level that owns the criterion |
| `depends_on` | dependent -> prerequisite | Scheduling and test-first ordering |
| `blocked_by` | blocked node -> ruling | Open decision that prevents work |
| `produces` | function -> artifact | The single producing function for a `G-01` artifact |

The parent spine is acyclic by construction. Artifacts attach to the stage for
containment and also depend on their producer's verification and commit steps.
`produces` is attribution rather than a scheduling edge, so the linter excludes it
from cycle detection while still requiring it for every artifact.

## Stable ID scheme

IDs are human-readable and stable. They are never recycled when a node is removed
in a future matrix version.

| Pattern | Meaning |
| --- | --- |
| `STG-S0` … `STG-S6` | Stage |
| `RUL-R-01` … `RUL-R-06` | Open ruling |
| `CAP-C-01` | Capability, including `CAP-C-ns-sync` |
| `FEA-F-01` | Feature, including `FEA-F-ns-sync` |
| `MOD-MOD-01` | Module interface |
| `SUB-F-01` | Subfeature derived from a feature |
| `BEH-UC-01` | Behavior from an `S0` use case |
| `BEH-F-16` | Definition-only behavior from a later feature |
| `FUN-FN-01` | `S0` function |
| `TASK-S0-00` | Plan task, one per function |
| `STEP-S0-00-3` | One of five checkbox steps |
| `TC-S0-00` | Test case for a plan task |
| `EVAL-AC-01` | Eval for an acceptance criterion |
| `ACC-AC-01` | Acceptance criterion |
| `ART-s0-gate-bundle` | Artifact bead |
| `GATE-G-01` | Gate |
| `KILL-KILLED-01` | Killed candidate |

`source_row` names the single matrix row a node represents. Derived nodes have a
null `source_row` and cite the parent row in `source_refs`. The linter proves that
all 235 matrix rows are represented exactly once and that all 84 `S0` rows
(stage plus 19 capabilities, 15 features, 15 use cases, 17 criteria, 16 functions
and one gate) are represented exactly once.

## S0 decomposition

`S0` is the only fully elaborated stage:

- 15 features each get one subfeature.
- 15 use cases become 15 behavior nodes under their feature.
- 16 functions each become one plan task and five checkbox-step beads.
- Each plan task gets one test case with the exact plan command.
- Each acceptance criterion gets one eval with the exact check, failure witness,
  `L2` level and evidence class.
- Acceptance criteria attach through `satisfies` at behavior, function and task
  level; there is no forced single-parent chain.

The five-step chain is:

```text
TC -> STEP 1
STEP 2 -> TC, STEP 1
STEP 3 -> STEP 2, TC, every linked ACC contract
STEP 4 -> STEP 3
STEP 5 -> STEP 4
EVAL -> relevant STEP 4 and TC
ARTIFACT -> producer STEP 4 and STEP 5
GATE -> every ARTIFACT and EVAL
```

Step 3 is the implementation step. It depends on its own Step 2, own test case and
every linked acceptance-criterion contract node. It never depends on a shared eval
execution node. Evals run after relevant Step 4 verification and test cases.
Artifacts and the gate prove a transitive path through implementation, verification
and all 16 commit steps. The linter rejects a broken chain, a Step 3 eval dependency,
a foreign task dependency, or a missing artifact/eval/commit closure.

## S1–S6 depth policy

- `S1` contains 8 existing module nodes plus 10 subfeatures and 10 definition-only
  behaviors. It contains no function, task, test, eval or acceptance criterion.
- `S2`–`S6` contain definition-only subfeatures and behaviors. They contain no
  function, task, test, eval or acceptance criterion.
- No blocked stage receives an invented acceptance criterion.
- Every blocked node inherits the stage's complete `depends_on_ruling` list and
  carries one `blocked_by` edge per ruling.

`R-01`–`R-06` remain `DECISION-REQUIRED` with `decision_status: OPEN`. Their
options, recommendations, cheapest tests and owner questions are retained in bead
metadata for the human owner.

## Evidence model

`evidence_refs` lists only `SRC-*` aliases registered in the matrix. The linter
rejects an invented alias. Eval beads use the current truth `not_run` and record a
separate `intended_evidence_class`. The six classes are:

| Class | Use |
| --- | --- |
| `actual_os` | Observed on the current host OS |
| `isolated_os` | Observed in a disposable VM, container or isolated image |
| `simulated` | Deterministic fixture, no real OS state changed |
| `expected_fail` | Known failure retained as evidence, never relabelled |
| `expected_limitation` | Documented platform limit, never promoted |
| `not_run` | Ordered but not executed |

No alias, abbreviation or colour word is accepted as evidence.

## Determinism

`build_beads.py` reads the matrix and writes JSON with sorted keys, a fixed indent,
UTF-8 and LF newlines. CSV uses a fixed field order and LF line endings. JSONL
uses sorted node keys. No wall-clock timestamp is written: `generated_at` comes from
the matrix. Two runs from the same matrix are byte-identical.

The recorded source identity is the portable relative path
`matrix/roadmap-matrix.json`, the matrix version `2026-11-27.3`, the row count 235
and the SHA-256 of the matrix bytes. The linter recomputes the hash when the matrix
is available.

## Portability seams

The graph is deliberately platform-neutral so it can be replayed on other hosts
without editing bead data:

- **Linux:** native host and isolated VM execution; the `S0` R-03 probe records
  `UNKNOWN` until a Linux VM runs it. No bead claims Linux support.
- **Windows:** POSIX-specific checks stay `not_run` or `expected_limitation`; the
  graph records no path syntax, drive letter or Windows identity.
- **Remote VMs:** the same bead IDs and test commands can run on a disposable
  worker; evidence class changes to `isolated_os` only when the run actually
  happened there.
- **OCI / containers:** artifact paths and test commands are relative, so a
  container can mount this directory read-only and regenerate the graph without
  rewriting IDs. Container execution is still `isolated_os`, never `actual_os`.

No generated public artifact contains a private home path, host name, live PID,
volume UUID or live endpoint. The linter scans every text file in this directory
for those forms.

## Linter

`lint_beads.py` performs 39 checks: unique IDs, required fields, source resolution,
edge typing, hierarchy order, acyclicity, full matrix coverage, `S0` coverage,
task/test and AC/eval completeness, the full test-first/contract-first chain, blocked
inheritance, blocked-stage depth, `G-01` artifacts and producers, JSON/CSV/JSONL
parity, source version and hash, evidence aliases, banned tokens, status vocabulary,
stage and ruling status, `S1` and `S2`–`S6` depth, exact plan commands and step
titles, exact eval fields, artifact paths, test-matrix parity, offline GitHub
payload, Beads import-plan parity, recursive schema validation, public hygiene,
package bytecode/cache rejection, counts, source-row uniqueness, completion
claims, cross-task inversion rejection and transitive closure.

`--self-test` applies 26 deliberate mutations, including duplicate IDs, dangling
references, a hierarchy inversion, a dependency cycle, a missing source row, a
missing test, a missing eval, a test-first violation, lost ruling inheritance,
blocked-stage implementation, a missing artifact, a missing hash, an invented
alias, an invalid status, a false `DONE`, a wrong failure witness, a CSV/JSONL
parity break, a banned token, a test-matrix column drift, a GitHub item drift, a
schema-required-field removal, an absolute target path, a missing doc needle, a
bytecode/cache artifact and a Beads import-field drift. Every mutation must be
rejected.

All entry points set `sys.dont_write_bytecode = True` before importing local
modules. `validate.sh` additionally exports `PYTHONDONTWRITEBYTECODE=1` and calls
`python3 -B`, so running validation cannot create `__pycache__`. If a cache or
bytecode artifact reappears from another invocation, `L-36` fails the bead lint
with the exact offending path. The internal design note `github-sync-design.md` is
included in the hygiene scan and is never edited.

## GitHub payload

`github-items.json` is a portable offline payload. It contains one item per
non-artifact bead, stable labels, dependency context and source references. Its
sync block declares `network_required: false` and `live_api_calls: 0`. Import is an
operator action outside this package.

## Beads import plan

`beads-import.json` projects all 521 nodes, including the 16 artifacts, into the
graph-plan shape from the design note's §Beads. Each node has `external_ref`,
metadata, primary parent, child keys, blocking dependencies, labels, mapped `type`,
provisional priority, canonical `status` and a description with the canonical
machine block and content hash. The top-level `edges` list projects every canonical
edge to `parent-child`, `blocks`, `validates` or `related`. `parent`, `blocked_by`
and `depends_on` are native; `tests`, `evaluates` and `satisfies` become
`validates`; other edges are `related`.

The plan is deliberately **`UNPROBED`**: `live_validated` and `bd_called` are
false, and the probe commands are recorded. No `bd` binary was run. An operator
must probe the installed version for `external_ref`, `metadata`, `parent-child`,
`blocks` and `--graph` before import. The type and priority mapping is a workflow
hint, not an approval.
