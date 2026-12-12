#!/usr/bin/env python3
"""Structural, lifecycle and hygiene linter for the AEP Resource Governor V2 roadmap.

The linter re-declares the 143 canonical source identifiers, the exact depth
counts and the ruling lifecycle independently of ``roadmap-matrix.json``.  It
also scans every file in the package for host identifiers, enforces gate
provenance, compares the CSV rendering field by field, and cross-checks the
canonical ruling block in Working Paper 03.

``--self-test`` applies deliberate in-memory mutations and fails unless every
mutation is rejected.  The linter never writes during self-test.

Usage:
    python3 matrix/lint_roadmap.py --report matrix/lint-report.json
    python3 matrix/lint_roadmap.py --self-test
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MATRIX_DIR = ROOT / "matrix"
STAGE_IDS = [f"S{i}" for i in range(7)]
STAGE_RANK = {sid: index for index, sid in enumerate(STAGE_IDS)}
CAP_STATUSES = {"VERIFIED", "DEFINED", "UNVERIFIED"}
EVAL_LEVELS = {"L0", "L1", "L2", "L3"}
STAGE_STATUSES = {"UNBLOCKED", "BLOCKED-ON-RULING"}

GROUP_SPEC = [
    ("rulings", "ruling", "R-"),
    ("stages", "stage", "S"),
    ("capabilities", "capability", "C-"),
    ("features", "feature", "F-"),
    ("modules", "module", "MOD-"),
    ("use_cases", "use_case", "UC-"),
    ("acceptance_criteria", "acceptance_criterion", "AC-"),
    ("functions", "function", "FN-"),
    ("gates", "gate", "G-"),
    ("killed_candidates", "killed_candidate", "KILLED-"),
]

ID_PATTERNS = {
    "ruling": re.compile(r"^R-0[1-9]$"),
    "stage": re.compile(r"^S[0-6]$"),
    "capability": re.compile(r"^C-(?:[0-9]{2,3}|ns-sync)$"),
    "feature": re.compile(r"^F-(?:[0-9]{2,3}|ns-sync)$"),
    "module": re.compile(r"^MOD-[0-9]{2}$"),
    "use_case": re.compile(r"^UC-[0-9]{2}$"),
    "acceptance_criterion": re.compile(r"^AC-[0-9]{2}$"),
    "function": re.compile(r"^FN-[0-9]{2}$"),
    "gate": re.compile(r"^G-[0-9]{2}$"),
    "killed_candidate": re.compile(r"^KILLED-[0-9]{2}$"),
}

COMMON_FIELDS = ("id", "row_type", "stage", "title", "links", "evidence", "depends_on_ruling")

EXPECTED_DEPTH = {
    "S0": {"capability": 19, "feature": 15, "module": 0, "use_case": 15, "acceptance_criterion": 17, "function": 16, "gate": 1},
    "S1": {"capability": 8, "feature": 10, "module": 8, "use_case": 0, "acceptance_criterion": 0, "function": 0, "gate": 0},
    "S2": {"capability": 10, "feature": 12, "module": 0, "use_case": 0, "acceptance_criterion": 0, "function": 0, "gate": 0},
    "S3": {"capability": 14, "feature": 14, "module": 0, "use_case": 0, "acceptance_criterion": 0, "function": 0, "gate": 0},
    "S4": {"capability": 7, "feature": 6, "module": 0, "use_case": 0, "acceptance_criterion": 0, "function": 0, "gate": 0},
    "S5": {"capability": 13, "feature": 11, "module": 0, "use_case": 0, "acceptance_criterion": 0, "function": 0, "gate": 0},
    "S6": {"capability": 10, "feature": 10, "module": 0, "use_case": 0, "acceptance_criterion": 0, "function": 0, "gate": 0},
}

TAUTOLOGY_MARKERS = (
    "completes successfully",
    "works as expected",
    "no errors",
    "all tests pass",
    "passes",
    "success",
    "tbd",
    "n/a",
)

OBSERVABLE_MARKERS = (
    "exit",
    "differs",
    "mismatch",
    "raises",
    "nonzero",
    "raise",
    "reach",
    "hash",
    "stderr",
    "byte",
    "status",
    "missing",
    "returns",
    "drop",
    "merge",
    "accept",
    "record",
    "report",
    "reject",
)

CHECK_MARKERS = ("python3", "sha256", "git -C", "--out", "Path(")


def expected_source_ids() -> list[str]:
    """Re-declare the 143 canonical identifiers, independent of the matrix."""

    ids: list[str] = []
    ids += [f"ARG-{i:03d}" for i in range(1, 7)]
    ids += [f"ARG-{i:03d}" for i in range(101, 111)]
    ids += [f"ARG-{i:03d}" for i in range(201, 211)]
    ids += [f"ARG-{i:03d}" for i in range(301, 310)]
    ids += [f"ARG-{i:03d}" for i in range(401, 410)]
    ids += [f"ARG-{i:03d}" for i in range(501, 511)]
    ids += [f"ARG-{i:03d}" for i in range(601, 611)]
    ids += [f"ARG-{i:03d}" for i in range(701, 711)]
    ids += [f"RG-{i:02d}" for i in range(1, 11)]
    ids += [f"AEX-{i:03d}" for i in range(101, 109)]
    ids += [f"AEX-{i:03d}" for i in range(201, 206)]
    ids += [f"AEX-{i:03d}" for i in range(301, 308)]
    ids += [f"AEX-{i:03d}" for i in range(401, 408)]
    ids += [f"AEX-{i:03d}" for i in range(501, 507)]
    ids += [f"AEX-{i:03d}" for i in range(601, 607)]
    ids += [f"B{i:02d}" for i in range(1, 13)]
    ids += [
        "REG-ENV-001",
        "REG-ENV-002",
        "FP-OS-001",
        "SIG-OS-004",
        "CACHE-OS-003",
        "CACHE-SIM-003",
        "CACHE-SIM-006",
        "PERF-OS-002",
    ]
    return ids


def expected_families() -> dict[str, list[str]]:
    return {
        "ARG-001..006": [f"ARG-{i:03d}" for i in range(1, 7)],
        "ARG-101..110": [f"ARG-{i:03d}" for i in range(101, 111)],
        "ARG-201..210": [f"ARG-{i:03d}" for i in range(201, 211)],
        "ARG-301..309": [f"ARG-{i:03d}" for i in range(301, 310)],
        "ARG-401..409": [f"ARG-{i:03d}" for i in range(401, 410)],
        "ARG-501..510": [f"ARG-{i:03d}" for i in range(501, 511)],
        "ARG-601..610": [f"ARG-{i:03d}" for i in range(601, 611)],
        "ARG-701..710": [f"ARG-{i:03d}" for i in range(701, 711)],
        "RG-01..10": [f"RG-{i:02d}" for i in range(1, 11)],
        "AEX-101..108": [f"AEX-{i:03d}" for i in range(101, 109)],
        "AEX-201..205": [f"AEX-{i:03d}" for i in range(201, 206)],
        "AEX-301..307": [f"AEX-{i:03d}" for i in range(301, 308)],
        "AEX-401..407": [f"AEX-{i:03d}" for i in range(401, 408)],
        "AEX-501..506": [f"AEX-{i:03d}" for i in range(501, 507)],
        "AEX-601..606": [f"AEX-{i:03d}" for i in range(601, 607)],
        "B01..B12": [f"B{i:02d}" for i in range(1, 13)],
        "validation-baseline": [
            "REG-ENV-001",
            "REG-ENV-002",
            "FP-OS-001",
            "SIG-OS-004",
            "CACHE-OS-003",
            "CACHE-SIM-003",
            "CACHE-SIM-006",
            "PERF-OS-002",
        ],
    }


def banned_patterns() -> list[tuple[str, re.Pattern[str]]]:
    """Patterns are assembled from fragments so this file stays clean."""

    sep = "/"
    return [
        ("raw-user-home", re.compile(sep + "Users" + sep)),
        ("raw-home-root", re.compile(sep + "home" + sep)),
        ("volume-root", re.compile(sep + "Volumes" + sep)),
        ("private-var", re.compile(sep + "private" + sep + "var" + sep)),
        ("homebrew-root", re.compile(sep + "opt" + sep + "homebrew")),
        ("short-home", re.compile("~" + sep)),
        ("local-host", re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*\." + "local" + r"\b")),
        ("apfs-uuid", re.compile("0FB9" + "B00A" + "-AC74" + "-4304" + "-AB74" + "-D85403A36DFE")),
        ("live-pid", re.compile(r"\b" + "946" + "52" + r"\b")),
        ("machine-hostname", re.compile("Neos" + "-" + "M3Max")),
        ("windows-user-home", re.compile(r"[A-Za-z]:\\" + "Users" + r"\\")),
        ("personal-email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ]


def all_text_files() -> list[Path]:
    """Every file in the package, with no exclusions."""

    return [path for path in sorted(ROOT.rglob("*")) if path.is_file()]


def read_texts() -> dict[str, str]:
    texts: dict[str, str] = {}
    for path in all_text_files():
        try:
            texts[str(path.relative_to(ROOT))] = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
    return texts


class Checker:
    def __init__(self) -> None:
        self.checks: list[dict] = []
        self.errors: list[str] = []
        self.rows: list[dict] = []

    def add(self, check_id: str, description: str, ok: bool, detail: str = "") -> None:
        status = "PASS" if ok else "FAIL"
        self.checks.append({"id": check_id, "description": description, "status": status, "detail": detail})
        if not ok:
            self.errors.append(f"{check_id}: {detail or description}")

    def fail(self, check_id: str, description: str, detail: str) -> None:
        self.add(check_id, description, False, detail)


def flatten(data: dict) -> list[dict]:
    rows: list[dict] = []
    for key, row_type, _prefix in GROUP_SPEC:
        for row in data.get(key, []):
            copy_row = dict(row)
            copy_row.setdefault("row_type", row_type)
            rows.append(copy_row)
    return rows


def check_schema(c: Checker, data: dict) -> None:
    required_sections = [key for key, _, _ in GROUP_SPEC]
    missing = [key for key in required_sections if key not in data]
    c.add("SCHEMA-SECTIONS", "all matrix sections are present", not missing, f"missing: {missing}" if missing else "")
    if missing:
        return

    ids: dict[str, str] = {}
    for key, row_type, _prefix in GROUP_SPEC:
        for index, row in enumerate(data.get(key, [])):
            where = f"{key}[{index}]"
            for field in COMMON_FIELDS:
                if field not in row:
                    c.fail("SCHEMA-FIELDS", "every row carries the required fields", f"{where} missing {field}")
                    return
            rid = str(row.get("id", ""))
            pattern = ID_PATTERNS[row_type]
            if not pattern.match(rid):
                c.fail("SCHEMA-IDS", "IDs use stable prefixes", f"{where} has invalid id {rid!r}")
                return
            if rid in ids:
                c.fail("SCHEMA-UNIQUE", "IDs are unique across the matrix", f"{rid} appears twice")
                return
            ids[rid] = row_type
            if row.get("row_type") != row_type:
                c.fail("SCHEMA-ROWTYPE", "row_type matches its section", f"{rid} has {row.get('row_type')!r}")
                return
            if not isinstance(row.get("links"), list):
                c.fail("SCHEMA-LINKS", "links is always a list", f"{rid} links is not a list")
                return
            if not isinstance(row.get("depends_on_ruling"), list):
                c.fail("SCHEMA-RULINGS", "depends_on_ruling is always a list", f"{rid} depends_on_ruling is not a list")
                return
            if not isinstance(row.get("evidence"), str) or not row["evidence"].strip():
                c.fail("SCHEMA-EVIDENCE", "evidence is a non-empty alias citation", f"{rid} has empty evidence")
                return
            if "SRC-" not in row["evidence"]:
                c.fail("SCHEMA-EVIDENCE", "evidence cites an SRC-* alias", f"{rid} cites no alias")
                return
            if not isinstance(row.get("title"), str) or not row["title"].strip():
                c.fail("SCHEMA-TITLE", "title is non-empty", f"{rid} has empty title")
                return
    c.add("SCHEMA-ROWS", "row schema, ids, links, evidence and titles are valid", True, f"{len(ids)} rows")


def check_sources(c: Checker, data: dict) -> None:
    expected = expected_source_ids()
    families_expected = expected_families()
    catalog = data.get("source_catalog", {})
    cat_all = catalog.get("all_source_ids", [])
    families = catalog.get("families", {})

    c.add("SRC-COUNT", "canonical source catalog declares exactly 143 ids", len(expected) == 143, f"expected={len(expected)}")
    c.add(
        "SRC-CATALOG-ALL",
        "source_catalog.all_source_ids equals the canonical set",
        sorted(cat_all) == sorted(expected),
        f"catalog={len(cat_all)} canonical={len(expected)}",
    )
    count_ok = catalog.get("count") == len(expected) == len(cat_all)
    version_ok = isinstance(data.get("matrix_version"), str) and bool(data["matrix_version"].strip())
    c.add(
        "SRC-CATALOG-COUNT",
        "source_catalog.count equals the canonical set length",
        count_ok,
        f"count={catalog.get('count')} catalog={len(cat_all)} canonical={len(expected)}",
    )
    c.add(
        "SRC-MATRIX-VERSION",
        "matrix_version is present and non-empty",
        version_ok,
        f"matrix_version={data.get('matrix_version')!r}",
    )
    c.add(
        "L-08",
        "source catalog count and matrix_version are enforced",
        count_ok and version_ok,
        f"count={catalog.get('count')} version={data.get('matrix_version')!r}",
    )

    family_ok = True
    detail = ""
    if set(families) != set(families_expected):
        family_ok = False
        detail = f"family keys differ: {sorted(set(families) ^ set(families_expected))}"
    else:
        for name, ids in families_expected.items():
            if sorted(families.get(name, [])) != sorted(ids):
                family_ok = False
                detail = f"family {name} mismatch"
                break
    c.add("SRC-CATALOG-FAMILIES", "each source family matches its canonical stretch", family_ok, detail)

    cap_ids: set[str] = set()
    feat_ids: set[str] = set()
    for row in data.get("capabilities", []):
        value = row.get("source_ids")
        if not isinstance(value, list):
            c.fail("SRC-FIELD", "capability source_ids is a list", f"{row.get('id')} missing source_ids")
            return
        cap_ids.update(value)
    for row in data.get("features", []):
        value = row.get("source_ids")
        if not isinstance(value, list):
            c.fail("SRC-FIELD", "feature source_ids is a list", f"{row.get('id')} missing source_ids")
            return
        feat_ids.update(value)

    union = cap_ids | feat_ids
    missing = sorted(set(expected) - union)
    invented = sorted(union - set(expected))
    c.add("SRC-COVERAGE", "100% of the 143 source ids appear on C/F rows", not missing, f"missing: {missing}" if missing else "0 missing")
    c.add("SRC-NO-INVENTED", "no invented source ids appear on C/F rows", not invented, f"unknown: {invented}" if invented else "0 unknown")

    scope_bad: list[str] = []
    for stage in data.get("stages", []):
        for sid in stage.get("scope_source_ids", []):
            if sid not in expected:
                scope_bad.append(f"{stage.get('id')}:{sid}")
    c.add("SRC-SCOPE", "stage scope source ids resolve", not scope_bad, f"bad: {scope_bad}" if scope_bad else "")


def check_stage_lifecycle(c: Checker, data: dict) -> None:
    rulings = {row["id"]: row for row in data.get("rulings", [])}
    c.add("RULINGS-PRESENT", "R-01..R-06 are declared", set(rulings) == {f"R-0{i}" for i in range(1, 7)}, f"found {sorted(rulings)}")

    stages = {row["id"]: row for row in data.get("stages", [])}
    c.add("STAGES-PRESENT", "S0..S6 are declared exactly once", set(stages) == set(STAGE_IDS), f"found {sorted(stages)}")
    if set(stages) != set(STAGE_IDS) or set(rulings) != {f"R-0{i}" for i in range(1, 7)}:
        return

    for sid in STAGE_IDS:
        stage = stages[sid]
        status = stage.get("status")
        deps = stage.get("depends_on_ruling", [])
        if status not in STAGE_STATUSES:
            c.fail("L-03", "stage status is UNBLOCKED or BLOCKED-ON-RULING", f"{sid} has {status!r}")
            return
        unknown = [dep for dep in deps if dep not in rulings]
        if unknown:
            c.fail("L-03", "depends_on_ruling names declared rulings", f"{sid} names {unknown}")
            return
        if status == "BLOCKED-ON-RULING" and not deps:
            c.fail("L-03", "a blocked stage names at least one ruling", f"{sid} has none")
            return
        if status == "UNBLOCKED" and deps:
            c.fail("L-03", "an unblocked stage has no ruling dependency", f"{sid} names {deps}")
            return

    for rid, ruling in rulings.items():
        expected_blocks = sorted(sid for sid in STAGE_IDS if rid in stages[sid].get("depends_on_ruling", []))
        declared = sorted(ruling.get("blocks_stages", []))
        if declared != expected_blocks:
            c.fail("L-03", "ruling blocks_stages equals the stages that name it", f"{rid} declares {declared}, stages use {expected_blocks}")
            return
    c.add("L-03", "stage status, ruling dependencies and ruling blocks_stages agree", True, "S0 unblocked; S1-S6 blocked")

    # L-02: every C, F and MOD row in a blocked stage carries exactly the stage deps.
    for row in c.rows:
        if row.get("row_type") not in {"capability", "feature", "module"}:
            continue
        stage = row.get("stage")
        if stage not in stages:
            continue
        stage_deps = set(stages[stage].get("depends_on_ruling", []))
        if stages[stage].get("status") != "BLOCKED-ON-RULING":
            continue
        if set(row.get("depends_on_ruling", [])) != stage_deps:
            c.fail("L-02", "blocked-stage C/F/MOD rows propagate the stage ruling dependencies", f"{row['id']} has {row.get('depends_on_ruling')} expected {sorted(stage_deps)}")
            return
    c.add("L-02", "blocked-stage C/F/MOD rows propagate depends_on_ruling", True)

    expected_depth_label = {"S0": "FULL", "S1": "MODULE", "S2": "FEATURE", "S3": "FEATURE", "S4": "FEATURE", "S5": "FEATURE", "S6": "FEATURE"}
    bad_depth = [sid for sid in STAGE_IDS if stages[sid].get("depth") != expected_depth_label[sid]]
    c.add("STAGE-DEPTH-LABEL", "each stage declares its graded depth", not bad_depth, f"bad: {bad_depth}")


def check_depth(c: Checker, data: dict) -> None:
    counts: dict[str, dict[str, int]] = {sid: {} for sid in STAGE_IDS}
    for row in c.rows:
        stage = row.get("stage")
        if stage in counts:
            row_type = row.get("row_type")
            counts[stage][row_type] = counts[stage].get(row_type, 0) + 1
    failures = []
    for sid in STAGE_IDS:
        for row_type, expected in EXPECTED_DEPTH[sid].items():
            actual = counts[sid].get(row_type, 0)
            if actual != expected:
                failures.append(f"{sid}.{row_type}={actual} expected {expected}")
    c.add("L-10", "exact depth counts per stage", not failures, "; ".join(failures) if failures else "S0 full, S1 module, S2-S6 feature")

    killed = data.get("killed_candidates", [])
    c.add("L-11", "killed_candidates contains exactly six entries", len(killed) == 6, f"found {len(killed)}")


def check_capabilities_and_features(c: Checker, data: dict) -> None:
    caps = {row["id"]: row for row in data.get("capabilities", [])}
    features = data.get("features", [])

    bad_status = [cid for cid, row in caps.items() if row.get("status") not in CAP_STATUSES]
    c.add("CAP-STATUS", "capability status is VERIFIED, DEFINED or UNVERIFIED", not bad_status, f"bad: {bad_status}")

    for row in features:
        links = [link for link in row.get("links", []) if str(link).startswith("C-")]
        if not links:
            c.fail("FEAT-LINK", "every feature links to at least one capability", f"{row['id']} has no C- link")
            return
        unknown = [link for link in links if link not in caps]
        if unknown:
            c.fail("FEAT-LINK", "feature links resolve to capabilities", f"{row['id']} -> {unknown}")
            return
        unverified = [link for link in links if caps[link].get("status") == "UNVERIFIED"]
        if unverified:
            c.fail("FEAT-UNVERIFIED", "no feature builds on an UNVERIFIED capability", f"{row['id']} -> {unverified}")
            return
        # L-04: a feature may depend on a capability at its own or an earlier stage only.
        feature_stage = row.get("stage")
        if feature_stage in STAGE_RANK:
            later = [link for link in links if STAGE_RANK.get(caps[link].get("stage"), 99) > STAGE_RANK[feature_stage]]
            if later:
                c.fail("L-04", "feature to capability links are stage-compatible", f"{row['id']} ({feature_stage}) links later-stage {later}")
                return
    c.add("FEAT-LINK", "every feature links only to stage-compatible VERIFIED/DEFINED capabilities", True, f"{len(features)} features")
    c.add("L-04", "feature to capability links respect stage order", True)


def check_use_cases(c: Checker, data: dict) -> None:
    features = {row["id"]: row for row in data.get("features", [])}
    use_cases = data.get("use_cases", [])
    acs = data.get("acceptance_criteria", [])
    functions = data.get("functions", [])

    for use_case in use_cases:
        links = [x for x in use_case.get("links", []) if str(x).startswith("F-")]
        if not links or any(x not in features for x in links):
            c.fail("UC-LINK", "every use case links to a feature", f"{use_case['id']} -> {links}")
            return
    c.add("UC-LINK", "use cases link to features", True, f"{len(use_cases)} use cases")

    uc_by_feature: dict[str, int] = {fid: 0 for fid in features}
    for use_case in use_cases:
        for link in use_case.get("links", []):
            if link in uc_by_feature:
                uc_by_feature[link] += 1
    orphan_features = [fid for fid, count in uc_by_feature.items() if count == 0 and features[fid].get("stage") == "S0"]
    c.add("F-UC", "every S0 feature has at least one use case", not orphan_features, f"orphans: {orphan_features}")

    uc_ids = {row["id"] for row in use_cases}
    ac_by_uc: dict[str, int] = {uid: 0 for uid in uc_ids}
    for ac in acs:
        for link in ac.get("links", []):
            if link in ac_by_uc:
                ac_by_uc[link] += 1
    orphan_ucs = [uid for uid, count in ac_by_uc.items() if count == 0]
    c.add("UC-AC", "every S0 use case has at least one acceptance criterion", not orphan_ucs, f"orphans: {orphan_ucs}")

    fn_by_ac: dict[str, int] = {row["id"]: 0 for row in acs}
    for fn in functions:
        for link in fn.get("links", []):
            if link in fn_by_ac:
                fn_by_ac[link] += 1
    orphan_acs = [aid for aid, count in fn_by_ac.items() if count == 0]
    c.add("AC-FN", "every acceptance criterion has at least one function/task", not orphan_acs, f"orphans: {orphan_acs}")

    for use_case in use_cases:
        if use_case.get("stage") not in {"S0", "S1"}:
            c.fail("UC-STAGE", "use cases exist only in fully mapped stages", f"{use_case['id']} in {use_case.get('stage')}")
            return
    c.add("UC-STAGE", "use cases are confined to S0/S1", True)


def check_acs(c: Checker, data: dict) -> None:
    bad_stage = [ac["id"] for ac in data.get("acceptance_criteria", []) if ac.get("stage") not in {"S0", "S1"}]
    c.add("AC-STAGE", "acceptance criteria are confined to S0/S1", not bad_stage, f"bad: {bad_stage}")
    bad_fn_stage = [fn["id"] for fn in data.get("functions", []) if fn.get("stage") not in {"S0", "S1"}]
    c.add("FN-STAGE", "function/task rows are confined to S0/S1", not bad_fn_stage, f"bad: {bad_fn_stage}")

    for ac in data.get("acceptance_criteria", []):
        aid = ac["id"]
        check = ac.get("check")
        witness = ac.get("failure_witness")
        level = ac.get("eval_level")
        safety = ac.get("safety_bearing")

        if not isinstance(check, str) or len(check.strip()) < 40:
            c.fail("L-05", "every AC has an exact runnable check", f"{aid} check is empty or too short")
            return
        if not any(marker in check for marker in CHECK_MARKERS):
            c.fail("L-05", "every AC check names a concrete runner or artifact", f"{aid} check has no runner token")
            return
        if "TODO" in check or "TBD" in check:
            c.fail("L-05", "every AC check is complete", f"{aid} check contains a placeholder")
            return
        if not isinstance(witness, str) or len(witness.strip()) < 30:
            c.fail("L-06", "every AC has an observable failure witness", f"{aid} witness is empty or too short")
            return
        lowered = witness.lower()
        hit = [marker for marker in TAUTOLOGY_MARKERS if marker in lowered]
        if hit:
            c.fail("L-06", "failure witness is observable, not tautological", f"{aid} contains {hit}")
            return
        if not any(marker in lowered for marker in OBSERVABLE_MARKERS):
            c.fail("L-06", "failure witness names an observable effect", f"{aid} has no observable marker")
            return
        if level not in EVAL_LEVELS:
            c.fail("AC-EVAL", "eval level is L0-L3", f"{aid} has {level!r}")
            return
        if not isinstance(safety, bool):
            c.fail("AC-SAFETY", "safety_bearing is boolean", f"{aid} has {safety!r}")
            return
        if safety and level not in {"L2", "L3"}:
            c.fail("L-06", "safety-bearing ACs are L2 or L3", f"{aid} is {level}")
            return
    c.add("L-05", "AC checks are non-trivial and runnable", True, f"{len(data.get('acceptance_criteria', []))} criteria")
    c.add("L-06", "AC witnesses are non-tautological and satisfy the L2 floor", True)


def check_gates(c: Checker, data: dict) -> None:
    stages = {row["id"]: row for row in data.get("stages", [])}
    gates = data.get("gates", [])
    for stage_id in STAGE_IDS:
        if stages.get(stage_id, {}).get("status") != "UNBLOCKED":
            continue
        linked = [gate for gate in gates if stage_id in gate.get("links", [])]
        if not linked:
            c.fail("GATE-COVERAGE", "each unblocked stage has at least one exit gate", f"{stage_id} has none")
            return

    producers: set[str] = set()
    for fn in data.get("functions", []):
        for artifact in fn.get("produces_artifacts", []):
            producers.add(artifact)
            if "(" in artifact or ")" in artifact:
                c.fail("L-07", "artifact paths carry no parenthetical notes", f"{fn['id']} -> {artifact}")
                return

    for gate in gates:
        artifacts = gate.get("evidence_artifacts")
        if not isinstance(artifacts, list) or not artifacts:
            c.fail("L-07", "gates name evidence artifacts in advance", f"{gate['id']} has none")
            return
        stage = gate.get("stage")
        if stages.get(stage, {}).get("status") == "BLOCKED-ON-RULING":
            c.fail("L-07", "blocked stages have no drafted gate", f"{gate['id']} in {stage}")
            return
        blocked_links = [link for link in gate.get("links", []) if stages.get(link, {}).get("status") == "BLOCKED-ON-RULING"]
        if blocked_links:
            c.fail("L-07", "a gate never links a blocked stage", f"{gate['id']} links {blocked_links}")
            return
        missing = [artifact for artifact in artifacts if artifact not in producers]
        if missing:
            c.fail("L-07", "every gate artifact has a producing function", f"{gate['id']} missing producers {missing}")
            return
    c.add("L-07", "gate evidence is produced, unparenthesised and not blocked", True, f"{len(gates)} gate(s)")


def check_csv(c: Checker, data: dict, csv_rows: list[dict] | None) -> None:
    if csv_rows is None:
        csv_path = MATRIX_DIR / "roadmap-matrix.csv"
        if not csv_path.is_file():
            c.fail("L-09", "CSV rendering exists beside the JSON matrix", "missing file")
            return
        with csv_path.open(newline="", encoding="utf-8") as handle:
            csv_rows = list(csv.DictReader(handle))

    json_rows = []
    keys: list[str] = []
    for group, _row_type, _prefix in GROUP_SPEC:
        for row in data.get(group, []):
            json_rows.append(row)
            for key in row:
                if key not in keys:
                    keys.append(key)
    if len(csv_rows) != len(json_rows):
        c.fail("L-09", "CSV has one row per matrix row", f"csv={len(csv_rows)} json={len(json_rows)}")
        return
    if not csv_rows:
        c.fail("L-09", "CSV is non-empty", "no rows")
        return
    header = list(csv_rows[0].keys())
    missing_header = [key for key in keys if key not in header]
    if missing_header:
        c.fail("L-09", "CSV exports every matrix field", f"missing columns {missing_header}")
        return

    for index, (json_row, csv_row) in enumerate(zip(json_rows, csv_rows)):
        rid = json_row.get("id", f"row{index}")
        for key in keys:
            expected = json_row.get(key)
            cell = csv_row.get(key)
            if isinstance(expected, str):
                actual = cell
            else:
                try:
                    actual = json.loads(cell) if cell not in (None, "") else None
                except json.JSONDecodeError:
                    c.fail("L-09", "CSV cells round-trip through JSON", f"{rid}.{key} is not valid JSON: {cell!r}")
                    return
            if actual != expected:
                c.fail("L-09", "CSV row and column content matches the JSON matrix", f"{rid}.{key} csv={actual!r} json={expected!r}")
                return
    c.add("L-09", "CSV row and column content matches the JSON matrix", True, f"{len(json_rows)} rows, {len(keys)} columns")


def check_hygiene(c: Checker, texts: dict[str, str]) -> list[dict]:
    hits: list[dict] = []
    patterns = banned_patterns()
    for name, text in texts.items():
        for line_no, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in patterns:
                if pattern.search(line):
                    hits.append({"rule": rule, "file": name, "line": line_no})
    c.add("L-01", "zero banned host identifiers in every package file", not hits, f"{len(hits)} hit(s)" if hits else "0 hits")
    return hits


def extract_ruling_block(text: str) -> list[dict] | None:
    start = text.find("<!-- canonical-rulings:start -->")
    end = text.find("<!-- canonical-rulings:end -->")
    if start == -1 or end == -1 or end <= start:
        return None
    payload = text[start + len("<!-- canonical-rulings:start -->"):end].strip()
    if payload.startswith("```json"):
        payload = payload[len("```json"):].strip()
    if payload.endswith("```"):
        payload = payload[:-3].strip()
    try:
        value = json.loads(payload)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, list) else None


def check_wp03(c: Checker, data: dict, texts: dict[str, str]) -> None:
    path = "working-papers/03-decision-briefs.md"
    text = texts.get(path, "")
    block = extract_ruling_block(text)
    if block is None:
        c.fail("L-12", "WP03 embeds a parseable canonical ruling block", f"{path} lacks the canonical-rulings markers")
        return
    if block != data.get("rulings"):
        c.fail("L-12", "WP03 ruling options, recommendations, tests and blocks match the matrix", "canonical block differs from rulings[]")
        return
    forbidden = ["Stage legend", "briefing stage", "briefing legend"]
    found = [marker for marker in forbidden if marker in text]
    if found:
        c.fail("L-12", "WP03 carries no competing stage legend", f"found {found}")
        return
    c.add("L-12", "WP03 canonical rulings and single stage legend match the matrix", True, f"{len(block)} rulings")


def run_checks(data: dict, csv_rows: list[dict] | None = None, texts: dict[str, str] | None = None) -> Checker:
    c = Checker()
    c.rows = flatten(data)
    check_schema(c, data)
    check_sources(c, data)
    check_stage_lifecycle(c, data)
    check_depth(c, data)
    check_capabilities_and_features(c, data)
    check_use_cases(c, data)
    check_acs(c, data)
    check_gates(c, data)
    check_csv(c, data, csv_rows)
    if texts is None:
        texts = read_texts()
    check_hygiene(c, texts)
    check_wp03(c, data, texts)
    return c


def csv_rows_for(data: dict) -> list[dict]:
    keys: list[str] = []
    rows: list[dict] = []
    for group, _row_type, _prefix in GROUP_SPEC:
        for row in data.get(group, []):
            rows.append(row)
            for key in row:
                if key not in keys:
                    keys.append(key)
    out = []
    for row in rows:
        record = {}
        for key in keys:
            value = row.get(key)
            record[key] = value if isinstance(value, str) else json.dumps(value, separators=(",", ":"), sort_keys=True)
        out.append(record)
    return out


def self_test(data: dict, texts: dict[str, str]) -> int:
    base_csv = csv_rows_for(data)
    mutations: list[tuple[str, dict, list[dict], dict[str, str]]] = []

    def mutate(label: str, fn) -> None:
        payload = copy.deepcopy(data)
        csv_rows = copy.deepcopy(base_csv)
        local_texts = dict(texts)
        fn(payload, csv_rows, local_texts)
        mutations.append((label, payload, csv_rows, local_texts))

    def no_matrix_version(d, _c, _t):
        d["matrix_version"] = ""

    def drop_source(d, _c, _t):
        d["source_catalog"]["all_source_ids"].pop()

    def wrong_status(d, _c, _t):
        next(s for s in d["stages"] if s["id"] == "S1")["status"] = "UNBLOCKED"

    def drop_row_dep(d, _c, _t):
        row = next(f for f in d["features"] if f["id"] == "F-26")
        row["depends_on_ruling"] = ["R-01", "R-03"]

    def later_cap(d, _c, _t):
        next(f for f in d["features"] if f["id"] == "F-38")["links"] = ["C-76"]

    def short_check(d, _c, _t):
        next(a for a in d["acceptance_criteria"] if a["id"] == "AC-01")["check"] = "run it"

    def tautology(d, _c, _t):
        next(a for a in d["acceptance_criteria"] if a["id"] == "AC-01")["failure_witness"] = "all tests pass"

    def blocked_gate(d, _c, _t):
        next(g for g in d["gates"] if g["id"] == "G-01")["links"].append("S2")

    def orphan_artifact(d, _c, _t):
        row = next(f for f in d["functions"] if f["id"] == "FN-02")
        row["produces_artifacts"].remove("reports/s0-host-probe.json")

    def csv_drift(_d, csv_rows, _t):
        csv_rows[0]["title"] = "mutated title"

    def hygiene_hit(_d, _c, local_texts):
        local_texts["README.md"] = local_texts.get("README.md", "") + "\n" + "/" + "Users" + "/example\n"

    def wp03_drift(_d, _c, local_texts):
        path = "working-papers/03-decision-briefs.md"
        text = local_texts.get(path, "")
        local_texts[path] = text.replace("Option A — hybrid.", "Option Z — mutated.", 1)

    def extra_feature(d, _c, _t):
        d["features"].append({
            "id": "F-99", "row_type": "feature", "stage": "S0", "title": "mutant",
            "links": ["C-01"], "evidence": "SRC-V2-PROP §1", "depends_on_ruling": [], "source_ids": [],
        })

    def drop_killed(d, _c, _t):
        d["killed_candidates"].pop()

    def competing_legend(_d, _c, local_texts):
        path = "working-papers/03-decision-briefs.md"
        local_texts[path] = local_texts.get(path, "") + "\n## 0.1 Stage legend\n"

    def unblocked_without_deps(d, _c, _t):
        stage = next(s for s in d["stages"] if s["id"] == "S2")
        stage["depends_on_ruling"] = []
        stage["status"] = "UNBLOCKED"

    mutate("matrix_version removed", no_matrix_version)
    mutate("source id removed", drop_source)
    mutate("S1 status inconsistent", wrong_status)
    mutate("S2 feature drops R-02", drop_row_dep)
    mutate("S3 feature links S6 capability", later_cap)
    mutate("AC check shortened", short_check)
    mutate("AC witness tautology", tautology)
    mutate("gate links blocked stage", blocked_gate)
    mutate("gate artifact has no producer", orphan_artifact)
    mutate("CSV cell drift", csv_drift)
    mutate("banned token injected", hygiene_hit)
    mutate("WP03 ruling drift", wp03_drift)
    mutate("extra S0 feature", extra_feature)
    mutate("killed candidate removed", drop_killed)
    mutate("competing stage legend", competing_legend)
    mutate("blocked stage loses deps", unblocked_without_deps)

    failures = []
    for label, payload, csv_rows, local_texts in mutations:
        checker = run_checks(payload, csv_rows=csv_rows, texts=local_texts)
        failed = [check["id"] for check in checker.checks if check["status"] == "FAIL"]
        if not failed:
            failures.append(label)
            print(f"  [MISS] {label}: no check rejected the mutation")
        else:
            print(f"  [OK]   {label}: rejected by {', '.join(sorted(set(failed)))}")

    print(f"\nself-test: {len(mutations) - len(failures)}/{len(mutations)} mutations rejected")
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint the AEP Resource Governor V2 roadmap matrix")
    parser.add_argument("--matrix", default=str(MATRIX_DIR / "roadmap-matrix.json"))
    parser.add_argument("--report", default=str(MATRIX_DIR / "lint-report.json"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    matrix_path = Path(args.matrix)
    if not matrix_path.is_file():
        print(f"roadmap lint: FAIL\n  - MATRIX-PRESENT: missing {matrix_path.name}")
        return 1
    try:
        data = json.loads(matrix_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"roadmap lint: FAIL\n  - MATRIX-JSON: {exc}")
        return 1

    texts = read_texts()
    if args.self_test:
        print("roadmap lint self-test")
        return self_test(data, texts)

    csv_rows = None
    csv_path = MATRIX_DIR / "roadmap-matrix.csv"
    if csv_path.is_file():
        with csv_path.open(newline="", encoding="utf-8") as handle:
            csv_rows = list(csv.DictReader(handle))

    c = run_checks(data, csv_rows=csv_rows, texts=texts)
    hits: list[dict] = []
    for rule, pattern in banned_patterns():
        for name, text in texts.items():
            for line_no, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    hits.append({"rule": rule, "file": name, "line": line_no})

    verdict = "PASS" if not c.errors else "FAIL"
    report = {
        "schema_version": "1.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "matrix": matrix_path.name,
        "matrix_version": data.get("matrix_version"),
        "verdict": verdict,
        "summary": {
            "checks": len(c.checks),
            "passed": sum(1 for check in c.checks if check["status"] == "PASS"),
            "failed": sum(1 for check in c.checks if check["status"] == "FAIL"),
            "rows": len(c.rows),
            "banned_token_hits": len(hits),
        },
        "checks": c.checks,
        "errors": c.errors,
        "banned_token_hits": hits,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"roadmap lint: {verdict}")
    for check in c.checks:
        print(f"  [{check['status']}] {check['id']}: {check['detail']}")
    if c.errors:
        print("\nerrors:")
        for error in c.errors:
            print(f"  - {error}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
