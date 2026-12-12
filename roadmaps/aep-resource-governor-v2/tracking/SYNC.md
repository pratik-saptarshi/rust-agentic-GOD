# GitHub Projects V2 Sync — Operator Guide

`sync_github.py` is a **dry-run-first, idempotent** synchronizer for the canonical
bead graph. It reads `beads.json` and the offline `github-items.json` payload and
projects the default 505 non-artifact nodes into one private user-owned GitHub
Projects V2 project. It reads active and archived project items, counts archived
items toward coverage, and never mutates an archived item: restore it first. It
never creates repository issues by default, never creates
a project unless explicitly told to, and never deletes or renames a project.

The canonical graph remains authoritative. GitHub is a projection. Beads import
continues to consume all 521 nodes, including the 16 artifacts and, if the safety
exclusion is used, the 6 killed candidates.

## Prerequisites

- Python 3.10 or newer, standard library only.
- GitHub CLI (`gh`) on `PATH`, or `AEP_GH_BIN` pointing at it.
- A GitHub account that can read and write Projects V2 for the chosen owner.
- The `project` authorization scope on `github.com`.
- Network access for `plan`/`verify`/`apply` unless `--actual` supplies an offline
  read model.
- A writable state location for `apply` and `rollback`; the default is
  `tracking/sync-state.json`.
- No `bd` binary is required. No Beads database is modified by this tool.

Check the CLI and identity without printing a token:

```bash
gh --version
gh auth status
```

If `gh auth status` does not identify a user, pass `--owner` explicitly. Do not
assume `@me` works for GitHub App or installation tokens.

## Authorization

Refresh the missing scope once:

```bash
gh auth refresh -s project --hostname github.com
```

For headless or remote hosts, use the device flow printed by `gh`, or provide a
secret-mounted token with Projects permission. Never put a token in a command
line, a journal, a report, or this repository.

Successful preflight requires:

```bash
gh auth status
gh api rate_limit --jq '.resources.graphql, .resources.core'
```

If the scope is missing, stop. Do not attempt a write and do not retry
`gh auth refresh` in a loop.

## Defaults

| Setting | Default | Override |
| --- | --- | --- |
| Project owner | `@me` (authenticated user) | `--owner` |
| Project title | `AEP Resource Governor V2` | `--title` |
| Repository | `pratik-saptarshi/autonomous-engineering-platform` | `--repo` |
| Project number | exact-title lookup | `--project` |
| Existing project adoption | marker required | `--adopt-existing` |
| Item mode | Draft issues | not configurable; no issue mode |
| GitHub items | 505 non-artifact nodes | `--include-artifacts` (521) |
| Archived items | read, counted, never mutated | restore first |
| Exclusion seam | none | `--exclude-node-types` |
| State | `tracking/sync-state.json` | `--state` |

An existing project with the exact title is reused only when it carries the
`aep-rg-v2:project-marker` README marker (and, if it is already populated, at
least one expected managed field), or when `--adopt-existing` is supplied.
Without either signal the tool fails closed with `PROJECT_NOT_ADOPTED` and
performs no mutation. A title match alone is never treated as permission to
populate a project. Two exact-title matches fail with `PROJECT_AMBIGUOUS`; pass
`--project`. A missing project is reported as `PROJECT_NOT_FOUND`;
`--create-project` is the only way to create one. The tool never renames or
deletes a project, field, or repository issue automatically.

Newly created and explicitly adopted projects receive the marker on a best-effort
`updateProjectV2` README write. Existing README text is retained and the marker
is appended. If that write is unsupported, the run warns; a later run must use
`--adopt-existing` or the marker must be added manually. Reuse is idempotent once
the marker is present.

`--repo` is recorded and used for best-effort project linking and repository
validation. Linking is non-fatal: if the host cannot link a user project, the
sync records a warning and continues.

## Item set, counts and the safety exclusion

The canonical graph currently has 521 nodes and a typed edge set that is read
dynamically from `beads.json`. The default GitHub payload excludes the 16
artifact nodes.

