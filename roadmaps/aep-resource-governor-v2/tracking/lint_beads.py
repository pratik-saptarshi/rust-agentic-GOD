#!/usr/bin/env python3
"""Structural and semantic linter for the bead tracking package.

Usage:

    python3 lint_beads.py
    python3 lint_beads.py --report validation-report.json --markdown validation-report.md
    python3 lint_beads.py --self-test

The linter is intentionally independent of the generator: it reads the emitted
JSON, CSV and JSONL, compares them with the matrix, and rejects deliberate
mutations in --self-test mode.
"""

from __future__ import annotations

import argparse
import copy
import csv
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

# Keep this package free of __pycache__ even without python3 -B.
sys.dont_write_bytecode = True

import beadlib


# --------------------------------------------------------------------------- io


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _resolve_schema_ref(root_schema: dict[str, Any], ref: str) -> dict[str, Any]:
    if not ref.startswith("#/"):
        raise ValueError(f"unsupported $ref {ref}")
    current: Any = root_schema
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        current = current[part]
    if not isinstance(current, dict):
        raise ValueError(f"$ref {ref} is not an object")
    return current


def _type_ok(value: Any, expected: str) -> bool:
    if expected == "null":
        return value is None
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    raise ValueError(f"unsupported schema type {expected}")


def validate_schema(
    value: Any,
    schema: dict[str, Any],
    root_schema: dict[str, Any],
    path: str = "$",
) -> list[str]:
    """Validate the JSON-Schema subset used by bead.schema.json."""
    errors: list[str] = []
    if "$ref" in schema:
        return validate_schema(value, _resolve_schema_ref(root_schema, schema["$ref"]), root_schema, path)
    expected_type = schema.get("type")
    if expected_type is not None:
        types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_type_ok(value, item) for item in types):
            errors.append(f"{path}: expected type {types}")
            return errors
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value not in enum")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: shorter than minLength {schema['minLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: does not match pattern {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: above maximum {schema['maximum']}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: fewer than minItems {schema['minItems']}")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                errors.extend(validate_schema(item, item_schema, root_schema, f"{path}[{index}]"))
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property {key}")
        properties = schema.get("properties", {})
        for key, item in value.items():
            if key in properties:
                errors.extend(validate_schema(item, properties[key], root_schema, f"{path}.{key}"))
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected property {key}")
            elif isinstance(schema.get("additionalProperties"), dict):
                errors.extend(
                    validate_schema(item, schema["additionalProperties"], root_schema, f"{path}.{key}")
                )
    return errors


def _matrix_artifact_producers(matrix: dict[str, Any]) -> dict[str, str]:
    gate_artifacts = list(matrix["gates"][0].get("evidence_artifacts", []))
    producers: dict[str, str] = {}
    for row in matrix["functions"]:
        for path in row.get("produces_artifacts", []):
            if path in gate_artifacts:
                if path in producers:
                    raise ValueError(f"multiple producers for {path}")
                producers[path] = row["id"]
    return producers


def _text_files(root: Path) -> list[Path]:
    files = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.suffix.lower() in beadlib.TEXT_SUFFIXES:
            files.append(path)
    return sorted(files)


# ----------------------------------------------------------------------- checks


def _result(check_id: str, name: str, failures: list[str], passed_detail: str) -> dict[str, Any]:
    return {
        "id": check_id,
        "name": name,
        "status": "PASS" if not failures else "FAIL",
        "detail": passed_detail if not failures else "; ".join(failures[:10]),
        "failure_count": len(failures),
    }


def _nodes_by_type(model: dict[str, Any], node_type: str) -> list[dict[str, Any]]:
    return [node for node in model["nodes"] if node["node_type"] == node_type]


