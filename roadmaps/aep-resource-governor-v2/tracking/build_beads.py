#!/usr/bin/env python3
"""Deterministic roadmap-matrix to bead-graph generator.

Run from this directory:

    python3 build_beads.py

The generator is deterministic: it reads the matrix, writes the canonical bead
files, then renders the validation report through ``lint_beads.py``. It never
writes outside this tracking directory and never calls a network or GitHub API.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

# Keep the package clean even when a caller forgets python3 -B. This must be set
# before importing any local module, otherwise Python writes __pycache__ first.
sys.dont_write_bytecode = True

import beadlib


def _node(
    node_id: str,
    node_type: str,
    stage: str,
    status: str,
    title: str,
    *,
    parent_id: str | None = None,
    source_row: str | None = None,
    source_refs: list[str] | None = None,
    depends_on_ruling: list[str] | None = None,
    evidence_refs: list[str] | None = None,
    evidence_class: str | None = None,
    eval_level: str | None = None,
    safety_bearing: bool = False,
    target_path: str | None = None,
    produces_artifacts: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": node_id,
        "node_type": node_type,
        "level": beadlib.NODE_LEVELS[node_type],
        "stage": stage,
        "status": status,
        "title": title,
        "parent_id": parent_id,
        "source_row": source_row,
        "source_refs": sorted(set(source_refs or [])),
        "depends_on_ruling": sorted(set(depends_on_ruling or [])),
        "evidence_refs": sorted(set(evidence_refs or [])),
        "evidence_class": evidence_class,
        "eval_level": eval_level,
        "safety_bearing": bool(safety_bearing),
        "target_path": target_path,
        "produces_artifacts": sorted(set(produces_artifacts or [])),
        "metadata": metadata or {},
    }


class EdgeSet:
    def __init__(self) -> None:
        self._edges: set[tuple[str, str, str]] = set()

    def add(self, source: str, target: str, edge_type: str) -> None:
        if edge_type not in beadlib.EDGE_TYPES:
            raise ValueError(f"unknown edge type: {edge_type}")
        self._edges.add((source, target, edge_type))

    def add_many(self, sources: list[str], target: str, edge_type: str) -> None:
        for source in sources:
            self.add(source, target, edge_type)

    def as_list(self) -> list[dict[str, str]]:
        return [
            {"from": source, "to": target, "type": edge_type}
            for source, target, edge_type in sorted(self._edges)
        ]


def build_model(matrix: dict[str, Any], matrix_path: Path = beadlib.MATRIX_PATH) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    edges = EdgeSet()
    row_ids = beadlib.matrix_row_ids(matrix)
    alias_set = set(matrix.get("source_aliases", {}))

    def ev(text: str) -> list[str]:
        found = beadlib.source_aliases(text)
        unknown = [alias for alias in found if alias not in alias_set]
        if unknown:
            raise ValueError(f"unknown evidence alias: {unknown}")
        return found

    def add(node: dict[str, Any]) -> None:
        nodes.append(node)
        if node["parent_id"]:
            edges.add(node["id"], node["parent_id"], "parent")

    # ------------------------------------------------------------------ stages
    stage_rows: dict[str, dict[str, Any]] = {}
    for row in matrix["stages"]:
        stage_rows[row["id"]] = row
        status = "READY" if row["id"] == "S0" else "BLOCKED"
        add(
            _node(
                f"STG-{row['id']}",
                "stage",
                row["id"],
                status,
                row["title"],
                source_row=row["id"],
                source_refs=[row["id"], *row.get("scope_source_ids", [])],
                depends_on_ruling=row.get("depends_on_ruling", []),
                evidence_refs=ev(row.get("evidence", "")),
                metadata={
                    "depth": row.get("depth"),
                    "matrix_status": row.get("status"),
                    "gate": row.get("gate"),
                    "scope": row.get("scope"),
                    "scope_source_ids": row.get("scope_source_ids", []),
                    "notes": row.get("notes"),
                    "links": row.get("links", []),
                },
            )
        )

    for sid, row in stage_rows.items():
        for linked in row.get("links", []):
            if linked in stage_rows:
                edges.add(f"STG-{sid}", f"STG-{linked}", "depends_on")
        for ruling in row.get("depends_on_ruling", []):
            edges.add(f"STG-{sid}", f"RUL-{ruling}", "blocked_by")

    # ----------------------------------------------------------------- rulings
    for row in matrix["rulings"]:
        add(
            _node(
                f"RUL-{row['id']}",
                "ruling",
                "GLOBAL",
                "DECISION-REQUIRED",
                row["title"],
                source_row=row["id"],
                source_refs=[row["id"], *row.get("blocks_stages", [])],
                evidence_refs=ev(row.get("evidence", "")),
                metadata={
                    "decision_status": row.get("status", "OPEN"),
                    "options": row.get("options", []),
                    "recommendation": row.get("recommendation"),
                    "cheapest_test": row.get("cheapest_test"),
                    "blocks_stages": row.get("blocks_stages", []),
                    "owner_question": row.get("owner_question"),
                },
            )
        )

    # ------------------------------------------------------------- capabilities
    cap_rows: dict[str, dict[str, Any]] = {}
    for row in matrix["capabilities"]:
        cap_rows[row["id"]] = row
        status = "DRAFT" if row["stage"] == "S0" else "BLOCKED"
        add(
            _node(
                f"CAP-{row['id']}",
                "capability",
                row["stage"],
                status,
                row["title"],
                parent_id=f"STG-{row['stage']}",
                source_row=row["id"],
                source_refs=[row["id"], *row.get("source_ids", [])],
                depends_on_ruling=row.get("depends_on_ruling", []),
                evidence_refs=ev(row.get("evidence", "")),
                metadata={
                    "capability_status": row.get("status"),
                    "matrix_source_ids": row.get("source_ids", []),
                },
            )
        )
        for ruling in row.get("depends_on_ruling", []):
            edges.add(f"CAP-{row['id']}", f"RUL-{ruling}", "blocked_by")

    # ----------------------------------------------------------------- features
    feature_rows: dict[str, dict[str, Any]] = {}
    for row in matrix["features"]:
        feature_rows[row["id"]] = row
        links = row.get("links", [])
        if not links:
            raise ValueError(f"feature {row['id']} has no capability link")
        status = "DRAFT" if row["stage"] == "S0" else "BLOCKED"
        add(
            _node(
                f"FEA-{row['id']}",
                "feature",
                row["stage"],
                status,
                row["title"],
                parent_id=f"CAP-{links[0]}",
                source_row=row["id"],
                source_refs=[row["id"], *row.get("source_ids", [])],
                depends_on_ruling=row.get("depends_on_ruling", []),
                evidence_refs=ev(row.get("evidence", "")),
                metadata={
                    "linked_capabilities": links,
                    "matrix_source_ids": row.get("source_ids", []),
                },
            )
        )
        for cap in links:
            edges.add(f"FEA-{row['id']}", f"CAP-{cap}", "implements")
        for ruling in row.get("depends_on_ruling", []):
            edges.add(f"FEA-{row['id']}", f"RUL-{ruling}", "blocked_by")

    # ------------------------------------------------------------------ modules
    for row in matrix["modules"]:
        add(
            _node(
                f"MOD-{row['id']}",
                "module",
                row["stage"],
                "BLOCKED",
                row["title"],
                parent_id=f"STG-{row['stage']}",
                source_row=row["id"],
                source_refs=[row["id"], *row.get("links", [])],
                depends_on_ruling=row.get("depends_on_ruling", []),
                evidence_refs=ev(row.get("evidence", "")),
                metadata={"linked_features": row.get("links", [])},
            )
        )
        for feature in row.get("links", []):
            edges.add(f"MOD-{row['id']}", f"FEA-{feature}", "implements")
        for ruling in row.get("depends_on_ruling", []):
            edges.add(f"MOD-{row['id']}", f"RUL-{ruling}", "blocked_by")

    # -------------------------------------------------------------- subfeatures
    for row in matrix["features"]:
        fid = row["id"]
        status = "DRAFT" if row["stage"] == "S0" else "BLOCKED"
        add(
            _node(
                f"SUB-{fid}",
                "subfeature",
                row["stage"],
                status,
                f"Subfeature: {row['title']}",
                parent_id=f"FEA-{fid}",
                source_refs=[fid],
                depends_on_ruling=row.get("depends_on_ruling", []),
                evidence_refs=ev(row.get("evidence", "")),
                metadata={"derived_from_feature": fid, "definition_only": row["stage"] != "S0"},
            )
        )
        edges.add(f"SUB-{fid}", f"FEA-{fid}", "implements")
        for ruling in row.get("depends_on_ruling", []):
            edges.add(f"SUB-{fid}", f"RUL-{ruling}", "blocked_by")

    # ---------------------------------------------------------------- behaviors
    use_case_rows = {row["id"]: row for row in matrix["use_cases"]}
    feature_behavior: dict[str, str] = {}
    for row in matrix["use_cases"]:
        linked_features = row.get("links", [])
        if not linked_features:
            raise ValueError(f"use case {row['id']} has no feature link")
        feature = linked_features[0]
        behavior_id = f"BEH-{row['id']}"
        feature_behavior[feature] = behavior_id
        add(
            _node(
                behavior_id,
                "behavior",
                row["stage"],
                "DRAFT",
                row["title"],
                parent_id=f"SUB-{feature}",
                source_row=row["id"],
                source_refs=[row["id"], *linked_features],
                evidence_refs=ev(row.get("evidence", "")),
                metadata={
                    "actor": row.get("actor"),
                    "goal": row.get("goal"),
                    "linked_features": linked_features,
                },
            )
        )
        edges.add(behavior_id, f"FEA-{feature}", "implements")

    for row in matrix["features"]:
        if row["id"] in feature_behavior:
            continue
        behavior_id = f"BEH-{row['id']}"
        feature_behavior[row["id"]] = behavior_id
        add(
            _node(
                behavior_id,
                "behavior",
                row["stage"],
                "BLOCKED",
                f"Definition-only behavior: {row['title']}",
                parent_id=f"SUB-{row['id']}",
                source_refs=[row["id"]],
                depends_on_ruling=row.get("depends_on_ruling", []),
                evidence_refs=ev(row.get("evidence", "")),
                metadata={"derived_from_feature": row["id"], "definition_only": True},
            )
        )
        edges.add(behavior_id, f"FEA-{row['id']}", "implements")
        for ruling in row.get("depends_on_ruling", []):
            edges.add(behavior_id, f"RUL-{ruling}", "blocked_by")

    # --------------------------------------------------- S0 acceptance criteria
    ac_rows = {row["id"]: row for row in matrix["acceptance_criteria"]}
    ac_to_functions: dict[str, list[str]] = {acid: [] for acid in ac_rows}
    for row in matrix["functions"]:
        for ac in row.get("links", []):
            ac_to_functions.setdefault(ac, []).append(row["id"])
    for acid in ac_to_functions:
        ac_to_functions[acid].sort()

    for row in matrix["acceptance_criteria"]:
        add(
            _node(
                f"ACC-{row['id']}",
                "acceptance_criterion",
                row["stage"],
                "DRAFT",
                row["title"],
                source_row=row["id"],
                source_refs=[row["id"], *row.get("links", [])],
                evidence_refs=ev(row.get("evidence", "")),
                eval_level=row.get("eval_level"),
                safety_bearing=row.get("safety_bearing", False),
                metadata={
                    "check": row.get("check"),
                    "failure_witness": row.get("failure_witness"),
                    "eval_level": row.get("eval_level"),
                    "safety_bearing": row.get("safety_bearing", False),
                    "linked_use_cases": row.get("links", []),
                    "linked_functions": ac_to_functions.get(row["id"], []),
                },
            )
        )
        for uc in row.get("links", []):
            edges.add(f"BEH-{uc}", f"ACC-{row['id']}", "satisfies")

    # ---------------------------------------------------------------- functions
    fn_rows: dict[str, dict[str, Any]] = {}
    for row in matrix["functions"]:
        fn_rows[row["id"]] = row
        acs = row.get("links", [])
        primary_ac = acs[0] if acs else None
        primary_uc = ac_rows[primary_ac]["links"][0] if primary_ac else None
        if not primary_uc:
            raise ValueError(f"function {row['id']} has no primary use case")
        primary_feature = use_case_rows[primary_uc]["links"][0]
        behavior_id = feature_behavior[primary_feature]
        add(
            _node(
                f"FUN-{row['id']}",
                "function",
                row["stage"],
                "READY",
                row["title"],
                parent_id=behavior_id,
                source_row=row["id"],
                source_refs=[row["id"], *acs],
                evidence_refs=ev(row.get("evidence", "")),
                target_path=row.get("target_path"),
                produces_artifacts=row.get("produces_artifacts", []),
                metadata={
                    "linked_acceptance_criteria": acs,
                    "target_path": row.get("target_path"),
                    "produces_artifacts": row.get("produces_artifacts", []),
                },
            )
        )
        edges.add(f"FUN-{row['id']}", behavior_id, "implements")
        for ac in acs:
            edges.add(f"FUN-{row['id']}", f"ACC-{ac}", "satisfies")

    # ------------------------------------------------------- tasks and five steps
    task_by_function: dict[str, str] = {}
    test_by_function: dict[str, str] = {}
    for plan in beadlib.PLAN_TASKS:
        fn = plan["function"]
        row = fn_rows[fn]
        task_id = f"TASK-S0-{plan['index']:02d}"
        tc_id = f"TC-S0-{plan['index']:02d}"
        task_by_function[fn] = task_id
        test_by_function[fn] = tc_id
        acs = row.get("links", [])
        add(
            _node(
                task_id,
                "task",
                "S0",
                "READY",
                f"Task {plan['index']}: {plan['title']}",
                parent_id=f"FUN-{fn}",
                source_refs=[fn, *acs],
                metadata={
                    "plan_task_index": plan["index"],
                    "plan_task_ref": f"Task {plan['index']}",
                    "function": fn,
                    "source_function": fn,
                    "commit_message": plan["commit"],
                    "linked_acceptance_criteria": acs,
                },
            )
        )
        edges.add(task_id, f"FUN-{fn}", "implements")
        for ac in acs:
            edges.add(task_id, f"ACC-{ac}", "satisfies")

        for number, step_title in enumerate(plan["steps"], start=1):
            step_id = f"STEP-S0-{plan['index']:02d}-{number}"
            add(
                _node(
                    step_id,
                    "task_step",
                    "S0",
                    "READY",
                    f"Task {plan['index']} step {number}: {step_title}",
                    parent_id=task_id,
                    source_refs=[fn],
                    metadata={
                        "plan_task_index": plan["index"],
                        "plan_task_ref": f"Task {plan['index']}",
                        "step_number": number,
                        "step_title": step_title,
                        "checkbox": f"- [ ] Step {number}: {step_title}",
                        "function": fn,
                    },
                )
            )
            edges.add(step_id, task_id, "implements")

        step = lambda n: f"STEP-S0-{plan['index']:02d}-{n}"
        edges.add(step(2), step(1), "depends_on")
        edges.add(step(2), tc_id, "depends_on")
        edges.add(step(3), step(2), "depends_on")
        edges.add(step(3), tc_id, "depends_on")
        for ac in acs:
            edges.add(step(3), f"ACC-{ac}", "depends_on")
        edges.add(step(4), step(3), "depends_on")
        edges.add(step(5), step(4), "depends_on")

        add(
            _node(
                tc_id,
                "test_case",
                "S0",
                "READY",
                f"Test case for Task {plan['index']}: {plan['title']}",
                parent_id=task_id,
                source_refs=[fn, *acs],
                evidence_class="not_run",
                metadata={
                    "plan_task_index": plan["index"],
                    "plan_task_ref": f"Task {plan['index']}",
                    "function": fn,
                    "test_command": plan["test_command"],
                    "test_commands": plan["test_commands"],
                    "first_step": step(1),
                    "evidence_class": "not_run",
                },
            )
        )
        edges.add(tc_id, task_id, "tests")
        edges.add(tc_id, f"FUN-{fn}", "tests")
        edges.add(tc_id, step(1), "depends_on")

    # -------------------------------------------------------------------- evals
    eval_by_ac: dict[str, str] = {}
    for row in matrix["acceptance_criteria"]:
        acid = row["id"]
        functions = ac_to_functions.get(acid, [])
        if not functions:
            raise ValueError(f"acceptance criterion {acid} has no producing function")
        primary_fn = functions[0]
        eval_id = f"EVAL-{acid}"
        eval_by_ac[acid] = eval_id
        tc_ids = [test_by_function[fn] for fn in functions]
        add(
            _node(
                eval_id,
                "eval",
                "S0",
                "READY",
                f"Eval for {acid}: {row['title']}",
                parent_id=f"FUN-{primary_fn}",
                source_refs=[acid, *functions],
                evidence_refs=ev(row.get("evidence", "")),
                evidence_class="not_run",
                eval_level=row.get("eval_level"),
                safety_bearing=row.get("safety_bearing", False),
                metadata={
                    "acceptance_criterion": acid,
                    "check": row.get("check"),
                    "failure_witness": row.get("failure_witness"),
                    "eval_level": row.get("eval_level"),
                    "safety_bearing": row.get("safety_bearing", False),
                    "evidence_class": "not_run",
                    "intended_evidence_class": beadlib.INTENDED_EVIDENCE_CLASS[acid],
                    "primary_function": primary_fn,
                    "test_cases": tc_ids,
                },
            )
        )
        edges.add(eval_id, f"ACC-{acid}", "evaluates")
        for fn in functions:
            plan = beadlib.PLAN_TASK_BY_FUNCTION[fn]
            edges.add(eval_id, f"STEP-S0-{plan['index']:02d}-4", "depends_on")
        for tc_id in tc_ids:
            edges.add(eval_id, tc_id, "depends_on")

    # ------------------------------------------------------------------ artifacts
    gate_row = matrix["gates"][0]
    gate_artifacts = list(gate_row.get("evidence_artifacts", []))
    producer_by_path: dict[str, str] = {}
    for row in matrix["functions"]:
        for path in row.get("produces_artifacts", []):
            if path in gate_artifacts:
                if path in producer_by_path:
                    raise ValueError(f"multiple producers for {path}")
                producer_by_path[path] = row["id"]
    if set(producer_by_path) != set(gate_artifacts):
        missing = sorted(set(gate_artifacts) - set(producer_by_path))
        raise ValueError(f"gate artifacts without producer: {missing}")

    artifact_node_by_path: dict[str, str] = {}
    for path in gate_artifacts:
        producer_fn = producer_by_path[path]
        art_id = beadlib.artifact_id(path)
        artifact_node_by_path[path] = art_id
        add(
            _node(
                art_id,
                "artifact",
                "S0",
                "DRAFT",
                f"G-01 artifact: {path}",
                parent_id="STG-S0",
                source_refs=["G-01", producer_fn],
                metadata={
                    "artifact_path": path,
                    "producer_function": f"FUN-{producer_fn}",
                    "producer_source_id": producer_fn,
                },
            )
        )
        edges.add(f"FUN-{producer_fn}", art_id, "produces")
        producer_plan = beadlib.PLAN_TASK_BY_FUNCTION[producer_fn]
        edges.add(art_id, f"STEP-S0-{producer_plan['index']:02d}-4", "depends_on")
        edges.add(art_id, f"STEP-S0-{producer_plan['index']:02d}-5", "depends_on")

    # ----------------------------------------------------------------------- gate
    add(
        _node(
            "GATE-G-01",
            "gate",
            "S0",
            "DRAFT",
            gate_row["title"],
            parent_id="STG-S0",
            source_row=gate_row["id"],
            source_refs=[gate_row["id"], *gate_row.get("links", [])],
            evidence_refs=ev(gate_row.get("evidence", "")),
            metadata={
                "artifacts": gate_artifacts,
                "artifact_ids": [artifact_node_by_path[path] for path in gate_artifacts],
                "eval_floor": gate_row.get("eval_floor"),
                "owner": gate_row.get("owner"),
                "pass_condition": gate_row.get("pass_condition"),
            },
        )
    )
    for path in gate_artifacts:
        edges.add("GATE-G-01", artifact_node_by_path[path], "depends_on")
    for acid in ac_rows:
        edges.add("GATE-G-01", f"EVAL-{acid}", "depends_on")
    for plan in beadlib.PLAN_TASKS:
        edges.add("GATE-G-01", f"STEP-S0-{plan['index']:02d}-5", "depends_on")

    # ---------------------------------------------------------- killed candidates
    for row in matrix["killed_candidates"]:
        add(
            _node(
                f"KILL-{row['id']}",
                "killed_candidate",
                "GLOBAL",
                "DRAFT",
                row["title"],
                source_row=row["id"],
                source_refs=[row["id"]],
                evidence_refs=ev(row.get("evidence", "")),
                metadata={
                    "candidate": row.get("candidate"),
                    "consumer": row.get("consumer"),
                    "reason": row.get("reason"),
                    "kill_criterion": row.get("kill_criterion"),
                    "reopen_condition": row.get("reopen_condition"),
                },
            )
        )

    # ------------------------------------------------------------------ validate
    ids = [node["id"] for node in nodes]
    if len(ids) != len(set(ids)):
        duplicates = sorted({item for item in ids if ids.count(item) > 1})
        raise ValueError(f"duplicate bead ids: {duplicates}")
    node_ids = set(ids)
    for node in nodes:
        for ref in node["source_refs"]:
            if ref not in row_ids and ref not in beadlib.matrix_source_ids(matrix):
                raise ValueError(f"{node['id']} has unresolved source_ref {ref}")
        unknown_aliases = [alias for alias in node["evidence_refs"] if alias not in alias_set]
        if unknown_aliases:
            raise ValueError(f"{node['id']} has unknown evidence aliases {unknown_aliases}")

    edge_list = edges.as_list()
    for edge in edge_list:
        if edge["from"] not in node_ids or edge["to"] not in node_ids:
            raise ValueError(f"unresolved edge: {edge}")

    counts = {node_type: 0 for node_type in beadlib.NODE_TYPES}
    for node in nodes:
        counts[node["node_type"]] += 1
    status_counts = {status: 0 for status in beadlib.STATUS_VALUES}
    for node in nodes:
        status_counts[node["status"]] += 1

    return {
        "schema_version": beadlib.SCHEMA_VERSION,
        "kind": beadlib.BEAD_KIND,
        "generated_at": matrix["generated_at"],
        "matrix_version": matrix["matrix_version"],
        "source": {
            "matrix_path": beadlib.MATRIX_RELPATH,
            "matrix_version": matrix["matrix_version"],
            "matrix_generated_at": matrix["generated_at"],
            "matrix_row_count": beadlib.EXPECTED_MATRIX_ROWS,
            "sha256": beadlib.sha256_file(matrix_path),
            "algorithm": "sha256",
        },
        "status_legend": beadlib.STATUS_LEGEND,
        "evidence_legend": beadlib.EVIDENCE_LEGEND,
        "counts": counts,
        "status_counts": status_counts,
        "nodes": nodes,
        "edges": edge_list,
    }


def _csv_text(rows: list[dict[str, Any]], fieldnames: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def _join(values: list[str] | None) -> str:
    return "|".join(values or [])


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _beads_import_payload(
    model: dict[str, Any], node_by_id: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Build the portable Beads graph plan.

    Shape follows the design note's §Beads example. It is deliberately marked
    UNPROBED: no bd binary was called and the installed bd schema was not read.
    """
    nodes = model["nodes"]
    edges = model["edges"]
    stage_rank = {"GLOBAL": 0, "S0": 1, "S1": 2, "S2": 3, "S3": 4, "S4": 5, "S5": 6, "S6": 7}
    outgoing: dict[str, list[dict[str, str]]] = {}
    children: dict[str, list[str]] = {}
    for edge in edges:
        outgoing.setdefault(edge["from"], []).append(edge)
        if edge["type"] == "parent":
            children.setdefault(edge["to"], []).append(edge["from"])
    for values in outgoing.values():
        values.sort(key=lambda item: (item["type"], item["to"]))
    for values in children.values():
        values.sort()

    stage_counts: dict[str, int] = {}
    for node in nodes:
        stage_counts[node["stage"]] = stage_counts.get(node["stage"], 0) + 1

    import_nodes = []
    for node in sorted(
        nodes,
        key=lambda item: (item["level"], stage_rank.get(item["stage"], 99), item["id"]),
    ):
        node_id = node["id"]
        external_ref = f"aep-rg-v2:{node_id}"
        machine = {
            "schema": "aep-rg-v2/1",
            "key": external_ref,
            "bead_id": node_id,
            "node_type": node["node_type"],
            "level": node["level"],
            "stage": node["stage"],
            "status": node["status"],
            "parent": node["parent_id"],
            "depends_on_ruling": sorted(node["depends_on_ruling"]),
            "edges": [
                {"type": edge["type"], "to": edge["to"]}
                for edge in outgoing.get(node_id, [])
            ],
            "source_row": node["source_row"],
            "source_refs": sorted(node["source_refs"]),
            "matrix_version": model["matrix_version"],
        }
        content_hash = "sha256:" + beadlib.sha256_bytes(
            _canonical_json(machine).encode("utf-8")
        )
        machine["content_hash"] = content_hash
        machine_json = _canonical_json(machine)

        rulings = ", ".join(sorted(node["depends_on_ruling"])) or "none"
        parent = node["parent_id"] or "none"
        source_row = node["source_row"] or "derived"
        description = "\n".join(
            [
                "<!-- aep-rg-v2:begin",
                machine_json,
                "aep-rg-v2:end -->",
                "<!-- aep-rg-v2:generated:begin -->",
                f"**Bead:** {node_id} | **Type:** {node['node_type']} | **Level:** {node['level']} | **Stage:** {node['stage']}",
                f"**Status:** {node['status']} | **Rulings:** {rulings}",
                f"**Source row:** {source_row} | **Source refs:** {', '.join(sorted(node['source_refs']))}",
                f"**Matrix version:** {model['matrix_version']}",
                f"**Parent:** {parent}",
                "<!-- aep-rg-v2:generated:end -->",
                "",
                node["title"],
            ]
        )

        blocking = [
            {"key": edge["to"], "relation": "blocked_by"}
            for edge in outgoing.get(node_id, [])
            if edge["type"] == "blocked_by"
        ]
        blocking.extend(
            {"key": edge["to"], "relation": "depends_on"}
            for edge in outgoing.get(node_id, [])
            if edge["type"] == "depends_on"
        )
        blocking.sort(key=lambda item: (item["relation"], item["key"]))

        labels = [
            "aep-rg-v2",
            f"bead:{node['node_type']}",
            f"stage:{node['stage'].lower()}",
            f"status:{node['status'].lower()}",
        ]
        import_nodes.append(
            {
                "key": node_id,
                "title": f"[{node['node_type']}] {node['title']}",
                "external_ref": external_ref,
                "type": beadlib.BEADS_ISSUE_TYPE[node["node_type"]],
                "priority": beadlib.beads_priority(node),
                "status": node["status"],
                "description": description,
                "labels": labels,
                "metadata": {
                    "aep_rg_v2": {
                        "key": external_ref,
                        "bead_id": node_id,
                        "node_type": node["node_type"],
                        "level": node["level"],
                        "stage": node["stage"],
                        "status": node["status"],
                        "matrix_version": model["matrix_version"],
                        "content_hash": content_hash,
                    }
                },
                "parent_key": node["parent_id"],
                "child_keys": children.get(node_id, []),
                "blocking_dependencies": blocking,
                "depends_on": [
                    edge["to"]
                    for edge in outgoing.get(node_id, [])
                    if edge["type"] == "depends_on"
                ],
                "source_row": node["source_row"],
                "source_refs": sorted(node["source_refs"]),
            }
        )

    projected_edges = []
    for edge in sorted(edges, key=lambda item: (item["from"], item["type"], item["to"])):
        canonical_type = edge["type"]
        if canonical_type == "parent":
            beads_type = "parent-child"
            native = True
        elif canonical_type in {"blocked_by", "depends_on"}:
            beads_type = "blocks"
            native = True
        elif canonical_type in {"tests", "evaluates", "satisfies"}:
            beads_type = "validates"
            native = False
        else:
            beads_type = "related"
            native = False
        projected_edges.append(
            {
                "from": edge["from"],
                "to": edge["to"],
                "canonical_type": canonical_type,
                "type": beads_type,
                "native": native,
            }
        )

    return {
        "schema_version": beadlib.SCHEMA_VERSION,
        "kind": "aep-resource-governor-beads-graph-plan",
        "generated_at": model["generated_at"],
        "matrix_version": model["matrix_version"],
        "source_sha256": model["source"]["sha256"],
        "validation": {
            "status": "UNPROBED",
            "live_validated": False,
            "bd_called": False,
            "probe_required": [
                "bd --version",
                "bd schema",
                "bd create --help",
                "bd dep add --help",
            ],
            "note": "Probe the installed bd version for external_ref, metadata, parent-child, blocks and --graph before import. No bd command was run.",
        },
        "graph": {
            "nodes": len(import_nodes),
            "canonical_edges": len(edges),
            "projected_edges": len(projected_edges),
            "includes_artifacts": True,
            "recommended_chunking": "per-stage",
            "stage_counts": dict(sorted(stage_counts.items())),
        },
        "nodes": import_nodes,
        "edges": projected_edges,
    }


