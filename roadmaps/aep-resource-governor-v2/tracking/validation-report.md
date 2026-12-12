# Bead Tracking Validation Report

**Verdict:** `PASS`
**Matrix version:** `2026-11-27.3`
**Source SHA-256:** `62d84bbda4b5794fada4b270fc516a9858bf3d69d842fc6670be57e5148ac42e`
**Nodes / edges:** 521 / 1852

## Summary

| Measure | Value |
| --- | --- |
| Checks | 39 |
| Passed | 39 |
| Failed | 0 |
| Mutations rejected | 26/26 |

## Structural and semantic checks

| ID | Check | Result | Detail |
| --- | --- | --- | --- |
| `L-01` | Unique bead IDs | `PASS` | 521 unique IDs |
| `L-02` | Required bead fields and levels | `PASS` | 521 nodes shaped |
| `L-03` | Source refs resolve to matrix rows or source IDs | `PASS` | 378 valid refs |
| `L-04` | Edges resolve, are typed and unique | `PASS` | 1852 edges |
| `L-05` | Hierarchy level order and parent typing | `PASS` | 485 parent edges |
| `L-06` | Graph is acyclic | `PASS` | no cycles |
| `L-07` | Every matrix row represented exactly once | `PASS` | 235 rows |
| `L-08` | Every S0 source row represented exactly once | `PASS` | 84 S0 rows |
| `L-09` | Every S0 plan task has one test case | `PASS` | 16 tasks |
| `L-10` | Every acceptance criterion has one eval | `PASS` | 17 criteria |
| `L-11` | Full test-first, contract-first and verification chain | `PASS` | 16 task chains |
| `L-12` | Blocked nodes inherit every stage ruling | `PASS` | all blocked nodes checked |
| `L-13` | No implementation nodes in blocked stages | `PASS` | S1-S6 definition-only |
| `L-14` | G-01 artifacts and producers match matrix ground truth | `PASS` | 16 matrix artifacts |
| `L-16` | Matrix version and source SHA-256 recorded | `PASS` | 62d84bbda4b5... |
| `L-17` | No invented evidence aliases | `PASS` | 10 registered aliases |
| `L-19` | Statuses are valid and no bead claims DONE | `PASS` | {"BLOCKED": 265, "DECISION-REQUIRED": 6, "DONE": 0, "DRAFT": 104, "READY": 146} |
| `L-20` | S0 READY, S1-S6 BLOCKED, rulings inherited | `PASS` | 7 stages |
| `L-21` | Six rulings remain OPEN decision nodes | `PASS` | 6 rulings |
| `L-22` | S1 has modules and definition-only subfeatures | `PASS` | 8 modules, 10/10 definitions |
| `L-23` | S2-S6 are definition-only and blocked | `PASS` | no implementation nodes |
| `L-24` | Every test case carries the exact plan commands | `PASS` | 16 plan tasks |
| `L-25` | Every eval has exact check, witness, level and evidence class | `PASS` | 17 evals |
| `L-26` | Artifact paths equal the matrix G-01 list | `PASS` | 16 paths |
| `L-33` | Step titles and checkboxes match the implementation plan | `PASS` | 16 tasks |
| `L-38` | No cross-task implementation inversions | `PASS` | 16 implementation steps |
| `L-39` | Artifacts, evals and gate reach implementation, verification and all commits | `PASS` | 16 artifacts, 16 commits |
| `L-31` | Declared hierarchy counts match | `PASS` | {"acceptance_criterion": 17, "artifact": 16, "behavior": 78, "capability": 81, "eval": 17, "feature": 78, "function": 16, "gate": 1, "killed_candidate": 6, "module": 8, "ruling": 6, "stage": 7, "subfeature": 78, "task": 16, "task_step": 80, "test_case": 16} |
| `L-34` | Source rows are unique | `PASS` | 235 primary rows |
| `L-35` | No bead claims implementation completion | `PASS` | zero completion claims |
| `L-15` | JSON, CSV and JSONL parity | `PASS` | 521 rows in all three formats |
| `L-18` | No banned tokens in package files | `PASS` | 25 files scanned |
| `L-27` | Test matrix JSON/CSV and plan/model parity | `PASS` | 16 tasks and 17 evals |
| `L-28` | GitHub payload is offline, field-complete and body-complete | `PASS` | 505 items |
| `L-37` | Beads import plan covers 521 nodes and remains UNPROBED | `PASS` | 521 nodes, 1852 edges |
| `L-29` | Beads document validates recursively against bead.schema.json | `PASS` | recursive schema subset |
| `L-30` | Public artifacts contain no private path, host, PID, UUID or endpoint | `PASS` | 12 public surfaces |
| `L-36` | No package bytecode or cache artifacts | `PASS` | no bytecode or cache artifacts |
| `L-32` | Required documentation is present and explicit | `PASS` | 5 documents |

