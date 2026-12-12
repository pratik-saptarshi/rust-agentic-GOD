# Working Paper 07 — Baseline Update 2026-12-11

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 07 — live baseline verification and owner-decision addendum
**Prepared:** 2026-12-11
**Baseline delta:** 2026-11-27 → 2026-12-11
**Status:** `PARTIALLY RULED` (2026-12-12): `RG-R-01` and `RG-R-02` RULED;
`RG-R-03`..`RG-R-06` OPEN; addendum only; no implementation authorized
**Hygiene:** public-safe. `SRC-*` aliases and placeholders only; no raw private
paths, host identifiers, live endpoints, credentials, personal data or generated
secrets. No protected matrix or tracking record is changed by this paper.

---

## 0. Source aliases used here

| Alias | Source |
| --- | --- |
| `SRC-AEP-REPO` | Autonomous-engineering-platform repository, read-only `origin/develop` check |
| `SRC-RUST-AGENTIC-GOD` | `rust-agentic-GOD`, check-only reference repository; pinned commit `3029506a3f80153136f9140117c170a4b410aaf1` |
| `SRC-PROVENANCE` | `SRC-AEP-REPO`, vendored `reference/rust-agentic-god/PROVENANCE.md` |
| `SRC-PLAYBOOK` | Accepted cooperative-pilot governance playbook, version `1.3`; operational baseline section and Change `1.3` |
| `SRC-INSTALLED-TOOLING` | `SRC-RUST-AGENTIC-GOD`, installed-tooling snapshot, supervisor `v3.4.1` row and pin checks |
| `SRC-ROADMAP-03` | `working-papers/03-decision-briefs.md`, original `R-01` and `R-02` briefs |
| `SRC-ADR-0001` | `adrs/ADR-0001-resource-governor-v2-architecture-draft.md`, proposed architecture and alternatives |
| `SRC-CS-VAL-RPT` | Historical extended safety-validation report for `cargo-safe v3.2`; verdict `BLOCKED` |
| `SRC-ENV-MAC` | Point-in-time macOS reference-host probe source; superseded in detail by this live check |

Existing source citations remain unchanged. This paper does not invent or update
entries in `matrix/roadmap-matrix.json`, `matrix/roadmap-matrix.csv`,
`tracking/beads.json`, `matrix/roadmap-matrix.json`, or any other canonical
register.

---

## 1. Baseline delta (2026-11-27 → 2026-12-11)

### 1.1 `SRC-AEP-REPO`: `origin/develop` advancement and vendored reference

| Baseline item | 2026-11-27 baseline | 2026-12-11 live check | Result |
| --- | --- | --- | --- |
| `SRC-AEP-REPO` `origin/develop` HEAD | `f76892cb2c6dc5fea9c65b25cff4ff0ec9cbc946` (`f76892cb`) | `d7ee79f2b696fb1880ecf71e8887e7c3479734ff` (`d7ee79f2`) | Advanced; HEAD read read-only |
| Current HEAD subject at `origin/develop` | Not applicable | `chore(vendor): vendor replay-core at 87f77037 as a reference tree (#275)` | Recorded; no working-tree checkout |
| Vendored check-only reference snapshot | Not in baseline | `reference/rust-agentic-god/` exists at `origin/develop` | Present |
| `SRC-PROVENANCE` pinned source | Not in baseline | Pinned redacted commit `1a36d78d35d1c6b61fc71de7fdb8b6d7d19eca37` (`1a36d78d`) | Recorded from provenance |
| `SRC-PROVENANCE` upstream-parent pin | Not in baseline | `3029506a3f80153136f9140117c170a4b410aaf1` (`3029506`) | Recorded from provenance |
| Vendored payload count | Not in baseline | 56 files in `reference/rust-agentic-god/`; 55 source files from pinned commit plus locally authored provenance; generated caches, local pins, receipts, logs, package outputs, `.git`, `.github/**`, `__pycache__`, `*.pyc`, `.DS_Store`, `sync-state.json`, `sync-report*` are not vendored | Matches `SRC-PROVENANCE`; `git ls-tree -r` count was 56 |
| Vendored source baseline revision | Not in baseline | `SRC-RUST-AGENTIC-GOD` contains pinned commit `3029506a3f80153136f9140117c170a4b410aaf1`; check-only ports are inspectable at that pin | Present |
| Operational status of vendored snapshot | Not in baseline | Reference-only, read-only snapshot; nothing in it executes, is installed, is linked, is built, or is run; it replaces no governance control | `SRC-PROVENANCE`, unchanged |

