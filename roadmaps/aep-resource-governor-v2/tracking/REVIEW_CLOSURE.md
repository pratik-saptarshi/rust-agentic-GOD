# Review Closure — Independent Neon Review

**Review verdict:** `APPROVED-WITH-CHANGES`
**Matrix version:** `2026-11-27.3`
**Package:** canonical roadmap-to-beads tracking graph
**Closure state:** all four major and six minor findings closed in the generator,
linter, tests, documentation and generated outputs.

## Major findings

| ID | Finding | Closure change | Verification |
| --- | --- | --- | --- |
| `M-01` | Shared-AC eval edges created cross-task scheduling inversions. | Step 3 now depends on its own Step 2, own test case and every linked acceptance-criterion contract, never on shared eval execution nodes. Evals depend on all relevant Step 4 verification and test cases. | `L-11`, `L-38`; no Step 3 depends on `EVAL-*`, foreign test or foreign step. |
| `M-02` | Gate and artifacts lacked transitive implementation/verification closure. | Every artifact depends on its producer Step 4 and Step 5; every eval depends on relevant Step 4 and test cases; the gate depends on every artifact, eval and all 16 Step 5 commit nodes. | `L-39` proves artifact/eval/gate closure reaches implementation, verification and every commit. |
| `M-03` | Test cases omitted identity and checker commands. | Test commands and step titles are parsed from `NEXT_STAGE_IMPLEMENTATION_PLAN.md`; test cases carry all exact commands. | `L-24`, `L-33`, `L-27` compare against the plan file itself. |
| `M-04` | Linter used constants or shallow parity checks. | L-14/L-26 read matrix gates/functions; L-29 recursively validates against the schema subset; L-27 compares every test-matrix column; L-28/L-37 compare projected fields and machine blocks; mutation coverage added. | `L-14`, `L-26`, `L-27`, `L-28`, `L-29`, `L-37`; 26 mutation self-tests. |

## Minor findings

| ID | Finding | Closure change | Verification |
| --- | --- | --- | --- |
| `m-01` | Test-case evidence class was only nested in metadata. | Every test-case bead has top-level `evidence_class: not_run`. | `L-24`; unit test. |
| `m-02` | Intended evidence mapping was inaccurate. | Simulated fixture/logic evals are `simulated`; host-observation evals are `actual_os`; no S0 eval claims `isolated_os`. | `L-25`; mapping test. |
| `m-03` | Beads projection disagreed with the design. | `depends_on` projects to native `blocks`; `tests`/`evaluates`/`satisfies` project to `validates`; node uses documented `type` key. | `L-37`; remains `UNPROBED`. |
| `m-04` | Validation wrote the parent report outside tracking. | `validate.sh` writes `validation-parent-roadmap-report.json` inside tracking. | `validate.sh`; package hygiene scan. |
| `m-05` | Step titles were generic. | Exact per-task titles and checkboxes are parsed from the plan. | `L-33`. |
| `m-06` | Hygiene and payload gaps. | Dead branch removed; design doc scanned; GitHub bodies carry eval check, failure witness, test commands and evidence class; short-home, private-var root, Homebrew root, email and single-backslash Windows-user patterns added. | `L-18`, `L-28`, `L-30`, `L-36`; mutation tests. |

## Post-fix verification

Run `./validate.sh`. Expected and observed:

| Gate | Result |
| --- | --- |
| Bead lint | `PASS`, 39/39 checks, 14/14 PACs |
| Bead mutation self-test | `26/26 mutations rejected` |
| Bead unit suite | `45 tests, OK` |
| GitHub sync unit suite | `65 tests, OK` |
| Parent roadmap lint | `PASS`, 34/34 checks, zero banned-token hits |
| Parent mutation self-test | `16/16 mutations rejected` |
| Bytecode/cache artifacts | none |

The consolidated `validate.sh` now runs both unit suites. The GitHub sync tests
use a fake GraphQL runner, so no live API, token, project or tracker write is
required. Project reuse is gated by the `aep-rg-v2:project-marker` README marker
plus expected managed fields, or explicit `--adopt-existing`; a title match alone
cannot adopt a foreign project. Dynamic canonical edges are classified in the
body as acceptance contracts, eval execution, artifact dependencies and gate
dependencies while every typed edge is preserved.

The Beads import remains explicitly `UNPROBED`; no `bd` command was run and no live validation is claimed.

## Final synchronizer review closure

The focused independent re-review verified all six major synchronizer findings
(`S-M-01`..`S-M-06`) and the sync minors closed. Its three residual minors were then
closed as follows:

| ID | Closure |
| --- | --- |
| `R-m-01` | Rollback aborts immediately on auth/rate errors in every phase, persists partial state, and propagates exit `3`/`6`. |
| `R-m-02` | A repeated rollback is a true no-op: zero GraphQL calls, no state rewrite, original audit journal preserved. |
| `R-m-03` | Reversed/unbalanced markers fail closed; helper auth/rate errors propagate; rate matching no longer relies on a broad substring. |

The sync regression suite is now 65 tests. Live GitHub validation remains a
separate operational gate: auth scope, read-only probes, seven-stage canary, full
505-item apply, and read-back verification.