```text
canonical_total = 521
desired         = 505   # non-artifact projection
included        = 505
excluded        = 16    # artifacts
active          = 338   # after the reversible S3-S6 archive
archived        = 167   # S3 56, S4 25, S5 46, S6 40
```

The archived projection keeps `GLOBAL` 12, `S0` 228, `S1` 47 and `S2` 47
active, plus one stage anchor item per `S3`-`S6`. The 167 archived items are the
non-anchor `S3`-`S6` work items. `verify` reports `505/505 (338 active, 167
archived)`; `plan` reports `archived_skipped=167` and plans no create, field or
body operation for them. Restore an item before syncing its stage.

`--include-artifacts` selects all 521 nodes. Artifact items are informational;
their bodies carry the artifact path and producer, but they are not units of
work.

`plan` and `verify` always print and report the explicit `canonical_total`,
`desired`, `included`, `excluded`, and per-type exclusion counts. They never
silently truncate a page, a list, or a desired set.

### Published project item limit

GitHub's 2025-04-09 changelog expanded Projects item limits to **50,000 items per
project**. The default 505-item projection is well below that published limit,
and 521 with artifacts is also far below it. Plan/verify therefore do **not**
treat 500 items as the expected 2026 ceiling. Limits can still vary by account
or plan, so confirm the live account limit before a first large apply.

The exclusion option is retained as an explicit safety seam for a host or
account whose live probe actually reports a lower ceiling:

```bash
python3 -B sync_github.py plan --exclude-node-types killed_candidate
```

That yields `505 -> 499` and removes the 6 `killed_candidate` nodes from the
GitHub projection only. The canonical `beads.json` still contains 521 nodes, and
the Beads import remains complete. The flag is repeatable and comma-separated:

```bash
--exclude-node-types killed_candidate
--exclude-node-types killed_candidate,artifact
```

`--item-ceiling N` is an opt-in guard. If the included count exceeds `N`, the
plan fails with `ITEM_CEILING` and names the documented fallback. The default is
no guard, so the 505-item behavior is unchanged unless the operator asks.

## Project schema

The project uses custom fields and deliberately avoids the built-in `Status`
field:

| Field | Type | Values / source |
| --- | --- | --- |
| `Stage` | SINGLE_SELECT | `S0`…`S6`, `GLOBAL` |
| `Level` | SINGLE_SELECT | 16 human node types |
| `Bead State` | SINGLE_SELECT | `READY`, `BLOCKED`, `DRAFT`, `DECISION-REQUIRED`, `DONE` |
| `Ruling` | TEXT | `none` or sorted comma list such as `R-01,R-03` |
| `Bead ID` | TEXT | stable bead ID, e.g. `CAP-C-01` |
| `Matrix Version` | TEXT | `2026-11-27.3` |
| `Sync Key` | TEXT | `aep-rg-v2:<bead-id>` |
| `Source Row` | TEXT | matrix row or `none` |

The built-in `Status` field is never renamed, extended, or deleted. If the
project already has a field named `Status`, it is ignored. A custom field with
the required name but the wrong type or missing single-select option fails with
`FIELD_TYPE_MISMATCH` or `FIELD_OPTION_MISSING`; the tool does not delete or
recreate fields.

## Identity and body contract

Each item has three consistent identity carriers:

```text
Sync Key field  = aep-rg-v2:<bead-id>
Bead ID field   = <bead-id>
body marker     = aep-rg-v2:<bead-id>
```

The body contains one bounded machine block and one bounded human block:

```html
<!-- aep-rg-v2:begin
{"schema":"aep-rg-v2/1","key":"...","bead_id":"...","edges":[...],"content_hash":"..."}
aep-rg-v2:end -->

<!-- aep-rg-v2:generated:begin -->
... generated summary ...
<!-- aep-rg-v2:generated:end -->
```