The vendored snapshot does not silently convert historical `SRC-CS-VAL-RPT`
findings into cleared findings. It supplies reviewable source and policy shapes
for separately gated future work; it does not prove AEP runtime adoption, owner
approval, process containment, leases, crash recovery, Windows Job Objects,
release readiness, or production safety.

### 1.2 Reference-host supervisor: `cargo-safe v3.2 BLOCKED` is superseded operationally by `v3.4.1`

| Operational item | Prior premise | 2026-12-11 live check | Effect on baseline |
| --- | --- | --- | --- |
| Current supervisor | Historical `cargo-safe v3.2` `BLOCKED` validation; V2 unruled | Reference host runs supervisor `v3.4.1`; accepted cooperative pilot under `SRC-PLAYBOOK` version `1.3` | The old `cargo-safe v3.2 BLOCKED` operational premise is superseded; it remains historical evidence about `v3.2`, not a claim that every historical defect remains in `v3.4.1` |
| Live `v3.4.1` digest | `7fe2f680…7536` recorded in `SRC-INSTALLED-TOOLING`; `7fe2f680…` recorded in `SRC-PLAYBOOK` operational baseline | `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536` from read-only checksum inspection of the installed supervisor artifact | Match |
| `SRC-PLAYBOOK` operational baseline | `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536` for supervisor `v3.4.1` | Same value in current playbook; live artifact digest equals it | Match |
| `SRC-INSTALLED-TOOLING` | `7fe2f680…7536`, shown as matching supervisor `v3.4.1` | Same truncated digest in installed-tooling snapshot; full active-pin value checked read-only | Match |
| Dispatcher pin | `SRC-PLAYBOOK` and `SRC-INSTALLED-TOOLING` dispatcher chain expects supervisor `v3.4.1`; pin checked | Dispatcher pinned supervisor digest `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536` | Match |
| Launcher pin | `SRC-PLAYBOOK` launcher checks pinned dispatcher, supervisor, router and watchdog components; supervisor pin checked | Launcher pinned supervisor digest `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536` | Match |
| Other active pins checked | Dispatcher, launcher and router fingerprints in `SRC-PLAYBOOK` operational baseline | Dispatcher digest `8979eab056ae39c584f5410c0cb7fa9ff2671eb83a98b8e0c65b71f68c9bcda2`; launcher digest `e02edeb33e141590232bbe758dc4e129833d65e850beca0b24323ce351de654e`; router digest `a44ad8105b64be62a9a0c91cf81c0aa3731fa6a8931c1180633bf89d8af75f8e`; values match recorded pins | Match; read-only check only |

#### Supervisor SHA-256 reconciliation against `SRC-PLAYBOOK` Change `1.3`

| Digest / claim | Value | Current check |
| --- | --- | --- |
| `SRC-PLAYBOOK` operational table | `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536` | Equals current live artifact digest |
| `SRC-PLAYBOOK` Change `1.3`, supervisor-row statement | `SRC-PLAYBOOK` says the supervisor row is unchanged, points to `7fe2f680…`, and notes a separate open pin discrepancy; Change `1.3` records `45c013242efc15578fdc717f92c37b62916a2980dae18c098fffa1a268b3b2d9` as the then-live file hash | The currently live file hash is no longer `45c01324…`; it is `7fe2f680…`; the currently pinned value is `7fe2f680…` |
| `SRC-INSTALLED-TOOLING` | `7fe2f680…7536`, match | Equals current live artifact digest |
| `SRC-INSTALLED-TOOLING`, `SRC-PLAYBOOK` and active launcher/dispatcher pins | `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536` | Active pin value and live artifact value both read; both match |
| `45c013242efc15578fdc717f92c37b62916a2980dae18c098fffa1a268b3b2d9` | Value recorded by Change `1.3` as then-live | Not the current live digest; not the active pin; current checks found this digest on a backup artifact, not the active supervisor; no backup promotion or pin rewrite |
| Discrepancy verdict | Change `1.3` records a separate open pin discrepancy as of its own baseline | **Resolved in the current live check** for the active supervisor: `7fe2f680…`, current live digest, `SRC-PLAYBOOK`, `SRC-INSTALLED-TOOLING`, dispatcher pin and launcher pin reconcile. Historical Change `1.3` wording remains historical; this paper does not edit it. No `45c01324…` active pin remains observed; no pin hygiene gap was newly introduced by this paper. |

