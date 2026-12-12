# Rollback — Tracking Package Only

## Scope

Rollback is **deletion of this tracking directory only**. The package is additive:
it reads the roadmap matrix and writes files inside its own directory. It does not
modify the matrix, roadmap, implementation plan, ADR, working papers, AEP sources,
supervisors, build artifacts, caches, sccache state or authentication.

No source rollback, runtime rollback, database rollback, lease rollback or cache
rollback is required.

## Procedure

From the roadmap package root:

```bash
rm -rf tracking
```

This removes every generated bead, test-matrix, GitHub payload, Beads import plan,
validation report and document in this directory. Nothing outside the directory is
touched.

## What must not be done

- Do not delete or edit `matrix/roadmap-matrix.json`.
- Do not delete or edit `roadmap/*` or `working-papers/*`.
- Do not reset, clean or remove any AEP worktree.
- Do not stop or reconfigure a cache daemon.
- Do not remove a supervisor, lease, reservation or artifact outside this directory.
- Do not run a destructive storage command.

## Recovery

Regenerate from the untouched matrix:

```bash
cd tracking
python3 -B build_beads.py
python3 -B lint_beads.py --report validation-report.json --markdown validation-report.md
python3 -B -m unittest test_beads.py -v
```

If the directory itself was deleted, recreate it from version control or from the
generator and documentation source, then rerun the commands. The matrix remains the
authoritative source; no bead state is authoritative on its own.

## Verification after rollback

After deletion, the roadmap package must still pass its own linter:

```bash
python3 -B matrix/lint_roadmap.py --report matrix/lint-report.json
```

Expected: `roadmap lint: PASS`, 34/34 checks, zero banned-token hits. The tracking
directory is not a dependency of the matrix, the roadmap, the plan or AEP.

While the tracking directory exists, `validate.sh` writes its parent lint report to
`validation-parent-roadmap-report.json` inside tracking and never writes the parent
matrix report.
