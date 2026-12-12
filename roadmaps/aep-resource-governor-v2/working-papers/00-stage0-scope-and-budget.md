# Working Paper 00 — Stage 0: Scope and Budget

**Run:** AEP Resource Governor V2 roadmapping
**Paper:** 00 of 06 (Stage 0)
**Prepared:** 2026-11-27
**Status:** ACCEPTED FOR RUN — Stage C judge adjudication applied
**Normative skill:** `SRC-AEP-SKILLS` → `skills/product-roadmapping/SKILL.md`
**Hygiene:** public-safe. This paper contains **no** raw private paths and **no** host identifiers. Every source is cited by `SRC-*` alias only.

---

## 1. What this run must produce

A gated, execution-grade roadmap for **AEP Resource Governor V2**: a deterministic resource-governance control plane that extends the V1 safety foundation with execution intelligence (optimization advisor, execution fabric, cache fabric, benchmark lab).

The run's product is a **traceability matrix** plus its human-readable renderings:

| Artefact | Owner | This paper's relationship |
| --- | --- | --- |
| Working Papers 00–03 and ADR-0001 | Stage A1 | Produced first, re-cut in Stage C |
| Capability map, matrix, roadmap, stages, gates | Stage A2 | Consumes these papers |
| Working Papers 04–05 | Stage C | Re-cuts, panel report and adjudication |
| Final gate rulings | Human owner | Panel recommends only |

**Decision requested from the owner:** approve the single unblocked `S0` slice, and rule `R-01`..`R-06` before any later stage.

---

## 2. Execution mode — Round-gated (Law 3 compliant)

**Mode:** `ROUND-GATED` with owner checkpoints.

**Why not one-shot:** six load-bearing rulings are open (`R-01`..`R-06`), and every one appears in `depends_on_ruling` on at least one stage or row. Under `product-roadmapping` Law 3 and Stage 0, **one-shot mode is forbidden while any load-bearing ruling is open**. A one-shot run would deliver the briefs and the roadmap built around their absence in the same package — exactly the failure the law prohibits.

**Explicit compliance statement:**

> This run is **NOT** one-shot. It is round-gated. `R-01` (control-plane language and CLI), `R-02` (cargo-safe v3.2.1 versus freeze), `R-03` (Linux cgroup delegation), `R-04` (destructive reclamation), `R-05` (concurrency and shared cache), and `R-06` (remote and P2 pilots) are all `OPEN — BLOCKING` at run start. Only `S0` is `UNBLOCKED`. `S1` is blocked on `R-01` at module depth; `S2`–`S6` are blocked at feature depth. No blocked stage carries acceptance criteria or a gate. Law 3 is satisfied structurally (the `depends_on_ruling` field), not by token greps.

**Adversarial requirement:** before handoff the roadmap passes `planning-wringer` — Phase 2 personas **Feasibility Analyst**, **Risk Assessor**, **Devil's Advocate** — followed by **Phase 4 Independent Reviewer** (fresh agent, no prior context). No role grades its own output. The Stage C report is `working-papers/05-wringer-panel-report.md`.

---

## 3. Panel composition — roles × rounds

Lean-but-adversarial panel. The source plan is decided; the open rulings are the risk, so the panel keeps the three adversarial seats and the independent reviewer rather than growing the authoring seats.

| Role | Seat type | Owns | Rounds active |
| --- | --- | --- | --- |
| Capability Mapper | Authoring | Stage 2 capability map; status (`VERIFIED`/`UNVERIFIED`/`DEFINED`) | R1 |
| Feature Developer | Authoring | Stage 4 feature specs and discovery; considered-and-killed list | R2 |
| Use-Case and Acceptance Analyst | Authoring (one role, deliberately) | Stage 5 use cases, acceptance criteria, failure witnesses and eval levels | R2 |
| Decomposer | Authoring | Stage 6 function/task map — **next stage only** | R3 |
| Synthesizer and judge | Authoring plus judge | Stage 3 briefs, Stage 7 assembly, disagreement log, `J-01`..`J-05` | R1–R4 |
| Feasibility Analyst | Adversarial (outside panel) | Backward-reason from outcome; FEASIBLE, FEASIBLE-WITH-CHANGES or INFEASIBLE | R4 |
| Risk Assessor | Adversarial (outside panel) | Failure modes ranked likelihood × impact; linter holes | R4 |
| Devil's Advocate | Adversarial (outside panel) | Try to kill the roadmap: invented models, undecided values encoded as decided, fixture-only evidence | R4 |
| Independent Reviewer | Fresh agent | Stage 8 semantic half; re-opens cited evidence; checks every criterion is mechanically checkable | R4 |

**Separation of duties:** the Synthesizer assembles the roadmap but does **not** rule its gates. Gate rulings belong to the human owner. The Independent Reviewer did not author any row it reviews.

---

## 4. Round plan and owner checkpoints