**Pin hygiene:** no pin, playbook, launcher, dispatcher, supervisor, registry,
protected verification artifact, or `SRC-PLAYBOOK` Change `1.3` text is changed
by this paper. The live check is evidence for owner review, not permission to
re-pin or promote any backup.

### 1.3 Check-only Rust + Python reference ports, vendored read-only into `SRC-AEP-REPO`

At pinned commit `3029506a3f80153136f9140117c170a4b410aaf1`, `SRC-RUST-AGENTIC-GOD`
provides check-only reference material, not deployed software:

- **Python reference port:** `god_governance/` is a check-only Python reference
  port for configuration, admission, dispatch policy, routing and related policy
  surface. It must never exec a command, write to the host, or accept a command
  to run. It does not replace installed authority.
- **Rust reference port:** `src/` is a dependency-free check-only Rust reference
  port for configuration, admission, dispatch policy, routing, JSON and SHA-256,
  informed by the same policy surface. It never execs a command, writes receipts,
  creates leases, starts an agent, sits on any production path, or replaces the
  installed launcher, dispatcher, supervisor, router, watchdog or cache.
- **Hand-rolled JSON/SHA-256:** `src/json.rs` is a hand-rolled small JSON reader;
  `src/sha256.rs` is a hand-rolled SHA-256 implementation; both are check-only
  reference components, not claims of production cryptographic readiness.
- **No MSRV:** `Cargo.toml` declares no `rust-version`, no MSRV, no
  `rust-toolchain`, no `rust-toolchain.toml`, and no verified minimum Rust
  version. `SRC-PROVENANCE` likewise records no MSRV or `rust-toolchain`.
- **Dependency boundary:** pinned `Cargo.toml` declares no third-party
  dependencies; this does not prove correctness, security, portability,
  performance, or production readiness.
- **Vendoring boundary:** `SRC-AEP-REPO` vendors the snapshot read-only at
  `reference/rust-agentic-god/`; `SRC-PROVENANCE` excludes `.github/**`,
  local real-pin configuration, real pins, generated sync state, caches, logs,
  receipts, build outputs, package outputs and secrets. `.github` is not part of
  the vendored payload.
- **What transfers:** reviewable policy shapes, check-only component designs,
  hand-rolled check-only implementations, target-key derivation,
  dispatcher-policy checks, workspace-category routing, admission checks,
  router/admission/dispatch comparison, and provenance for separately gated
  future work. Nothing transfers as automatic authorization.

### 1.4 Cross-board ruling-prefix convention

The cross-board ruling-prefix convention for this baseline is:

```text
RG-R-01..RG-R-06   Resource Governor board rulings
RW-R-01..RW-R-08   Separate other-board rulings; never merge into RG-R-* IDs
```

Rules:

1. Use `RG-R-01..RG-R-06`, not `RW-R-01..RW-R-08`, for cross-board references
   to this Resource Governor package's six owner rulings.
2. `RW-R-01..RW-R-08` denotes a separate board/ruling stream; it must not be
   renamed, copied, inferred, or treated as satisfied by `RG-R-*`.
3. The currently machine-checked package register still uses legacy local IDs
   `R-01..R-06`. This paper maps `RG-R-01`→`R-01`, `RG-R-02`→`R-02`,
   `RG-R-03`→`R-03`, `RG-R-04`→`R-04`, `RG-R-05`→`R-05`, `RG-R-06`→`R-06`
   for references in this addendum only. It does not renumber
   `matrix/roadmap-matrix.json`, `matrix/roadmap-matrix.csv`, `SRC-ROADMAP-03`,
   `SRC-ADR-0001`, or `tracking/beads.json`.
4. The updated briefs below are `RG-R-01` and `RG-R-02`, corresponding to
   legacy local `R-01` and `R-02`. They are not `RW-R-01` or `RW-R-02`.

---

## 2. Updated Owner Decision Briefs — `RG-R-01` and `RG-R-02`