The machine JSON is canonical (sorted keys, UTF-8, no insignificant whitespace).
Its `content_hash` is SHA-256 over the canonical JSON with the hash field
excluded. The body also carries evidence class, eval level, eval check, failure
witness, test-first, source refs, parent, dependencies, blockers, and the full
typed-edge list. The original offline payload body follows the generated blocks.

Edge semantics are consumed dynamically; no edge count or old edge direction is
hardcoded. In addition to the complete `edges` list, the machine block classifies
the graph for readers without re-deriving it:

- `contract_edges` and `acceptance_contracts`: every edge whose target is an
  `acceptance_criterion` node. This distinguishes an implementation step's
  acceptance contract from test execution.
- `execution_edges`: every `depends_on` edge whose target is a `task_step` or
  `test_case`, for any node type. `eval_execution` is the eval-only subset.
- `artifact_dependencies`: `depends_on` edges from an artifact to its producer
  verification and commit steps; artifact bodies also carry `artifact_path` and
  `producer_function`.
- `gate_dependencies`: direct ART/EVAL targets of the gate;
  `gate_all_dependencies` also includes the Step 5 commit targets, and
  `gate_commit_dependencies` exposes those commit targets directly.
  `gate_artifact_eval_dependencies` mirrors `gate_dependencies`.
- `dependency_edges`: every `depends_on` edge with the target node type, so new
  canonical dependencies remain legible without a schema change.

The generated human block renders the same distinctions when non-empty:
`Acceptance contracts`, `Eval execution`, `Artifact dependencies`,
`Artifact path`, `Producer function`, `Gate dependencies`, and
`Gate commit dependencies`. Every typed edge stays in `edges`; classification is
additive metadata, not a replacement for the graph.

Update rules:

- Only the two bounded blocks are replaced. Human text outside them is preserved
  byte-for-byte by `replace_managed`.
- Duplicate, unbalanced, or reversed managed markers fail closed as
  `BODY_AMBIGUOUS`; the tool does not choose one or append a second block.
- A machine block whose content hash no longer matches fails as `BODY_DRIFT` by
  default. `--force-body` is required to overwrite it.
- A missing managed block is inserted; the rest of the body is retained.
- Titles and body markers are never used as the primary identity. `Sync Key`,
  `Bead ID`, and the marker must agree.

## Commands

Run from the tracking directory, with bytecode disabled:

```bash
export PYTHONDONTWRITEBYTECODE=1

# Read-only plan. No report is written unless explicitly requested.
python3 -B sync_github.py plan

# Plan with explicit JSON/Markdown output.
python3 -B sync_github.py plan \
  --report sync-report.json --markdown sync-report.md

# Apply is a dry run unless --apply is present.
python3 -B sync_github.py apply
python3 -B sync_github.py apply --apply

# First-time, explicit project creation.
python3 -B sync_github.py apply --apply --create-project

# Explicitly adopt an exact-title project that lacks the README marker.
python3 -B sync_github.py apply --apply --adopt-existing

# Read-only verification; writes sync-report.json/.md by default.
python3 -B sync_github.py verify

# Inverse plan only.
python3 -B sync_github.py rollback

# Execute the newest journaled run's inverse plan.
python3 -B sync_github.py rollback --apply

# Execute a specific run.
python3 -B sync_github.py rollback --run <run-id> --apply
```

`plan` and `verify` are read-only. `apply` and `rollback` require the literal
`--apply` flag before any mutation. `apply --apply --actual ...` and
`apply --apply --offline` are rejected; offline read models are for plan/verify
only.

Useful options:

```bash
--owner @me
--title "AEP Resource Governor V2"
--repo pratik-saptarshi/autonomous-engineering-platform
--project 7
--include-artifacts
--exclude-node-types killed_candidate
--item-ceiling 499
--adopt-existing
--force-body
--force-unlock
--continue-on-error
--page-size 100
--max-pages 100
--max-items 10000
--report path/to/report.json
--markdown path/to/report.md
--json
--quiet
```

## Live-run output hygiene