| Round | Work | Exit check | Owner checkpoint |
| --- | --- | --- | --- |
| **R0 — Baseline** | Stage 0 (this paper), Stage 1 (aliases, probes, hygiene) | Budget, mode and retry cap written; every source aliased and resolvable; probes recorded | **CP-0**: confirm scope, budget, alias table, hygiene rule |
| **R1 — Capability and briefs** | Stage 2 capability map; Stage 3 decision briefs for `R-01`..`R-06` | 100% of capability rows semantically re-verified by a non-author; every `depends_on_ruling` has a brief | **CP-1**: owner receives briefs **now**, not bundled with the finished roadmap |
| **R2 — Features and criteria** | Stage 4 features and discovery; Stage 5 use cases and criteria, **skipping blocked stages** | Traceability lint on existing rows; every criterion has a failure witness and eval level; blocked stages have none | — (panel-internal) |
| **R3 — Assembly** | Stage 6 depth-graded mapping; Stage 7 stages and gate register | Only `S0` has a gate with named evidence; blocked stages name their ruling | **CP-2**: owner reviews assembled draft plus disagreement log |
| **R4 — Wringer** | Stage 8 structural lints, semantic sample, `planning-wringer`, Phase 4 Independent Reviewer | Lint output attached; semantic sample documented with rate; every P1 folded in or overruled in writing with a ground-truth citation | **CP-3**: final handoff; owner rules gates |

**Checkpoint rule:** the owner may stop, re-scope or re-run any round at a checkpoint. No round starts before the prior checkpoint is acknowledged, except R2 → R3, which may proceed if the Stage 5 exit check is clean and no new ruling opens.

---

## 5. Budget

### 5.1 Agent-session and token budget

| Round | Sessions | Estimated input+output tokens | Wall-clock ceiling |
| --- | --- | --- | --- |
| R0 | 1 (Synthesizer) | 80k | 1.0 h |
| R1 | 2 (Capability Mapper, Synthesizer) | 260k | 2.0 h |
| R2 | 2 (Feature Developer, Criteria Analyst) | 280k | 2.5 h |
| R3 | 2 (Decomposer, Synthesizer) | 240k | 2.0 h |
| R4 | 4 (Feasibility, Risk, Devil's Advocate, Independent Reviewer) plus 1 revision pass | 300k | 2.5 h |
| **Total** | **12 sessions** | **≈1.16M tokens** | **≤10 h elapsed** |

These are **ceilings**, not entitlements. A session that reaches 80% of its round ceiling stops and reports rather than continuing.

### 5.2 Retry cap

**Retry cap = 2 per round.** A round whose exit check fails twice **escalates to the owner** with the failing evidence; it does not loop a third time. The escalation names: the check that failed, the two attempts, the observed output, and the smallest question the owner must answer to unblock.

### 5.3 Cost discipline

- Cheapest mechanism first: reuse `SRC-AEP-SKILLS` procedures and existing `SRC-AEP-REPO` artefacts before commissioning new analysis.
- No new benchmarks during roadmapping. The authoritative validation run (`SRC-CS-VAL-RPT`) is the evidence; the proposal's preliminary numbers are treated as claims.
- No dependency installation, no container pulls, no host reconfiguration as part of this run.

---

## 6. Hygiene rule (binding on every artefact)

**Rule H-1 — alias-only citation.** All artefacts cite sources by `SRC-*` alias. Raw filenames are permitted only where the filename itself carries no private path (e.g. `cmd/aep/main.go:30-50`), and only as a path *inside* the aliased repository.

**Rule H-2 — host-identifier ban.** No artefact may contain an absolute home path, a volume path, a Homebrew prefix, a machine host name, an APFS UUID, a live PID or a personal address. Working Paper 01 is redacted with placeholders, not exempt. The linter scans **100% of files** in this package, with zero exclusions.

**Rule H-3 — banned-token lint.** Before any artefact leaves the package:

```bash
python3 matrix/lint_roadmap.py --report matrix/lint-report.json
```

Expected result: `roadmap lint: PASS`, zero banned-token hits. A single match is a hygiene defect, not a style issue.

**Rule H-4 — no private source names in citations.** A citation must not leak what the alias protects. Cite `SRC-CS-VAL-RPT §Gate Evaluation`, never a bundle path.

---

## 7. Stage 0 exit check

| Requirement | Evidence | Status |
| --- | --- | --- |
| Budget written | §5.1 table | PASS |
| Mode written and legal under Law 3 | §2, with `R-01`..`R-06` open and only `S0` unblocked | PASS |
| Retry cap written | §5.2 (=2) | PASS |
| Panel priced | §3 roles × rounds, §5.1 sessions | PASS |
| Adversarial seats named | Feasibility, Risk, Devil's Advocate | PASS |
| Independent reviewer named | Phase 4, fresh agent | PASS |
| Hygiene rule fixed | §6, H-1..H-4 | PASS |
| Sources aliased | Working Paper 01 | PASS |

---

## 8. Non-goals and mutation invariants for this run

This run is **documentation-only**. It does not:

- modify the AEP repository or any `aep-*` worktree;
- run `git pull`, `git checkout` or `git clean` in the AEP repository;
- modify NeuroStrata state, `cargo-safe-*` trees or live cache daemons;
- install tools, start containers or change OS settings;
- delete or reclaim any storage.

AEP `origin/develop` is read strictly through `git show` and `git ls-tree`. The live sccache daemon observed during probing is left running and untouched. The macOS host is the **experimental reference platform**; the Linux target remains `UNVERIFIED` until probed on a Linux VM (Working Paper 01 §3.1).

**Stage C guarantee:** the package rewrite edits only files under
`aep-resource-governor-roadmap/`. The AEP repository, every `aep-*` worktree,
NeuroStrata, `cargo-safe-v3.2`, `cargo-safe-validation`, the installed
`cargo-safe` binaries and the live sccache process are unchanged.