**Ruling status:** `RG-R-01` and `RG-R-02` RULED (2026-12-12, §4);
`RG-R-03`..`RG-R-06` `OPEN`. **Code status:** no implementation authorized.
**Recommendation status:** recommendations below, if any, are recommendations
**for owner ruling**, not owner approval, not a ruling, and not permission to
edit code. No original option is silently rescinded except where this addendum
says a recommendation is updated for owner consideration; only an explicit owner
ruling can supersede a source recommendation. No source brief is rewritten.

### `RG-R-01` — Control-plane language and CLI integration: Option A hybrid vs updated Option D Rust

**Legacy local ID:** `R-01`
**Title:** Control-plane language, CLI surface and reuse of AEP runtime primitives
**Status:** `OPEN — BLOCKING`
**Blocks in `SRC-ROADMAP-03`:** `S1`, `S2`, `S3`, `S4`, `S5`
**Evidence:** `SRC-ROADMAP-03` §1; `SRC-ADR-0001`; `SRC-AEP-REPO`; `SRC-RUST-AGENTIC-GOD`; `SRC-PROVENANCE`; `SRC-INSTALLED-TOOLING`
**Scope of this update:** compare **Option A** against **updated Option D**.
Original Option B and Option C are not erased from `SRC-ROADMAP-03`; this
addendum does not silently exclude an owner choice that already exists, but the
requested decision focus here is A vs D.

#### Current source position

`SRC-ROADMAP-03` recommends **Option A — hybrid** as a recommendation, not an
owner ruling. Original Option D was **deferred Rust rewrite** after a measured
profile, with no measured need in the original baseline. The new vendored,
check-only Rust reference port is fresh evidence **for evaluation**; it is not a
measured production profile, a process-supervision component, a lease component,
or evidence that Rust is now required. `SRC-ADR-0001` keeps Rust rewrite as
`R-01` Option D, not a decision, while noting check-only reference material is
not production adoption.

#### Option A — Hybrid Go enforcement + Python evidence

**Shape:** Go owns enforcement, admission, leases, supervision, the resource CLI
and safety decisions. Reuse `internal/platform/{process,lock,memory}`; add
resource-specific policy only after ruling; do not reimplement working process,
lock, or memory primitives. Process containment uses existing POSIX
process-group/descendant cleanup and, on Windows, existing Job Object support in
the platform layer, subject to verification. Python provides evidence,
orchestration, advisor and benchmark output; Python is not on the admission path.

**Python evidence boundary:** Python may request a reservation and receive a
decision; it may not compute allow or deny. If Python evidence is absent, Go
still enforces policy; advisor output is `advisor: unavailable`, never `allow`.
Stable JSON contracts and boundary tests are required.

**Pros:**

- Reuses tested Go process, lock and memory primitives instead of rewriting them.
- Keeps safety-critical admission deterministic and independent of Python,
  NeuroStrata, LLM availability, network availability and benchmark tooling.
- Uses Python where exploratory evidence and reporting are cheaper and safer.
- Preserves existing `cmd/aep` verbs and deployment shape; supports Linux and
  Windows containment paths already represented in `SRC-AEP-REPO`, subject to
  validation.
- Smallest credible route from current working substrate to V2 without a second
  rewrite risk.

**Cons:**

- Two languages and two test styles; stable cross-language contracts required.
- Logic can drift into Python unless boundary tests fail closed.
- Reuse claims must be verified; existing primitives do not automatically prove
  resource-governor lease, reservation, crash-recovery, policy, or CLI
  semantics.

#### Option D — Rust control plane informed by vendored check-only Rust reference port

**Shape:** implement the control plane in Rust, using `SRC-RUST-AGENTIC-GOD`
only as reviewable check-only reference material, especially configuration,
admission, dispatch policy, routing, target-key derivation, dispatcher-policy
checks, workspace-category routing, hand-rolled check-only JSON/SHA-256
components and provenance. Python evidence may remain separate but cannot
compute safety decisions unless an explicit owner-approved boundary says
otherwise.

**Check-only boundary — explicitly not already supplied:** the vendored Rust
port is **check-only**; it has **zero process supervision**, **zero leases**, and
**zero Windows Job Objects**. It does not start an agent, exec a command, create
or enforce reservations/leases, supervise a process tree, terminate processes,
reconcile crash state, write receipts, provide a production lock/memory backend,
or replace Go platform primitives. It includes **hand-rolled JSON/SHA-256**;
those components are not automatically production-grade, externally audited, or
feature-complete. It declares **no MSRV** and no verified minimum Rust version;
no `rust-toolchain` pin is present. No third-party dependency at the pinned
commit does not eliminate the need for a verified toolchain policy.

