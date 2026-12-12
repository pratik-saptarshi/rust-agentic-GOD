"""Shared constants and helpers for the AEP Resource Governor V2 bead package.

This module is deliberately dependency-free (Python standard library only) and
contains no private paths, host names, live endpoints or evidence aliases that
are not present in the roadmap matrix.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

TRACKING_ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = TRACKING_ROOT.parent
MATRIX_RELPATH = "matrix/roadmap-matrix.json"
MATRIX_PATH = PACKAGE_ROOT / MATRIX_RELPATH

SCHEMA_VERSION = "1.0.0"
BEAD_KIND = "aep-resource-governor-roadmap-beads"

STATUS_VALUES = ("READY", "BLOCKED", "DRAFT", "DECISION-REQUIRED", "DONE")
STATUS_LEGEND = {
    "READY": "Unblocked and actionable now. This is not evidence that the work is complete.",
    "BLOCKED": "Cannot start until every ruling in depends_on_ruling closes.",
    "DRAFT": "Definition or artifact is recorded but not implemented, verified or gated.",
    "DECISION-REQUIRED": "An open human-owner ruling. Nothing downstream may start.",
    "DONE": "Reserved for verified completion. This package deliberately contains zero DONE beads.",
}

EVIDENCE_CLASSES = (
    "actual_os",
    "isolated_os",
    "simulated",
    "expected_fail",
    "expected_limitation",
    "not_run",
)
EVIDENCE_LEGEND = {
    "actual_os": "Observed on the current host operating system.",
    "isolated_os": "Observed inside a disposable VM, container or isolated OS image.",
    "simulated": "A deterministic fixture simulates the condition; no real OS state changed.",
    "expected_fail": "A known-failing case retained as evidence, never relabelled as a pass.",
    "expected_limitation": "A documented platform limit, never promoted to a capability claim.",
    "not_run": "The check exists and is ordered, but has not executed in this tracking package.",
}

NODE_TYPES = (
    "stage",    "ruling",
    "capability",
    "feature",
    "module",
    "subfeature",
    "behavior",
    "function",
    "task",
    "task_step",
    "test_case",
    "eval",
    "acceptance_criterion",
    "artifact",
    "gate",
    "killed_candidate",
)

EDGE_TYPES = (
    "parent",
    "implements",
    "tests",
    "evaluates",
    "satisfies",
    "depends_on",
    "blocked_by",
    "produces",
)

ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9-]*$")

NODE_LEVELS = {
    "stage": 0,
    "ruling": 0.5,
    "killed_candidate": 0.5,
    "capability": 1,
    "gate": 1.5,
    "feature": 2,
    "module": 2.5,
    "subfeature": 3,
    "behavior": 4,
    "function": 5,
    "artifact": 5.5,
    "task": 6,
    "task_step": 7,
    "test_case": 8,
    "eval": 9,
    "acceptance_criterion": 10,
}

EXPECTED_PARENT_TYPE = {
    "capability": "stage",
    "feature": "capability",
    "module": "stage",
    "subfeature": "feature",
    "behavior": "subfeature",
    "function": "behavior",
    "task": "function",
    "task_step": "task",
    "test_case": "task",
    "eval": "function",
    "artifact": "stage",
    "gate": "stage",
    "stage": None,
    "ruling": None,
    "killed_candidate": None,
    "acceptance_criterion": None,
}

PLAN_RELPATH = "roadmap/NEXT_STAGE_IMPLEMENTATION_PLAN.md"
PLAN_PATH = PACKAGE_ROOT / PLAN_RELPATH

COMMIT_MESSAGES = {
    0: "chore(rg-s0): create isolated worktree and non-mutation harness",
    1: "feat(rg-s0): add read-only host and storage probes",
    2: "feat(rg-s0): add five fail-closed JSON schemas",
    3: "feat(rg-s0): add nine-field workload manifest schema",
    4: "feat(rg-s0): export the 61-case seed corpus",
    5: "feat(rg-s0): verify the audited hash and v3.1 rollback",
    6: "feat(rg-s0): measure the symmetric R-01 spike",
    7: "feat(rg-s0): probe Linux controls without asserting availability",
    8: "feat(orch): defer resource-denied candidates with a bound",
    9: "docs(rg-s0): place and validate ADR-0001",
    10: "docs(rg-s0): specify remediation for eight v3.2 defects",
    11: "feat(rg-s0): aggregate every G-01 artifact",
    12: "feat(rg-s0): require provenance in the capability catalog",
    13: "test(rg-s0): pin offline and identity fail-closed behaviour",
    14: "test(rg-s0): trap writes outside the declared output directory",
    15: "test(rg-s0): pin CI discovery and forbid legacy runners",
}


def parse_plan_tasks(text: str) -> list[dict[str, Any]]:
    """Parse exact task titles, step titles and Test Plan commands from the plan."""
    tasks: list[dict[str, Any]] = []
    sections = re.split(r"(?m)^## Task ", text)[1:]
    for section in sections:
        header = section.splitlines()[0]
        match = re.match(r"(\d+): (.+?) \(`(FN-\d+)`\)$", header)
        if not match:
            continue
        index = int(match.group(1))
        title = match.group(2).strip()
        function = match.group(3)
        steps = re.findall(r"(?m)^- \[ \] \*\*Step (\d+): (.+?)\*\*$", section)
        step_titles = [step_title.strip() for number, step_title in steps]
        test_block = re.search(
            r"\*\*Test Plan:\*\*(.*?)\*\*Acceptance Criteria:", section, re.S
        )
        if not test_block:
            raise ValueError(f"Task {index} has no Test Plan block")
        commands: list[str] = []
        for span in re.findall(r"`([^`]+)`", test_block.group(1)):
            span = span.strip()
            if span.startswith("python3 "):
                commands.append(span)
            elif span.startswith("-p "):
                if not commands:
                    raise ValueError(f"Task {index} has an orphan -p command")
                commands.append(
                    "python3 -m unittest discover -s scripts/tests " + span
                )
        if not commands:
            raise ValueError(f"Task {index} has no runnable test command")
        if len(step_titles) != 5:
            raise ValueError(f"Task {index} has {len(step_titles)} steps, expected 5")
        tasks.append(
            {
                "index": index,
                "function": function,
                "title": title,
                "test_command": commands[0],
                "test_commands": commands,
                "steps": step_titles,
                "commit": COMMIT_MESSAGES.get(index, ""),
            }
        )
    tasks.sort(key=lambda item: item["index"])
    if len(tasks) != 16:
        raise ValueError(f"parsed {len(tasks)} plan tasks, expected 16")
    return tasks


def load_plan_tasks(path: Path = PLAN_PATH) -> list[dict[str, Any]]:
    return parse_plan_tasks(path.read_text(encoding="utf-8"))


PLAN_TASKS = load_plan_tasks()
PLAN_TASK_BY_FUNCTION = {item["function"]: item for item in PLAN_TASKS}

INTENDED_EVIDENCE_CLASS = {
    "AC-01": "actual_os",
    "AC-02": "actual_os",
    "AC-03": "actual_os",
    "AC-04": "simulated",
    "AC-05": "simulated",
    "AC-06": "simulated",
    "AC-07": "simulated",
    "AC-08": "simulated",
    "AC-09": "simulated",
    "AC-10": "actual_os",
    "AC-11": "simulated",
    "AC-12": "actual_os",
    "AC-13": "simulated",
    "AC-14": "actual_os",
    "AC-15": "actual_os",
    "AC-16": "simulated",
    "AC-17": "actual_os",
}

BEADS_ISSUE_TYPE = {
    "stage": "epic",
    "ruling": "decision",
    "capability": "feature",
    "feature": "task",
    "module": "task",
    "subfeature": "task",
    "behavior": "story",
    "function": "task",
    "task": "task",
    "task_step": "task",
    "test_case": "task",
    "eval": "task",
    "acceptance_criterion": "task",
    "artifact": "task",
    "gate": "milestone",
    "killed_candidate": "decision",
}


def beads_priority(node: dict[str, Any]) -> int:
    """Return the documented provisional priority 1..4 for a bead node."""
    node_type = node["node_type"]
    stage = node["stage"]
    if node_type == "ruling" or node_type == "gate":
        return 1
    if node_type == "killed_candidate":
        return 4
    if node_type == "stage":
        if stage == "S0":
            return 1
        if stage == "S1":
            return 2
        return 3
    if stage == "S0":
        return 1
    if stage == "S1":
        return 2
    return 3


EXPECTED_COUNTS = {
    "stage": 7,
    "ruling": 6,
    "capability": 81,
    "feature": 78,
    "module": 8,
    "subfeature": 78,
    "behavior": 78,
    "function": 16,
    "task": 16,
    "task_step": 80,
    "test_case": 16,
    "eval": 17,
    "acceptance_criterion": 17,
    "artifact": 16,
    "gate": 1,
    "killed_candidate": 6,
}
EXPECTED_TOTAL_NODES = 521
EXPECTED_MATRIX_ROWS = 235
EXPECTED_S0_SOURCE_ROWS = 84
EXPECTED_MUTATION_TESTS = 26

PACKAGE_ACCEPTANCE = (
    ("PAC-01", "Canonical hierarchy counts match the declared bead contract.", "L-31"),
    ("PAC-02", "Every one of the 235 matrix rows is represented exactly once.", "L-07, L-34"),
    ("PAC-03", "Seven stages and six OPEN rulings exist as first-class nodes.", "L-20, L-21"),
    ("PAC-04", "S0 decomposes 15 features, 15 use cases, 16 functions, 16 tasks, 80 steps, 16 tests, 17 evals and 17 ACs, with exact plan commands and step titles.", "L-08, L-09, L-24, L-31, L-33"),
    ("PAC-05", "Every implementation step depends on its own test case and every linked acceptance-criterion contract, never on shared eval execution nodes.", "L-11, L-38"),
    ("PAC-06", "Every AC has exactly one eval with the matrix check, failure witness, L2 level and a valid evidence class.", "L-10, L-25"),
    ("PAC-07", "Blocked stages inherit every ruling blocker and contain no implementation nodes.", "L-12, L-13, L-23"),
    ("PAC-08", "G-01 carries all 16 artifacts and every artifact has its declared producer.", "L-14, L-26"),
    ("PAC-09", "JSON, CSV and JSONL are in field parity.", "L-15"),
    ("PAC-10", "Matrix version and source SHA-256 are recorded; evidence aliases are not invented.", "L-16, L-17"),
    ("PAC-11", "No private path, host name, PID, volume UUID, live endpoint or package cache artifact appears in a public artifact.", "L-18, L-30, L-36"),
    ("PAC-12", "The linter rejects every one of its deliberate mutations.", "SELF-TEST"),
    ("PAC-13", "The portable Beads import plan covers all 521 nodes, including artifacts, and is explicitly marked unprobed.", "L-37"),
    ("PAC-14", "Artifacts, evals and the gate have a transitive dependency closure through implementation, verification and commit.", "L-39"),
)

# Patterns are assembled from fragments so this source file itself stays clean.
BANNED_PATTERNS = (
    ("private_home_path", re.compile(r"/(?:" + "Users|home|Volumes" + r")/")),
    ("private_var_path", re.compile(r"/" + "private" + r"/" + "var" + r"/")),
    ("homebrew_root", re.compile(r"/" + "opt" + r"/" + "homebrew")),
    ("short_home", re.compile(r"~" + r"/")),
    ("windows_home_path", re.compile(r"[A-Za-z]:\\" + "Users" + r"\\")),
    ("local_hostname", re.compile(r"\b[a-z0-9][a-z0-9-]*\." + "local" + r"\b", re.IGNORECASE)),
    ("live_endpoint", re.compile(r"\bht" + r"tps?://", re.IGNORECASE)),
    ("ipv4_literal", re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")),
    ("volume_uuid", re.compile(r"\b[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\b", re.IGNORECASE)),
    ("live_pid", re.compile(r"\bPID\s*[=:]\s*\d+\b")),
    ("personal_email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
)

TEXT_SUFFIXES = {".json", ".jsonl", ".csv", ".md", ".py", ".sh", ".txt", ".yaml", ".yml"}


def load_matrix(path: Path = MATRIX_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def stable_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def github_related_maps(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    eval_by_ac: dict[str, dict[str, Any]] = {}
    test_by_fn: dict[str, dict[str, Any]] = {}
    ac_by_uc: dict[str, list[str]] = {}
    node_by_id = {node["id"]: node for node in nodes}
    for node in nodes:
        if node["node_type"] == "eval":
            eval_by_ac[node["metadata"]["acceptance_criterion"]] = node
        elif node["node_type"] == "test_case":
            test_by_fn[node["metadata"]["function"]] = node
        elif node["node_type"] == "acceptance_criterion":
            for uc in node["metadata"].get("linked_use_cases", []):
                ac_by_uc.setdefault(uc, []).append(node["source_row"])
    return {
        "node_by_id": node_by_id,
        "eval_by_ac": eval_by_ac,
        "test_by_fn": test_by_fn,
        "ac_by_uc": ac_by_uc,
    }


def github_related(node: dict[str, Any], maps: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    evals: list[dict[str, Any]] = []
    tests: list[dict[str, Any]] = []
    node_type = node["node_type"]
    if node_type == "eval":
        evals = [node]
        for tc_id in node["metadata"].get("test_cases", []):
            tc = maps["node_by_id"].get(tc_id)
            if tc:
                tests.append(tc)
    elif node_type == "test_case":
        tests = [node]
        for ev in maps["eval_by_ac"].values():
            if node["id"] in ev["metadata"].get("test_cases", []):
                evals.append(ev)
    elif node_type in {"task", "function"}:
        acs = node["metadata"].get("linked_acceptance_criteria", [])
        evals = [maps["eval_by_ac"][ac] for ac in acs if ac in maps["eval_by_ac"]]
        fn = node["metadata"].get("source_function") or (
            node["source_row"] if node_type == "function" else None
        )
        if fn and fn in maps["test_by_fn"]:
            tests = [maps["test_by_fn"][fn]]
    elif node_type == "acceptance_criterion":
        acid = node["source_row"]
        if acid in maps["eval_by_ac"]:
            evals = [maps["eval_by_ac"][acid]]
        for fn in node["metadata"].get("linked_functions", []):
            if fn in maps["test_by_fn"]:
                tests.append(maps["test_by_fn"][fn])
    elif node_type == "behavior" and node["source_row"] in maps["ac_by_uc"]:
        for acid in maps["ac_by_uc"][node["source_row"]]:
            if acid in maps["eval_by_ac"]:
                evals.append(maps["eval_by_ac"][acid])
    unique_evals = {ev["id"]: ev for ev in evals}
    unique_tests = {tc["id"]: tc for tc in tests}
    return [unique_evals[key] for key in sorted(unique_evals)], [
        unique_tests[key] for key in sorted(unique_tests)
    ]


def github_item_body(
    node: dict[str, Any],
    *,
    dependencies: list[str],
    blocked_by: list[str],
    produces: list[str],
    evals: list[dict[str, Any]],
    tests: list[dict[str, Any]],
) -> str:
    lines = [
        f"Bead: {node['id']}",
        f"Type: {node['node_type']}",
        f"Stage: {node['stage']}",
        f"Status: {node['status']}",
        f"Source row: {node['source_row'] or 'derived'}",
        f"Source refs: {', '.join(node['source_refs'])}",
    ]
    if node["parent_id"]:
        lines.append(f"Parent: {node['parent_id']}")
    if node["depends_on_ruling"]:
        lines.append(f"Ruling blockers: {', '.join(node['depends_on_ruling'])}")
    if dependencies:
        lines.append(f"Depends on: {', '.join(sorted(set(dependencies)))}")
    if blocked_by:
        lines.append(f"Blocked by: {', '.join(sorted(set(blocked_by)))}")
    if produces:
        lines.append(f"Produces: {', '.join(sorted(set(produces)))}")
    if node["target_path"]:
        lines.append(f"Target path: {node['target_path']}")
    for ev in evals:
        meta = ev["metadata"]
        lines.extend(
            [
                f"Eval: {ev['id']}",
                f"Eval check: {meta.get('check')}",
                f"Failure witness: {meta.get('failure_witness')}",
                f"Evidence class: {ev.get('evidence_class') or 'not_run'}",
            ]
        )
    for tc in tests:
        commands = tc["metadata"].get("test_commands") or [
            tc["metadata"].get("test_command", "")
        ]
        lines.append(f"Test case: {tc['id']}")
        for command in commands:
            lines.append(f"Test command: {command}")
        lines.append(f"Test evidence class: {tc.get('evidence_class') or 'not_run'}")
    return "\n".join(lines)


def source_aliases(text: str) -> list[str]:
    found = re.findall(r"SRC-[A-Z0-9]+(?:-[A-Z0-9]+)*", text or "")
    return sorted(set(found))


def artifact_id(path: str) -> str:
    leaf = path.rsplit("/", 1)[-1]
    if leaf.endswith(".json"):
        leaf = leaf[: -len(".json")]
    elif leaf.endswith(".log"):
        leaf = leaf[: -len(".log")]
    slug = re.sub(r"[^a-z0-9]+", "-", leaf.lower()).strip("-")
    return f"ART-{slug}"


def function_task_ids(function_id: str) -> tuple[str, str]:
    task = PLAN_TASK_BY_FUNCTION[function_id]
    return f"TASK-S0-{task['index']:02d}", f"TC-S0-{task['index']:02d}"


def matrix_row_ids(matrix: dict[str, Any]) -> set[str]:
    ids: set[str] = set()
    for key in (
        "rulings",
        "stages",
        "capabilities",
        "features",
        "modules",
        "use_cases",
        "acceptance_criteria",
        "functions",
        "gates",
        "killed_candidates",
    ):
        for row in matrix.get(key, []):
            ids.add(row["id"])
    return ids


def matrix_source_ids(matrix: dict[str, Any]) -> set[str]:
    return set(matrix.get("source_catalog", {}).get("all_source_ids", []))


def banned_hits(text: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for name, pattern in BANNED_PATTERNS:
        for match in pattern.finditer(text):
            hits.append((name, match.group(0)))
    return hits