def render_outputs(matrix: dict[str, Any], matrix_path: Path = beadlib.MATRIX_PATH) -> dict[str, str]:
    model = build_model(matrix, matrix_path)
    nodes = model["nodes"]
    node_by_id = {node["id"]: node for node in nodes}

    bead_csv_fields = [
        "id",
        "node_type",
        "level",
        "stage",
        "status",
        "title",
        "parent_id",
        "source_row",
        "source_refs",
        "depends_on_ruling",
        "evidence_refs",
        "evidence_class",
        "eval_level",
        "safety_bearing",
        "target_path",
        "produces_artifacts",
        "metadata_json",
    ]
    bead_rows = []
    for node in nodes:
        bead_rows.append(
            {
                "id": node["id"],
                "node_type": node["node_type"],
                "level": node["level"],
                "stage": node["stage"],
                "status": node["status"],
                "title": node["title"],
                "parent_id": node["parent_id"] or "",
                "source_row": node["source_row"] or "",
                "source_refs": _join(node["source_refs"]),
                "depends_on_ruling": _join(node["depends_on_ruling"]),
                "evidence_refs": _join(node["evidence_refs"]),
                "evidence_class": node["evidence_class"] or "",
                "eval_level": node["eval_level"] or "",
                "safety_bearing": "true" if node["safety_bearing"] else "false",
                "target_path": node["target_path"] or "",
                "produces_artifacts": _join(node["produces_artifacts"]),
                "metadata_json": json.dumps(
                    node["metadata"], ensure_ascii=False, sort_keys=True
                ),
            }
        )

    jsonl = "".join(
        json.dumps(node, ensure_ascii=False, sort_keys=True) + "\n" for node in nodes
    )

    # ------------------------------------------------------------- test matrix
    task_rows = []
    for plan in beadlib.PLAN_TASKS:
        task_id = f"TASK-S0-{plan['index']:02d}"
        tc_id = f"TC-S0-{plan['index']:02d}"
        fn = plan["function"]
        acs = node_by_id[f"FUN-{fn}"]["metadata"]["linked_acceptance_criteria"]
        eval_ids = [f"EVAL-{ac}" for ac in acs]
        task_rows.append(
            {
                "id": tc_id,
                "function_id": f"FUN-{fn}",
                "task_id": task_id,
                "test_command": plan["test_command"],
                "test_commands": plan["test_commands"],
                "acceptance_criteria": acs,
                "eval_ids": eval_ids,
                "evidence_class": "not_run",
                "status": "READY",
            }
        )
    eval_rows = []
    for ac in sorted(ac_rows_of(model)):
        node = node_by_id[f"EVAL-{ac}"]
        meta = node["metadata"]
        parent = node_by_id[node["parent_id"]]
        plan = beadlib.PLAN_TASK_BY_FUNCTION[parent["source_row"]]
        eval_rows.append(
            {
                "id": node["id"],
                "function_id": node["parent_id"],
                "task_id": f"TASK-S0-{plan['index']:02d}",
                "primary_test_case_id": f"TC-S0-{plan['index']:02d}",
                "acceptance_criterion": ac,
                "check": meta["check"],
                "failure_witness": meta["failure_witness"],
                "evidence_class": "not_run",
                "intended_evidence_class": meta["intended_evidence_class"],
                "eval_level": meta["eval_level"],
                "safety_bearing": meta["safety_bearing"],
                "status": "READY",
            }
        )

    test_matrix = {
        "schema_version": beadlib.SCHEMA_VERSION,
        "generated_at": model["generated_at"],
        "matrix_version": model["matrix_version"],
        "source_sha256": model["source"]["sha256"],
        "tasks": task_rows,
        "evals": eval_rows,
    }

    test_csv_fields = [
        "record_type",
        "id",
        "function_id",
        "task_id",
        "test_case_id",
        "test_command",
        "test_commands",
        "acceptance_criteria",
        "eval_ids",
        "evidence_class",
        "intended_evidence_class",
        "status",
        "check",
        "failure_witness",
    ]
    test_csv_rows = []
    for row in task_rows:
        test_csv_rows.append(
            {
                "record_type": "test_case",
                "id": row["id"],
                "function_id": row["function_id"],
                "task_id": row["task_id"],
                "test_case_id": row["id"],
                "test_command": row["test_command"],
                "test_commands": _join(row["test_commands"]),
                "acceptance_criteria": _join(row["acceptance_criteria"]),
                "eval_ids": _join(row["eval_ids"]),
                "evidence_class": row["evidence_class"],
                "intended_evidence_class": "",
                "status": row["status"],
                "check": "",
                "failure_witness": "",
            }
        )
    for row in eval_rows:
        test_csv_rows.append(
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

    # ----------------------------------------------------------- github payload
    deps_by_node: dict[str, list[str]] = {}
    blocked_by: dict[str, list[str]] = {}
    produces_by_node: dict[str, list[str]] = {}
    for edge in model["edges"]:
        if edge["type"] == "depends_on":
            deps_by_node.setdefault(edge["from"], []).append(edge["to"])
        elif edge["type"] == "blocked_by":
            blocked_by.setdefault(edge["from"], []).append(edge["to"])
        elif edge["type"] == "produces":
            produces_by_node.setdefault(edge["from"], []).append(edge["to"])

    items = []
    related_maps = beadlib.github_related_maps(nodes)
    for node in nodes:
        if node["node_type"] == "artifact":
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
        related_evals, related_tests = beadlib.github_related(node, related_maps)
        body_markdown = beadlib.github_item_body(
            node,
            dependencies=deps_by_node.get(node["id"], []),
            blocked_by=blocked_by.get(node["id"], []),
            produces=produces_by_node.get(node["id"], []),
            evals=related_evals,
            tests=related_tests,
        )
        items.append(
            {
                "id": node["id"],
                "title": f"[{node['node_type']}] {node['title']}",
                "body_markdown": body_markdown,
                "labels": labels,
                "state": "open",
                "stage": node["stage"],
                "status": node["status"],
                "source_row": node["source_row"],
                "source_refs": node["source_refs"],
            }
        )

    github_payload = {
        "schema_version": beadlib.SCHEMA_VERSION,
        "generated_at": model["generated_at"],
        "matrix_version": model["matrix_version"],
        "source_sha256": model["source"]["sha256"],
        "sync": {
            "mode": "offline-sync-payload",
            "target": "github-issues",
            "network_required": False,
            "live_api_calls": 0,
            "note": "Portable payload only. Import it with an operator-controlled sync tool.",
        },
        "item_count": len(items),
        "items": items,
    }

    beads_import = _beads_import_payload(model, node_by_id)

    return {
        "beads.json": beadlib.stable_json(model),
        "beads.jsonl": jsonl,
        "beads.csv": _csv_text(bead_rows, bead_csv_fields),
        "test-matrix.json": beadlib.stable_json(test_matrix),
        "test-matrix.csv": _csv_text(test_csv_rows, test_csv_fields),
        "github-items.json": beadlib.stable_json(github_payload),
        "beads-import.json": beadlib.stable_json(beads_import),
    }


def ac_rows_of(model: dict[str, Any]) -> list[str]:
    return sorted(
        node["source_row"]
        for node in model["nodes"]
        if node["node_type"] == "acceptance_criterion" and node["source_row"]
    )


def write_outputs(root: Path, outputs: dict[str, str]) -> None:
    for name, text in outputs.items():
        path = root / name
        path.write_text(text, encoding="utf-8", newline="\n")


def build_and_write(root: Path, matrix_path: Path, with_report: bool = True) -> dict[str, str]:
    matrix = beadlib.load_matrix(matrix_path)
    outputs = render_outputs(matrix, matrix_path)
    write_outputs(root, outputs)
    if with_report:
        import lint_beads

        report = lint_beads.run_lint(root)
        lint_beads.write_reports(root, report)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the bead graph from the roadmap matrix.")
    parser.add_argument("--matrix", default=str(beadlib.MATRIX_PATH), help="Path to roadmap-matrix.json")
    parser.add_argument("--out", default=str(beadlib.TRACKING_ROOT), help="Output directory")
    parser.add_argument("--no-report", action="store_true", help="Skip validation-report rendering")
    args = parser.parse_args(argv)
    root = Path(args.out).resolve()
    root.mkdir(parents=True, exist_ok=True)
    outputs = build_and_write(root, Path(args.matrix), with_report=not args.no_report)
    matrix = beadlib.load_matrix(Path(args.matrix))
    model = json.loads(outputs["beads.json"])
    print(f"generated {len(model['nodes'])} beads, {len(model['edges'])} edges")
    print(f"matrix {matrix['matrix_version']} sha256 {model['source']['sha256']}")
    for name in sorted(outputs):
        print(f"  wrote {name}")
    if not args.no_report:
        print("  wrote validation-report.json")
        print("  wrote validation-report.md")
        report = json.loads((root / "validation-report.json").read_text(encoding="utf-8"))
        if report.get("verdict") != "PASS":
            print(f"validation FAIL: {report.get('summary')}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