**Missing work if Option D is ruled:** implement or reuse process supervision
and termination; preserve POSIX process-group behavior; implement or reuse
Windows Job Objects with correct close-on-kill and suspended-start behavior;
implement atomic leases/reservations; implement crash recovery and reconciliation;
implement platform lock/memory/process equivalents or reuse tested existing
ones; verify JSON/SHA-256 correctness and input bounds; define CLI contracts;
establish MSRV/toolchain pinning; test Linux, macOS, Windows, failure,
concurrency, signal, path, volume, timezone, and security cases; complete a
security and operational review. Rust memory safety alone is not containment.

**Pros:**

- Single-language safety/control-plane potential; possible single deployable
  artifact; memory-safe implementation potential.
- Check-only reference port can reduce uncertainty about policy-shape porting
  and hand-rolled check-only component design.
- No external third-party Rust dependency at pinned commit can simplify initial
  offline verification **if** required functionality is already present.
- Could reuse AEP's tested platform layer rather than discard it; Option D need
  not mean replacing Go primitives if an owner chooses a Rust shell around
  proven components, but no such hybrid is silently selected here.

**Cons:**

- Reference port supplies only check-only policy-shape and check-only component
  evidence, not the hardest operational requirements.
- Higher rewrite and verification scope than Option A; risk of reimplementing
  process supervision, leases, Windows Job Objects, JSON/SHA-256, locks, memory,
  and platform adapters incorrectly.
- No measured production need in original baseline; vendored read-only snapshot
  does not supply one.
- No MSRV and hand-rolled JSON/SHA-256 increase toolchain and correctness
  verification burden.
- Cost is higher than Option A absent evidence that reuse blocks required V2
  invariants.

#### Recommendation status for `RG-R-01`

- **Current source recommendation:** Option A in `SRC-ROADMAP-03`; not an owner
  ruling.
- **This addendum's effect:** updates what Option D would rest on and explicitly
  records what it does not provide. It does **not** select Option A or D, does
  not reverse Option A, does not promote the check-only port, and does not rule
  out original Option B/C.
- **Recommendation for owner consideration:** retain Option A as the lower-risk
  starting recommendation unless the owner determines, from evidence, that
  updated Option D solves a measured need Option A cannot meet. This sentence is
  a recommendation, not a self-ruling.

#### Cheapest empirical test if owner wants evidence

Only after owner authorization for evidence-gathering, use disposable fixtures
and no production changes. Symmetric spike: implement no more than a shared
policy/admission slice. Option A checks reuse of at least two
`internal/platform` packages, median startup, test setup, stable JSON contract,
fail-closed advisor absence, and compatibility with existing verification.
Option D checks policy equivalence against check-only vectors, JSON/SHA-256
equivalence, toolchain/MSRV feasibility, no-exec/no-write boundary, and explicit
accounting of missing process supervision, leases, Windows Job Objects, locks,
memory, CLI, crash recovery and platform verification. Compare under identical
conditions; do not infer production readiness from check-only unit tests. No
spike is merged and no code is authorized by this paper.

#### Exact owner decision question

> **Do you rule `RG-R-01` in favor of Option A — Hybrid Go enforcement reusing
> `internal/platform/{process,lock,memory}` plus Python evidence, or updated
> Option D — Rust informed by the vendored check-only Rust reference port
> (explicitly noting no process supervision, no leases, no Windows Job Objects,
> hand-rolled JSON/SHA-256 and no MSRV), or defer pending the cheapest empirical
> test? If A vs D is not the full scope, which original source option in
> `SRC-ROADMAP-03` governs?**

---

### `RG-R-02` — `cargo-safe v3.2` historical evidence vs `v3.4.1` baseline