def _node_map(model: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {node["id"]: node for node in model["nodes"]}


def _edge_set(model: dict[str, Any]) -> set[tuple[str, str, str]]:
    return {(edge["from"], edge["to"], edge["type"]) for edge in model["edges"]}


def _s0_matrix_ids(matrix: dict[str, Any]) -> set[str]:
    ids = {"S0"}
    for key in (
        "capabilities",
        "features",
        "use_cases",
        "acceptance_criteria",
        "functions",
        "gates",
    ):
        for row in matrix.get(key, []):
            if row.get("stage") == "S0":
                ids.add(row["id"])
    return ids


def _stage_row(matrix: dict[str, Any], stage: str) -> dict[str, Any]:
    for row in matrix["stages"]:
        if row["id"] == stage:
            return row
    raise KeyError(stage)


def _cycle_failures(model: dict[str, Any]) -> list[str]:
    adjacency: dict[str, list[str]] = {}
    for edge in model["edges"]:
        # produces is attribution, not a scheduling/containment dependency.
        if edge["type"] == "produces":
            continue
        adjacency.setdefault(edge["from"], []).append(edge["to"])
    color: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> str | None:
        color[node] = 1
        stack.append(node)
        for nxt in adjacency.get(node, []):
            if color.get(nxt, 0) == 1:
                start = stack.index(nxt)
                return " -> ".join(stack[start:] + [nxt])
            if color.get(nxt, 0) == 0:
                found = visit(nxt, stack)
                if found:
                    return found
        stack.pop()
        color[node] = 2
        return None

    for node in sorted(adjacency):
        if color.get(node, 0) == 0:
            found = visit(node, [])
            if found:
                return [found]
    return []


def core_checks(model: dict[str, Any], matrix: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    nodes = model.get("nodes", [])
    edges = model.get("edges", [])
    node_map = _node_map(model)
    edge_tuples = _edge_set(model)
    row_ids = beadlib.matrix_row_ids(matrix)
    source_ids = beadlib.matrix_source_ids(matrix)
    valid_refs = row_ids | source_ids
    alias_set = set(matrix.get("source_aliases", {}))

    # L-01 unique ids
    ids = [node.get("id") for node in nodes]
    dupes = sorted({str(item) for item in ids if ids.count(item) > 1})
    checks.append(_result("L-01", "Unique bead IDs", [f"duplicate: {item}" for item in dupes], f"{len(ids)} unique IDs"))

    # L-02 required fields and primitive shapes
    required = {
        "id": str,
        "node_type": str,
        "level": (int, float),
        "stage": str,
        "status": str,
        "title": str,
        "source_refs": list,
        "depends_on_ruling": list,
        "evidence_refs": list,
        "safety_bearing": bool,
        "produces_artifacts": list,
        "metadata": dict,
    }
    failures = []
    for node in nodes:
        for field, kind in required.items():
            if field not in node:
                failures.append(f"{node.get('id')} missing {field}")
            elif not isinstance(node[field], kind):
                failures.append(f"{node.get('id')} {field} has wrong type")
        if "parent_id" not in node:
            failures.append(f"{node.get('id')} missing parent_id")
        if node.get("node_type") not in beadlib.NODE_TYPES:
            failures.append(f"{node.get('id')} unknown node_type")
        if not beadlib.ID_PATTERN.fullmatch(str(node.get("id", ""))):
            failures.append(f"{node.get('id')} does not match the stable ID pattern")
        if node.get("node_type") in beadlib.NODE_LEVELS and node.get("level") != beadlib.NODE_LEVELS[node["node_type"]]:
            failures.append(f"{node.get('id')} level mismatch")
        if not node.get("source_refs"):
            failures.append(f"{node.get('id')} has empty source_refs")
    checks.append(_result("L-02", "Required bead fields and levels", failures, f"{len(nodes)} nodes shaped"))

    # L-03 source refs resolve
    failures = []
    for node in nodes:
        for ref in node.get("source_refs", []):
            if ref not in valid_refs:
                failures.append(f"{node.get('id')} -> {ref}")
    checks.append(_result("L-03", "Source refs resolve to matrix rows or source IDs", failures, f"{len(valid_refs)} valid refs"))

    # L-04 edges resolve and are typed
    failures = []
    seen = set()
    for edge in edges:
        if not isinstance(edge, dict) or not {"from", "to", "type"} <= set(edge):
            failures.append("malformed edge")
            continue
        if edge["type"] not in beadlib.EDGE_TYPES:
            failures.append(f"unknown edge type {edge['type']}")
        if edge["from"] not in node_map:
            failures.append(f"missing from {edge['from']}")
        if edge["to"] not in node_map:
            failures.append(f"missing to {edge['to']}")
        key = (edge["from"], edge["to"], edge["type"])
        if key in seen:
            failures.append(f"duplicate edge {key}")
        seen.add(key)
    checks.append(_result("L-04", "Edges resolve, are typed and unique", failures, f"{len(edges)} edges"))

    # L-05 hierarchy order and parent typing
    parent_edges = [edge for edge in edges if edge["type"] == "parent"]
    parent_by_child: dict[str, list[str]] = {}
    for edge in parent_edges:
        parent_by_child.setdefault(edge["from"], []).append(edge["to"])
    failures = []
    for node in nodes:
        expected = beadlib.EXPECTED_PARENT_TYPE[node["node_type"]]
        parents = parent_by_child.get(node["id"], [])
        if expected is None:
            if parents:
                failures.append(f"{node['id']} must not have a parent")
            if node.get("parent_id"):
                failures.append(f"{node['id']} parent_id must be null")
        else:
            if len(parents) != 1:
                failures.append(f"{node['id']} has {len(parents)} parents")
            else:
                parent = node_map.get(parents[0])
                if not parent or parent["node_type"] != expected:
                    failures.append(f"{node['id']} parent must be {expected}")
                elif parent["level"] >= node["level"]:
                    failures.append(f"{node['id']} parent level not lower")
                if node.get("parent_id") != parents[0]:
                    failures.append(f"{node['id']} parent_id disagrees with edge")
    checks.append(_result("L-05", "Hierarchy level order and parent typing", failures, f"{len(parent_edges)} parent edges"))

    # L-06 acyclic
    cycles = _cycle_failures(model)
    checks.append(_result("L-06", "Graph is acyclic", [f"cycle {item}" for item in cycles], "no cycles"))

    # L-07 full matrix coverage exactly once
    source_rows = [node.get("source_row") for node in nodes if node.get("source_row")]
    failures = []
    for matrix_id in sorted(row_ids):
        count = source_rows.count(matrix_id)
        if count != 1:
            failures.append(f"{matrix_id} represented {count} times")
    for item in sorted({row for row in source_rows if row not in row_ids}):
        failures.append(f"unknown source row {item}")
    checks.append(_result("L-07", "Every matrix row represented exactly once", failures, f"{len(row_ids)} rows"))

    # L-08 S0 source rows exactly once
    s0_ids = _s0_matrix_ids(matrix)
    failures = []
    for matrix_id in sorted(s0_ids):
        count = source_rows.count(matrix_id)
        if count != 1:
            failures.append(f"{matrix_id} represented {count} times")
    checks.append(_result("L-08", "Every S0 source row represented exactly once", failures, f"{len(s0_ids)} S0 rows"))

    # L-09 every S0 task has exactly one test case
    failures = []
    tasks = [node for node in _nodes_by_type(model, "task") if node["stage"] == "S0"]
    for task in tasks:
        children = [
            node
            for node in _nodes_by_type(model, "test_case")
            if node.get("parent_id") == task["id"]
        ]
        if len(children) != 1:
            failures.append(f"{task['id']} has {len(children)} test cases")
        elif (children[0]["id"], task["id"], "tests") not in edge_tuples:
            failures.append(f"{task['id']} test edge missing")
    if len(tasks) != 16:
        failures.append(f"expected 16 S0 tasks, found {len(tasks)}")
    checks.append(_result("L-09", "Every S0 plan task has one test case", failures, f"{len(tasks)} tasks"))

    # L-10 every AC has exactly one eval
    failures = []
    acs = _nodes_by_type(model, "acceptance_criterion")
    for ac in acs:
        evals = [node for node in _nodes_by_type(model, "eval") if (node["id"], ac["id"], "evaluates") in edge_tuples]
        if len(evals) != 1:
            failures.append(f"{ac['id']} has {len(evals)} evals")
    if len(acs) != 17:
        failures.append(f"expected 17 ACs, found {len(acs)}")
    checks.append(_result("L-10", "Every acceptance criterion has one eval", failures, f"{len(acs)} criteria"))

    # L-11 full test-first / contract-first / verification chain
    failures = []
    for task in tasks:
        index = task["metadata"].get("plan_task_index")
        if not isinstance(index, int):
            failures.append(f"{task['id']} has no plan index")
            continue
        tc_id = f"TC-S0-{index:02d}"
        step1 = f"STEP-S0-{index:02d}-1"
        step2 = f"STEP-S0-{index:02d}-2"
        step3 = f"STEP-S0-{index:02d}-3"
        step4 = f"STEP-S0-{index:02d}-4"
        step5 = f"STEP-S0-{index:02d}-5"
        fn = node_map.get(task["parent_id"], {})
        acs = sorted(
            set(task["metadata"].get("linked_acceptance_criteria", []))
            | set(fn.get("metadata", {}).get("linked_acceptance_criteria", []))
        )
        required = [
            (tc_id, step1, "test case depends on step 1"),
            (step2, step1, "step 2 depends on step 1"),
            (step2, tc_id, "step 2 depends on test case"),
            (step3, step2, "step 3 depends on step 2"),
            (step3, tc_id, "step 3 depends on test case"),
            (step4, step3, "step 4 depends on step 3"),
            (step5, step4, "step 5 depends on step 4"),
        ]
        for source, target, label in required:
            if (source, target, "depends_on") not in edge_tuples:
                failures.append(f"{label}: {source} -> {target}")
        for ac in acs:
            if (step3, f"ACC-{ac}", "depends_on") not in edge_tuples:
                failures.append(f"{step3} missing acceptance contract ACC-{ac}")
        eval_deps = [
            target
            for source, target, kind in edge_tuples
            if source == step3 and kind == "depends_on" and target.startswith("EVAL-")
        ]
        if eval_deps:
            failures.append(f"{step3} must not depend on shared eval execution nodes")
        if not acs:
            failures.append(f"{task['id']} has no linked acceptance contract")
    checks.append(_result("L-11", "Full test-first, contract-first and verification chain", failures, f"{len(tasks)} task chains"))

    # L-12 blocked children inherit stage rulings
    failures = []
    stage_nodes = {node["stage"]: node for node in _nodes_by_type(model, "stage")}
    for node in nodes:
        if node["status"] != "BLOCKED":
            continue
        stage_node = stage_nodes.get(node["stage"])
        if not stage_node:
            failures.append(f"{node['id']} has no stage node")
            continue
        expected = sorted(stage_node.get("depends_on_ruling", []))
        actual = sorted(node.get("depends_on_ruling", []))
        if expected != actual:
            failures.append(f"{node['id']} rulings {actual} != stage {expected}")
        for ruling in expected:
            if (node["id"], f"RUL-{ruling}", "blocked_by") not in edge_tuples:
                failures.append(f"{node['id']} missing blocked_by {ruling}")
    checks.append(_result("L-12", "Blocked nodes inherit every stage ruling", failures, "all blocked nodes checked"))

    # L-13 no implementation nodes in blocked stages
    forbidden = {"function", "task", "task_step", "test_case", "eval", "acceptance_criterion"}
    failures = [
        f"{node['id']} is {node['node_type']} in blocked stage {node['stage']}"
        for node in nodes
        if node["stage"] in {"S1", "S2", "S3", "S4", "S5", "S6"} and node["node_type"] in forbidden
    ]
    checks.append(_result("L-13", "No implementation nodes in blocked stages", failures, "S1-S6 definition-only"))

    # L-14 G-01 artifacts and producers, read from the matrix
    failures = []
    matrix_gate = matrix["gates"][0]
    matrix_artifacts = list(matrix_gate.get("evidence_artifacts", []))
    matrix_producers = _matrix_artifact_producers(matrix)
    if len(matrix_artifacts) != 16:
        failures.append(f"matrix gate has {len(matrix_artifacts)} artifacts, expected 16")
    if set(matrix_producers) != set(matrix_artifacts):
        failures.append("matrix producer map does not cover every gate artifact")
    gate = node_map.get("GATE-G-01")
    if not gate:
        failures.append("GATE-G-01 missing")
    else:
        artifacts = list(gate["metadata"].get("artifacts", []))
        if artifacts != matrix_artifacts:
            failures.append("gate artifact list differs from the matrix order")
        expected_ids = [beadlib.artifact_id(path) for path in matrix_artifacts]
        if list(gate["metadata"].get("artifact_ids", [])) != expected_ids:
            failures.append("gate artifact_ids differ from matrix-derived IDs")
    artifact_nodes = _nodes_by_type(model, "artifact")
    if len(artifact_nodes) != len(matrix_artifacts):
        failures.append(f"artifact bead count {len(artifact_nodes)} != {len(matrix_artifacts)}")
    for path in matrix_artifacts:
        fn = matrix_producers.get(path)
        matches = [node for node in artifact_nodes if node["metadata"].get("artifact_path") == path]
        if len(matches) != 1:
            failures.append(f"{path} has {len(matches)} artifact beads")
            continue
        node = matches[0]
        if node["metadata"].get("producer_source_id") != fn:
            failures.append(f"{path} producer is not {fn}")
        if (f"FUN-{fn}", node["id"], "produces") not in edge_tuples:
            failures.append(f"{path} missing produces edge from FUN-{fn}")
    checks.append(_result("L-14", "G-01 artifacts and producers match matrix ground truth", failures, f"{len(matrix_artifacts)} matrix artifacts"))

    # L-15 parity is file-backed (handled later)

    # L-16 matrix version and source sha
    failures = []
    if model.get("matrix_version") != matrix.get("matrix_version"):
        failures.append("matrix_version mismatch")
    sha = model.get("source", {}).get("sha256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        failures.append("source sha256 is not 64 lowercase hex characters")
    elif beadlib.MATRIX_PATH.exists() and sha != beadlib.sha256_file(beadlib.MATRIX_PATH):
        failures.append("source sha256 does not match the matrix file")
    if model.get("source", {}).get("matrix_path") != beadlib.MATRIX_RELPATH:
        failures.append("source matrix_path is not the portable relative path")
    checks.append(_result("L-16", "Matrix version and source SHA-256 recorded", failures, sha[:12] + "..."))

    # L-17 evidence aliases
    failures = []
    for node in nodes:
        for alias in node.get("evidence_refs", []):
            if alias not in alias_set:
                failures.append(f"{node['id']} uses invented alias {alias}")
            if not re.fullmatch(r"SRC-[A-Z0-9]+(?:-[A-Z0-9]+)*", alias):
                failures.append(f"{node['id']} malformed alias {alias}")
    checks.append(_result("L-17", "No invented evidence aliases", failures, f"{len(alias_set)} registered aliases"))

    # L-18 banned tokens is file-backed

    # L-19 status vocabulary
    failures = []
    counts = {status: 0 for status in beadlib.STATUS_VALUES}
    for node in nodes:
        if node.get("status") not in beadlib.STATUS_VALUES:
            failures.append(f"{node['id']} status {node.get('status')}")
        else:
            counts[node["status"]] += 1
    if counts["DONE"] != 0:
        failures.append(f"DONE count is {counts['DONE']}, expected 0")
    for required_status in ("READY", "BLOCKED", "DRAFT", "DECISION-REQUIRED"):
        if counts[required_status] == 0:
            failures.append(f"{required_status} is never used")
    checks.append(_result("L-19", "Statuses are valid and no bead claims DONE", failures, json.dumps(counts, sort_keys=True)))

    # L-20 stage statuses and rulings
    failures = []
    stages = _nodes_by_type(model, "stage")
    if len(stages) != 7:
        failures.append(f"stage count {len(stages)}")
    for stage in stages:
        expected = "READY" if stage["stage"] == "S0" else "BLOCKED"
        if stage["status"] != expected:
            failures.append(f"{stage['id']} status {stage['status']} expected {expected}")
        row = _stage_row(matrix, stage["stage"])
        if sorted(stage.get("depends_on_ruling", [])) != sorted(row.get("depends_on_ruling", [])):
            failures.append(f"{stage['id']} rulings differ from matrix")
    checks.append(_result("L-20", "S0 READY, S1-S6 BLOCKED, rulings inherited", failures, "7 stages"))

    # L-21 open rulings
    failures = []
    rulings = _nodes_by_type(model, "ruling")
    expected_rulings = [f"R-{number:02d}" for number in range(1, 7)]
    if sorted(node["source_row"] for node in rulings) != expected_rulings:
        failures.append("ruling IDs are not R-01..R-06")
    for ruling in rulings:
        if ruling["status"] != "DECISION-REQUIRED":
            failures.append(f"{ruling['id']} status is not DECISION-REQUIRED")
        if ruling["metadata"].get("decision_status") != "OPEN":
            failures.append(f"{ruling['id']} is not OPEN")
    checks.append(_result("L-21", "Six rulings remain OPEN decision nodes", failures, f"{len(rulings)} rulings"))

    # L-22 S1 module depth
    failures = []
    s1_modules = [node for node in _nodes_by_type(model, "module") if node["stage"] == "S1"]
    s1_features = [node for node in _nodes_by_type(model, "feature") if node["stage"] == "S1"]
    s1_subfeatures = [node for node in _nodes_by_type(model, "subfeature") if node["stage"] == "S1"]
    s1_behaviors = [node for node in _nodes_by_type(model, "behavior") if node["stage"] == "S1"]
    if len(s1_modules) != 8:
        failures.append(f"modules {len(s1_modules)}")
    if len(s1_features) != 10:
        failures.append(f"features {len(s1_features)}")
    if len(s1_subfeatures) != 10:
        failures.append(f"subfeatures {len(s1_subfeatures)}")
    if len(s1_behaviors) != 10:
        failures.append(f"behaviors {len(s1_behaviors)}")
    for node in s1_modules + s1_features + s1_subfeatures + s1_behaviors:
        if node["status"] != "BLOCKED":
            failures.append(f"{node['id']} is not BLOCKED")
    checks.append(_result("L-22", "S1 has modules and definition-only subfeatures", failures, "8 modules, 10/10 definitions"))

    # L-23 S2-S6 definition-only
    failures = []
    for stage in ("S2", "S3", "S4", "S5", "S6"):
        features = [node for node in _nodes_by_type(model, "feature") if node["stage"] == stage]
        subfeatures = [node for node in _nodes_by_type(model, "subfeature") if node["stage"] == stage]
        behaviors = [node for node in _nodes_by_type(model, "behavior") if node["stage"] == stage]
        if len(subfeatures) != len(features):
            failures.append(f"{stage} subfeatures {len(subfeatures)} != features {len(features)}")
        if len(behaviors) != len(features):
            failures.append(f"{stage} behaviors {len(behaviors)} != features {len(features)}")
        for node in features + subfeatures + behaviors:
            if node["status"] != "BLOCKED":
                failures.append(f"{node['id']} is not BLOCKED")
    checks.append(_result("L-23", "S2-S6 are definition-only and blocked", failures, "no implementation nodes"))

    # L-24 exact test commands parsed from the implementation plan
    failures = []
    plan_tasks = beadlib.load_plan_tasks()
    tasks_by_index = {
        node["metadata"].get("plan_task_index"): node
        for node in _nodes_by_type(model, "task")
        if node["stage"] == "S0"
    }
    for plan in plan_tasks:
        task = tasks_by_index.get(plan["index"])
        if not task:
            failures.append(f"Task {plan['index']} missing")
            continue
        tc = node_map.get(f"TC-S0-{plan['index']:02d}")
        if not tc:
            failures.append(f"Task {plan['index']} test case missing")
            continue
        if tc["metadata"].get("test_commands") != plan["test_commands"]:
            failures.append(f"{tc['id']} commands differ from the plan")
        if tc["metadata"].get("test_command") != plan["test_commands"][0]:
            failures.append(f"{tc['id']} primary command differs from the plan")
        if tc.get("evidence_class") != "not_run":
            failures.append(f"{tc['id']} top-level evidence_class is not not_run")
    checks.append(_result("L-24", "Every test case carries the exact plan commands", failures, f"{len(plan_tasks)} plan tasks"))

    # L-25 exact eval fields
    failures = []
    ac_rows = {row["id"]: row for row in matrix["acceptance_criteria"]}
    for ac in _nodes_by_type(model, "acceptance_criterion"):
        acid = ac["source_row"]
        row = ac_rows.get(acid)
        evals = [node for node in _nodes_by_type(model, "eval") if node["metadata"].get("acceptance_criterion") == acid]
        if not row or len(evals) != 1:
            failures.append(f"{acid} eval coverage")
            continue
        ev = evals[0]
        meta = ev["metadata"]
        if meta.get("check") != row.get("check"):
            failures.append(f"{acid} check mismatch")
        if meta.get("failure_witness") != row.get("failure_witness"):
            failures.append(f"{acid} failure witness mismatch")
        if meta.get("eval_level") != row.get("eval_level"):
            failures.append(f"{acid} eval level mismatch")
        if meta.get("safety_bearing") != row.get("safety_bearing"):
            failures.append(f"{acid} safety flag mismatch")
        if ev.get("evidence_class") not in beadlib.EVIDENCE_CLASSES:
            failures.append(f"{acid} invalid evidence class")
        if meta.get("intended_evidence_class") not in beadlib.EVIDENCE_CLASSES:
            failures.append(f"{acid} invalid intended evidence class")
        elif meta.get("intended_evidence_class") != beadlib.INTENDED_EVIDENCE_CLASS[acid]:
            failures.append(f"{acid} intended evidence class differs from the documented mapping")
        if acid.startswith("AC-") and meta.get("intended_evidence_class") == "isolated_os":
            failures.append(f"{acid} claims isolated_os without a VM/container run")
        if ev.get("eval_level") != "L2":
            failures.append(f"{acid} eval level is not L2")
    checks.append(_result("L-25", "Every eval has exact check, witness, level and evidence class", failures, "17 evals"))

    # L-26 artifact path mapping from the matrix gate
    failures = []
    matrix_artifacts = list(matrix["gates"][0].get("evidence_artifacts", []))
    artifact_paths = sorted(
        node["metadata"].get("artifact_path", "") for node in _nodes_by_type(model, "artifact")
    )
    if artifact_paths != sorted(matrix_artifacts):
        failures.append("artifact path set differs from the matrix gate")
    checks.append(_result("L-26", "Artifact paths equal the matrix G-01 list", failures, f"{len(matrix_artifacts)} paths"))

    # L-33 exact plan step titles
    failures = []
    plan_tasks = beadlib.load_plan_tasks()
    for plan in plan_tasks:
        for number, step_title in enumerate(plan["steps"], start=1):
            step = node_map.get(f"STEP-S0-{plan['index']:02d}-{number}")
            if not step:
                failures.append(f"Task {plan['index']} step {number} missing")
                continue
            if step["metadata"].get("step_title") != step_title:
                failures.append(f"{step['id']} step_title differs from the plan")
            if step["title"] != f"Task {plan['index']} step {number}: {step_title}":
                failures.append(f"{step['id']} title differs from the plan step title")
            expected_checkbox = f"- [ ] Step {number}: {step_title}"
            if step["metadata"].get("checkbox") != expected_checkbox:
                failures.append(f"{step['id']} checkbox differs from the plan")
    checks.append(_result("L-33", "Step titles and checkboxes match the implementation plan", failures, f"{len(plan_tasks)} tasks"))

    # L-38 no cross-task implementation inversion
    failures = []
    for plan in plan_tasks:
        index = plan["index"]
        step3 = f"STEP-S0-{index:02d}-3"
        own_tc = f"TC-S0-{index:02d}"
        own_prefix = f"STEP-S0-{index:02d}-"
        for source, target, kind in edge_tuples:
            if source != step3 or kind != "depends_on":
                continue
            if target.startswith("EVAL-"):
                failures.append(f"{step3} depends on shared eval {target}")
            elif target.startswith("TC-") and target != own_tc:
                failures.append(f"{step3} depends on foreign test {target}")
            elif target.startswith("STEP-S0-") and not target.startswith(own_prefix):
                failures.append(f"{step3} depends on foreign step {target}")
    checks.append(_result("L-38", "No cross-task implementation inversions", failures, f"{len(plan_tasks)} implementation steps"))

    # L-39 transitive implementation/verification closure
    failures = []
    dep_map: dict[str, list[str]] = {}
    for edge in edges:
        if edge["type"] == "depends_on":
            dep_map.setdefault(edge["from"], []).append(edge["to"])

    def closure(start: str) -> set[str]:
        seen: set[str] = set()
        stack = list(dep_map.get(start, []))
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(dep_map.get(current, []))
        return seen

    matrix_functions = {row["id"]: row for row in matrix["functions"]}
    artifact_nodes = _nodes_by_type(model, "artifact")
    for artifact in artifact_nodes:
        producer = artifact["metadata"].get("producer_source_id")
        plan = beadlib.PLAN_TASK_BY_FUNCTION.get(producer)
        if not plan:
            failures.append(f"{artifact['id']} has unknown producer {producer}")
            continue
        step4 = f"STEP-S0-{plan['index']:02d}-4"
        step5 = f"STEP-S0-{plan['index']:02d}-5"
        reachable = closure(artifact["id"])
        if step4 not in reachable:
            failures.append(f"{artifact['id']} does not reach producer verification {step4}")
        if step5 not in reachable:
            failures.append(f"{artifact['id']} does not reach producer commit {step5}")
    for ev in _nodes_by_type(model, "eval"):
        acid = ev["metadata"].get("acceptance_criterion")
        reachable = closure(ev["id"])
        for fn in matrix_functions:
            if acid not in matrix_functions[fn].get("links", []):
                continue
            plan = beadlib.PLAN_TASK_BY_FUNCTION[fn]
            step4 = f"STEP-S0-{plan['index']:02d}-4"
            tc = f"TC-S0-{plan['index']:02d}"
            if step4 not in reachable:
                failures.append(f"{ev['id']} does not depend on verification {step4}")
            if tc not in reachable:
                failures.append(f"{ev['id']} does not depend on test {tc}")
    gate_id = "GATE-G-01"
    gate_reachable = closure(gate_id)
    artifact_ids = {node["id"] for node in artifact_nodes}
    eval_ids = {node["id"] for node in _nodes_by_type(model, "eval")}
    if not artifact_ids <= gate_reachable:
        failures.append("gate does not reach every artifact")
    if not eval_ids <= gate_reachable:
        failures.append("gate does not reach every eval")
    all_step3 = {f"STEP-S0-{plan['index']:02d}-3" for plan in plan_tasks}
    all_step4 = {f"STEP-S0-{plan['index']:02d}-4" for plan in plan_tasks}
    all_step5 = {f"STEP-S0-{plan['index']:02d}-5" for plan in plan_tasks}
    if not all_step3 <= gate_reachable:
        failures.append("gate closure does not include every implementation step")
    if not all_step4 <= gate_reachable:
        failures.append("gate closure does not include every verification step")
    if not all_step5 <= gate_reachable:
        failures.append("gate closure does not include all 16 commit steps")
    for artifact in artifact_nodes:
        if artifact["id"] not in gate_reachable:
            failures.append(f"gate does not reach {artifact['id']}")
    checks.append(_result("L-39", "Artifacts, evals and gate reach implementation, verification and all commits", failures, f"{len(artifact_nodes)} artifacts, {len(plan_tasks)} commits"))

    # L-27 to L-32 are file-backed

    # L-31 counts
    computed = {node_type: 0 for node_type in beadlib.NODE_TYPES}
    for node in nodes:
        computed[node["node_type"]] += 1
    failures = []
    if model.get("counts") != computed:
        failures.append("counts object differs from node tally")
    for node_type, expected in beadlib.EXPECTED_COUNTS.items():
        if computed.get(node_type) != expected:
            failures.append(f"{node_type} {computed.get(node_type)} != {expected}")
    if len(nodes) != beadlib.EXPECTED_TOTAL_NODES:
        failures.append(f"total {len(nodes)} != {beadlib.EXPECTED_TOTAL_NODES}")
    checks.append(_result("L-31", "Declared hierarchy counts match", failures, json.dumps(computed, sort_keys=True)))

    # L-34 source row uniqueness
    failures = []
    seen_rows: dict[str, int] = {}
    for node in nodes:
        row = node.get("source_row")
        if row:
            seen_rows[row] = seen_rows.get(row, 0) + 1
    for row, count in sorted(seen_rows.items()):
        if count != 1:
            failures.append(f"{row} appears {count} times as source_row")
    checks.append(_result("L-34", "Source rows are unique", failures, f"{len(seen_rows)} primary rows"))

    # L-35 no completion claim anywhere
    failures = []
    for node in nodes:
        if node.get("status") == "DONE":
            failures.append(f"{node['id']} is DONE")
        if node.get("metadata", {}).get("completed") is True:
            failures.append(f"{node['id']} claims completed")
    checks.append(_result("L-35", "No bead claims implementation completion", failures, "zero completion claims"))

    return checks


def file_checks(root: Path, model: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    nodes = model["nodes"]
    edges = model["edges"]
    node_map = _node_map(model)

    # L-15 JSON / CSV / JSONL parity
    failures = []
    try:
        jsonl_nodes = _read_jsonl(root / "beads.jsonl")
        csv_rows = _read_csv(root / "beads.csv")
    except FileNotFoundError as exc:
        failures.append(str(exc))
        jsonl_nodes = []
        csv_rows = []
    if len(jsonl_nodes) != len(nodes):
        failures.append(f"jsonl rows {len(jsonl_nodes)} != nodes {len(nodes)}")
    if len(csv_rows) != len(nodes):
        failures.append(f"csv rows {len(csv_rows)} != nodes {len(nodes)}")
    jsonl_by_id = {row.get("id"): row for row in jsonl_nodes}
    csv_by_id = {row.get("id"): row for row in csv_rows}
    for node in nodes:
        if jsonl_by_id.get(node["id"]) != node:
            failures.append(f"{node['id']} jsonl mismatch")
        row = csv_by_id.get(node["id"])
        if not row:
            failures.append(f"{node['id']} csv missing")
            continue
        for field in ("node_type", "stage", "status", "title"):
            if row.get(field) != str(node.get(field)):
                failures.append(f"{node['id']} csv {field} mismatch")
        if row.get("level") != str(node.get("level")):
            failures.append(f"{node['id']} csv level mismatch")
        if row.get("parent_id", "") != (node.get("parent_id") or ""):
            failures.append(f"{node['id']} csv parent mismatch")
        if row.get("source_row", "") != (node.get("source_row") or ""):
            failures.append(f"{node['id']} csv source_row mismatch")
        if row.get("evidence_class", "") != (node.get("evidence_class") or ""):
            failures.append(f"{node['id']} csv evidence_class mismatch")
        if row.get("eval_level", "") != (node.get("eval_level") or ""):
            failures.append(f"{node['id']} csv eval_level mismatch")
        if row.get("target_path", "") != (node.get("target_path") or ""):
            failures.append(f"{node['id']} csv target_path mismatch")
        if row.get("safety_bearing") != ("true" if node.get("safety_bearing") else "false"):
            failures.append(f"{node['id']} csv safety_bearing mismatch")
        for field in ("source_refs", "depends_on_ruling", "evidence_refs", "produces_artifacts"):
            if row.get(field, "") != "|".join(node.get(field, [])):
                failures.append(f"{node['id']} csv {field} mismatch")
        try:
            if json.loads(row.get("metadata_json", "{}")) != node.get("metadata", {}):
                failures.append(f"{node['id']} csv metadata mismatch")
        except json.JSONDecodeError:
            failures.append(f"{node['id']} csv metadata is not JSON")
    checks.append(_result("L-15", "JSON, CSV and JSONL parity", failures, f"{len(nodes)} rows in all three formats"))

    # L-18 banned tokens across every package-owned text file
    failures = []
    scanned = 0
    for path in _text_files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        for name, hit in beadlib.banned_hits(text):
            failures.append(f"{path.name}: {name}")
    detail = f"{scanned} files scanned"
    checks.append(_result("L-18", "No banned tokens in package files", failures, detail))

    # L-27 test matrix JSON/CSV parity and plan/model fidelity
    failures = []
    try:
        tm = _read_json(root / "test-matrix.json")
        tm_csv = _read_csv(root / "test-matrix.csv")
        plan_tasks = beadlib.load_plan_tasks()
        if len(tm.get("tasks", [])) != 16:
            failures.append("test-matrix tasks != 16")
        if len(tm.get("evals", [])) != 17:
            failures.append("test-matrix evals != 17")
        if len(tm_csv) != 33:
            failures.append("test-matrix CSV rows != 33")
        task_by_id = {row["id"]: row for row in tm.get("tasks", [])}
        eval_by_id = {row["id"]: row for row in tm.get("evals", [])}
        for plan in plan_tasks:
            row = task_by_id.get(f"TC-S0-{plan['index']:02d}")
            if not row:
                failures.append(f"test-matrix Task {plan['index']} missing")
                continue
            if row.get("test_commands") != plan["test_commands"]:
                failures.append(f"test-matrix Task {plan['index']} commands differ from plan")
            if row.get("test_command") != plan["test_commands"][0]:
                failures.append(f"test-matrix Task {plan['index']} primary command differs")
            if row.get("evidence_class") != "not_run":
                failures.append(f"test-matrix Task {plan['index']} evidence class is not not_run")
        for ac in _nodes_by_type(model, "acceptance_criterion"):
            acid = ac["source_row"]
            row = eval_by_id.get(f"EVAL-{acid}")
            ev = node_map.get(f"EVAL-{acid}")
            if not row or not ev:
                failures.append(f"test-matrix eval {acid} missing")
                continue
            for field in ("check", "failure_witness"):
                if row.get(field) != ev["metadata"].get(field):
                    failures.append(f"test-matrix eval {acid} {field} mismatch")
            if row.get("intended_evidence_class") != ev["metadata"].get("intended_evidence_class"):
                failures.append(f"test-matrix eval {acid} intended evidence mismatch")

        expected_rows = []
        for row in tm.get("tasks", []):
            expected_rows.append(
                {
                    "record_type": "test_case",
                    "id": row["id"],
                    "function_id": row["function_id"],
                    "task_id": row["task_id"],
                    "test_case_id": row["id"],
                    "test_command": row["test_command"],
                    "test_commands": "|".join(row["test_commands"]),
                    "acceptance_criteria": "|".join(row["acceptance_criteria"]),
                    "eval_ids": "|".join(row["eval_ids"]),
                    "evidence_class": row["evidence_class"],
                    "intended_evidence_class": "",
                    "status": row["status"],
                    "check": "",
                    "failure_witness": "",
                }
            )
        for row in tm.get("evals", []):
            expected_rows.append(
                {
                    "record_type": "eval",
                    "id": row["id"],
                    "function_id": row["function_id"],
                    "task_id": row["task_id"],
                    "test_case_id": row["primary_test_case_id"],
                    "test_command": "",
                    "test_commands": "",
                    "acceptance_criteria": row["acceptance_criterion"],
                    "eval_ids": row["id"],
                    "evidence_class": row["evidence_class"],
                    "intended_evidence_class": row["intended_evidence_class"],
                    "status": row["status"],
                    "check": row["check"],
                    "failure_witness": row["failure_witness"],
                }
            )
        if tm_csv != expected_rows:
            for index, (actual, expected) in enumerate(zip(tm_csv, expected_rows)):
                if actual != expected:
                    differing = sorted(
                        key for key in set(actual) | set(expected) if actual.get(key) != expected.get(key)
                    )
                    failures.append(f"test-matrix CSV row {index} differs in {differing}")
                    break
            if len(tm_csv) != len(expected_rows):
                failures.append("test-matrix CSV row count differs from JSON")
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as exc:
        failures.append(str(exc))
    checks.append(_result("L-27", "Test matrix JSON/CSV and plan/model parity", failures, "16 tasks and 17 evals"))

    # L-28 github payload offline, field-complete and body-complete
    failures = []
    try:
        payload = _read_json(root / "github-items.json")
        sync = payload.get("sync") or {}
        if sync.get("network_required") is not False:
            failures.append("network_required is not false")
        if sync.get("live_api_calls") != 0:
            failures.append("live_api_calls is not 0")
        expected_nodes = [node for node in nodes if node["node_type"] != "artifact"]
        item_by_id = {item.get("id"): item for item in payload.get("items", [])}
        expected_ids = {node["id"] for node in expected_nodes}
        if set(item_by_id) != expected_ids:
            failures.append(f"item IDs differ by {len(expected_ids ^ set(item_by_id))}")
        if payload.get("item_count") != len(payload.get("items", [])):
            failures.append("item_count mismatch")
        deps_by_node: dict[str, list[str]] = {}
        blocked_by: dict[str, list[str]] = {}
        produces_by_node: dict[str, list[str]] = {}
        for edge in edges:
            if edge["type"] == "depends_on":
                deps_by_node.setdefault(edge["from"], []).append(edge["to"])
            elif edge["type"] == "blocked_by":
                blocked_by.setdefault(edge["from"], []).append(edge["to"])
            elif edge["type"] == "produces":
                produces_by_node.setdefault(edge["from"], []).append(edge["to"])
        related_maps = beadlib.github_related_maps(nodes)
        for node in expected_nodes:
            item = item_by_id.get(node["id"])
            if not item:
                continue
            labels = [
                f"bead:{node['node_type']}",
                f"stage:{node['stage'].lower()}",
                f"status:{node['status'].lower()}",
            ]
            if node["node_type"] == "ruling":
                labels.append("decision-required")
            if node["status"] == "BLOCKED":
                labels.append("blocked")
            evals, tests = beadlib.github_related(node, related_maps)
            expected_body = beadlib.github_item_body(
                node,
                dependencies=deps_by_node.get(node["id"], []),
                blocked_by=blocked_by.get(node["id"], []),
                produces=produces_by_node.get(node["id"], []),
                evals=evals,
                tests=tests,
            )
            expected_fields = {
                "title": f"[{node['node_type']}] {node['title']}",
                "labels": labels,
                "state": "open",
                "stage": node["stage"],
                "status": node["status"],
                "source_row": node["source_row"],
                "source_refs": node["source_refs"],
                "body_markdown": expected_body,
            }
            for field, expected in expected_fields.items():
                if item.get(field) != expected:
                    failures.append(f"{node['id']} github {field} mismatch")
            if node["node_type"] in {"eval", "test_case", "task", "function", "acceptance_criterion"}:
                body = item.get("body_markdown", "")
                if node["node_type"] in {"eval", "test_case"} and "Eval check:" not in body and "Test command:" not in body:
                    failures.append(f"{node['id']} github body lacks eval/test evidence")
        serialized = beadlib.stable_json(payload)
        for name, hit in beadlib.banned_hits(serialized):
            failures.append(f"github payload {name}")
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as exc:
        failures.append(str(exc))
    checks.append(_result("L-28", "GitHub payload is offline, field-complete and body-complete", failures, f"{len(expected_nodes) if 'expected_nodes' in locals() else 0} items"))

    # L-37 portable Beads graph plan completeness and parity
    failures = []
    try:
        plan = _read_json(root / "beads-import.json")
        node_map = _node_map(model)
        children: dict[str, list[str]] = {}
        outgoing: dict[str, list[dict[str, str]]] = {}
        for edge in model["edges"]:
            outgoing.setdefault(edge["from"], []).append(edge)
            if edge["type"] == "parent":
                children.setdefault(edge["to"], []).append(edge["from"])
        for values in children.values():
            values.sort()

        if plan.get("kind") != "aep-resource-governor-beads-graph-plan":
            failures.append("wrong kind")
        validation = plan.get("validation") or {}
        if validation.get("status") != "UNPROBED" or validation.get("live_validated") is not False:
            failures.append("plan does not declare UNPROBED / not live-validated")
        if validation.get("bd_called") is not False:
            failures.append("plan claims bd was called")
        plan_nodes = plan.get("nodes", [])
        if len(plan_nodes) != len(nodes):
            failures.append(f"node count {len(plan_nodes)} != {len(nodes)}")
        plan_by_id = {item.get("key"): item for item in plan_nodes}
        if set(plan_by_id) != set(node_map):
            failures.append(f"node keys differ by {len(set(plan_by_id) ^ set(node_map))}")
        artifact_keys = {
            node["id"] for node in nodes if node["node_type"] == "artifact"
        }
        if not artifact_keys <= set(plan_by_id):
            failures.append("artifacts are missing from the import plan")
        for node in nodes:
            item = plan_by_id.get(node["id"])
            if not item:
                continue
            external_ref = f"aep-rg-v2:{node['id']}"
            expected_children = children.get(node["id"], [])
            expected_outgoing = sorted(
                outgoing.get(node["id"], []), key=lambda edge: (edge["type"], edge["to"])
            )
            expected_blocking = sorted(
                [
                    {"key": edge["to"], "relation": "blocked_by"}
                    for edge in expected_outgoing
                    if edge["type"] == "blocked_by"
                ]
                + [
                    {"key": edge["to"], "relation": "depends_on"}
                    for edge in expected_outgoing
                    if edge["type"] == "depends_on"
                ],
                key=lambda entry: (entry["relation"], entry["key"]),
            )
            expected_labels = [
                "aep-rg-v2",
                f"bead:{node['node_type']}",
                f"stage:{node['stage'].lower()}",
                f"status:{node['status'].lower()}",
            ]
            checks_to_run = [
                (item.get("key") == node["id"], "key"),
                (item.get("title") == f"[{node['node_type']}] {node['title']}", "title"),
                (item.get("external_ref") == external_ref, "external_ref"),
                (item.get("type") == beadlib.BEADS_ISSUE_TYPE[node["node_type"]], "type"),
                (item.get("priority") == beadlib.beads_priority(node), "priority"),
                (item.get("status") == node["status"], "status"),
                (item.get("parent_key") == node["parent_id"], "parent_key"),
                (item.get("child_keys") == expected_children, "child_keys"),
                (item.get("blocking_dependencies") == expected_blocking, "blocking_dependencies"),
                (
                    item.get("depends_on")
                    == [
                        edge["to"]
                        for edge in expected_outgoing
                        if edge["type"] == "depends_on"
                    ],
                    "depends_on",
                ),
                (item.get("labels") == expected_labels, "labels"),
                (item.get("source_row") == node["source_row"], "source_row"),
                (item.get("source_refs") == node["source_refs"], "source_refs"),
            ]
            for ok, label in checks_to_run:
                if not ok:
                    failures.append(f"{node['id']} {label} mismatch")
            meta = (item.get("metadata") or {}).get("aep_rg_v2", {})
            for field, expected in (
                ("key", external_ref),
                ("bead_id", node["id"]),
                ("node_type", node["node_type"]),
                ("level", node["level"]),
                ("stage", node["stage"]),
                ("status", node["status"]),
                ("matrix_version", model["matrix_version"]),
            ):
                if meta.get(field) != expected:
                    failures.append(f"{node['id']} metadata.{field} mismatch")
            description = item.get("description") or ""
            if external_ref not in description:
                failures.append(f"{node['id']} description lacks external_ref")
            if not description.rstrip().endswith(node["title"]):
                failures.append(f"{node['id']} description lacks the node title")
            if "<!-- aep-rg-v2:begin" not in description or "aep-rg-v2:end -->" not in description:
                failures.append(f"{node['id']} description lacks machine block")
            else:
                block = description.split("<!-- aep-rg-v2:begin\n", 1)[1].split("\naep-rg-v2:end -->", 1)[0]
                try:
                    machine = json.loads(block)
                    claimed = machine.pop("content_hash", "")
                    expected_machine = {
                        "schema": "aep-rg-v2/1",
                        "key": external_ref,
                        "bead_id": node["id"],
                        "node_type": node["node_type"],
                        "level": node["level"],
                        "stage": node["stage"],
                        "status": node["status"],
                        "parent": node["parent_id"],
                        "depends_on_ruling": sorted(node["depends_on_ruling"]),
                        "edges": [
                            {"type": edge["type"], "to": edge["to"]}
                            for edge in expected_outgoing
                        ],
                        "source_row": node["source_row"],
                        "source_refs": sorted(node["source_refs"]),
                        "matrix_version": model["matrix_version"],
                    }
                    digest = "sha256:" + beadlib.sha256_bytes(
                        _canonical_json(expected_machine).encode("utf-8")
                    )
                    if claimed != digest:
                        failures.append(f"{node['id']} description content_hash mismatch")
                    if machine != expected_machine:
                        failures.append(f"{node['id']} description machine block differs from beads.json")
                    if meta.get("content_hash") != claimed:
                        failures.append(f"{node['id']} metadata content_hash mismatch")
                except (json.JSONDecodeError, KeyError, IndexError):
                    failures.append(f"{node['id']} description machine block is invalid")

        plan_edges = plan.get("edges", [])
        if len(plan_edges) != len(model["edges"]):
            failures.append(f"edge count {len(plan_edges)} != {len(model['edges'])}")
        actual_edges = {
            (edge.get("from"), edge.get("to"), edge.get("canonical_type")): edge
            for edge in plan_edges
        }
        for edge in model["edges"]:
            key = (edge["from"], edge["to"], edge["type"])
            projected = actual_edges.get(key)
            if not projected:
                failures.append(f"edge missing {key}")
                continue
            expected_type = (
                "parent-child"
                if edge["type"] == "parent"
                else "blocks"
                if edge["type"] in {"blocked_by", "depends_on"}
                else "validates"
                if edge["type"] in {"tests", "evaluates", "satisfies"}
                else "related"
            )
            if projected.get("type") != expected_type:
                failures.append(f"edge type mismatch {key}")
            expected_native = edge["type"] in {"parent", "blocked_by", "depends_on"}
            if projected.get("native") is not expected_native:
                failures.append(f"edge native flag mismatch {key}")
        graph = plan.get("graph") or {}
        if graph.get("nodes") != len(nodes):
            failures.append("graph.nodes mismatch")
        if graph.get("canonical_edges") != len(model["edges"]):
            failures.append("graph.canonical_edges mismatch")
        if graph.get("projected_edges") != len(plan_edges):
            failures.append("graph.projected_edges mismatch")
        if graph.get("includes_artifacts") is not True:
            failures.append("graph.includes_artifacts is not true")
        expected_stage_counts: dict[str, int] = {}
        for node in nodes:
            expected_stage_counts[node["stage"]] = expected_stage_counts.get(node["stage"], 0) + 1
        if graph.get("stage_counts") != dict(sorted(expected_stage_counts.items())):
            failures.append("graph.stage_counts mismatch")
        if graph.get("recommended_chunking") != "per-stage":
            failures.append("graph.recommended_chunking mismatch")
    except (FileNotFoundError, json.JSONDecodeError, KeyError, IndexError) as exc:
        failures.append(str(exc))
    checks.append(_result("L-37", "Beads import plan covers 521 nodes and remains UNPROBED", failures, f"{len(nodes)} nodes, {len(model['edges'])} edges"))

    # L-29 recursive schema validation
    failures = []
    try:
        schema = _read_json(root / "bead.schema.json")
        if not isinstance(schema, dict):
            failures.append("schema is not an object")
        else:
            disk_model = _read_json(root / "beads.json")
            failures.extend(validate_schema(disk_model, schema, schema))
            node_def = schema.get("$defs", {}).get("bead", {})
            if set(node_def.get("properties", {}).get("status", {}).get("enum", [])) != set(beadlib.STATUS_VALUES):
                failures.append("schema status enum mismatch")
            if set(node_def.get("properties", {}).get("node_type", {}).get("enum", [])) != set(beadlib.NODE_TYPES):
                failures.append("schema node_type enum mismatch")
            if node_def.get("additionalProperties") is not False:
                failures.append("bead schema is not fail-closed")
    except (FileNotFoundError, json.JSONDecodeError, KeyError, ValueError) as exc:
        failures.append(str(exc))
    checks.append(_result("L-29", "Beads document validates recursively against bead.schema.json", failures, "recursive schema subset"))

    # L-30 public artifact hygiene, specific to generated surfaces
    failures = []
    public = [
        "beads.json",
        "beads.csv",
        "beads.jsonl",
        "test-matrix.json",
        "test-matrix.csv",
        "github-items.json",
        "beads-import.json",
        "README.md",
        "ARCHITECTURE.md",
        "ACCEPTANCE.md",
        "ROLLBACK.md",
        "validate.sh",
    ]
    for name in public:
        path = root / name
        if not path.exists():
            failures.append(f"{name} missing")
            continue
        text = path.read_text(encoding="utf-8")
        for pattern_name, hit in beadlib.banned_hits(text):
            failures.append(f"{name}: {pattern_name}")
        if "source" in text and "matrix_path" in text:
            if beadlib.MATRIX_RELPATH not in text:
                failures.append(f"{name} source path is not portable")
    parent_report = root / "validation-parent-roadmap-report.json"
    if parent_report.exists():
        for pattern_name, hit in beadlib.banned_hits(parent_report.read_text(encoding="utf-8")):
            failures.append(f"{parent_report.name}: {pattern_name}")
    try:
        disk_model = _read_json(root / "beads.json")
    except (FileNotFoundError, json.JSONDecodeError):
        disk_model = {"nodes": []}
    for node in disk_model.get("nodes", []):
        target = node.get("target_path")
        if target and target.startswith("/"):
            failures.append(f"{node.get('id')} target_path is absolute")
    checks.append(_result("L-30", "Public artifacts contain no private path, host, PID, UUID or endpoint", failures, f"{len(public)} public surfaces"))

    # L-36 bytecode and cache artifacts must never be packaged
    failures = []
    cache_names = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
    bytecode_suffixes = {".pyc", ".pyo"}
    for path in sorted(root.rglob("*")):
        if path.name in cache_names:
            failures.append(f"cache directory: {path.relative_to(root)}")
        elif path.is_file() and path.suffix in bytecode_suffixes:
            failures.append(f"bytecode file: {path.relative_to(root)}")
    checks.append(_result("L-36", "No package bytecode or cache artifacts", failures, "no bytecode or cache artifacts"))

    # L-32 documentation completeness
    failures = []
    required_docs = {
        "README.md": ("Canonical hierarchy", "Regenerate"),
        "ARCHITECTURE.md": ("Graph model", "Portability"),
        "ACCEPTANCE.md": ("machine-checkable", "PAC-"),
        "ROLLBACK.md": ("deletion", "tracking directory"),
        "REVIEW_CLOSURE.md": ("APPROVED-WITH-CHANGES", "M-01", "m-06"),
    }
    for name, needles in required_docs.items():
        path = root / name
        if not path.exists():
            failures.append(f"{name} missing")
            continue
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle not in text:
                failures.append(f"{name} missing {needle}")
    checks.append(_result("L-32", "Required documentation is present and explicit", failures, f"{len(required_docs)} documents"))

    return checks


# ------------------------------------------------------------------- self-test


def _find(model: dict[str, Any], node_type: str, stage: str | None = None) -> dict[str, Any]:
    for node in model["nodes"]:
        if node["node_type"] == node_type and (stage is None or node["stage"] == stage):
            return node
    raise KeyError((node_type, stage))


def _remove_node(model: dict[str, Any], node_id: str) -> None:
    model["nodes"] = [node for node in model["nodes"] if node["id"] != node_id]
    model["edges"] = [
        edge for edge in model["edges"] if edge["from"] != node_id and edge["to"] != node_id
    ]


def run_self_test(model: dict[str, Any], matrix: dict[str, Any], root: Path) -> dict[str, Any]:
    baseline = core_checks(model, matrix) + file_checks(root, model)
    baseline_failures = [check["id"] for check in baseline if check["status"] != "PASS"]
    if baseline_failures:
        return {
            "expected": beadlib.EXPECTED_MUTATION_TESTS,
            "rejected": 0,
            "result": "FAIL",
            "detail": f"baseline is not clean: {baseline_failures}",
            "mutations": [],
        }

    mutations: list[tuple[str, Callable[[dict[str, Any]], None]]] = []

    def duplicate_id(m: dict[str, Any]) -> None:
        m["nodes"].append(copy.deepcopy(m["nodes"][0]))

    def dangling_source_ref(m: dict[str, Any]) -> None:
        _find(m, "capability")["source_refs"].append("NOPE-999")

    def dangling_edge(m: dict[str, Any]) -> None:
        m["edges"].append({"from": "MISSING-A", "to": "MISSING-B", "type": "depends_on"})

    def hierarchy_inversion(m: dict[str, Any]) -> None:
        feature = _find(m, "feature", "S0")
        feature["parent_id"] = "STG-S0"

    def cycle(m: dict[str, Any]) -> None:
        m["edges"].append({"from": "STG-S0", "to": "STG-S1", "type": "depends_on"})

    def missing_source_row(m: dict[str, Any]) -> None:
        _remove_node(m, _find(m, "capability", "S0")["id"])

    def task_without_test(m: dict[str, Any]) -> None:
        _remove_node(m, "TC-S0-00")

    def ac_without_eval(m: dict[str, Any]) -> None:
        _remove_node(m, "EVAL-AC-01")

    def test_first_violation(m: dict[str, Any]) -> None:
        m["edges"] = [
            edge
            for edge in m["edges"]
            if not (
                edge["from"] == "STEP-S0-00-3"
                and edge["to"] == "TC-S0-00"
                and edge["type"] == "depends_on"
            )
        ]

    def blocked_inheritance(m: dict[str, Any]) -> None:
        _find(m, "capability", "S2")["depends_on_ruling"] = []

    def blocked_impl(m: dict[str, Any]) -> None:
        template = copy.deepcopy(_find(m, "function", "S0"))
        template["id"] = "FUN-MUTANT"
        template["stage"] = "S2"
        template["status"] = "BLOCKED"
        template["parent_id"] = "BEH-F-26"
        template["source_refs"] = ["F-26"]
        m["nodes"].append(template)
        m["edges"].append({"from": "FUN-MUTANT", "to": "BEH-F-26", "type": "parent"})

    def g01_missing_artifact(m: dict[str, Any]) -> None:
        _remove_node(m, "ART-s0-gate-bundle")

    def missing_source_sha(m: dict[str, Any]) -> None:
        m["source"]["sha256"] = ""

    def invented_alias(m: dict[str, Any]) -> None:
        _find(m, "capability")["evidence_refs"].append("SRC-NOT-REAL")

    def invalid_status(m: dict[str, Any]) -> None:
        _find(m, "task")["status"] = "COMPLETE"

    def done_claim(m: dict[str, Any]) -> None:
        _find(m, "acceptance_criterion")["status"] = "DONE"

    def eval_wrong_witness(m: dict[str, Any]) -> None:
        _find(m, "eval")["metadata"]["failure_witness"] = "mutated witness"

    mutations.extend(
        [
            ("duplicate_id", duplicate_id),
            ("dangling_source_ref", dangling_source_ref),
            ("dangling_edge", dangling_edge),
            ("hierarchy_inversion", hierarchy_inversion),
            ("cycle", cycle),
            ("missing_source_row", missing_source_row),
            ("task_without_test", task_without_test),
            ("ac_without_eval", ac_without_eval),
            ("test_first_violation", test_first_violation),
            ("blocked_inheritance", blocked_inheritance),
            ("blocked_impl", blocked_impl),
            ("g01_missing_artifact", g01_missing_artifact),
            ("missing_source_sha", missing_source_sha),
            ("invented_alias", invented_alias),
            ("invalid_status", invalid_status),
            ("done_claim", done_claim),
            ("eval_wrong_witness", eval_wrong_witness),
        ]
    )

    results = []
    rejected = 0
    for name, mutate in mutations:
        mutated = copy.deepcopy(model)
        mutate(mutated)
        checks = core_checks(mutated, matrix)
        failures = [check["id"] for check in checks if check["status"] != "PASS"]
        ok = bool(failures)
        if ok:
            rejected += 1
        results.append({"mutation": name, "rejected": ok, "checks": failures})

    # The eighteenth mutation is a file-parity mutation: the model changes while
    # the on-disk CSV/JSONL stay at their original values.
    parity_model = copy.deepcopy(model)
    _find(parity_model, "task")["title"] = "mutated title for parity"
    parity_checks = file_checks(root, parity_model)
    parity_failures = [check["id"] for check in parity_checks if check["status"] != "PASS"]
    parity_ok = bool(parity_failures)
    if parity_ok:
        rejected += 1
    results.append({"mutation": "csv_jsonl_parity", "rejected": parity_ok, "checks": parity_failures})

    def mutate_copy(name: str, mutate) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "tracking"
            shutil.copytree(
                root,
                destination,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
            )
            mutate(destination)
            checks = file_checks(destination, model)
            failed = [check["id"] for check in checks if check["status"] != "PASS"]
            ok = bool(failed)
            nonlocal rejected
            if ok:
                rejected += 1
            results.append({"mutation": name, "rejected": ok, "checks": failed})

    def m18(destination: Path) -> None:
        path = destination / "README.md"
        path.write_text(path.read_text(encoding="utf-8") + "\nhttps://example.invalid\n", encoding="utf-8")

    def m27(destination: Path) -> None:
        path = destination / "test-matrix.csv"
        path.write_text(path.read_text(encoding="utf-8") + "corrupt,row\n", encoding="utf-8")

    def m28(destination: Path) -> None:
        path = destination / "github-items.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["items"][0]["title"] = "mutated title"
        path.write_text(beadlib.stable_json(payload), encoding="utf-8")

    def m29(destination: Path) -> None:
        path = destination / "beads.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload.pop("matrix_version", None)
        path.write_text(beadlib.stable_json(payload), encoding="utf-8")

    def m30(destination: Path) -> None:
        path = destination / "beads.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["nodes"][0]["target_path"] = "/tmp/escape"
        path.write_text(beadlib.stable_json(payload), encoding="utf-8")

    def m32(destination: Path) -> None:
        path = destination / "ROLLBACK.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace("deletion", "removal"),
            encoding="utf-8",
        )

    def m36(destination: Path) -> None:
        cache = destination / "__pycache__"
        cache.mkdir()
        (cache / "probe.pyc").write_bytes(b"probe")

    def m37(destination: Path) -> None:
        path = destination / "beads-import.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["nodes"][0]["priority"] = 99
        path.write_text(beadlib.stable_json(payload), encoding="utf-8")

    for name, mutate in (
        ("l18_banned_token", m18),
        ("l27_test_matrix_csv", m27),
        ("l28_github_item", m28),
        ("l29_schema_required", m29),
        ("l30_absolute_target", m30),
        ("l32_doc_needle", m32),
        ("l36_bytecode_cache", m36),
        ("l37_import_field", m37),
    ):
        mutate_copy(name, mutate)

    expected = beadlib.EXPECTED_MUTATION_TESTS
    return {
        "expected": expected,
        "rejected": rejected,
        "result": "PASS" if rejected == expected else "FAIL",
        "detail": f"{rejected}/{expected} mutations rejected",
        "mutations": results,
    }


# --------------------------------------------------------------------- reports


def run_lint(root: Path) -> dict[str, Any]:
    model = _read_json(root / "beads.json")
    matrix = beadlib.load_matrix()
    checks = core_checks(model, matrix) + file_checks(root, model)
    self_test = run_self_test(model, matrix, root)

    check_status = {check["id"]: check["status"] for check in checks}
    pac_results = []
    for pac_id, statement, mapping in beadlib.PACKAGE_ACCEPTANCE:
        if mapping == "SELF-TEST":
            ok = self_test["result"] == "PASS"
        else:
            ids = [part.strip() for part in mapping.split(",")]
            ok = all(check_status.get(item) == "PASS" for item in ids)
        pac_results.append(
            {
                "id": pac_id,
                "statement": statement,
                "check": mapping,
                "result": "PASS" if ok else "FAIL",
            }
        )

    failures = [check for check in checks if check["status"] != "PASS"]
    if self_test["result"] != "PASS":
        failures.append({"id": "SELF-TEST", "name": "Mutation self-test", "detail": self_test["detail"]})
    if any(item["result"] != "PASS" for item in pac_results):
        failures.append({"id": "PAC", "name": "Package acceptance", "detail": "one or more PAC checks failed"})

    return {
        "schema_version": beadlib.SCHEMA_VERSION,
        "generated_at": model.get("generated_at"),
        "matrix_version": model.get("matrix_version"),
        "source_sha256": model.get("source", {}).get("sha256"),
        "verdict": "PASS" if not failures else "FAIL",
        "summary": {
            "checks": len(checks),
            "passed": sum(1 for check in checks if check["status"] == "PASS"),
            "failed": len([check for check in checks if check["status"] != "PASS"]),
            "mutations_expected": self_test["expected"],
            "mutations_rejected": self_test["rejected"],
        },
        "checks": checks,
        "package_acceptance": pac_results,
        "self_test": self_test,
        "counts": model.get("counts"),
        "status_counts": model.get("status_counts"),
        "matrix_rows": beadlib.EXPECTED_MATRIX_ROWS,
        "node_count": len(model.get("nodes", [])),
        "edge_count": len(model.get("edges", [])),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Bead Tracking Validation Report",
        "",
        f"**Verdict:** `{report['verdict']}`",
        f"**Matrix version:** `{report['matrix_version']}`",
        f"**Source SHA-256:** `{report['source_sha256']}`",
        f"**Nodes / edges:** {report['node_count']} / {report['edge_count']}",
        "",
        "## Summary",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Checks | {report['summary']['checks']} |",
        f"| Passed | {report['summary']['passed']} |",
        f"| Failed | {report['summary']['failed']} |",
        f"| Mutations rejected | {report['summary']['mutations_rejected']}/{report['summary']['mutations_expected']} |",
        "",
        "## Structural and semantic checks",
        "",
        "| ID | Check | Result | Detail |",
        "| --- | --- | --- | --- |",
    ]
    for check in report["checks"]:
        detail = str(check["detail"]).replace("|", "\\|")
        lines.append(f"| `{check['id']}` | {check['name']} | `{check['status']}` | {detail} |")
    lines.extend(
        [
            "",
            "## Package acceptance criteria",
            "",
            "| ID | Criterion | Check | Result |",
            "| --- | --- | --- | --- |",
        ]
    )
    for item in report["package_acceptance"]:
        lines.append(
            f"| `{item['id']}` | {item['statement']} | `{item['check']}` | `{item['result']}` |"
        )
    lines.extend(
        [
            "",
            "## Mutation self-test",
            "",
            f"Result: `{report['self_test']['detail']}`",
            "",
            "| Mutation | Rejected | Triggered checks |",
            "| --- | --- | --- |",
        ]
    )
    for mutation in report["self_test"]["mutations"]:
        checks = ", ".join(mutation["checks"]) if mutation["checks"] else "none"
        lines.append(
            f"| `{mutation['mutation']}` | {'yes' if mutation['rejected'] else 'NO'} | {checks} |"
        )
    lines.extend(
        [
            "",
            "## Status counts",
            "",
            "| Status | Count |",
            "| --- | --- |",
        ]
    )
    for status, count in report["status_counts"].items():
        lines.append(f"| `{status}` | {count} |")
    lines.append("")
    return "\n".join(lines)


def write_reports(
    root: Path,
    report: dict[str, Any],
    report_name: str = "validation-report.json",
    markdown_name: str = "validation-report.md",
) -> None:
    (root / report_name).write_text(beadlib.stable_json(report), encoding="utf-8", newline="\n")
    (root / markdown_name).write_text(render_markdown(report), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint the bead tracking package.")
    parser.add_argument("--root", default=str(beadlib.TRACKING_ROOT))
    parser.add_argument("--report", default="validation-report.json")
    parser.add_argument("--markdown", default="validation-report.md")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    if args.self_test:
        model = _read_json(root / "beads.json")
        matrix = beadlib.load_matrix()
        result = run_self_test(model, matrix, root)
        print(f"self-test: {result['detail']}")
        for item in result["mutations"]:
            marker = "rejected" if item["rejected"] else "ACCEPTED"
            print(f"  {marker}: {item['mutation']}")
        return 0 if result["result"] == "PASS" else 1

    report = run_lint(root)
    write_reports(root, report, args.report, args.markdown)
    print(f"bead lint: {report['verdict']}")
    for check in report["checks"]:
        print(f"  [{check['status']}] {check['id']}: {check['name']}")
    print(f"  [{'PASS' if report['self_test']['result'] == 'PASS' else 'FAIL'}] SELF-TEST: {report['self_test']['detail']}")
    for item in report["package_acceptance"]:
        print(f"  [{item['result']}] {item['id']}: {item['check']}")
    if args.report:
        print(f"wrote {args.report}")
    if args.markdown:
        print(f"wrote {args.markdown}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