Live Project reports and journals contain GitHub URLs and native Project item IDs.
Keep them **outside** this roadmap package so the package hygiene linter continues to
see zero live endpoints. Use an external state directory, for example:

```bash
LIVE_STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/aep-rg-v2-sync"
mkdir -p "$LIVE_STATE_DIR"

python3 -B sync_github.py apply --apply --create-project \
  --state "$LIVE_STATE_DIR/sync-state.json" \
  --report "$LIVE_STATE_DIR/sync-apply.json" \
  --markdown "$LIVE_STATE_DIR/sync-apply.md"
```

Only the deterministic package-validation reports belong inside `tracking/`. Do not
copy raw live Project URLs, native item IDs, or journals into this package.

## Seven-stage canary before full apply

Run a small scratch Project cycle before the 505-item mirror. The exclusion list
leaves only the seven stage nodes; artifacts remain excluded by default.

```bash
LIVE_STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/aep-rg-v2-sync-canary"
mkdir -p "$LIVE_STATE_DIR"
EXCLUDE="ruling,capability,feature,module,subfeature,behavior,function,task,task_step,test_case,eval,acceptance_criterion,gate,killed_candidate"

python3 -B sync_github.py apply --apply --create-project \
  --title "AEP RG V2 Sync Canary" --no-link-repo \
  --exclude-node-types "$EXCLUDE" \
  --state "$LIVE_STATE_DIR/sync-state.json" \
  --report "$LIVE_STATE_DIR/apply.json"

python3 -B sync_github.py verify \
  --project <canary-number> --title "AEP RG V2 Sync Canary" --no-link-repo \
  --exclude-node-types "$EXCLUDE" \
  --state "$LIVE_STATE_DIR/sync-state.json" \
  --report "$LIVE_STATE_DIR/verify.json"

python3 -B sync_github.py rollback --apply \
  --state "$LIVE_STATE_DIR/sync-state.json" \
  --report "$LIVE_STATE_DIR/rollback.json"

# Delete only the temporary canary after rollback verification.
gh project delete <canary-number> --owner "@me"
```

A failed canary blocks the full apply. Never point the canary at an existing project.

## API probes before apply

These are read-only and safe to run first. Replace the placeholder number and
owner with the operator's values.

```bash
gh auth status
gh api rate_limit --jq '.resources.graphql, .resources.core'
gh repo view "$AEP_RG_REPO" --json nameWithOwner,hasIssuesEnabled,viewerPermission
gh project list --owner "@me" --format json --limit 100
gh project view <number> --owner "@me" --format json
gh project field-list <number> --owner "@me" --format json --limit 100
gh project item-list <number> --owner "@me" --format json --limit 1
```

For a machine-shaped read, the tool uses GraphQL directly:

```bash
gh api graphql -f query='query { viewer { login } }'
```

Confirm the built-in `Status` options, the exact project title, the README
marker (`aep-rg-v2:project-marker`), the item count, the repository linkage, and
the account's project item limit. Do not run a mutation against the real project
until a small scratch project or a small `--item-ceiling` dry run has passed.

## Pagination, batching and rate limits

- Every project, field, and item read is cursor-paginated. A read that exceeds
  `--max-pages`, `--max-items`, or fails to advance the cursor fails closed with
  `PAGINATION_CEILING`. No partial read is applied.
- Item pages default to 100. Fields are read in pages of 100. A read records
  `complete`; an incomplete read blocks apply.
- Writes are batched with GraphQL aliases. Draft creation uses up to 10 aliases
  per request; field writes use up to 40 aliases per request; body writes use up
  to 10. A 505-item, 8-field first apply is therefore tens of requests, not
  `505 x 10` subprocess calls.
- The real runner executes `gh api graphql --input -` with a JSON body on stdin.
  It never interpolates untrusted text into a shell command.