**Legacy local ID:** `R-02`
**Title:** Freeze `cargo-safe v3.2` historical evidence-only; anchor V2 on supervisor `v3.4.1` after pin hygiene
**Status:** `OPEN — BLOCKING`
**Blocks in `SRC-ROADMAP-03`:** `S2`, `S3`
**Evidence:** `SRC-CS-VAL-RPT`; `SRC-ROADMAP-03` §2; `SRC-ADR-0001`; `SRC-PLAYBOOK`; `SRC-INSTALLED-TOOLING`; §1.2 above
**Update trigger:** supervisor `v3.4.1` is deployed on the reference host;
accepted cooperative pilot under `SRC-PLAYBOOK` version `1.3`; `v3.2.1`
remediation is likely moot; current pin reconciliation shows `7fe2f680…` on the
live artifact, playbook, installed-tooling snapshot, dispatcher pin and launcher
pin.

#### Current source position

`SRC-ROADMAP-03` preserves historical `cargo-safe v3.2.1` remediation versus
freezing `v3.2`; its current recommendation is original Option B, a time-boxed
`v3.2.1` remediation with fallback to Option A. That source recommendation is
not an owner ruling. `SRC-CS-VAL-RPT` documents `cargo-safe v3.2` as `BLOCKED`
with historical defects; it does not describe current `v3.4.1` as failing those
same checks. `SRC-ADR-0001` still says whether `v3.2` is remediated is `R-02`
until an owner ruling lands. This paper does not rewrite that history.

#### Option A — Freeze `v3.2` historical evidence-only; anchor V2 on `v3.4.1` after confirming pin hygiene *(updated recommendation for owner ruling)*

**Recommended if owner accepts updated baseline:** declare `cargo-safe v3.2` a
historical, documented failure/evidence artifact, retain its findings and killed
candidates, and stop treating `v3.2.1` remediation as the default prerequisite
for V2. Anchor V2's reference baseline on **supervisor `v3.4.1`**, currently
deployed on the reference host, as an accepted cooperative-pilot baseline—not a
claim of full production enforcement—after confirming pin hygiene.

**Pin-hygiene gate before any baseline lock:**

1. Live installed-supervisor SHA-256 equals
   `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536`.
2. `SRC-PLAYBOOK` operational table pins
   `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536`.
3. `SRC-INSTALLED-TOOLING` records matching `7fe2f680…7536`.
4. Dispatcher pinned supervisor digest equals
   `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536`.
5. Launcher pinned supervisor digest equals
   `7fe2f680ea6d964974849a12df1963d9400d23c6ea30dacf1d92a2c9ce587536`.
6. Launcher dispatcher digest, dispatcher itself, router digest, watchdog
   digest, service-runner digest, and other recorded active pins match
   `SRC-PLAYBOOK` operational baseline; no backup is promoted.
7. `SRC-PLAYBOOK` Change `1.3`, historical `45c01324…` wording, source docs,
   backups, pins, launcher, dispatcher, supervisor, and verification artifacts
   remain unmodified by this check. The current observed reconciliation is
   `7fe2f680…`, not `45c01324…`, for active live artifact and active pins.
8. No claim is made that historical `v3.2` defects were fixed in `v3.2.1`, no
   claim is made that `v3.4.1` passed a newly rerun `v3.2` 61-test suite, and
   no claim is made that `v3.4.1` satisfies V2's not-yet-ruled requirements.

**Pros:** stops spending scope on likely moot legacy remediation; uses currently
deployed governed supervisor; keeps old evidence honest; reduces forking,
parallel baselines, confusion between `v3.2`, `v3.2.1`, and `v3.4.1`; moves
owner attention to V2 requirements after pin hygiene.

**Cons:** historical `v3.2` defects remain in historical `v3.2`; legacy users
of `v3.2`, if any, are not repaired by anchoring V2 on `v3.4.1`; operational
relevance of `v3.4.1` still needs owner acceptance for this V2 baseline;
currently accepted cooperative-pilot scope is not full enforcement; no new test
run against `v3.4.1` under V2 acceptance criteria is claimed.

#### Option B — Original time-boxed `v3.2.1` remediation

Patch only historical `v3.2` defects in a `v3.2.1` candidate, rerun the
historical checks, and promote only on required gates. This remains an original
source option, but is **likely moot** for current V2 baseline because `v3.4.1`
is already deployed. It would be chosen only if owner independently wants
legacy `v3.2` remediation or does not accept `v3.4.1` as the anchor.

#### Option C — Replace reference supervisor with a new minimal supervisor

Retire or bypass currently pinned `v3.4.1` in favor of a new supervisor. Not
recommended under updated Option A; would need separate owner scope, evidence,
security review, rollback, pin hygiene and verification. No basis in this
baseline update alone.

