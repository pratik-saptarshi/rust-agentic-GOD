# AEP Resource Governor V2 — Portable GitHub Project and Beads Sync Design

**Status:** design only. No project was created, no field was created, no issue or bead was
written, no authorization was changed, no `bd` binary was installed, and no repository was
modified. The only file written by this design task is this note.

**Verdict:** **feasible-with-changes.** The package already contains the hard part: a
deterministic bead graph (`tracking/beads.json`, 521 nodes and 1,783 typed edges) and an
offline GitHub payload (`tracking/github-items.json`, 505 non-artifact items). A portable,
idempotent, dry-run-first sync is buildable on top of those artifacts. Apply must wait for the
probes and decisions in [Unknowns before apply](#unknowns-before-apply). The main changes are:
refresh the token scope to `project`, resolve the built-in `Status` field collision, confirm
sub-issue and issue-dependency availability, and decide whether the 505-item mirror uses draft
items or real issues.

---

## 1. Scope, inputs and invariants

### 1.1 Inputs

| Artifact | Role | Count |
| --- | --- | --- |
| `matrix/roadmap-matrix.json` | Upstream source of truth | 235 rows, version `2026-11-27.3` |
| `tracking/beads.json` | Canonical bead graph | 521 nodes, 1,783 edges |
| `tracking/github-items.json` | Portable GitHub payload | 505 items, zero network calls |
| `tracking/bead.schema.json` | Fail-closed graph schema | node and edge definitions |
| `tracking/ARCHITECTURE.md` | Graph and edge semantics | hierarchy, evidence, test-first |

The matrix is upstream provenance. The **bead graph** is the unit of synchronization for
Beads; the **GitHub payload** is the unit for GitHub. The payload is derived from the graph by
excluding the 16 `artifact` nodes: 521 − 16 = 505. Artifacts are file paths produced by
functions, not actionable work items, so they are Beads-only by default. `github-items.json`
records this explicitly: `item_count: 505`, `sync.mode: offline-sync-payload`,
`sync.network_required: false`.

The graph is not the matrix re-labelled. It adds stable bead IDs, typed edges, test-first
ordering, eval-first acceptance, 16 tasks, 80 task steps, 16 test cases, 17 evals and 16
artifacts. A sync that mirrored only the 235 matrix rows would silently drop most of the
package.

### 1.2 What is synchronized

| Provider | Unit | Default count |
| --- | --- | --- |
| GitHub Projects V2 | One project item per non-artifact bead | 505 |
| Beads (`bd`) | One bead per graph node, including artifacts | 521 |

The default GitHub item set excludes artifacts. `--include-artifacts` adds the 16 artifact
nodes to GitHub as informational items; it is not the default because an artifact is a file,
not a unit of work.

### 1.3 Invariants

- **Dry-run is the default.** `plan` never writes. `apply` requires an explicit `--apply`.
  `rollback` also requires `--apply`.
- **Idempotent by construction.** Re-running `plan` after a successful `apply` yields an empty
  plan. Re-running `apply` never creates a duplicate.
- **Stable identity is the bead ID.** A node is identified by its `id` (`CAP-C-01`,
  `FUN-FN-01`, `STEP-S0-00-3`), never by its title, position, matrix row or current GitHub
  item ID. The canonical key is `aep-rg-v2:<bead-id>`.
- **The graph is authoritative, the provider is a projection.** The machine block in the body
  carries the full typed-edge set. Native sub-issues and native issue dependencies are a
  subset projection, never the only copy.
- **No silent truncation.** Every list read is pinned to a limit and fails closed when the
  result might be incomplete, matching the existing Beads adapter's `FetchCeilingExceeded`
  discipline.
- **No secrets in output.** Tokens, authorization headers and environment dumps are never
  printed, journaled or committed.
- **No destructive default.** Deletion of real issues, fields, projects or beads is never a
  default rollback action. Archive/close is the default.
- **Graph validation is a precondition.** Apply refuses a graph whose `matrix_version`,
  matrix SHA-256, node counts or edge counts do not match the package.

### 1.4 Non-goals

- This design does not enable resource enforcement, create leases, delete artifacts, or change
  AEP runtime behavior.
- It does not close any ruling (`R-01`–`R-06`). It does not unblock `S1`–`S6`.
- It does not require `bd` to exist. GitHub tracking works when `bd` is absent.
- It does not create a GitHub project automatically. Project creation is an explicit,
  separately confirmed action.
- It does not regenerate `beads.json` or `github-items.json`. The generator
  (`tracking/build_beads.py`) remains the producer; this tool consumes its output.
- It does not replace the package linter (`tracking/lint_beads.py`) or the roadmap linter
  (`matrix/lint_roadmap.py`). Those remain the verifiers of the source artifacts.

---

## 2. Provider-neutral sync interface

### 2.1 Shared records

```text
DesiredState
  matrix_version: str
  source_sha256: str                 # matrix hash recorded by the payload/graph
  generated_at: str                  # UTC ISO-8601
  records: list[DesiredRecord]       # deterministic order
  graph_counts: dict                 # node and edge counts

DesiredRecord
  key: str                           # "aep-rg-v2:<bead-id>"
  bead_id: str                       # graph node id, e.g. "CAP-C-01"
  node_type: str                     # stage|ruling|capability|...|killed_candidate
  level: float                       # graph numeric level, 0..10
  stage: str                         # S0..S6|GLOBAL
  title: str
  status: str                        # READY|BLOCKED|DRAFT|DECISION-REQUIRED|DONE
  parent_id: str | None              # graph primary containment parent
  edges: list[Edge]                  # typed edges, sorted by (type, to)
  depends_on_ruling: list[str]       # sorted R-ids
  evidence_class: str | None         # actual_os|...|not_run|null
  eval_level: str | None             # L1|L2|L3|null
  test_first: str                    # yes|no|unknown|n/a
  source_row: str | None             # matrix row, if the bead represents one
  source_refs: list[str]             # source aliases and original IDs, sorted
  body_markdown: str                 # portable human body from the payload
  labels: list[str]                  # payload labels, for issue mode
  state: str                         # payload state, "open" or "closed"
  marker_json: str                   # canonical machine block
  content_hash: str                  # sha256 of marker_json

Edge
  type: str                          # parent|implements|tests|evaluates|satisfies|
                                     # depends_on|blocked_by|produces
  to: str                            # bead id
```

`ActualState` is the provider read model:

```text
ActualState
  provider: str
  complete: bool                     # false if any list read hit a ceiling
  items: list[ActualRecord]
  fields: list[FieldDef]             # GitHub only
  capabilities: dict[str, bool]      # sub_issues, issue_dependencies, ...
```

`ActualRecord` carries the native ID (`PVTI_...`, issue number, bead ID), the `bead_id`, the
managed field values, the body, the native parent, the native blocker IDs and the observed
`updated_at` or content hash.

### 2.2 The interface

Every provider implements the same five operations:

```text
probe() -> ProbeResult
read(query: ReadQuery) -> ActualState
plan(desired: DesiredState, actual: ActualState, options: PlanOptions) -> Plan
apply(plan: Plan, options: ApplyOptions) -> ApplyResult
verify(desired: DesiredState, options: VerifyOptions) -> VerifyResult
rollback(journal: Journal, options: RollbackOptions) -> RollbackResult
```

`Plan` is an ordered list of `Operation`s:

```text
Operation
  op_key: str                        # stable hash of provider+action+target+desired value
  provider: str                      # github|beads
  action: str                        # create|update_field|update_body|add_parent|
                                     # remove_parent|add_edge|remove_edge|
                                     # add_to_project|archive|close|noop
  target_key: str                    # "aep-rg-v2:CAP-C-01"
  target_native: str | None          # native ID if known
  before: object | None
  after: object | None
  depends_on: list[str]              # op_keys that must run first
  reversible: bool
  reason: str
```

### 2.3 CLI contract

```text
python3 tracking/sync.py plan     [--provider github,beads] [--json]
python3 tracking/sync.py apply    [--provider github,beads] --apply [--continue-on-error]
python3 tracking/sync.py verify   [--provider github,beads] [--json]
python3 tracking/sync.py rollback --run <run-id> --apply
```

Rules:

- `plan` and `verify` are read-only. They may write a report only under an explicit
  `--report` path or the state directory.
- `apply` without `--apply` prints the plan and exits `0`. It is a dry run, not a partial
  apply.
- `apply --apply` executes operations in dependency order and journals each one.
- `rollback` without `--apply` prints the inverse plan. `rollback --apply` executes it.
- `--provider` defaults to `github`. `--provider github,beads` or `--with-beads` enables the
  optional Beads projection.
- `--include-artifacts` adds the 16 artifact nodes to GitHub. It is off by default.
- Exit codes are defined in [Appendix D](#appendix-d-exit-codes).

### 2.4 Why a provider-neutral layer

The bead graph is richer than either provider. It has 16 node types and 8 edge types. GitHub
Projects V2 has fields and sub-issues; Beads has types, parents and dependencies. Encoding the
graph directly in one provider's vocabulary would make the other a rewrite. The neutral record
lets the same desired state feed:

- a GitHub Projects V2 adapter (draft items or real issues),
- a Beads adapter (`bd`),
- a future Jira/Linear adapter,
- a `json` adapter used only in tests, which writes a deterministic file and proves the
  planner without network access.

---

## 3. Stable external IDs and the desired-state document

### 3.1 Canonical identity

| Context | Form | Example |
| --- | --- | --- |
| Canonical key | `aep-rg-v2:<bead-id>` | `aep-rg-v2:CAP-C-01` |
| Human bead ID | `<bead-id>` | `CAP-C-01` |
| GitHub Project `Source ID` field | `<bead-id>` | `CAP-C-01` |
| GitHub body marker `bead_id` | `<bead-id>` | `CAP-C-01` |
| Beads `external_ref` | `aep-rg-v2:<bead-id>` | `aep-rg-v2:CAP-C-01` |
| Beads `metadata.aep_rg_v2.key` | `aep-rg-v2:<bead-id>` | `aep-rg-v2:CAP-C-01` |
| Matrix row | `source_row`, not identity | `C-01` |
| GitHub issue/PR number | cached, not identity | `#123` |
| GitHub Project item ID | cached, not identity | `PVTI_...` |
| Beads native ID | cached, not identity | `aep-a1b2` |

**The bead ID is the identity. The matrix row is provenance.** The bead graph already encodes
the row in `source_row` for matrix-derived nodes, and in `source_refs` for derived nodes. A
sync that keyed on `source_row` would collapse the 80 task steps and 16 test cases into their
parent task.

IDs are never recycled. A removed node's ID stays retired. If a node is renamed, a one-line
migration map (`old_key -> new_key`) is required. The tool fails closed on a renamed ID with no
map; it must not silently create a new item and orphan the old one.

### 3.2 Deterministic ordering

Records are sorted by:

1. numeric `level` (`0`, `0.5`, `1`, `1.5`, … `10`),
2. stage rank (`GLOBAL`, `S0` … `S6`),
3. `bead_id`.

This ordering matches the package's level table and is used for the plan, the body block, the
journal and the verification report. Two runs over the same graph produce byte-identical
desired state.

### 3.3 Canonical machine block

Every item and bead carries a delimited, machine-readable JSON block. The same block is used
in the GitHub body and the Beads description. It is the portable fallback when native
hierarchy or native dependencies are unavailable.

```html
<!-- aep-rg-v2:begin
{"schema":"aep-rg-v2/1","key":"aep-rg-v2:CAP-C-01","bead_id":"CAP-C-01",
 "node_type":"capability","level":1,"stage":"S0","status":"DRAFT",
 "parent":"STG-S0","depends_on_ruling":[],
 "edges":[{"type":"implements","to":"FEA-F-01"}],
 "source_row":"C-01","source_refs":["ARG-001","ARG-002","C-01"],
 "matrix_version":"2026-11-27.3","content_hash":"sha256:<computed>"}
aep-rg-v2:end -->
```

Rules:

- The JSON is canonical: sorted keys, UTF-8, no insignificant whitespace.
- `content_hash` is SHA-256 over the canonical JSON with the hash field itself excluded.
- `edges` is the full typed-edge set for the node, sorted by `(type, to)`. It is the
  authoritative hierarchy and traceability record.
- The generated human block wraps the payload body:

```markdown
<!-- aep-rg-v2:generated:begin -->
**Bead:** CAP-C-01 · **Type:** Capability · **Level:** 1 · **Stage:** S0
**Status:** DRAFT · **Rulings:** none
**Evidence class:** none · **Eval:** n/a · **Test-first:** n/a
**Source row:** C-01 · **Source refs:** ARG-001, ARG-002, C-01
**Matrix version:** 2026-11-27.3
**Parent:** STG-S0
**Edges:** implements→FEA-F-01
<!-- aep-rg-v2:generated:end -->

<the payload body_markdown follows verbatim>
```

- The generated block is bounded by `<!-- aep-rg-v2:generated:begin -->` and
  `<!-- aep-rg-v2:generated:end -->` so a human can add text outside it without the sync
  overwriting it.
- On update, the tool reads the existing body, replaces only the bounded generated block and
  the machine block, preserves everything outside them, and writes the result atomically.
- If the machine block is missing, it is inserted at the top. If there are two machine blocks
  or two generated blocks, the item fails verification as `BODY_AMBIGUOUS`; the tool does not
  guess.
- If a human edits inside the machine block, the content hash no longer matches. The default is
  `BODY_DRIFT` and no write. `--force-body` is required to overwrite a drifted machine block.
- The payload body is not rewritten. It is appended below the generated block, so the
  package's own wording remains visible.

### 3.4 Why not put the matrix version in the key

A versioned key (`aep-rg-v2:CAP-C-01@2026-11-27.3`) would create a new item on every matrix
revision. That is the opposite of idempotent. The version belongs in the `Matrix Version` field
and the machine block, so the same item records which revision produced it.

---

## 4. Idempotent upsert strategy

### 4.1 GitHub Projects V2

**Read index.** Read all project items with pagination (GraphQL `items(first:100)`, or
`gh project item-list --limit <high>`), then build:

```text
by_source_id: {"CAP-C-01": item, ...}
by_marker:    {"aep-rg-v2:CAP-C-01": item, ...}
```

The `Source ID` field is the primary index. The body marker is the fallback for a project where
the field was not yet populated. Titles are never used as identity.

**Upsert per row:**

1. If `bead_id` is present exactly once: update in place.
2. If absent: create (draft item or real issue, per item mode), add it to the project if it is
   an issue, then set all fields.
3. If present more than once: fail with `DUPLICATE_SOURCE_ID` and list the item IDs. Never pick
   one silently. `--dedupe` may archive all but the canonical item, but it is not the default.
4. If the body marker exists under a different `bead_id`: fail with `IDENTITY_CONFLICT`.

**Field update:** compare normalized actual and desired values. Update only differences. Text
fields compare exactly after trailing-whitespace trim. Single-select fields compare by option
name, then resolve the option ID. `none` is a literal text value for `Bead ID` and a literal
single-select value for `Evidence Class`; it is not an empty field.

**Create:** after a create, re-read the item by `Source ID` before recording success. If the
create response was lost (timeout, 5xx), the re-read prevents a duplicate.

**Item add:** `gh project item-add` is treated as idempotent only after a re-read confirms the
item is present. If the API returns an "already exists" error and the re-read finds the item,
the operation is `noop`; otherwise it is a failure.

### 4.2 Beads

**Read index.** One complete read, not one call per row:

```bash
bd list --json --all --limit 0
```

The pinned `--limit 0` is deliberate: an unpinned fetch silently windows the result set. If the
result exceeds the configured ceiling (default `10000`, matching `max_candidates` in the
orchestrator), fail closed with `FETCH_CEILING_EXCEEDED`. Index by `external_ref`, then by
`metadata.aep_rg_v2.key`.

**Upsert per row:**

1. Present once: `bd update <native-id>` with the full desired field set.
2. Absent: `bd create` with `--external-ref`, `--metadata`, `--parent` (if the parent already
   exists), `--type`, `--priority`, `--labels` and a body file.
3. Present more than once: fail `DUPLICATE_EXTERNAL_REF`; do not merge.
4. Present with a different `external_ref` but the same key in metadata: fail
   `IDENTITY_CONFLICT`.

**Bulk first apply.** For a new database, prefer one `bd create --graph <plan.json>` per stage
chunk. The graph plan supports `external_ref`, `metadata`, `parent_key`/`parent_id`, labels,
priority, type, description and an `edges` list. It is atomic per chunk, so a partial stage
does not leave half a hierarchy. Subsequent applies use `bd update`.

**Dependencies.** Pre-read `bd dep list --json` for the relevant IDs and add only missing
edges. Re-running `bd dep add` may report "already exists"; that specific response is treated
as `noop` only after a read confirms the edge.

**Writeback.** `Bead ID` in GitHub is populated from the native Beads ID after a successful
Beads apply. If Beads is absent, the field is `none`.

### 4.3 Cross-provider reconciliation

The pair `(aep-rg-v2:<bead-id>)` is the reconciliation key:

```text
GitHub item.Source ID == Beads metadata.aep_rg_v2.bead_id == <bead-id>
GitHub item.Bead ID  == Beads native ID (or "none")
Beads external_ref   == "aep-rg-v2:<bead-id>"
```

`verify --provider github,beads` checks all three. A GitHub item with a Bead ID that does not
resolve to a bead with the same `external_ref` is `CROSS_PROVIDER_DRIFT`. An artifact node has
a Bead ID but no GitHub item by default; that is not drift, it is the documented artifact
exclusion.

### 4.4 Content hash and drift

The hash covers the canonical machine block, not the human prose. This lets a human edit the
payload body without triggering drift, while machine-relevant changes are detected.

- `BODY_DRIFT`: the machine block was edited. No write; report.
- `FIELD_DRIFT`: a managed field differs from desired. Plan an update.
- `ORPHAN`: an item or bead with the sync prefix is not in the desired state. Report; archive
  only with `--prune`.
- `MISSING`: a desired row has no provider item. Plan a create.
- `GRAPH_DRIFT`: `beads.json` or `github-items.json` no longer matches the matrix hash or the
  recorded counts. No apply.

---

## 5. GitHub owner, repository and project defaults

### 5.1 Repository

Resolution order:

1. `AEP_RG_REPO` (explicit `owner/repo`).
2. `GH_REPO` (GitHub CLI convention).
3. `git -C <repo-root> remote get-url origin`, normalized to `owner/repo`.
4. Fail with `REPO_UNRESOLVED`. Never infer a repository from a directory name.

The observed remote for the AEP checkout normalizes to the symbolic owner/repo form:

```text
pratik-saptarshi/autonomous-engineering-platform
```

That yields the default `pratik-saptarshi/autonomous-engineering-platform`. It is a default,
not a hardcoded constant: `--repo` and `AEP_RG_REPO` override it. The normalization mirrors
`_normalize_remote` in `scripts/orch/workflow.py`: strip a trailing `.git`, strip the scheme
and host, and keep the last two path segments.

### 5.2 Project owner

Resolution order:

1. `AEP_RG_PROJECT_OWNER`.
2. `--owner`.
3. `@me` — the authenticated user.

**User-level Project V2 is the default.** The evidence supports it: the repository owner is a
user account, and nothing in the package requires an organization-level project. An
organization owner is used only when the operator passes it explicitly or when the repository
is organization-owned and the user-level lookup fails with a clear permission error. The tool
does not auto-switch owners.

`@me` is not assumed to work for GitHub App tokens or installation tokens. If `gh auth status`
does not identify a user, the tool requires an explicit `--owner`.

### 5.3 Project selection

Resolution order:

1. `AEP_RG_PROJECT_NUMBER` or `--project`.
2. Exact-title lookup with `gh project list --owner <owner> --format json`:
   `AEP Resource Governor V2`.
3. Fail with `PROJECT_NOT_FOUND` and print the manual create command.

Creation is explicit only:

```bash
gh project create --owner "$PROJECT_OWNER" --title "$PROJECT_TITLE" --format json
```

`--create-project` is required to create. If two projects share the exact title, fail with
`PROJECT_AMBIGUOUS` and require `--project`. Never choose the first result.

Optional linkage is best-effort and non-fatal:

```bash
gh project link "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --repo "$REPO"
```

If linkage fails (for example, a user project cannot be linked in the target host), record
`project_linked: false` and continue. Do not fail the whole sync for a convenience link.

### 5.4 Item mode

| Mode | Default | Behavior |
| --- | --- | --- |
| `draft` | yes | One draft issue per payload item via `gh project item-create`. No repository issues. Labels and state are encoded in fields and the body. |
| `issue` | no | One real issue per payload item in `$REPO`, added to the project. Requires `--allow-issue-creation`. Labels and `state` from the payload are applied. |

The payload is issue-shaped (`sync.target: github-issues`), but 505 new issues is a large,
visible side effect. Draft mode protects the repository and still gives a complete project
view. Issue mode is opt-in for teams that want native sub-issues and issue search.

---

## 6. Project fields

### 6.1 Required fields and types

Projects V2 supports `TEXT`, `SINGLE_SELECT`, `DATE`, `NUMBER` and `ITERATION` field types.
There is no boolean type. The design therefore uses `SINGLE_SELECT` for every logical boolean
or enum.

| Field | Type | Allowed values | Source |
| --- | --- | --- | --- |
| `Stage` | SINGLE_SELECT | `S0`…`S6`, `GLOBAL` | `node.stage` |
| `Level` | SINGLE_SELECT | `Stage`, `Ruling`, `Capability`, `Feature`, `Module`, `Subfeature`, `Behavior`, `Function`, `Task`, `Task Step`, `Test Case`, `Eval`, `Acceptance Criterion`, `Artifact`, `Gate`, `Killed Candidate` | `node.node_type` |
| `Status` | SINGLE_SELECT | `READY`, `BLOCKED`, `DRAFT`, `DECISION-REQUIRED`, `DONE` | `node.status` |
| `Source ID` | TEXT | bead ID, e.g. `CAP-C-01` | `node.id` |
| `Ruling` | TEXT | `none` or sorted comma list, e.g. `R-01,R-03` | `node.depends_on_ruling` |
| `Evidence Class` | SINGLE_SELECT | `actual_os`, `isolated_os`, `simulated`, `expected_fail`, `expected_limitation`, `not_run`, `none` | `node.evidence_class` |
| `Test-first` | SINGLE_SELECT | `yes`, `no`, `unknown`, `n/a` | derived from the test-first chain |
| `Eval` | SINGLE_SELECT | `L1`, `L2`, `L3`, `n/a` | `node.eval_level` |
| `Matrix Version` | TEXT | `2026-11-27.3` | `matrix_version` |
| `Bead ID` | TEXT | native Beads ID or `none` | Beads writeback |

`Title` is a built-in project field and is set from the payload title, e.g.
`[stage] S0 · Discovery, neutral schemas, symmetric probes and gate evidence`. It is not a
custom field and is not duplicated.

Two optional fields are recommended but not required:

| Field | Type | Purpose |
| --- | --- | --- |
| `Depth` | NUMBER | Numeric graph `level` (0, 0.5, … 10) for sorting. |
| `Source Row` | TEXT | Matrix row (`C-01`, `F-01`, `null`) for traceability. |

If the operator wants exactly the ten required fields, `Depth` and `Source Row` stay in the
body machine block and are omitted from the project.

### 6.2 Level mapping

The graph's numeric `level` is not a GitHub field by default; the human level is the
`node_type`. The mapping is:

| Graph level | `node_type` | `Level` value |
| ---: | --- | --- |
| 0 | `stage` | `Stage` |
| 0.5 | `ruling` | `Ruling` |
| 0.5 | `killed_candidate` | `Killed Candidate` |
| 1 | `capability` | `Capability` |
| 1.5 | `gate` | `Gate` |
| 2 | `feature` | `Feature` |
| 2.5 | `module` | `Module` |
| 3 | `subfeature` | `Subfeature` |
| 4 | `behavior` | `Behavior` |
| 5 | `function` | `Function` |
| 5.5 | `artifact` | `Artifact` |
| 6 | `task` | `Task` |
| 7 | `task_step` | `Task Step` |
| 8 | `test_case` | `Test Case` |
| 9 | `eval` | `Eval` |
| 10 | `acceptance_criterion` | `Acceptance Criterion` |

### 6.3 Status and blocked representation

The bead graph's status is authoritative:

| Status | Count | Meaning |
| --- | ---: | --- |
| `READY` | 146 | Unblocked and actionable now; not evidence of completion |
| `BLOCKED` | 265 | Cannot start until every ruling in `depends_on_ruling` closes |
| `DRAFT` | 104 | Definition or artifact recorded; not implemented or verified |
| `DECISION-REQUIRED` | 6 | Open human-owner ruling; downstream must not start |
| `DONE` | 0 | Reserved for verified completion; deliberately unused |

**Blocked is explicit.** An item is blocked when `Status = BLOCKED`. Its `Ruling` field lists
the blocking rulings (`R-01`, `R-02`, …). It also carries native `blockedBy` edges (GitHub) or
`blocks` edges (Beads) to the ruling items/beads. There is no separate boolean field and no
matrix-status predicate.

Examples:

| Bead | Status | Ruling | Blocked |
| --- | --- | --- | --- |
| `STG-S0` | `READY` | `none` | no |
| `STG-S1` | `BLOCKED` | `R-01` | yes |
| `CAP-C-01` | `DRAFT` | `none` | no |
| `MOD-MOD-01` | `BLOCKED` | `R-01` | yes |
| `RUL-R-01` | `DECISION-REQUIRED` | `none` | no (it is the decision) |
| `KILL-KILLED-01` | `DRAFT` | `none` | no |

A ruling is not "blocked"; it is `DECISION-REQUIRED`, which is stronger. The `Level = Ruling`
value identifies it.

### 6.4 Evidence Class

The graph's `evidence_class` is one of the six package classes or `null`. The project field
uses:

- the graph value when it is `actual_os`, `isolated_os`, `simulated`, `expected_fail`,
  `expected_limitation` or `not_run`;
- `none` when the graph value is `null`, meaning no evidence class is recorded for that node.

`none` is a UI value, not a seventh package evidence class. It must not be read as `not_run`.
`not_run` means the check exists and is ordered but has not executed; `none` means the node is
not an evidence-bearing check. Eval nodes currently record `not_run` plus an
`intended_evidence_class` in metadata; only `not_run` is the current truth. The intended class
is never promoted to actual evidence.

### 6.5 Test-first

`Test-first` is a derived convenience field, not a new truth. The graph's test-first chain is:

```text
TC -> STEP 1
STEP 2 -> TC, STEP 1
STEP 3 -> STEP 2, TC, every linked EVAL
```

Derivation:

| Node type | Value | Rule |
| --- | --- | --- |
| `task` | `yes` | Every S0 task is a test-first task |
| `test_case` | `yes` | The test case is the first artifact |
| `task_step` 1–3 | `yes` | The step is part of the write-test/run-test/implement chain |
| `task_step` 4–5 | `yes` | The step belongs to the same test-first task; it does not create a new test |
| all other types | `n/a` | No test-first claim is made |

`unknown` is reserved for a future node whose test-first status cannot be derived. `no` is
reserved for a future node that explicitly is not test-first. The field never claims that a
test passed; it only records ordering.

### 6.6 Eval

`Eval` is `node.eval_level` (`L1`, `L2`, `L3`) for eval and acceptance-criterion nodes, and
`n/a` for every other node. The package has no `L0`; do not invent one. `safety_bearing` is not
a field in the required set; it is captured in the body and can be added as an optional
`Safety` single-select (`yes`/`no`) if the operator wants a filter. The package's safety floor
is `L2`, and every S0 acceptance criterion is `L2`; the field does not lower it.

### 6.7 Built-in `Status` field collision

Every Projects V2 project has a built-in single-select `Status` field (typically `Todo`,
`In Progress`, `Done`). A custom field with the same name cannot be assumed creatable.

Resolution order, probed at apply time:

1. Read `gh project field-list`. If `Status` exists, inspect its options.
2. If its options can be extended to the required values, reuse it. The GraphQL
   `updateProjectV2Field` capability must be confirmed first.
3. If they cannot be extended, create a field named `AEP Status` and treat it as the logical
   `Status` field. Record the alias in the sync configuration and verification report.
4. Renaming the built-in field to `Workflow Status` and creating `Status` is allowed only with
   explicit `--rename-builtin-status`; it can break existing views and automation.
5. Never delete the built-in field.

This is a **change from the ideal field name** and is one reason the verdict is
feasible-with-changes.

### 6.8 Field creation sequence

Read first, create only missing fields:

```bash
gh project field-list "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" --format json --limit 100
```

Then, for each missing custom field:

```bash
gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Stage" --data-type SINGLE_SELECT \
  --single-select-options "S0,S1,S2,S3,S4,S5,S6,GLOBAL"

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Level" --data-type SINGLE_SELECT \
  --single-select-options "Stage,Ruling,Capability,Feature,Module,Subfeature,Behavior,Function,Task,Task Step,Test Case,Eval,Acceptance Criterion,Artifact,Gate,Killed Candidate"

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Source ID" --data-type TEXT

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Ruling" --data-type TEXT

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Evidence Class" --data-type SINGLE_SELECT \
  --single-select-options "actual_os,isolated_os,simulated,expected_fail,expected_limitation,not_run,none"

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Test-first" --data-type SINGLE_SELECT \
  --single-select-options "yes,no,unknown,n/a"

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Eval" --data-type SINGLE_SELECT \
  --single-select-options "L1,L2,L3,n/a"

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Matrix Version" --data-type TEXT

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Bead ID" --data-type TEXT

# Optional
gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Depth" --data-type NUMBER

gh project field-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --name "Source Row" --data-type TEXT
```

The `Status` field is handled by the collision resolution in §6.7, not by this list.

Field creation is not blindly retried. If `field-create` reports that the field exists, the
tool re-reads `field-list`; if the existing name and type match, it is a `noop`. If the type
differs, the tool fails with `FIELD_TYPE_MISMATCH` and does not delete or recreate the field.

---

## 7. Hierarchy representation

### 7.1 The graph

`beads.json` is a typed graph, not a single tree:

| Edge | Count | Direction | Native projection |
| --- | ---: | --- | --- |
| `parent` | 485 | child → parent | GitHub sub-issue / Beads `parent-child` |
| `implements` | 362 | lower → higher | body link only |
| `tests` | 32 | test → unit | body link only |
| `evaluates` | 17 | eval → AC | body link only |
| `satisfies` | 59 | behavior/function/task → AC | body link only |
| `depends_on` | 194 | dependent → prerequisite | Beads `blocks`; GitHub body link by default |
| `blocked_by` | 618 | blocked → ruling | GitHub `blockedBy` / Beads `blocks` |
| `produces` | 16 | function → artifact | Beads `related`; artifacts are not GitHub items |

Only `parent` and `blocked_by` are guaranteed native projections. Everything else is
body-embedded. This is the central portability decision: **the body block is authoritative;
native edges are a convenience projection.**

### 7.2 Projects V2 limitation

Projects V2 has no general-purpose native parent/child field for arbitrary items. A project
item wraps an issue, pull request or draft issue. Native sub-issues exist for **real issues**,
not draft issues. Issue dependencies (`blockedBy` / `blocking`) also exist for real issues, not
drafts. Availability depends on the GitHub host and API version.

Therefore:

- Do not assume native arbitrary hierarchy.
- Do not make native sub-issues the only source of truth.
- Always write the body-embedded typed edges.
- Treat native sub-issues and issue dependencies as a projection when available.
- If native support is absent, verification checks the body edges and reports
  `NATIVE_HIERARCHY_UNAVAILABLE` as informational, not a failure.

### 7.3 Primary parent and depth

`node.parent_id` is the primary containment parent. It is the only edge eligible for a native
sub-issue. The parent spine is acyclic by construction.

| Node type | Parent rule |
| --- | --- |
| `stage` | none (root) |
| `ruling` | none (root) |
| `killed_candidate` | none (root) |
| `capability` | stage |
| `feature` | capability |
| `subfeature` | feature |
| `behavior` | subfeature |
| `function` | behavior |
| `task` | function |
| `task_step` | task |
| `test_case` | task |
| `eval` | function |
| `acceptance_criterion` | none (attaches via `satisfies`) |
| `module` | stage (S1 side node) |
| `artifact` | stage (S0 side node) |
| `gate` | stage (S0) |

Acceptance criteria deliberately have no single parent. The architecture says they attach at
behavior, function or task level through `satisfies`; forcing one parent would invent a
relationship the package rejects. The `satisfies` edges are body links and, in Beads, `related`
or `validates` edges.

Depth: the longest containment chain is `stage → capability → feature → subfeature → behavior
→ function → task → test_case`, which is eight nodes including the root. GitHub documents a
limit of eight levels of nested sub-issues; the graph is at the boundary. Confirm the limit on
the target host. If the host counts the root as level 1 and rejects level 8, keep `test_case`
as a body-linked child of `task` instead of a native sub-issue. Per-parent counts are at most
19 (S0 capabilities), well under the documented 100-sub-issue limit.

### 7.4 Draft items versus real issues

| Aspect | Draft item | Real issue |
| --- | --- | --- |
| Repository noise | none | 505 issues |
| Identity | item ID + `Source ID` field + marker | issue number + `Source ID` field + marker |
| Native sub-issues | no | yes, if available |
| Native `blockedBy`/`blocking` | no | yes, if available |
| Labels, assignees, milestones | no | yes; the payload already supplies labels |
| Comments and full history | limited | yes |
| Search | project filters and body marker | issue search and project filters |
| Deletion | draft item deletion is comparatively safe | never delete by default |
| Best for | complete 505-item mirror, low noise | native hierarchy and agent workflow |

**Recommendation:** default to draft items for the complete 505-item mirror. It gives one
project, zero repository issue spam, and a faithful field view. Use real issues only when
native sub-issues and native blocked-by are required. Real-issue mode requires `--item-mode
issue --allow-issue-creation`; it should be a deliberate operator decision.

A hybrid is allowed: real issues for stages, rulings and the gate (a small, stable set), draft
items for the rest. Because drafts cannot be native children of issues, the hybrid still relies
on body links for the detailed rows. The hybrid is not the default.

### 7.5 Body-embedded typed links

The machine block is authoritative for hierarchy:

```json
{"parent":"STG-S0",
 "edges":[{"type":"implements","to":"FEA-F-01"},
          {"type":"satisfies","to":"ACC-AC-01"}]}
```

The human block renders it:

```markdown
**Parent:** STG-S0
**Edges:** implements→FEA-F-01, satisfies→ACC-AC-01
```

Rules:

- `parent` is a bead ID, not a title.
- `edges` are sorted by `(type, to)`.
- The body is portable: it survives a provider migration, a project copy and a loss of native
  sub-issue support.
- If native sub-issues are available, the native parent must agree with `parent_id`. A mismatch
  is `HIERARCHY_DRIFT`, not a silent repair.
- If native sub-issues are unavailable, verification checks the body link and reports
  `NATIVE_HIERARCHY_UNAVAILABLE` as informational.
- Cycles are rejected before any write. The planner performs a topological sort on the
  `parent` and `depends_on` edges and fails with `HIERARCHY_CYCLE` if a cycle exists.
- A missing parent is `HIERARCHY_MISSING_PARENT`. The default is fail; `--allow-orphan-root`
  may root the item with a warning.

### 7.6 Native edge policy

| Edge | GitHub native | Beads native | Default |
| --- | --- | --- | --- |
| `parent` | sub-issue / `--parent` | `parent-child` | native when available |
| `blocked_by` | `blockedBy` | `blocks` | native; all 618 edges |
| `depends_on` | `blockedBy` (optional) | `blocks` | Beads native; GitHub body-only unless `--native-depends-on` |
| `implements` | none | `related` | body + `related` |
| `tests` | none | `validates` | body + `validates` |
| `evaluates` | none | `validates` | body + `validates` |
| `satisfies` | none | `validates` | body + `validates` |
| `produces` | none (artifacts excluded) | `related` | body + `related` |

`depends_on` is body-only on GitHub by default because 194 native issue dependencies would
make the issue graph hard to read and would duplicate the Beads scheduling graph. Beads uses
native `blocks` for both `blocked_by` and `depends_on`, because bd's `ready` query depends on
it. The asymmetry is deliberate and documented in the verification report.

### 7.7 Native sub-issue and dependency commands

Real-issue mode:

```bash
gh issue create --repo "$REPO" \
  --title "[stage] S0 · Discovery, neutral schemas, symmetric probes and gate evidence" \
  --body-file "$BODY_FILE" \
  --label "bead:stage" --label "stage:s0" --label "status:ready" \
  --parent "$PARENT_ISSUE_NUMBER"

gh issue edit "$PARENT_ISSUE_NUMBER" --repo "$REPO" \
  --add-sub-issue "$CHILD_ISSUE_NUMBER"

gh issue edit "$CHILD_ISSUE_NUMBER" --repo "$REPO" \
  --add-blocked-by "$BLOCKER_ISSUE_NUMBER"
```

Availability and limits must be probed with `gh issue create --help`, `gh issue edit --help`,
and a scratch issue in a disposable repository. If the host rejects `--parent` or
`--add-blocked-by`, fall back to body links and record the degradation.

Beads mode:

```bash
bd create --external-ref "aep-rg-v2:CAP-C-01" --parent "$PARENT_BEAD_ID" ...
bd dep add "$CHILD_BEAD_ID" "$PARENT_BEAD_ID" --type parent-child
bd dep add "$BLOCKED_BEAD_ID" "$BLOCKER_BEAD_ID" --type blocks
```

Beads supports hierarchical IDs through `--parent`, so a created child receives a native
hierarchical ID. The sync does not depend on the shape of that ID; it stores the returned
native ID in the mapping.

---

## 8. Authorization: the missing `project` scope

### 8.1 Current state

`gh auth status` reports the active account and the token scopes. The observed scopes are
`gist`, `read:org`, `repo` and `workflow`. The `project` scope (and the read-only
`read:project` alternative) is absent. `gh project --help` states that the minimum required
scope is `project`.

Read-only project inspection may work with `read:project`, but apply needs `project`.

### 8.2 Exact safe step

Run, in an interactive shell on a machine with a browser:

```bash
gh auth status
gh auth refresh -s project
gh auth status
```

What happens:

- `gh auth refresh -s project` starts the OAuth device/browser flow for the active account.
- It prints a one-time code and a URL. Complete the flow in the browser.
- The token remains in `gh`'s credential store. The command does not print the token.
- The second `gh auth status` must show `project` in the scope list.

Rules:

- Do **not** use `gh auth token` or any `--show-token` flag.
- Do **not** echo, log, paste or commit the token, the one-time code, or the authorization
  header.
- Do **not** ask the operator to paste a token into the chat or a document.
- Do **not** run `gh auth refresh` in a non-interactive CI job and expect it to work.

### 8.3 Headless and remote hosts

On a remote VM or OCI image without a browser, `gh auth refresh -s project` still prints the
device URL and code. Complete the flow on another device. If the CLI cannot open a browser,
it prints the URL; that is expected.

If `GH_TOKEN` is set, `gh auth refresh` may refuse because it only manages the keyring OAuth
credential. Use a subshell that removes the variable for the refresh, without printing it:

```bash
env -u GH_TOKEN gh auth refresh -s project
```

PowerShell equivalent:

```powershell
Remove-Item Env:GH_TOKEN -ErrorAction SilentlyContinue
gh auth refresh -s project
```

`GH_TOKEN` may still be the right mechanism in CI. In that case the token must be a classic
PAT with `project` scope, or a GitHub App installation token with Projects permissions. Inject
it from a secret store; never write it to the repository, the journal or a command line that is
logged. Fine-grained PATs do not offer the classic `project` scope, so they are not a drop-in
substitute.

For GitHub Enterprise Server, add the host:

```bash
gh auth refresh -h "$GH_HOST" -s project
```

### 8.4 Detecting the scope without leaking it

The tool runs `gh auth status` and parses the scope line. It never prints the token prefix.
If the scope is missing, it exits `3` with the exact instruction above and performs no write.
`gh api rate_limit` is a safe read-only probe; it does not require the project scope.

---

## 9. Beads: optional local projection

### 9.1 `bd` is not a prerequisite

The sync tool discovers `bd` with `shutil.which("bd")` or `AEP_BD_BIN`. If it is absent:

- `probe` reports `beads: absent`.
- `plan --provider github` is unaffected.
- `apply --provider github --apply` runs normally.
- `Bead ID` is `none`.
- `verify --provider github` passes; `verify --provider github,beads` reports
  `BEADS_UNAVAILABLE` as skipped, not failed.

This matches the current reference host, where `bd` is not on `PATH`.

### 9.2 Detection and version probe

```bash
bd --version
bd list --json --all --limit 0
bd schema
```

The last command prints the canonical JSON schema for the installed build. Use it to confirm
that `external_ref`, `metadata`, `parent-child` dependencies and `--graph` are present. Do not
assume the installed version matches the upstream documentation. The AEP runbook pins
`v1.3.1`; newer builds add commands and fields.

### 9.3 Initialization without touching the repository

The rule is: **never initialize implicitly, and never modify `AGENTS.md`, git hooks or
`.gitignore` as a side effect of sync.**

If the operator wants a local Beads DB:

```bash
bd --version
bd -C "$BEADS_DIR" init --quiet --stealth --skip-agents
bd -C "$BEADS_DIR" ping
```

Notes:

- `--stealth` and `--skip-agents` must be confirmed with `bd init --help` on the installed
  build. If either flag is unavailable, stop and ask; do not fall back to a plain `bd init`
  that rewrites `AGENTS.md`.
- Prefer an explicit writable directory for `BEADS_DIR`: the repository's existing `.beads`
  if it already exists, otherwise a directory under the sync state root. On a read-only OCI
  layer, point `BEADS_DIR` at a writable volume or skip Beads.
- Do not commit the embedded Dolt database as part of this design. If a versioned snapshot is
  wanted, use `bd export` to JSONL and commit that artifact separately, with the operator's
  consent.
- `bd metrics off` is recommended once per environment; it is idempotent and unrelated to the
  sync.

### 9.4 Import and upsert

Preferred first apply: one graph plan per stage chunk. The graph has 521 nodes; a single
`--graph` call is possible but a per-stage chunk bounds the blast radius and matches the
package's stage model.

```bash
bd create --graph "$GRAPH_JSON" --json
```

Each node carries:

```json
{
  "key": "CAP-C-01",
  "title": "[capability] Host and process discovery",
  "type": "feature",
  "priority": 1,
  "description": "<generated body with machine block>",
  "external_ref": "aep-rg-v2:CAP-C-01",
  "labels": ["aep-rg-v2", "bead:capability", "stage:s0", "status:draft"],
  "metadata": {
    "aep_rg_v2": {
      "key": "aep-rg-v2:CAP-C-01",
      "bead_id": "CAP-C-01",
      "node_type": "capability",
      "level": 1,
      "stage": "S0",
      "status": "DRAFT",
      "matrix_version": "2026-11-27.3",
      "content_hash": "sha256:<computed>"
    }
  },
  "parent_key": "STG-S0"
}
```

If `--graph` is unavailable, fall back to per-row `bd create` followed by `bd update`. The
fallback is slower but has the same identity semantics.

`bd import` is supported as a bulk alternative when the operator already has a canonical
JSONL export. `beads.jsonl` is available. It is not the primary upsert path because its
conflict rule is based on issue identity and `updated_at`, not on `external_ref`. If used,
generate deterministic IDs or reconcile by `external_ref` after import.

### 9.5 Beads metadata and labels

The machine block in `description` is authoritative. `metadata` duplicates the key fields so
`bd list --json` can filter without parsing the body.

Suggested labels (matching the payload's labels):

```text
aep-rg-v2
bead:stage
stage:s0
status:ready
```

The package's `github-items.json` already supplies `bead:<type>`, `stage:<s0>` and
`status:<ready>` labels. Reuse them exactly in issue mode and in Beads; do not invent a second
label vocabulary.

### 9.6 Beads read discipline

Reuse the existing adapter's lesson: one pinned full read, no silent window.

```bash
bd list --json --all --limit 0
```

The orchestrator adapter
(`autonomous-engineering-platform/scripts/orch/adapters_beads.py`) reads `bd list --json
--all --limit 0` for candidates and `bd show <id> --json` for by-ID reads. It treats only the
documented "Issue <id> not found" signal as absence, and raises on every other failure. The
sync tool follows the same rule:

- A missing external ref is absence.
- A `bd` error, unparseable JSON, or a result above the ceiling is a failure, not an empty
  result.
- A record with no dependencies has zero blockers; a blocker target absent from the read is
  carried with an empty state, not treated as terminal.
- The read paths spell dependency edges differently (`bd list` edge objects vs `bd show`
  embedded records); the sync normalizes both, as the adapter does.

---

## 10. Execution algorithm

### 10.1 Phases

```text
0. Preflight
   - validate github-items.json and beads.json against the matrix
     (matrix_version, source_sha256, counts, edge counts)
   - gh --version, gh auth status, gh api rate_limit
   - repo lookup, project lookup, field read
   - capability probes: sub-issues, issue dependencies, item-add idempotency,
     built-in Status options, bd presence/version
1. Build desired state
   - load github-items.json and beads.json, validate schema, sort, hash
   - no network
2. Read actual state
   - GitHub project + fields + items (paginated)
   - Beads full list (pinned) if enabled
3. Plan
   - diff, topological sort, cycle check, duplicate check
   - emit operations with stable op keys
4. Apply (only with --apply)
   - ensure project and fields (idempotent)
   - create/update in level order
   - set fields, body, parent, blockers, project membership
   - journal every operation
5. Verify
   - re-read, assert coverage, uniqueness, fields, graph edges,
     blocking, cross-provider links, no secrets
6. Report
   - JSON report, exit code
```

### 10.2 Ordering

1. Stages and rulings (roots).
2. Capabilities, gate.
3. Features, modules.
4. Subfeatures.
5. Behaviors.
6. Functions, artifacts (Beads only by default).
7. Tasks.
8. Task steps and test cases.
9. Evals.
10. Acceptance criteria.

Within a level, sort by `bead_id`. A child is never created before its parent. If a parent is
missing from the desired state, fail before any write.

Parent edges are created immediately after the child is created. Blocking edges are created
after both endpoints exist. Project membership is added immediately after issue creation,
before field writes, so a partial failure still leaves a discoverable item.

### 10.3 Journal

Append-only JSONL, one line per operation attempt:

```json
{"run_id":"<uuid>","op_key":"<stable>","provider":"github","action":"create_item",
 "target":"aep-rg-v2:CAP-C-01","before":null,"after":{"item_id":"PVTI_..."},
 "status":"ok","attempt":1,"ts":"2026-11-27T00:00:00Z"}
```

Rules:

- `before` is captured from the actual read, never reconstructed.
- `after` is captured from the provider response or a re-read.
- Failed attempts are journaled with `status:"error"` and a sanitized error code.
- The journal never contains tokens, headers, environment dumps or absolute host paths.
- The journal is written with `O_APPEND` and flushed before the next operation. A crash leaves
  a valid prefix, not a truncated line.
- A separate `state.json` holds the mapping `bead_id -> {github_item_id, issue_number,
  bead_id}`. It is written atomically with `os.replace`.

### 10.4 Resume

Resume is not a special mode. Re-run `plan` and `apply`:

- The plan is recomputed from the current actual state.
- Completed operations are `noop`.
- Failed operations are retried only if they are safe to retry.
- A create that timed out is resolved by re-reading by `Source ID` before retrying.
- `--continue-on-error` is available for bulk runs, but the default stops at the first
  failure and exits `2`; a partial apply is always visible.

### 10.5 Concurrency

- Single writer by default. The tool takes a lock file with `O_CREAT|O_EXCL` and a random
  token plus timestamp. A stale lock older than 15 minutes may be cleared with
  `--force-unlock`; the tool never uses process liveness as the lock criterion.
- If parallel workers are enabled, cap at 2–4 and only for independent field updates. Never
  parallelize creates of the same parent's children without a deterministic ordering, and
  never parallelize parent creation with child creation.
- Optimistic concurrency: before updating an item, compare the observed `updated_at` or content
  hash with the value captured during the read. If it changed, fail `CONFLICT` and re-plan.
  GitHub GraphQL has no ETag-style preconditions for these mutations, so the re-read is the
  guard.

---

## 11. Rate limiting, pagination, partial failure, reconciliation, verification, rollback

### 11.1 Rate limiting

- Probe: `gh api rate_limit --jq '.resources.core, .resources.graphql'`.
- Budget: 505 GitHub items. A naive path is one create, one item-add and ten field edits per
  item, about 6,060 requests. At the authenticated 5,000-per-hour core budget, this spans more
  than one hour. Batch field writes with GraphQL aliases to cut the count, or run with
  `--max-ops` and resume.
- Beads: 521 creates, 1,783 edges and 521 updates. Use `bd create --graph` per stage and
  `bd dep add --file` for bulk edges. Beads is local and does not consume GitHub rate limit.
- Honor `Retry-After`, `X-RateLimit-Reset` and secondary-rate-limit responses. Back off with
  exponential delay and jitter, cap attempts, and stop before the budget is exhausted.
- Do not retry a create blindly. On timeout or 5xx, re-read by `Source ID` first.
- For GraphQL, budget points, not calls; a mutation is cheap but a large paginated query is
  not. Read pages of 100, not 1,000.
- If the budget is exhausted, exit `6` with the reset time and a resumable journal.

### 11.2 Pagination

- Projects: GraphQL `items(first:100, after:$cursor)` with `pageInfo { hasNextPage endCursor }`.
  `gh project item-list --limit` is acceptable for a human dry run; the machine path uses
  GraphQL so field values and item IDs are unambiguous.
- Issues: `gh issue list --limit 1000 --state all --json ...`, or GraphQL with `pageInfo`. Do
  not rely on the default limit of 30.
- Fields: `gh project field-list --limit 100`, or GraphQL `fields(first:50)`.
- Beads: `bd list --json --all --limit 0` with the ceiling check.
- Every read records `complete: true|false`. If any page fails, the read is incomplete and the
  plan is not applied.

### 11.3 Partial failure

- Default: stop at the first failed operation, journal it, exit `2`.
- `--continue-on-error`: continue independent operations, but never continue a child whose
  parent failed. At the end, exit `2` and list failed op keys.
- A partial apply is always safe to resume because identity is stable and every operation is
  idempotent.
- A verification run distinguishes `MISSING`, `DRIFT`, `ORPHAN`, `DUPLICATE`, `CONFLICT` and
  `SKIPPED`.

### 11.4 Reconciliation

`--reconcile` is a read-only mode that reports drift without writing. It is the default for
`verify` when the caller does not ask for apply.

Report categories:

| Category | Meaning | Default action |
| --- | --- | --- |
| `MISSING` | desired bead has no provider item | create on apply |
| `FIELD_DRIFT` | managed field differs | update on apply |
| `BODY_DRIFT` | machine block edited or hash mismatch | report; `--force-body` to overwrite |
| `ORPHAN` | provider item with sync prefix not in desired | report; `--prune` to archive |
| `DUPLICATE` | two items share a `Source ID` | report; `--dedupe` to archive all but canonical |
| `CONFLICT` | item changed since the plan read | re-plan |
| `CROSS_PROVIDER_DRIFT` | GitHub `Bead ID` and Beads `external_ref` disagree | report; re-apply the writeback |
| `HIERARCHY_DRIFT` | native parent and body parent disagree | report; no silent repair |
| `NATIVE_HIERARCHY_UNAVAILABLE` | host lacks sub-issues | informational; body links remain authoritative |
| `GRAPH_DRIFT` | source hash/counts do not match | no apply |

`--prune` archives, never deletes, by default. Real issues are closed and archived, not
deleted. Draft items may be deleted only with `--allow-delete`.

Archived-aware sync: the item read requests `archivedStates: [ARCHIVED,
NOT_ARCHIVED]` and each node's `isArchived`. An archived item still satisfies
coverage and still participates in duplicate detection (an active and an archived
twin sharing one sync key is a `DUPLICATE_IDENTITY` failure), but `plan` never
targets it: no create, field, clear or body operation is planned, and the item is
counted as `archived_skipped`. `verify` skips active field, body and edge parity
assertions for intentionally archived items while still failing on missing keys
or duplicates. Restore an archived item before syncing its stage; the restore
path is `restore_archived_items.py` with the `archive-manifest-2026-12-11.json`
manifest (dry-run by default, `--apply` to execute).

### 11.5 Verification

`verify` is read-only and exits `0` only when every required check passes.

Checks:

1. **Source integrity:** `github-items.json.source_sha256` and `beads.json.source.sha256`
   match the matrix; `matrix_version` matches; counts are 505 and 521; edge count is 1,783.
2. **Scope and capability:** auth scope present; project readable; field schema matches.
3. **Coverage:** every desired non-artifact bead has exactly one item; every sync-prefixed item
   maps to a desired bead or is reported as an orphan. Artifact beads have no GitHub item by
   default; that is not an error.
4. **Fields:** every required field exists with the right type; every value is in the allowed
   set; `Source ID` is unique; `Matrix Version` equals the desired version; `Bead ID` is
   `none` or a real bead.
5. **Hierarchy:** every non-null `parent_id` resolves; native parent (if available) agrees; no
   cycles; depth within the probed limit; per-parent count within the probed limit. Nodes with
   `parent_id: null` (rulings, stages, killed candidates, acceptance criteria) are roots by
   design.
6. **Edges:** every `parent`, `blocked_by` and (in Beads) `depends_on` edge exists in the
   provider's native graph; every `implements`, `tests`, `evaluates`, `satisfies` and
   `produces` edge exists in the body block. Counts match 1,783 total.
7. **Blocking:** `Status=BLOCKED` iff `depends_on_ruling` is non-empty (for stages and their
   descendants); every blocked node has a `blocked_by` edge per ruling; every ruling is
   `DECISION-REQUIRED`.
8. **Evidence:** `Evidence Class` is `not_run`, `none`, or one of the six package classes;
   `intended_evidence_class` is never promoted; `Eval` is `L1`–`L3` or `n/a`.
9. **Test-first:** every S0 task has a test case; steps 1–3 follow the chain; no implementation
   step precedes its test.
10. **Beads:** `external_ref` unique; metadata key matches; parent-child and blocks edges match;
    `bd list` read was complete.
11. **Cross-provider:** GitHub `Bead ID` resolves to the same `external_ref`; Beads metadata
    `bead_id` matches.
12. **Hygiene:** generated bodies contain no token-like strings, no raw host path, no personal
    email. This is a defense-in-depth check in addition to the package linters.

The report is JSON:

```json
{
  "verdict": "PASS",
  "provider": "github",
  "project": {"number": 1, "items": 505},
  "graph": {"nodes": 521, "edges": 1783},
  "checks": [{"id": "COVERAGE", "status": "PASS", "detail": "505/505 (338 active, 167 archived)"}],
  "errors": []
}
```

### 11.6 Rollback

Rollback is journal-driven and inverse-order.

| Applied action | Inverse | Notes |
| --- | --- | --- |
| Create draft item | `gh project item-delete --id <item>` | Draft deletion is the only default delete |
| Create real issue | close + remove from project + archive | Never delete; preserve discussion |
| Add issue to project | archive item | Do not delete the issue |
| Set text/single-select field | restore `before`, or `--clear` if absent | One field per `item-edit` call |
| Update body | restore `before` body | Splice the bounded blocks only |
| Add parent/sub-issue | remove parent/sub-issue | `gh issue edit --remove-sub-issue` / `bd dep remove` |
| Add blocker | remove blocker | `gh issue edit --remove-blocked-by` / `bd dep remove` |
| Create bead | close + label `rolled-back` | `bd delete` only with `--allow-delete --force` |
| Create project/field | never auto-delete | Report `IRREVERSIBLE`; operator decision |

Rules:

- `rollback` without `--apply` prints the inverse plan.
- `rollback --run <run-id>` defaults to the latest run.
- `--to <op-key>` performs a partial rollback through that operation.
- If an inverse fails, stop and report; do not claim success. The journal records the rollback
  attempt separately so a second rollback can resume.
- After rollback, run `verify` against the pre-apply snapshot captured in the journal. The
  snapshot is the `before` state of every touched item, not a second full copy.
- Rollback never deletes a project or a custom field. A project or field created by mistake is
  an operator decision.

---

## 12. Concrete command sequences and GraphQL operations

> **Probe warning.** The commands below are the intended sequence, not a promise that the
> installed host supports every capability. Before `apply`, run the probes in §12.1. In
> particular, confirm: the `project` scope, the built-in `Status` options, the `gh project`
> JSON shapes, `item-add` idempotency, sub-issues, issue dependencies, and the `bd`
> version/flags. Do not run a mutation against the real project until a scratch project or a
> 10-item dry run has passed.

### 12.1 Preflight probes

```bash
python3 tracking/build_beads.py --check
python3 tracking/lint_beads.py --report tracking/validation-report.json --markdown tracking/validation-report.md

gh --version
gh auth status
gh api rate_limit --jq '.resources.core, .resources.graphql'
gh repo view "$REPO" --json nameWithOwner,hasIssuesEnabled,viewerPermission
gh project list --owner "$PROJECT_OWNER" --format json --limit 100
gh project field-list "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" --format json --limit 100
gh project item-list "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" --format json --limit 1
```

`build_beads.py --check` is a proposal; if the generator has no `--check` flag, run
`python3 tracking/build_beads.py` and then `python3 tracking/lint_beads.py --self-test`. The
point is to validate the graph before any network write.

If `gh project` reports a missing scope, stop and follow §8. Do not attempt a write.

### 12.2 Create a project (explicit only)

```bash
gh project create --owner "$PROJECT_OWNER" --title "$PROJECT_TITLE" --format json
```

Do not run this in the design phase. It is listed so the operator can see the exact command.

### 12.3 Create a draft item and set fields

```bash
gh project item-create "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --title "[capability] Host and process discovery" \
  --body "$(cat "$BODY_FILE")" \
  --format json

gh project item-edit "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --id "$ITEM_ID" --project-id "$PROJECT_ID" \
  --field-id "$STAGE_FIELD_ID" --single-select-option-id "$S0_OPTION_ID"

gh project item-edit "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --id "$ITEM_ID" --project-id "$PROJECT_ID" \
  --field-id "$SOURCE_ID_FIELD_ID" --text "CAP-C-01"
```

`gh project item-create` and `gh project item-edit` expose `--body` as a string, not a
`--body-file` flag. Read the file into the argument as shown, or pass the body directly.

For non-draft issues, `gh project item-edit` updates only one field per invocation. Loop over
the fields, or use the batched GraphQL path in §12.6.

### 12.4 Create a real issue and add it

```bash
gh issue create --repo "$REPO" \
  --title "[capability] Host and process discovery" \
  --body-file "$BODY_FILE" \
  --label "bead:capability" --label "stage:s0" --label "status:draft" \
  --parent "$PARENT_ISSUE_NUMBER"

gh project item-add "$PROJECT_NUMBER" --owner "$PROJECT_OWNER" \
  --url "$ISSUE_URL" --format json
```

`--parent` and `--add-blocked-by` are available in `gh` 2.105 on GitHub.com; probe the target
host. If they fail, omit them and rely on the body block.

### 12.5 Beads

```bash
bd --version
bd list --json --all --limit 0
bd create --graph "$GRAPH_JSON" --json
bd update "$BEAD_ID" \
  --title "[capability] Host and process discovery" \
  --body-file "$BODY_FILE" \
  --external-ref "aep-rg-v2:CAP-C-01" \
  --metadata "$METADATA_JSON" \
  --parent "$PARENT_BEAD_ID" \
  --type feature \
  --priority 1 \
  --set-labels "aep-rg-v2,bead:capability,stage:s0,status:draft"
bd dep add "$CHILD_BEAD_ID" "$PARENT_BEAD_ID" --type parent-child
bd dep add "$BLOCKED_BEAD_ID" "$BLOCKER_BEAD_ID" --type blocks
bd show "$BEAD_ID" --json
```

`--set-labels` replaces the full label set, which makes repeated applies idempotent. Confirm
`--metadata` replacement semantics with `bd update --help`; if it merges instead, read the
existing metadata and send the merged object.

For 1,783 edges, use the bulk file form:

```bash
bd dep add --file "$EDGES_JSONL"
```

Each line is `{"from":"...","to":"...","type":"parent-child"}` or `"blocks"`/`"related"`.
Pre-read the existing edges and send only missing ones, or treat the bulk call's duplicate
errors as `noop` after a read.

### 12.6 GraphQL operations

Use `gh api graphql` with variables. The following are the intended shapes; confirm the schema
with introspection before apply.

**Read project, fields and options:**

```graphql
query Project($owner: String!, $number: Int!) {
  user(login: $owner) {
    projectV2(number: $number) {
      id
      title
      fields(first: 50) {
        nodes {
          ... on ProjectV2FieldCommon { id name dataType }
          ... on ProjectV2SingleSelectField { options { id name } }
        }
      }
    }
  }
}
```

For an organization owner, use `organization(login: $owner) { projectV2(...) }`. For a
repository-level project, use `repository(owner: $owner, name: $repo) { projectV2(...) }`.
Detect the owner type first; do not assume `user`.

**Read items with pagination and field values:**

```graphql
query Items($project: ID!, $cursor: String) {
  node(id: $project) {
    ... on ProjectV2 {
      items(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          content {
            ... on Issue { id number url title body }
            ... on DraftIssue { id title body }
            ... on PullRequest { id number url title body }
          }
          fieldValues(first: 50) {
            nodes {
              ... on ProjectV2ItemFieldTextValue {
                text
                field { ... on ProjectV2FieldCommon { name } }
              }
              ... on ProjectV2ItemFieldSingleSelectValue {
                name
                optionId
                field { ... on ProjectV2FieldCommon { name } }
              }
            }
          }
        }
      }
    }
  }
}
```

**Create a draft issue:**

```graphql
mutation Draft($project: ID!, $title: String!, $body: String!) {
  addProjectV2DraftIssue(input: {projectId: $project, title: $title, body: $body}) {
    projectItem { id }
  }
}
```

**Add an existing issue to the project:**

```graphql
mutation AddItem($project: ID!, $content: ID!) {
  addProjectV2ItemById(input: {projectId: $project, contentId: $content}) {
    item { id }
  }
}
```

**Set a text field:**

```graphql
mutation Text($project: ID!, $item: ID!, $field: ID!, $value: String!) {
  updateProjectV2ItemFieldValue(
    input: {projectId: $project, itemId: $item, fieldId: $field, value: {text: $value}}
  ) { projectV2Item { id } }
}
```

**Set a single-select field:**

```graphql
mutation Select($project: ID!, $item: ID!, $field: ID!, $option: String!) {
  updateProjectV2ItemFieldValue(
    input: {projectId: $project, itemId: $item, fieldId: $field,
            value: {singleSelectOptionId: $option}}
  ) { projectV2Item { id } }
}
```

**Archive and delete a project item:**

```graphql
mutation Archive($project: ID!, $item: ID!) {
  archiveProjectV2Item(input: {projectId: $project, itemId: $item}) { item { id } }
}

mutation DeleteItem($project: ID!, $item: ID!) {
  deleteProjectV2Item(input: {projectId: $project, itemId: $item}) { deletedItemId }
}
```

**Update a field's options (probe only):**

```graphql
mutation UpdateField($field: ID!, $name: String!, $options: [ProjectV2SingleSelectFieldOptionInput!]!) {
  updateProjectV2Field(input: {fieldId: $field, name: $name, singleSelectOptions: $options}) {
    projectV2Field { ... on ProjectV2FieldCommon { id name } }
  }
}
```

Confirm `updateProjectV2Field` and `ProjectV2SingleSelectFieldOptionInput` exist in the target
schema. If not, use the `AEP Status` fallback in §6.7. Do not delete the built-in field.

**Sub-issues and issue dependencies:** use `gh issue create --parent` and
`gh issue edit --add-sub-issue` / `--add-blocked-by`. These wrap the underlying mutations and
are less brittle than hand-written GraphQL. If a GraphQL path is required, introspect
`Mutation` for `addSubIssue`, `removeSubIssue`, `addBlockedBy` and `removeBlockedBy` before
use; names are host/version dependent.

### 12.7 Batched field writes

For 10 fields per item, `gh project item-edit` means 10 subprocesses per item. A batched
GraphQL document can alias several `updateProjectV2ItemFieldValue` mutations:

```graphql
mutation Batch($project: ID!, $item: ID!, $stage: ID!, $level: ID!, $source: ID!) {
  a: updateProjectV2ItemFieldValue(input: {projectId: $project, itemId: $item, fieldId: $stage, value: {singleSelectOptionId: "..."}}) { projectV2Item { id } }
  b: updateProjectV2ItemFieldValue(input: {projectId: $project, itemId: $item, fieldId: $level, value: {singleSelectOptionId: "..."}}) { projectV2Item { id } }
  c: updateProjectV2ItemFieldValue(input: {projectId: $project, itemId: $item, fieldId: $source, value: {text: "CAP-C-01"}}) { projectV2Item { id } }
}
```

GraphQL executes these serially and returns per-alias errors. The client must inspect each
alias, not just the top-level `errors`. Batch size should be small enough that one failure does
not hide others; 10–20 aliases per request is reasonable.

---

## 13. Portability: Linux, Windows, remote VMs and OCI

### 13.1 Rules

| Concern | Rule | Why |
| --- | --- | --- |
| User paths | Resolve from `$HOME`, `%USERPROFILE%`, `AEP_RG_STATE_DIR`, or the repository root; never hardcode a user directory | macOS, Linux and Windows differ |
| Executables | `shutil.which("gh")`, `shutil.which("bd")`, `shutil.which("git")`; allow `AEP_GH_BIN`, `AEP_BD_BIN`; use `sys.executable` for Python | `PATH`, `PATHEXT` and `.exe` differ |
| Temp | `tempfile.mkdtemp(prefix="aep-rg-v2-")`; shell examples use `mktemp -d` or `$env:TEMP` | Never hardcode a temp root |
| Process inspection | None. Do not call `lsof`, `ps`, `pgrep`, `tasklist`, or read `/proc` | macOS-only or Linux-only; the sync does not need it |
| Locking | `os.open(..., O_CREAT | O_EXCL)` lock file with a random token and timestamp; stale timeout; `--force-unlock` | No `fcntl`, `flock` or `msvcrt` dependency |
| Atomic writes | Write a sibling temp file in the same directory, then `os.replace` | Works on POSIX and Windows |
| Encoding | UTF-8 for all JSON, JSONL and Markdown; `errors="replace"` only for diagnostics | Windows consoles default to legacy code pages |
| Newlines | Write `\n`; read with `newline=""`; never compare CRLF-sensitive strings | Cross-platform diffs |
| Time | UTC ISO-8601, `datetime.now(timezone.utc)`; no locale parsing | Avoid TZ asymmetry |
| Subprocess | `subprocess.run([...], shell=False, capture_output=True, text=True, encoding="utf-8")` | No shell injection, no shell differences |
| Shell examples | Provide POSIX and PowerShell forms; never rely on `export`, `xargs`, `sed` or `awk` inside the tool | Windows and minimal OCI images |
| Paths | `pathlib.Path`; `resolve()` for comparison; do not assume case sensitivity | Case-insensitive filesystems |
| Secrets | Read from `gh` credential store or environment; never log; never write to journal | CI and shared hosts |
| Browser | Do not require one. Device flow is acceptable; print the URL and code, not a token | Remote VMs and OCI |
| Proxy/TLS | Honor `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY`; never hardcode a proxy or CA | Corporate and OCI networks |
| Keychain | Do not require a keychain. If `gh` has no credential store, use a secret-mounted `GH_TOKEN` or `--insecure-storage` only with explicit consent | Headless Linux |
| Versions | Probe `gh --version` and `bd --version`; degrade gracefully; never assume a feature from a version string alone | Hosts differ |

### 13.2 State and temp layout

```text
<repo-root>/tracking/state/          # persistent mapping, journal, lock
  state.json
  journal/<run-id>.jsonl
  lock
  reports/<run-id>.json

<system-temp>/aep-rg-v2-<random>/    # ephemeral bodies, graph plans, dry-run plans
```

`AEP_RG_STATE_DIR` overrides the state root. On a read-only checkout or OCI image, point it at
a writable volume. If no writable state root is available, `plan` still works (read-only) and
`apply` fails with `STATE_NOT_WRITABLE`.

### 13.3 POSIX and PowerShell examples

POSIX:

```bash
REPO="${AEP_RG_REPO:-pratik-saptarshi/autonomous-engineering-platform}"
PROJECT_OWNER="${AEP_RG_PROJECT_OWNER:-@me}"
PROJECT_TITLE="${AEP_RG_PROJECT_TITLE:-AEP Resource Governor V2}"
TMP_DIR="$(mktemp -d)"
python3 tracking/sync.py plan --provider github --json
```

PowerShell:

```powershell
$env:AEP_RG_REPO = "pratik-saptarshi/autonomous-engineering-platform"
$env:AEP_RG_PROJECT_OWNER = "@me"
$env:AEP_RG_PROJECT_TITLE = "AEP Resource Governor V2"
$TmpDir = Join-Path $env:TEMP ("aep-rg-v2-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $TmpDir | Out-Null
python tracking/sync.py plan --provider github --json
```

### 13.4 Linux, OCI and remote VMs

- Do not assume cgroups, root, systemd or a user D-Bus. The sync is a client process; it needs
  only `python3`, `gh` and (optionally) `bd`.
- On a read-only OCI layer, set `AEP_RG_STATE_DIR` and `BEADS_DIR` to writable volumes, or run
  GitHub-only.
- `bd` source builds may need a C toolchain and ICU; the release tarball avoids that. The sync
  does not install or build `bd`; absence is a skipped provider.
- Device flow is the default for first-time auth. A secret-mounted `GH_TOKEN` is the CI path.
  Never bake a token into an image layer.
- If `gh` cannot reach the network, fail with `NETWORK_UNAVAILABLE` before any write. Do not
  fall back to a cached token or a local mock.

### 13.5 Windows

- `shutil.which` handles `.exe`, `.cmd` and `.bat`; do not append `.exe` manually.
- Use `pathlib` and `os.replace`; avoid symlinks and hard links.
- Keep paths under the modern long-path limit or enable long paths; the state tree is shallow
  by design.
- PowerShell examples are provided for environment variables and temp directories.
- Do not use `kill`, `ps` or `taskkill`; the sync has no worker process to supervise.

---

## 14. Testing and acceptance

### 14.1 Unit tests (no network)

- `source_integrity`: `github-items.json.source_sha256` and `beads.json.source.sha256` match
  the matrix; counts are 505 and 521; edges are 1,783.
- `desired_state_is_deterministic`: two builds over the same graph are byte-identical.
- `identity_is_stable_across_versions`: changing `matrix_version` changes the field, not the
  key, and the plan has no creates.
- `plan_twice_is_empty`: plan → apply (mock) → plan yields zero operations.
- `dry_run_writes_nothing`: `apply` without `--apply` performs no runner call with a mutating
  verb.
- `duplicate_source_id_fails`: two items with the same `Source ID` produce
  `DUPLICATE_SOURCE_ID`.
- `missing_parent_fails`: a child whose parent is absent produces
  `HIERARCHY_MISSING_PARENT`.
- `cycle_fails`: a synthetic cycle produces `HIERARCHY_CYCLE`.
- `artifact_exclusion`: the 16 artifact nodes are not planned for GitHub by default; they are
  planned for Beads.
- `blocked_status`: `Status=BLOCKED` iff `depends_on_ruling` is non-empty; a `DRAFT` node with
  no ruling is not blocked.
- `evidence_none`: a null `evidence_class` becomes `none`, not `actual_os` and not `not_run`.
- `test_first_chain`: every S0 task has a test case; step 3 depends on the test case and at
  least one eval.
- `rollback_inverse`: a create + field update rolls back to the captured `before` state.
- `journal_redaction`: a token-like string never appears in the journal or report.
- `hygiene_scan`: a generated body containing a raw host path or token-like string fails
  closed.

Use an injectable runner seam, as `adapters_beads.py` does, so the tests do not need `gh` or
`bd`.

### 14.2 Integration tests (manual, gated)

1. Create a disposable user project with 10 non-artifact beads.
2. `plan` → inspect → `apply --apply`.
3. `plan` again → empty.
4. `verify` → PASS.
5. Mutate one field by hand → `verify` → `FIELD_DRIFT`; `apply` → repaired.
6. Mutate the machine block → `verify` → `BODY_DRIFT`; `apply` without `--force-body` refuses.
7. `rollback --run <id> --apply` → `verify` against the pre-apply snapshot → PASS.
8. Delete the scratch project only after the test, and only with explicit consent.

Do not run the integration test against the real project until the scratch test passes.

### 14.3 Acceptance for the design

This design is accepted when:

- it passes `matrix/lint_roadmap.py` and `tracking/lint_beads.py` with zero banned-token hits;
- every required section (1–10 in the task, plus the provider interface) is covered;
- the graph counts, hashes and edge semantics match `beads.json` and `github-items.json`;
- the unknowns below are either resolved or explicitly accepted with a fallback;
- the verdict is recorded.

---

## 15. Unknowns before apply

Each unknown has a probe and a fallback. None is a hard blocker to the design; they are
blockers to an unqualified `apply`.

| # | Unknown | Probe | Fallback / decision needed |
| --- | --- | --- | --- |
| 1 | The token lacks `project` scope | `gh auth status`; §8 | `gh auth refresh -s project`; if `GH_TOKEN` is set, use a classic PAT or GitHub App token with Projects permission |
| 2 | Can the built-in `Status` field's options be extended? | `gh project field-list`; GraphQL introspection of `updateProjectV2Field` | `AEP Status` alias; or rename built-in with explicit consent; never delete |
| 3 | Exact JSON shapes of `gh project list`, `field-list`, `item-list` | Run each `--format json` on a scratch project | Use GraphQL for the machine path; treat CLI shapes as human-only |
| 4 | Is `gh project item-add` idempotent for an already-present issue? | Add the same URL twice on a scratch project | Treat "already exists" as success only after a re-read; otherwise fail |
| 5 | Does the host support sub-issues, and what are the limits? | `gh issue create --parent` on a scratch issue; introspection | Body links are authoritative; `NATIVE_HIERARCHY_UNAVAILABLE` informational |
| 6 | Does the host support `blockedBy`/`blocking`? | `gh issue edit --add-blocked-by` on a scratch issue | Body `blocked_by` links and the `Ruling` field; no native edge |
| 7 | Can a user-level Project V2 be linked to the repository? | `gh project link` on a scratch project | Continue with `project_linked: false`; linking is convenience only |
| 8 | Is the repository's issue tracker enabled? | `gh repo view --json hasIssuesEnabled` | Draft mode; or fail issue mode with instructions |
| 9 | Is `bd` present, and does the installed version support `external_ref`, `--graph`, `parent-child`, `--set-labels`? | `bd --version`, `bd schema`, `bd <cmd> --help` | Skip Beads; or use per-row `bd create`/`bd update` without `--graph` |
| 10 | Does `bd init` support `--stealth` and `--skip-agents` without touching `AGENTS.md`? | `bd init --help` | Do not initialize; require an existing DB or skip Beads |
| 11 | Is the 505-issue volume acceptable in the AEP repository? | Operator decision | Draft mode default; real issues only with `--allow-issue-creation` |
| 12 | What is the project item/field limit on the account plan? | `gh project view` / account docs | 505 items and 10 fields are modest; confirm before apply |
| 13 | What is the rate-limit budget and reset window? | `gh api rate_limit` | Stage with `--max-ops`; exit `6` and resume after reset |
| 14 | Should artifacts and killed candidates be mirrored to GitHub? | Operator decision | Default: artifacts excluded (505), killed candidates included as `Killed Candidate`; `--include-artifacts` adds 16 |
| 15 | Should `depends_on` be native on GitHub? | Operator decision | Default body-only; `--native-depends-on` adds native issue dependencies |
| 16 | Does the target host count eight sub-issue levels including the root? | Scratch chain of eight issues | Keep `test_case` as a body-linked child of `task` if level 8 is rejected |

### 15.1 Recommended resolution order

1. Validate the graph and payload: `tracking/lint_beads.py --self-test` and a normal run.
2. Resolve the scope (#1) and read the real field list (#2, #3).
3. Run a 10-item scratch project end to end (#4, #5, #6, #7).
4. Decide item mode and issue volume (#8, #11, #12, #14, #15).
5. Probe `bd` only if local Beads is wanted (#9, #10).
6. Apply to the real project only after the scratch run and a dry-run plan review.

---

## Appendix A: Node mapping

| Graph `node_type` | `Level` value | Beads type | Primary parent | Native edges |
| --- | --- | --- | --- | --- |
| `stage` | `Stage` | `epic` | none | `blocked_by` if blocked |
| `ruling` | `Ruling` | `decision` | none | none |
| `capability` | `Capability` | `feature` | stage | `parent`; `blocked_by` if blocked |
| `feature` | `Feature` | `task` | capability | `parent`; `blocked_by` if blocked |
| `module` | `Module` | `task` | stage | `parent`; `blocked_by` if blocked |
| `subfeature` | `Subfeature` | `task` | feature | `parent`; `blocked_by` if blocked |
| `behavior` | `Behavior` | `story` | subfeature | `parent`; `blocked_by` if blocked |
| `function` | `Function` | `task` | behavior | `parent`; `blocked_by` if blocked; `produces` |
| `task` | `Task` | `task` | function | `parent`; `blocked_by` if blocked |
| `task_step` | `Task Step` | `task` | task | `parent`; `depends_on` |
| `test_case` | `Test Case` | `task` | task | `parent`; `depends_on` |
| `eval` | `Eval` | `task` | function | `parent`; `evaluates`; `depends_on` |
| `acceptance_criterion` | `Acceptance Criterion` | `task` | none | `satisfies`; `evaluates` |
| `artifact` | `Artifact` | `task` | stage | `produces`; Beads-only by default |
| `gate` | `Gate` | `milestone` | stage | `parent` |
| `killed_candidate` | `Killed Candidate` | `decision` | none | none |

Beads priority defaults (configurable):

| Node | Priority |
| --- | --- |
| `stage` S0 | `P1` |
| `stage` S1 | `P2` |
| `stage` S2–S6 | `P3` |
| `ruling` that blocks a stage | `P1` |
| `gate` | `P1` |
| `killed_candidate` | `P4` |
| all other nodes | inherit the stage priority |

Priority is a Beads workflow hint, not a product ruling. It must not be read as approval.

## Appendix B: Field schema summary

| Field | Type | Required | Stable | Notes |
| --- | --- | --- | --- | --- |
| `Stage` | SINGLE_SELECT | yes | yes | `GLOBAL` for rulings and killed candidates |
| `Level` | SINGLE_SELECT | yes | yes | 16 node types |
| `Status` | SINGLE_SELECT | yes | yes | 5 bead statuses; built-in collision |
| `Source ID` | TEXT | yes | yes | Bead ID; unique |
| `Ruling` | TEXT | yes | yes | `none` or sorted list |
| `Evidence Class` | SINGLE_SELECT | yes | yes | Six classes plus `none` |
| `Test-first` | SINGLE_SELECT | yes | yes | Derived from the task/test chain |
| `Eval` | SINGLE_SELECT | yes | yes | `L1`–`L3` or `n/a` |
| `Matrix Version` | TEXT | yes | yes | Changes on revision |
| `Bead ID` | TEXT | yes | no | Native ID or `none` |
| `Depth` | NUMBER | no | yes | Numeric graph level 0–10 |
| `Source Row` | TEXT | no | yes | Matrix row for traceability |

## Appendix C: Worked example

Desired record for `CAP-C-01`:

```json
{
  "key": "aep-rg-v2:CAP-C-01",
  "bead_id": "CAP-C-01",
  "node_type": "capability",
  "level": 1,
  "stage": "S0",
  "title": "[capability] Host and process discovery",
  "status": "DRAFT",
  "parent_id": "STG-S0",
  "edges": [{"type": "implements", "to": "FEA-F-01"}],
  "depends_on_ruling": [],
  "evidence_class": null,
  "eval_level": null,
  "test_first": "n/a",
  "source_row": "C-01",
  "source_refs": ["ARG-001", "ARG-002", "C-01"],
  "matrix_version": "2026-11-27.3"
}
```

Plan (first run):

```text
CREATE github:item  key=aep-rg-v2:CAP-C-01 parent=aep-rg-v2:STG-S0
SET    github:field key=aep-rg-v2:CAP-C-01 field=Stage value=S0
SET    github:field key=aep-rg-v2:CAP-C-01 field=Level value=Capability
SET    github:field key=aep-rg-v2:CAP-C-01 field=Status value=DRAFT
SET    github:field key=aep-rg-v2:CAP-C-01 field=Source ID value=CAP-C-01
SET    github:field key=aep-rg-v2:CAP-C-01 field=Ruling value=none
SET    github:field key=aep-rg-v2:CAP-C-01 field=Evidence Class value=none
SET    github:field key=aep-rg-v2:CAP-C-01 field=Test-first value=n/a
SET    github:field key=aep-rg-v2:CAP-C-01 field=Eval value=n/a
SET    github:field key=aep-rg-v2:CAP-C-01 field=Matrix Version value=2026-11-27.3
SET    github:field key=aep-rg-v2:CAP-C-01 field=Bead ID value=none
CREATE beads:issue  key=aep-rg-v2:CAP-C-01 external_ref=aep-rg-v2:CAP-C-01 parent=STG-S0
LINK   beads:parent child=aep-rg-v2:CAP-C-01 parent=aep-rg-v2:STG-S0
LINK   beads:related child=aep-rg-v2:CAP-C-01 to=aep-rg-v2:FEA-F-01
```

Plan (second run): `0 operations` if every field and edge matches.

## Appendix D: Exit codes

| Code | Meaning |
| --- | --- |
| `0` | success or no-op; verification passed |
| `1` | usage, configuration or graph validation error |
| `2` | partial apply or verification failure |
| `3` | authorization or scope failure |
| `4` | capability probe failed or required capability absent |
| `5` | conflict or drift requiring a re-plan |
| `6` | rate limit or budget exhausted; resume later |
| `7` | state/journal not writable, or lock held |

## Appendix E: Sources read for this design

- `aep-resource-governor-roadmap/README.md`
- `aep-resource-governor-roadmap/matrix/roadmap-matrix.json`
- `aep-resource-governor-roadmap/roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md`
- `aep-resource-governor-roadmap/tracking/beads.json`
- `aep-resource-governor-roadmap/tracking/github-items.json`
- `aep-resource-governor-roadmap/tracking/bead.schema.json`
- `aep-resource-governor-roadmap/tracking/ARCHITECTURE.md`
- `aep-resource-governor-roadmap/tracking/README.md`
- `autonomous-engineering-platform/docs/operations.md` §beads
- `autonomous-engineering-platform/scripts/orch/adapters_beads.py`
- `autonomous-engineering-platform/scripts/orch/model.py`
- `autonomous-engineering-platform/scripts/orch/workflow.py`
- `gh project --help` and the help for `create`, `list`, `view`, `field-create`,
  `field-list`, `field-delete`, `item-create`, `item-add`, `item-edit`, `item-list`,
  `item-archive`, `item-delete`, `link`, `close`, `copy`
- `gh auth refresh --help`
- `gh issue create --help`, `gh issue edit --help`, `gh issue list --help`
- GitHub Docs: sub-issues and Projects V2 field types
- Beads CLI reference and README (v1.3.x): `bd create`, `bd update`, `bd list`, `bd dep add`,
  `bd export`, `bd import`, `bd schema`

**Final verdict:** **feasible-with-changes.** The graph and payload are deterministic and
already encode the identity, status, evidence and test-first semantics the sync needs. The
changes are operational: refresh the `project` scope, resolve the `Status` field collision,
confirm native sub-issue/dependency support, decide draft versus real issues for 505 items, and
confirm the optional Beads version and initialization flags. No design-level blocker was found.