## Package acceptance criteria

| ID | Criterion | Check | Result |
| --- | --- | --- | --- |
| `PAC-01` | Canonical hierarchy counts match the declared bead contract. | `L-31` | `PASS` |
| `PAC-02` | Every one of the 235 matrix rows is represented exactly once. | `L-07, L-34` | `PASS` |
| `PAC-03` | Seven stages and six OPEN rulings exist as first-class nodes. | `L-20, L-21` | `PASS` |
| `PAC-04` | S0 decomposes 15 features, 15 use cases, 16 functions, 16 tasks, 80 steps, 16 tests, 17 evals and 17 ACs, with exact plan commands and step titles. | `L-08, L-09, L-24, L-31, L-33` | `PASS` |
| `PAC-05` | Every implementation step depends on its own test case and every linked acceptance-criterion contract, never on shared eval execution nodes. | `L-11, L-38` | `PASS` |
| `PAC-06` | Every AC has exactly one eval with the matrix check, failure witness, L2 level and a valid evidence class. | `L-10, L-25` | `PASS` |
| `PAC-07` | Blocked stages inherit every ruling blocker and contain no implementation nodes. | `L-12, L-13, L-23` | `PASS` |
| `PAC-08` | G-01 carries all 16 artifacts and every artifact has its declared producer. | `L-14, L-26` | `PASS` |
| `PAC-09` | JSON, CSV and JSONL are in field parity. | `L-15` | `PASS` |
| `PAC-10` | Matrix version and source SHA-256 are recorded; evidence aliases are not invented. | `L-16, L-17` | `PASS` |
| `PAC-11` | No private path, host name, PID, volume UUID, live endpoint or package cache artifact appears in a public artifact. | `L-18, L-30, L-36` | `PASS` |
| `PAC-12` | The linter rejects every one of its deliberate mutations. | `SELF-TEST` | `PASS` |
| `PAC-13` | The portable Beads import plan covers all 521 nodes, including artifacts, and is explicitly marked unprobed. | `L-37` | `PASS` |
| `PAC-14` | Artifacts, evals and the gate have a transitive dependency closure through implementation, verification and commit. | `L-39` | `PASS` |

## Mutation self-test

Result: `26/26 mutations rejected`

| Mutation | Rejected | Triggered checks |
| --- | --- | --- |
| `duplicate_id` | yes | L-01, L-07, L-08, L-20, L-31, L-34 |
| `dangling_source_ref` | yes | L-03 |
| `dangling_edge` | yes | L-04 |
| `hierarchy_inversion` | yes | L-05 |
| `cycle` | yes | L-06 |
| `missing_source_row` | yes | L-05, L-07, L-08, L-31 |
| `task_without_test` | yes | L-09, L-11, L-24, L-39, L-31 |
| `ac_without_eval` | yes | L-10, L-25, L-31 |
| `test_first_violation` | yes | L-11 |
| `blocked_inheritance` | yes | L-12 |
| `blocked_impl` | yes | L-07, L-08, L-12, L-13, L-31, L-34 |
| `g01_missing_artifact` | yes | L-14, L-26, L-31 |
| `missing_source_sha` | yes | L-16 |
| `invented_alias` | yes | L-17 |
| `invalid_status` | yes | L-19 |
| `done_claim` | yes | L-19, L-35 |
| `eval_wrong_witness` | yes | L-25 |
| `csv_jsonl_parity` | yes | L-15, L-28, L-37 |
| `l18_banned_token` | yes | L-18, L-30 |
| `l27_test_matrix_csv` | yes | L-27 |
| `l28_github_item` | yes | L-28 |
| `l29_schema_required` | yes | L-29 |
| `l30_absolute_target` | yes | L-30 |
| `l32_doc_needle` | yes | L-32 |
| `l36_bytecode_cache` | yes | L-36 |
| `l37_import_field` | yes | L-37 |

## Status counts

| Status | Count |
| --- | --- |
| `BLOCKED` | 265 |
| `DECISION-REQUIRED` | 6 |
| `DONE` | 0 |
| `DRAFT` | 104 |
| `READY` | 146 |