#### Recommendation status for `RG-R-02`

- **Updated recommendation for owner ruling:** choose updated **Option A**:
  freeze `v3.2` as historical evidence-only, anchor V2 on `v3.4.1`, after
  confirming pin hygiene.
- **Original source recommendation:** `SRC-ROADMAP-03` currently recommends
  original Option B; this paper records an updated recommendation for owner
  consideration and does **not** rule that original Option B is invalid in all
  possible scopes.
- **No self-ruling:** this paper does not mark `RG-R-02` decided, does not edit
  `SRC-ROADMAP-03`, does not change any pin, does not remediate `v3.2`, does
  not run `v3.2.1`, does not re-pin `v3.4.1`, and does not authorize code.

#### Cheapest empirical test to decide

Perform read-only pin reconciliation: live digest, playbook table, Change `1.3`
history, installed-tooling snapshot, dispatcher pin, launcher pin, router pin,
watchdog pin, service-runner pin, backup separation, active artifact separation,
and no protected-pin edit. Require exact match on active `7fe2f680…`; explain
historical `45c01324…` rather than silently rewriting it. If owner needs more
than current pin hygiene, require a separately scoped `v3.4.1` verification run
against explicitly chosen V2 acceptance criteria; do not substitute historical
`v3.2` results.

#### Exact owner decision question

> **Do you rule `RG-R-02` with updated Option A: freeze `cargo-safe v3.2` as
> historical evidence-only and anchor V2 on supervisor `v3.4.1`, after pin
> hygiene is confirmed? Or choose original Option B (`v3.2.1` remediation),
> Option C (new minimal supervisor), or defer? Acceptance of updated Option A
> must not be inferred from current `v3.4.1` deployment or this addendum's
> read-only checks.**

---

## 3. No-code / no-ruling boundary

This paper records baseline facts and owner-decision briefs only, and §4
records owner rulings without making them. Independent of those rulings, it
makes no architecture selection, no language selection, no `v3.2.1` remediation, no
`v3.4.1` re-pin, no `v3.4.1` promotion, no process-supervision claim, no lease
claim, no Windows Job Objects claim, no MSRV claim, no production-readiness
claim, no roadmap renumbering, no tracking rewrite, no matrix rewrite, no
implementation, no test weakening, no push, and no pull request. Recording the
owner rulings in §4 is a decision record, not implementation authorization:
`RG-R-01` and `RG-R-02` are ruled, but no code, matrix register, tracking record,
pin, or roadmap file is changed or authorized merely by that record.
`RG-R-03`..`RG-R-06` remain open for owner ruling before code.

---

## 4. Owner Rulings Recorded (2026-12-12)

**Recording status:** the owner ruled `RG-R-01` and `RG-R-02` on 2026-12-12;
`RG-R-03`..`RG-R-06` remain open. **Code status:** no implementation authorized
by this record. §2 remains the pre-ruling brief; only this owner ruling record
supersedes its recommendation status, and it rewrites no source brief.

### 4.1 `RG-R-01` (legacy `R-01`) — RULED: Option A

**Ruling:** Option A, hybrid. Go owns enforcement and reuses
`internal/platform/{process,lock,memory}`; Python supplies evidence only.
Python is not on the admission path. When Python is absent, Go still enforces
policy and advisor output is `advisor: unavailable`, never `allow`.
`S1` remains gated on the `S0` exit gate `G-01` and a future versioned matrix
amendment; the ruling does not itself start `S1`, change
`matrix/roadmap-matrix.json`, or authorize code.

### 4.2 `RG-R-02` (legacy `R-02`) — RULED: Updated Option A

**Ruling:** Updated Option A. Freeze `cargo-safe v3.2` as historical
evidence-only. Anchor the V2 baseline on the deployed, pin-reconciled
supervisor `v3.4.1` matching `7fe2f680…`. The ruling does not re-pin, promote,
or modify any artifact; it records which baseline the owner selected.

### 4.3 Still open

`RG-R-03`, `RG-R-04`, `RG-R-05` and `RG-R-06` remain `OPEN` for owner ruling.

### 4.4 What these rulings do not authorize

No code, matrix register, tracking record, pin, ADR decision beyond the
recorded rows, or roadmap file is changed, and none is authorized merely by
this record. See §3.
