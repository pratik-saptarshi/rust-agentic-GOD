#!/usr/bin/env python3
"""Unit and integration tests for the bead tracking package.

Run from this directory:

    python3 -m unittest test_beads.py -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

# Keep this package free of __pycache__ even without python3 -B.
sys.dont_write_bytecode = True

import beadlib
import build_beads
import lint_beads

ROOT = Path(__file__).resolve().parent
MATRIX = beadlib.load_matrix()
MODEL = json.loads((ROOT / "beads.json").read_text(encoding="utf-8"))
NODES = MODEL["nodes"]
NODE_MAP = {node["id"]: node for node in NODES}
EDGES = {(edge["from"], edge["to"], edge["type"]) for edge in MODEL["edges"]}
MATRIX_ROWS = beadlib.matrix_row_ids(MATRIX)
MATRIX_ARTIFACTS = list(MATRIX["gates"][0]["evidence_artifacts"])
MATRIX_PRODUCERS = {}
for _row in MATRIX["functions"]:
    for _path in _row.get("produces_artifacts", []):
        if _path in MATRIX_ARTIFACTS:
            MATRIX_PRODUCERS[_path] = _row["id"]


def nodes_of(node_type: str, stage: str | None = None):
    return [
        node
        for node in NODES
        if node["node_type"] == node_type and (stage is None or node["stage"] == stage)
    ]


class CountTest(unittest.TestCase):
    def test_declared_counts(self):
        self.assertEqual(MODEL["counts"], beadlib.EXPECTED_COUNTS)
        self.assertEqual(len(NODES), beadlib.EXPECTED_TOTAL_NODES)
        self.assertEqual(MODEL["status_counts"]["DONE"], 0)

    def test_stage_and_ruling_counts(self):
        self.assertEqual(len(nodes_of("stage")), 7)
        self.assertEqual(len(nodes_of("ruling")), 6)
        self.assertEqual(len(nodes_of("capability")), 81)
        self.assertEqual(len(nodes_of("feature")), 78)
        self.assertEqual(len(nodes_of("module")), 8)

    def test_s0_counts(self):
        self.assertEqual(len(nodes_of("subfeature", "S0")), 15)
        self.assertEqual(len(nodes_of("behavior", "S0")), 15)
        self.assertEqual(len(nodes_of("function")), 16)
        self.assertEqual(len(nodes_of("task")), 16)
        self.assertEqual(len(nodes_of("task_step")), 80)
        self.assertEqual(len(nodes_of("test_case")), 16)
        self.assertEqual(len(nodes_of("eval")), 17)
        self.assertEqual(len(nodes_of("acceptance_criterion")), 17)
        self.assertEqual(len(nodes_of("artifact")), 16)
        self.assertEqual(len(nodes_of("gate")), 1)

    def test_status_vocabulary_is_used(self):
        for status in ("READY", "BLOCKED", "DRAFT", "DECISION-REQUIRED"):
            self.assertGreater(MODEL["status_counts"][status], 0, status)
        self.assertEqual(MODEL["status_counts"]["DONE"], 0)


class CoverageTest(unittest.TestCase):
    def test_all_235_matrix_rows_once(self):
        source_rows = [node["source_row"] for node in NODES if node["source_row"]]
        self.assertEqual(len(source_rows), 235)
        self.assertEqual(set(source_rows), MATRIX_ROWS)
        for row in MATRIX_ROWS:
            self.assertEqual(source_rows.count(row), 1, row)

    def test_all_s0_rows_once(self):
        source_rows = [node["source_row"] for node in NODES if node["source_row"]]
        s0_rows = ["S0"] + [
            row["id"]
            for key in (
                "capabilities",
                "features",
                "use_cases",
                "acceptance_criteria",
                "functions",
                "gates",
            )
            for row in MATRIX[key]
            if row.get("stage") == "S0"
        ]
        self.assertEqual(len(s0_rows), beadlib.EXPECTED_S0_SOURCE_ROWS)
        for row in s0_rows:
            self.assertEqual(source_rows.count(row), 1, row)

    def test_source_sha_matches_matrix(self):
        self.assertEqual(MODEL["source"]["sha256"], beadlib.sha256_file(beadlib.MATRIX_PATH))
        self.assertEqual(MODEL["matrix_version"], MATRIX["matrix_version"])
        self.assertEqual(MODEL["source"]["matrix_path"], beadlib.MATRIX_RELPATH)

    def test_every_source_ref_resolves(self):
        valid = MATRIX_ROWS | beadlib.matrix_source_ids(MATRIX)
        for node in NODES:
            self.assertTrue(node["source_refs"], node["id"])
            for ref in node["source_refs"]:
                self.assertIn(ref, valid, node["id"])


class GraphTest(unittest.TestCase):
    def test_unique_ids(self):
        self.assertEqual(len(NODE_MAP), len(NODES))

    def test_edges_resolve_and_are_typed(self):
        for edge in MODEL["edges"]:
            self.assertIn(edge["type"], beadlib.EDGE_TYPES)
            self.assertIn(edge["from"], NODE_MAP)
            self.assertIn(edge["to"], NODE_MAP)

    def test_acyclic(self):
        self.assertEqual(lint_beads._cycle_failures(MODEL), [])

    def test_parent_types_and_levels(self):
        for edge in MODEL["edges"]:
            if edge["type"] != "parent":
                continue
            child = NODE_MAP[edge["from"]]
            parent = NODE_MAP[edge["to"]]
            self.assertEqual(parent["node_type"], beadlib.EXPECTED_PARENT_TYPE[child["node_type"]])
            self.assertLess(parent["level"], child["level"])

    def test_acceptance_criteria_are_not_a_false_chain(self):
        for ac in nodes_of("acceptance_criterion"):
            self.assertIsNone(ac["parent_id"])
            satisfiers = [
                source
                for source, target, kind in EDGES
                if target == ac["id"] and kind == "satisfies"
            ]
            self.assertGreaterEqual(len(satisfiers), 1, ac["id"])


class S0WorkflowTest(unittest.TestCase):
    def test_s0_unblocked(self):
        stage = NODE_MAP["STG-S0"]
        self.assertEqual(stage["status"], "READY")
        self.assertEqual(stage["depends_on_ruling"], [])

    def test_every_task_has_one_test(self):
        for task in nodes_of("task"):
            tests = [node for node in nodes_of("test_case") if node["parent_id"] == task["id"]]
            self.assertEqual(len(tests), 1, task["id"])
            self.assertIn((tests[0]["id"], task["id"], "tests"), EDGES)

    def test_test_first_dependencies(self):
        for task in nodes_of("task"):
            index = task["metadata"]["plan_task_index"]
            tc = f"TC-S0-{index:02d}"
            step1 = f"STEP-S0-{index:02d}-1"
            step2 = f"STEP-S0-{index:02d}-2"
            step3 = f"STEP-S0-{index:02d}-3"
            step4 = f"STEP-S0-{index:02d}-4"
            step5 = f"STEP-S0-{index:02d}-5"
            self.assertIn((tc, step1, "depends_on"), EDGES)
            self.assertIn((step2, step1, "depends_on"), EDGES)
            self.assertIn((step2, tc, "depends_on"), EDGES)
            self.assertIn((step3, step2, "depends_on"), EDGES)
            self.assertIn((step3, tc, "depends_on"), EDGES)
            self.assertIn((step4, step3, "depends_on"), EDGES)
            self.assertIn((step5, step4, "depends_on"), EDGES)
            acs = NODE_MAP[task["parent_id"]]["metadata"]["linked_acceptance_criteria"]
            for ac in acs:
                self.assertIn((step3, f"ACC-{ac}", "depends_on"), EDGES)
            evals = [
                target
                for source, target, kind in EDGES
                if source == step3 and kind == "depends_on" and target.startswith("EVAL-")
            ]
            self.assertEqual(evals, [], step3)

    def test_shared_ac_eval_does_not_invert_tasks(self):
        for task in nodes_of("task"):
            index = task["metadata"]["plan_task_index"]
            step3 = f"STEP-S0-{index:02d}-3"
            for source, target, kind in EDGES:
                if source != step3 or kind != "depends_on":
                    continue
                self.assertFalse(target.startswith("EVAL-"), target)
                self.assertFalse(
                    target.startswith("TC-") and target != f"TC-S0-{index:02d}", target
                )
                self.assertFalse(
                    target.startswith("STEP-S0-")
                    and not target.startswith(f"STEP-S0-{index:02d}-"),
                    target,
                )

    def test_eval_depends_on_verification(self):
        for eval_node in nodes_of("eval"):
            acid = eval_node["metadata"]["acceptance_criterion"]
            functions = [
                row["id"] for row in MATRIX["functions"] if acid in row.get("links", [])
            ]
            for fn in functions:
                plan = beadlib.PLAN_TASK_BY_FUNCTION[fn]
                self.assertIn(
                    (eval_node["id"], f"STEP-S0-{plan['index']:02d}-4", "depends_on"),
                    EDGES,
                )
                self.assertIn(
                    (eval_node["id"], f"TC-S0-{plan['index']:02d}", "depends_on"),
                    EDGES,
                )

    def test_every_ac_has_one_eval(self):
        for ac in nodes_of("acceptance_criterion"):
            evals = [
                node
                for node in nodes_of("eval")
                if (node["id"], ac["id"], "evaluates") in EDGES
            ]
            self.assertEqual(len(evals), 1, ac["id"])

    def test_eval_fields_match_matrix(self):
        rows = {row["id"]: row for row in MATRIX["acceptance_criteria"]}
        for ac_id, row in rows.items():
            eval_node = NODE_MAP[f"EVAL-{ac_id}"]
            meta = eval_node["metadata"]
            self.assertEqual(meta["check"], row["check"])
            self.assertEqual(meta["failure_witness"], row["failure_witness"])
            self.assertEqual(meta["eval_level"], "L2")
            self.assertEqual(meta["safety_bearing"], row["safety_bearing"])
            self.assertEqual(eval_node["evidence_class"], "not_run")
            self.assertIn(meta["intended_evidence_class"], beadlib.EVIDENCE_CLASSES)

    def test_test_commands_are_exact(self):
        for plan in beadlib.PLAN_TASKS:
            tc = NODE_MAP[f"TC-S0-{plan['index']:02d}"]
            self.assertEqual(tc["metadata"]["test_command"], plan["test_command"])

    def test_intended_evidence_mapping(self):
        expected = {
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
        for acid, evidence in expected.items():
            self.assertEqual(
                NODE_MAP[f"EVAL-{acid}"]["metadata"]["intended_evidence_class"],
                evidence,
                acid,
            )
            self.assertNotEqual(evidence, "isolated_os")

    def test_plan_commands_and_step_titles(self):
        plan_tasks = beadlib.load_plan_tasks()
        self.assertEqual(len(plan_tasks), 16)
        self.assertEqual(
            plan_tasks[13]["test_commands"],
            [
                "python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_offline.py' -v",
                "python3 -m unittest discover -s scripts/tests -p 'test_rg_s0_identity.py' -v",
            ],
        )
        self.assertEqual(
            plan_tasks[9]["test_commands"][1],
            "python3 scripts/rg_s0/check_adr.py docs/decisions/ADR-0001-resource-governor-v2-architecture.md",
        )
        for plan in plan_tasks:
            for number, title in enumerate(plan["steps"], start=1):
                node = NODE_MAP[f"STEP-S0-{plan['index']:02d}-{number}"]
                self.assertEqual(node["metadata"]["step_title"], title)
                self.assertEqual(node["title"], f"Task {plan['index']} step {number}: {title}")

    def test_gate_transitive_closure(self):
        dep_map = {}
        for source, target, kind in EDGES:
            if kind == "depends_on":
                dep_map.setdefault(source, []).append(target)

        def closure(start):
            seen = set()
            stack = list(dep_map.get(start, []))
            while stack:
                current = stack.pop()
                if current in seen:
                    continue
                seen.add(current)
                stack.extend(dep_map.get(current, []))
            return seen

        gate_seen = closure("GATE-G-01")
        for plan in beadlib.PLAN_TASKS:
            self.assertIn(f"STEP-S0-{plan['index']:02d}-5", gate_seen)
        for node in NODES:
            if node["node_type"] == "artifact":
                self.assertIn(node["id"], gate_seen)
                producer = node["metadata"]["producer_source_id"]
                plan = beadlib.PLAN_TASK_BY_FUNCTION[producer]
                self.assertIn(f"STEP-S0-{plan['index']:02d}-4", closure(node["id"]))
                self.assertIn(f"STEP-S0-{plan['index']:02d}-5", closure(node["id"]))
            if node["node_type"] in {"task_step", "eval"}:
                if node["node_type"] == "eval":
                    self.assertIn(node["id"], gate_seen)

    def test_g01_artifacts_and_producers(self):
        gate = NODE_MAP["GATE-G-01"]
        self.assertEqual(sorted(gate["metadata"]["artifacts"]), sorted(MATRIX_ARTIFACTS))
        self.assertEqual(len(gate["metadata"]["artifact_ids"]), 16)
        for path, fn in MATRIX_PRODUCERS.items():
            matches = [
                node
                for node in nodes_of("artifact")
                if node["metadata"]["artifact_path"] == path
            ]
            self.assertEqual(len(matches), 1, path)
            self.assertEqual(matches[0]["metadata"]["producer_source_id"], fn)
            self.assertIn((f"FUN-{fn}", matches[0]["id"], "produces"), EDGES)
            plan = beadlib.PLAN_TASK_BY_FUNCTION[fn]
            self.assertIn(
                (matches[0]["id"], f"STEP-S0-{plan['index']:02d}-4", "depends_on"),
                EDGES,
            )
            self.assertIn(
                (matches[0]["id"], f"STEP-S0-{plan['index']:02d}-5", "depends_on"),
                EDGES,
            )


class BlockedStageTest(unittest.TestCase):
    def test_blocked_inherits_rulings(self):
        for node in NODES:
            if node["status"] != "BLOCKED":
                continue
            stage = NODE_MAP[f"STG-{node['stage']}"]
            self.assertEqual(
                sorted(node["depends_on_ruling"]),
                sorted(stage["depends_on_ruling"]),
                node["id"],
            )
            for ruling in stage["depends_on_ruling"]:
                self.assertIn((node["id"], f"RUL-{ruling}", "blocked_by"), EDGES)

    def test_no_blocked_stage_implementation(self):
        forbidden = {
            "function",
            "task",
            "task_step",
            "test_case",
            "eval",
            "acceptance_criterion",
        }
        for node in NODES:
            if node["stage"] in {"S1", "S2", "S3", "S4", "S5", "S6"}:
                self.assertNotIn(node["node_type"], forbidden, node["id"])

    def test_s1_depth(self):
        self.assertEqual(len(nodes_of("module", "S1")), 8)
        self.assertEqual(len(nodes_of("subfeature", "S1")), 10)
        self.assertEqual(len(nodes_of("behavior", "S1")), 10)
        for node in nodes_of("module", "S1") + nodes_of("subfeature", "S1") + nodes_of("behavior", "S1"):
            self.assertEqual(node["status"], "BLOCKED")

    def test_s2_to_s6_definition_only(self):
        for stage in ("S2", "S3", "S4", "S5", "S6"):
            features = nodes_of("feature", stage)
            self.assertEqual(len(nodes_of("subfeature", stage)), len(features))
            self.assertEqual(len(nodes_of("behavior", stage)), len(features))
            for node in features + nodes_of("subfeature", stage) + nodes_of("behavior", stage):
                self.assertEqual(node["status"], "BLOCKED")

    def test_rulings_are_open_decisions(self):
        rulings = nodes_of("ruling")
        self.assertEqual(sorted(node["source_row"] for node in rulings), [f"R-{n:02d}" for n in range(1, 7)])
        for ruling in rulings:
            self.assertEqual(ruling["status"], "DECISION-REQUIRED")
            self.assertEqual(ruling["metadata"]["decision_status"], "OPEN")


class PortabilityTest(unittest.TestCase):
    def test_parity(self):
        jsonl = lint_beads._read_jsonl(ROOT / "beads.jsonl")
        csv_rows = lint_beads._read_csv(ROOT / "beads.csv")
        self.assertEqual(len(jsonl), len(NODES))
        self.assertEqual(len(csv_rows), len(NODES))
        self.assertEqual({row["id"] for row in jsonl}, set(NODE_MAP))
        self.assertEqual({row["id"] for row in csv_rows}, set(NODE_MAP))
        for row in csv_rows:
            node = NODE_MAP[row["id"]]
            self.assertEqual(row["status"], node["status"])
            self.assertEqual(row["title"], node["title"])
            self.assertEqual(row["parent_id"], node["parent_id"] or "")
            self.assertEqual(json.loads(row["metadata_json"]), node["metadata"])

    def test_test_matrix_parity(self):
        test_matrix = json.loads((ROOT / "test-matrix.json").read_text(encoding="utf-8"))
        rows = lint_beads._read_csv(ROOT / "test-matrix.csv")
        self.assertEqual(len(test_matrix["tasks"]), 16)
        self.assertEqual(len(test_matrix["evals"]), 17)
        self.assertEqual(len(rows), 33)
        for row in test_matrix["tasks"]:
            self.assertTrue(row["test_command"].startswith("python3 -m unittest"))
            self.assertEqual(row["evidence_class"], "not_run")

    def test_github_payload_is_offline(self):
        payload = json.loads((ROOT / "github-items.json").read_text(encoding="utf-8"))
        self.assertFalse(payload["sync"]["network_required"])
        self.assertEqual(payload["sync"]["live_api_calls"], 0)
        expected = {node["id"] for node in NODES if node["node_type"] != "artifact"}
        self.assertEqual({item["id"] for item in payload["items"]}, expected)

    def test_schema_contract(self):
        schema = json.loads((ROOT / "bead.schema.json").read_text(encoding="utf-8"))
        self.assertFalse(schema["additionalProperties"])
        bead = schema["$defs"]["bead"]
        self.assertFalse(bead["additionalProperties"])
        self.assertEqual(set(bead["properties"]["status"]["enum"]), set(beadlib.STATUS_VALUES))
        self.assertEqual(set(bead["properties"]["node_type"]["enum"]), set(beadlib.NODE_TYPES))
        self.assertEqual(lint_beads.validate_schema(MODEL, schema, schema), [])

    def test_no_banned_tokens_in_package_owned_files(self):
        for path in lint_beads._text_files(ROOT):
            text = path.read_text(encoding="utf-8", errors="ignore")
            self.assertEqual(beadlib.banned_hits(text), [], path.name)

    def test_hygiene_patterns(self):
        samples = {
            "private_var_path": "/" + "private" + "/" + "var" + "/x",
            "homebrew_root": "/" + "opt" + "/" + "homebrew" + "/x",
            "short_home": "~" + "/x",
            "personal_email": "a" + "@" + "b" + "." + "co",
            "windows_home_path": "C:" + "\\" + "Users" + "\\" + "name",
        }
        for expected, sample in samples.items():
            names = {name for name, hit in beadlib.banned_hits(sample)}
            self.assertIn(expected, names, expected)

    def test_no_absolute_target_paths(self):
        for node in NODES:
            if node["target_path"]:
                self.assertFalse(node["target_path"].startswith("/"), node["id"])

    def test_no_completion_claims(self):
        for node in NODES:
            self.assertNotEqual(node["status"], "DONE", node["id"])
            self.assertIsNot(node["metadata"].get("completed"), True, node["id"])


class ImportPlanTest(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((ROOT / "beads-import.json").read_text(encoding="utf-8"))
        self.by_id = {item["key"]: item for item in self.plan["nodes"]}

    def test_all_nodes_and_artifacts_are_present(self):
        self.assertEqual(self.plan["kind"], "aep-resource-governor-beads-graph-plan")
        self.assertEqual(self.plan["validation"]["status"], "UNPROBED")
        self.assertFalse(self.plan["validation"]["live_validated"])
        self.assertFalse(self.plan["validation"]["bd_called"])
        self.assertEqual(len(self.plan["nodes"]), len(NODES))
        self.assertEqual(set(self.by_id), set(NODE_MAP))
        for node in NODES:
            item = self.by_id[node["id"]]
            self.assertEqual(item["external_ref"], f"aep-rg-v2:{node['id']}")
            self.assertEqual(item["type"], beadlib.BEADS_ISSUE_TYPE[node["node_type"]])
            self.assertEqual(item["priority"], beadlib.beads_priority(node))
            self.assertEqual(item["status"], node["status"])
            self.assertEqual(item["parent_key"], node["parent_id"])
            self.assertEqual(item["metadata"]["aep_rg_v2"]["bead_id"], node["id"])
        artifacts = {node["id"] for node in NODES if node["node_type"] == "artifact"}
        self.assertEqual(len(artifacts), 16)
        self.assertTrue(artifacts <= set(self.by_id))

    def test_parent_child_and_blocking_parity(self):
        children = {}
        outgoing = {}
        for edge in MODEL["edges"]:
            outgoing.setdefault(edge["from"], []).append(edge)
            if edge["type"] == "parent":
                children.setdefault(edge["to"], []).append(edge["from"])
        for node in NODES:
            item = self.by_id[node["id"]]
            self.assertEqual(item["child_keys"], sorted(children.get(node["id"], [])), node["id"])
            expected_blocking = sorted(
                [
                    {"key": edge["to"], "relation": "blocked_by"}
                    for edge in outgoing.get(node["id"], [])
                    if edge["type"] == "blocked_by"
                ]
                + [
                    {"key": edge["to"], "relation": "depends_on"}
                    for edge in outgoing.get(node["id"], [])
                    if edge["type"] == "depends_on"
                ],
                key=lambda entry: (entry["relation"], entry["key"]),
            )
            self.assertEqual(item["blocking_dependencies"], expected_blocking, node["id"])

    def test_edges_and_description_machine_block(self):
        self.assertEqual(len(self.plan["edges"]), len(MODEL["edges"]))
        actual = {
            (edge["from"], edge["to"], edge["canonical_type"]): edge
            for edge in self.plan["edges"]
        }
        for edge in MODEL["edges"]:
            projected = actual[(edge["from"], edge["to"], edge["type"])]
            expected_type = (
                "parent-child"
                if edge["type"] == "parent"
                else "blocks"
                if edge["type"] in {"blocked_by", "depends_on"}
                else "validates"
                if edge["type"] in {"tests", "evaluates", "satisfies"}
                else "related"
            )
            self.assertEqual(projected["type"], expected_type)
            self.assertEqual(
                projected["native"],
                edge["type"] in {"parent", "blocked_by", "depends_on"},
            )
        for node in NODES:
            description = self.by_id[node["id"]]["description"]
            block = description.split("<!-- aep-rg-v2:begin\n", 1)[1].split("\naep-rg-v2:end -->", 1)[0]
            machine = json.loads(block)
            claimed = machine.pop("content_hash")
            digest = "sha256:" + beadlib.sha256_bytes(
                lint_beads._canonical_json(machine).encode("utf-8")
            )
            self.assertEqual(claimed, digest, node["id"])


class GeneratorTest(unittest.TestCase):
    def test_deterministic_render(self):
        first = build_beads.render_outputs(MATRIX)
        second = build_beads.render_outputs(MATRIX)
        self.assertEqual(first, second)
        for name, text in first.items():
            self.assertEqual((ROOT / name).read_text(encoding="utf-8"), text, name)

    def test_linter_verdict_and_package_acceptance(self):
        report = lint_beads.run_lint(ROOT)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["summary"]["failed"], 0)
        for check in report["checks"]:
            self.assertEqual(check["status"], "PASS", check["id"])
        for pac in report["package_acceptance"]:
            self.assertEqual(pac["result"], "PASS", pac["id"])

    def test_mutation_self_test(self):
        result = lint_beads.run_self_test(MODEL, MATRIX, ROOT)
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["rejected"], beadlib.EXPECTED_MUTATION_TESTS)
        self.assertEqual(len(result["mutations"]), beadlib.EXPECTED_MUTATION_TESTS)

    def test_docs_exist(self):
        for name in ("README.md", "ARCHITECTURE.md", "ACCEPTANCE.md", "ROLLBACK.md"):
            self.assertTrue((ROOT / name).is_file(), name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