- Rate limits are account- and query-cost-dependent. `apply` sends one lightweight
  GraphQL `rateLimit` probe before any mutation and aborts with exit `6` when the
  remaining budget is below the safe floor. Operators should still run
  `gh api rate_limit` during preflight. A rate-limit or authorization response at
  any batch step exits `6` or `3` immediately with a resumable journal; no
  follow-up read or mutation is sent. The tool does not spin or sleep for an
  hour.
- A create is never blindly retried. After a create, the tool re-reads the
  project and matches by `Sync Key`/`Bead ID`, so a lost response does not create
  a duplicate.

## Journal and resume

`sync-state.json` is an atomically written JSON journal. Each `apply` run records:

- run ID, mode, start/finish timestamps, status;
- project identity (ID, number, title, owner);
- desired/included/excluded counts and operation counts;
- every operation with `op_key`, action, target key, native item ID, before and
  after values (or body), before/after content hashes, status, completion, and
  timestamp;
- errors and warnings.

A partial failure leaves `status: "partial"` and the failed operations in the
journal. Resume is ordinary `plan` then `apply --apply`: the plan is recomputed
from the current provider state, completed items are `noop`, and missing items
are created. `--resume <run-id>` reuses a run identifier; it does not skip the
re-read. `--continue-on-error` continues independent batches but still exits `2`
and reports failures.

## Verification

`verify` performs read-only checks and writes timestamped `sync-report.json` and
`sync-report.md` by default:

- source integrity: matrix version, source SHA-256, 521 nodes, and the typed
  edge set read from `beads.json` (no hardcoded edge count);
- project identity: exact title, project number, private visibility when the host
  reports it, and the `aep-rg-v2:project-marker` README marker (or explicit
  `--adopt-existing`);
- field schema: required names/types/options; built-in `Status` untouched;
- coverage: one managed item per included bead, no duplicates; 505/505 or 521/521,
  with an active/archived breakdown when archived items are present (for example
  `505/505 (338 active, 167 archived)`); archived items count toward coverage but
  their field, body and edge parity is asserted only after restore;
- uniqueness: `Sync Key`, `Bead ID`, and marker agree;
- matrix version: every managed item matches the graph version;
- field values: all managed fields equal the desired state;
- body markers: exactly one machine and one generated block, valid hash;
- edge parity: body `edges`, `parent`, `depends_on`, and `blocked_by` match the
  canonical graph;
- blocked parity: `Bead State=BLOCKED` iff `depends_on_ruling` is non-empty, every
  blocked node has its `blocked_by` edges, and rulings are
  `DECISION-REQUIRED`;
- hygiene: no token-like string, private path, endpoint, UUID, or email in a
  generated body;
- exclusions: included, excluded, and per-type counts, including the 499-item
  fallback when requested.

A failed check sets `verdict: "FAIL"` and exits `2`. Warnings, such as an
unavailable project-link probe or an excluded item still present, do not by
themselves fail verification.

## Rollback

Rollback is journal-driven and inverse-order:

- archives only draft items created by the selected journaled run;
- restores field values from the journal's `before` values, or clears a field
  when there was no before value;
- restores updated bodies from the journal's before body;
- never deletes a project, a custom field, or an unrelated item;
- never deletes a repository issue; issue creation is not implemented;
- reports `IRREVERSIBLE` for project/field/link/marker operations and leaves them
  for an operator decision.

`rollback` without `--apply` prints the inverse plan only. A rate-limit or
authorization failure in any rollback phase (archive, field restore, clear, or
body restore) aborts immediately with exit `6` or `3`, persists the partial
journal and `rollback_partial` status, and sends no later-phase mutation. Other
inverse failures leave the run not marked rolled back and are journaled for
another attempt.

A successful rollback persists `rolled_back` and its audit journal into
`state["runs"][run_id]`. A second `rollback --apply` on that run returns
`ALREADY_ROLLED_BACK` without any GraphQL call, without overwriting the audit
journal, and without rewriting `sync-state.json`. Dry-run rollback writes no
state. After rollback, run `verify`; items created by the run should be absent
from the project, while unrelated items remain.

## Offline plan/verify

`plan` and `verify` accept a read model so tests and reviews make no network
calls:

```bash
python3 -B sync_github.py plan --actual actual-state.json --report plan.json
python3 -B sync_github.py verify --actual actual-state.json
```

The file shape is the same as `ActualState.to_dict()`. The example is abbreviated;
include all required field definitions and the items for a passing verification.

```json
{
  "project": {
    "id": "PVT_example",
    "number": 1,
    "title": "AEP Resource Governor V2",
    "owner": "octocat",
    "linked_repos": ["pratik-saptarshi/autonomous-engineering-platform"],
    "sync_marker": true
  },
  "fields": [
    {"id": "PVTF_1", "name": "Stage", "data_type": "SINGLE_SELECT",
     "options": {"S0": "OPT_S0", "GLOBAL": "OPT_GLOBAL"}}
  ],
  "items": [],
  "complete": true,
  "warnings": [],
  "capabilities": {}
}
```

`--offline` without `--actual` fails with `OFFLINE_REQUIRES_ACTUAL`. This is
intentional: the tool does not guess a project state from a cache or a local
mock.

## Exit codes

| Code | Meaning |
| ---: | --- |
| `0` | success, no-op, or verification passed |
| `1` | usage, configuration, or graph validation error |
| `2` | partial apply or verification failure |
| `3` | authorization or scope failure |
| `4` | capability or pagination ceiling failure |
| `5` | conflict, ambiguity, or drift requiring a re-plan |
| `6` | rate limit or budget exhausted |
| `7` | state/journal not writable, or lock held |

## Tests and linters

```bash
export PYTHONDONTWRITEBYTECODE=1
python3 -B -m unittest test_sync_github.py -v
python3 -B lint_beads.py --report validation-report.json --markdown validation-report.md
python3 -B lint_beads.py --self-test
python3 -B ../matrix/lint_roadmap.py --report validation-parent-roadmap-report.json
python3 -B ../matrix/lint_roadmap.py --self-test
```

The unit tests use `FakeRunner`; they never call GitHub. The current regression
suite contains 65 tests and covers deterministic plans, existing-project reuse,
missing-project plans, duplicate identity,
body-drift preservation, built-in `Status` avoidance, pagination ceilings,
batched mutation shape, partial-failure journal/resume, rollback safety,
artifact opt-in, blocked parity, and a no-network plan.

## Known limitations and live unknowns

1. **Draft mode only.** Repository issue mode, native sub-issues, native
   `blockedBy`, labels, assignees, and milestones are not written. The body block
   is authoritative for the full typed graph.
2. **Project creation is explicit.** `--create-project` is required; the tool
   does not create a project as a side effect of `plan` or bare `apply`.
3. **Project linking is best effort.** If the host does not expose linked
   repositories or rejects the link, the sync warns and continues.
4. **README marker writes are best effort.** If `updateProjectV2` cannot set the
   README, or the README cannot be read on an adopted project, the run warns; the
   next run fails closed unless the marker is added manually or
   `--adopt-existing` is supplied.
5. **Field option extension is not automated.** An existing single-select field
   with missing options fails closed. Do not delete or recreate the field
   automatically.
6. **No `bd` execution.** The tool consumes `beads.json`; Beads import remains a
   separate operator action.
7. **Account item limit is a live unknown.** The published limit is 50,000 per
   project, but confirm the account/plan limit with a live probe. The
   `--exclude-node-types killed_candidate` fallback is a safety seam, not an
   assumption that a 500-item ceiling exists.
8. **GraphQL host variance.** The exact schema for linked repositories, the
   project README, and project linking can vary by host and API version. Those
   reads are treated as optional; the core fields/items path is required.
9. **Rate-limit reset is not slept through.** A rate-limit response exits `6`
   with a resumable journal.
10. **Rollback is not a project teardown.** Created projects, fields, and links
    remain. Only draft items created by the journaled run are archived.
11. **No live GitHub API call is made by this package's tests.** A real apply
    still requires the scope probe, a scratch run, and operator approval.
