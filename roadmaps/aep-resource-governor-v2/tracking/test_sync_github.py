#!/usr/bin/env python3
"""Unit tests for the dry-run-first GitHub Projects V2 synchronizer.

Run from this directory with bytecode disabled:

    PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest test_sync_github.py -v

The tests never call GitHub.  FakeRunner implements the small GraphQL surface
used by sync_github.py and records every request so batching and dry-run
behaviour can be asserted.
"""

from __future__ import annotations

import copy
import io
import json
import re
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

import sync_github as sync
import beadlib

ROOT = Path(__file__).resolve().parent
DESIRED = sync.build_desired_state()
PROJECT = sync.ProjectInfo(
    id="PVT_test",
    number=1,
    title=sync.DEFAULT_TITLE,
    owner="octocat",
    linked_repos=[sync.DEFAULT_REPO],
    sync_marker=True,
)


def make_fields(include_status: bool = False, omit: tuple[str, ...] = ()) -> list[sync.FieldDef]:
    fields: list[sync.FieldDef] = []
    for index, spec in enumerate(sync.FIELD_SPECS):
        if spec["name"] in omit:
            continue
        options = {
            option: f"OPT_{index}_{option_index}" for option_index, option in enumerate(spec["options"])
        }
        fields.append(
            sync.FieldDef(
                id=f"PVTF_{index}",
                name=spec["name"],
                data_type=spec["data_type"],
                options=options,
            )
        )
    if include_status:
        fields.append(
            sync.FieldDef(
                id="PVTF_builtin_status",
                name="Status",
                data_type="SINGLE_SELECT",
                options={"Todo": "STATUS_TODO", "In Progress": "STATUS_PROGRESS", "Done": "STATUS_DONE"},
            )
        )
    return fields


FIELDS = make_fields()


def make_items(
    records: list[sync.DesiredRecord] | None = None,
    fields: list[sync.FieldDef] | None = None,
) -> list[sync.ActualItem]:
    records = records if records is not None else DESIRED.records
    field_names = {field.name for field in (fields or FIELDS)}
    items: list[sync.ActualItem] = []
    for index, record in enumerate(records):
        values = {name: value for name, value in record.fields.items() if name in field_names}
        items.append(
            sync.ActualItem(
                item_id=f"PVTI_{index:04d}",
                content_id=f"DI_{index:04d}",
                content_type="DraftIssue",
                title=record.title,
                body=record.body,
                number=None,
                state=None,
                fields=values,
            )
        )
    return items


def make_actual(
    records: list[sync.DesiredRecord] | None = None,
    project: sync.ProjectInfo | None = PROJECT,
    fields: list[sync.FieldDef] | None = None,
    items: list[sync.ActualItem] | None = None,
) -> sync.ActualState:
    return sync.ActualState(
        project=project,
        fields=fields if fields is not None else FIELDS,
        items=items if items is not None else make_items(records, fields),
    )


def subset(desired: sync.DesiredState, bead_ids: list[str]) -> sync.DesiredState:
    wanted = set(bead_ids)
    records = [record for record in desired.records if record.bead_id in wanted]
    counts = dict(desired.counts)
    counts.update(
        {
            "included": len(records),
            "excluded": desired.canonical_total - len(records),
            "excluded_node_types": {"not_selected": desired.canonical_total - len(records)},
        }
    )
    return replace(desired, records=records, counts=counts, excluded_ids=set())


def synthetic_rollback_state(operations: list[dict]) -> dict:
    return {
        "schema": sync.STATE_SCHEMA,
        "runs": {
            "synthetic-run": {
                "run_id": "synthetic-run",
                "mode": "apply",
                "status": "completed",
                "project": PROJECT.to_dict(),
                "operations": operations,
            }
        },
    }


OP_RE = re.compile(r"^\s*(query|mutation)\s+(\w+)", re.S)


class FakeRunner:
    """A deterministic in-memory GitHub Projects V2 GraphQL runner."""

    def __init__(
        self,
        project: sync.ProjectInfo | None = PROJECT,
        fields: list[sync.FieldDef] | None = None,
        items: list[sync.ActualItem] | None = None,
        repo: str = sync.DEFAULT_REPO,
        infinite_items: bool = False,
        owner_type: str = "User",
    ):
        self.project = copy.deepcopy(project)
        self.fields = copy.deepcopy(fields if fields is not None else FIELDS)
        self.items = copy.deepcopy(items if items is not None else [])
        self.repo = repo
        self.infinite_items = infinite_items
        self.owner_type = owner_type
        self.calls: list[tuple[str, dict]] = []
        self.fail_batch_create_call: int | None = None
        self.batch_create_calls = 0
        self.counter = 0
        self.archived_ids: set[str] = set()
        self.archived_content_ids: set[str] = set()
        self.mutation_targets: list[tuple[str, list[str]]] = []
        self.fail_operations: dict[str, sync.SyncError] = {}
        self.error_responses: dict[str, dict] = {}
        self.rate_remaining = 5000

    def _next(self, prefix: str) -> str:
        self.counter += 1
        return f"{prefix}_{self.counter:04d}"

    def _field_nodes(self) -> list[dict]:
        nodes = []
        for field in self.fields:
            node = {"id": field.id, "name": field.name, "dataType": field.data_type}
            if field.options:
                node["options"] = [{"id": oid, "name": name} for name, oid in field.options.items()]
            nodes.append(node)
        return nodes

    def _project_node(self) -> dict:
        assert self.project is not None
        return {"id": self.project.id, "number": self.project.number, "title": self.project.title}

    def _item_node(self, item: sync.ActualItem) -> dict:
        field_values = []
        for name, value in item.fields.items():
            field = next((f for f in self.fields if f.name == name), None)
            if field is None:
                continue
            if field.data_type == "SINGLE_SELECT":
                field_values.append(
                    {
                        "name": value,
                        "optionId": field.options.get(value, ""),
                        "field": {"name": name},
                    }
                )
            else:
                field_values.append({"text": value, "field": {"name": name}})
        content: dict = {
            "__typename": item.content_type,
            "id": item.content_id,
            "title": item.title,
            "body": item.body,
        }
        if item.content_type != "DraftIssue":
            content["number"] = item.number
            content["state"] = item.state
        return {
            "id": item.item_id,
            "isArchived": item.is_archived,
            "content": content,
            "fieldValues": {"nodes": field_values},
        }

    def _error(self, message: str = "injected failure") -> dict:
        return {"errors": [{"message": message, "type": "INJECTED", "path": ["c0"]}], "data": {}}

    def run(self, query: str, variables: dict | None = None) -> dict:
        variables = dict(variables or {})
        match = OP_RE.match(query)
        if not match:
            raise AssertionError("query has no operation name")
        operation = match.group(2)
        self.calls.append((operation, variables))
        if operation in self.fail_operations:
            raise self.fail_operations[operation]
        if operation in self.error_responses:
            return self.error_responses[operation]

        if operation == "RateLimitBudget":
            return {
                "data": {
                    "rateLimit": {
                        "cost": 1,
                        "remaining": self.rate_remaining,
                        "limit": 5000,
                        "resetAt": "2026-11-27T12:00:00Z",
                    }
                }
            }
        if operation == "ProjectsViewer":
            projects = [self._project_node()] if self.project else []
            return {
                "data": {
                    "viewer": {
                        "login": self.project.owner if self.project else "octocat",
                        "id": "U_me",
                        "projectsV2": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": projects,
                        },
                    }
                }
            }
        if operation == "ProjectsOwner":
            if self.owner_type == "Unknown":
                return {"data": {"repositoryOwner": None}}
            projects = [self._project_node()] if self.project else []
            login = self.project.owner if self.project else variables.get("login")
            node = {
                "__typename": self.owner_type,
                "login": login,
                "id": "U_owner" if self.owner_type == "User" else "O_owner",
                "projectsV2": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": projects,
                },
            }
            return {"data": {"repositoryOwner": node}}
        if operation in {"ProjectNumberViewer", "ProjectNumberOwner"}:
            project = self._project_node() if self.project else None
            if operation == "ProjectNumberViewer":
                selected = {"login": "octocat", "id": "U_me", "projectV2": project}
                return {"data": {"viewer": selected}}
            if self.owner_type == "Unknown":
                return {"data": {"repositoryOwner": None}}
            selected = {
                "__typename": self.owner_type,
                "login": self.project.owner if self.project else variables.get("login"),
                "id": "U_owner" if self.owner_type == "User" else "O_owner",
                "projectV2": project,
            }
            return {"data": {"repositoryOwner": selected}}
        if operation == "Fields":
            if not self.project:
                return {"data": {"node": None}}
            return {
                "data": {
                    "node": {
                        "fields": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": self._field_nodes(),
                        }
                    }
                }
            }
        if operation == "Items":
            if not self.project:
                return {"data": {"node": None}}
            # GitHub omits archived items unless archivedStates is requested.
            archived_requested = "archivedStates" in query
            live = [
                item
                for item in self.items
                if item.item_id and (archived_requested or not item.is_archived)
            ]
            if self.infinite_items:
                return {
                    "data": {
                        "node": {
                            "items": {
                                "pageInfo": {"hasNextPage": True, "endCursor": "same"},
                                "nodes": [self._item_node(item) for item in live],
                            }
                        }
                    }
                }
            page_size = int(variables.get("pageSize") or 100)
            offset = int(variables.get("cursor") or 0)
            page = live[offset : offset + page_size]
            has_next = offset + page_size < len(live)
            return {
                "data": {
                    "node": {
                        "items": {
                            "pageInfo": {
                                "hasNextPage": has_next,
                                "endCursor": str(offset + page_size) if has_next else None,
                            },
                            "nodes": [self._item_node(item) for item in page],
                        }
                    }
                }
            }
        if operation in {"ProjectMeta", "ProjectMetaReadme"}:
            if not self.project:
                return {"data": {"node": None}}
            node = {
                "id": self.project.id,
                "number": self.project.number,
                "title": self.project.title,
                "readme": self.project.readme
                if self.project.readme is not None
                else (sync.PROJECT_MARKER if self.project.sync_marker else ""),
                "public": False,
                "repositories": {
                    "nodes": [{"nameWithOwner": name} for name in (self.project.linked_repos or [])]
                },
            }
            if operation == "ProjectMeta":
                node["shortDescription"] = ""
            return {"data": {"node": node}}
        if operation == "ViewerIdentity":
            return {"data": {"viewer": {"id": "U_me", "login": "octocat"}}}
        if operation == "OwnerIdentity":
            if self.owner_type == "Unknown":
                return {"data": {"repositoryOwner": None}}
            return {
                "data": {
                    "repositoryOwner": {
                        "__typename": self.owner_type,
                        "id": "U_owner" if self.owner_type == "User" else "O_owner",
                        "login": variables.get("login"),
                    }
                }
            }
        if operation == "RepositoryId":
            return {"data": {"repository": {"id": "R_repo", "nameWithOwner": self.repo}}}

        if operation == "CreateProject":
            self.project = sync.ProjectInfo(
                id="PVT_created",
                number=7,
                title=str(variables.get("title")),
                owner="octocat",
                linked_repos=[],
                sync_marker=False,
            )
            return {"data": {"createProjectV2": {"projectV2": self._project_node()}}}
        if operation == "MarkProject":
            assert self.project is not None
            self.project.readme = str(variables.get("readme") or "")
            self.project.sync_marker = sync.PROJECT_MARKER in self.project.readme
            return {"data": {"updateProjectV2": {"projectV2": {"id": self.project.id}}}}
        if operation in {"CreateTextField", "CreateSelectField"}:
            name = str(variables.get("name"))
            options = {
                str(option["name"]): self._next("OPT")
                for option in variables.get("options") or []
            }
            field = sync.FieldDef(
                id=self._next("PVTF"),
                name=name,
                data_type="SINGLE_SELECT" if operation == "CreateSelectField" else "TEXT",
                options=options,
            )
            self.fields.append(field)
            node = {"id": field.id, "name": field.name, "dataType": field.data_type}
            if options:
                node["options"] = [{"id": oid, "name": name} for name, oid in options.items()]
            return {"data": {"createProjectV2Field": {"projectV2Field": node}}}
        if operation == "LinkRepo":
            assert self.project is not None
            if self.repo not in (self.project.linked_repos or []):
                self.project.linked_repos = list(self.project.linked_repos or []) + [self.repo]
            return {"data": {"linkProjectV2ToRepository": {"repository": {"id": "R_repo"}}}}

        if operation == "BatchCreate":
            self.batch_create_calls += 1
            if self.fail_batch_create_call == self.batch_create_calls:
                return self._error("injected create failure")
            data = {}
            indexes = sorted(
                int(key[1:]) for key in variables if re.fullmatch(r"t\d+", key)
            )
            for index in indexes:
                item = sync.ActualItem(
                    item_id=self._next("PVTI"),
                    content_id=self._next("DI"),
                    content_type="DraftIssue",
                    title=str(variables[f"t{index}"]),
                    body=str(variables[f"b{index}"]),
                    number=None,
                    state=None,
                    fields={},
                )
                self.items.append(item)
                data[f"c{index}"] = {"projectItem": {"id": item.item_id}}
            return {"data": data}
        if operation == "BatchFields":
            data = {}
            errors = []
            targets = []
            for key in sorted(variables):
                match_index = re.fullmatch(r"i(\d+)", key)
                if not match_index:
                    continue
                index = match_index.group(1)
                item_id = variables[f"i{index}"]
                targets.append(item_id)
                field_id = variables[f"f{index}"]
                value = variables[f"v{index}"]
                item = next((candidate for candidate in self.items if candidate.item_id == item_id), None)
                field = next((candidate for candidate in self.fields if candidate.id == field_id), None)
                if item is None or field is None:
                    data[f"u{index}"] = None
                    errors.append({"message": "unknown or archived item", "path": [f"u{index}"]})
                    continue
                if field.data_type == "SINGLE_SELECT":
                    name = next((name for name, oid in field.options.items() if oid == value), value)
                    item.fields[field.name] = name
                else:
                    item.fields[field.name] = value
                data[f"u{index}"] = {"projectV2Item": {"id": item_id}}
            self.mutation_targets.append((operation, targets))
            response = {"data": data}
            if errors:
                response["errors"] = errors
            return response
        if operation == "BatchClear":
            data = {}
            errors = []
            targets = []
            for key in sorted(variables):
                match_index = re.fullmatch(r"i(\d+)", key)
                if not match_index:
                    continue
                index = match_index.group(1)
                item_id = variables[f"i{index}"]
                targets.append(item_id)
                item = next(
                    (candidate for candidate in self.items if candidate.item_id == item_id),
                    None,
                )
                field = next(
                    (candidate for candidate in self.fields if candidate.id == variables[f"f{index}"]),
                    None,
                )
                if item is None or field is None:
                    data[f"c{index}"] = None
                    errors.append({"message": "unknown or archived item", "path": [f"c{index}"]})
                    continue
                item.fields.pop(field.name, None)
                data[f"c{index}"] = {"projectV2Item": {"id": item_id}}
            self.mutation_targets.append((operation, targets))
            response = {"data": data}
            if errors:
                response["errors"] = errors
            return response
        if operation in {"BatchDraftBody", "BatchIssueBody"}:
            data = {}
            errors = []
            targets = []
            indexes = sorted(
                int(key[1:]) for key in variables if re.fullmatch(r"[dt]\d+", key)
            )
            for index in indexes:
                content_key = f"d{index}" if f"d{index}" in variables else f"i{index}"
                content_id = variables[content_key]
                targets.append(content_id)
                item = next((candidate for candidate in self.items if candidate.content_id == content_id), None)
                if item is None:
                    data[f"u{index}"] = None
                    errors.append({"message": "unknown or archived content", "path": [f"u{index}"]})
                    continue
                item.title = str(variables[f"t{index}"])
                item.body = str(variables[f"b{index}"])
                data[f"u{index}"] = {"draftIssue": {"id": content_id}}
            self.mutation_targets.append((operation, targets))
            response = {"data": data}
            if errors:
                response["errors"] = errors
            return response
        if operation == "BatchArchive":
            data = {}
            for key in sorted(variables):
                match_index = re.fullmatch(r"i(\d+)", key)
                if not match_index:
                    continue
                index = match_index.group(1)
                item_id = variables[f"i{index}"]
                item = next((candidate for candidate in self.items if candidate.item_id == item_id), None)
                if item is not None and item.content_id:
                    self.archived_content_ids.add(item.content_id)
                self.items = [item for item in self.items if item.item_id != item_id]
                self.archived_ids.add(item_id)
                data[f"a{index}"] = {"item": {"id": item_id}}
            self.mutation_targets.append((operation, [variables[f"i{i}"] for i in sorted(
                int(re.fullmatch(r"i(\d+)", key).group(1)) for key in variables if re.fullmatch(r"i\d+", key)
            )]))
            return {"data": data}
        raise AssertionError(f"unexpected operation {operation}")


class SourceTest(unittest.TestCase):
    def test_default_and_artifact_counts(self):
        self.assertEqual(len(DESIRED.records), 505)
        self.assertEqual(DESIRED.counts["canonical_total"], 521)
        self.assertEqual(DESIRED.counts["desired"], 505)
        self.assertEqual(DESIRED.counts["included"], 505)
        self.assertEqual(DESIRED.counts["excluded"], 16)
        self.assertEqual(DESIRED.counts["excluded_node_types"], {"artifact": 16})
        self.assertNotIn("artifact", {record.node_type for record in DESIRED.records})

    def test_artifact_opt_in(self):
        with_artifacts = sync.build_desired_state(include_artifacts=True)
        self.assertEqual(len(with_artifacts.records), 521)
        self.assertEqual(with_artifacts.counts["included"], 521)
        self.assertEqual(with_artifacts.counts["excluded"], 0)
        self.assertIn("artifact", {record.node_type for record in with_artifacts.records})

    def test_exclusion_fallback_preserves_canonical_graph(self):
        fallback = sync.build_desired_state(exclude_node_types=["killed_candidate"])
        self.assertEqual(len(fallback.records), 499)
        self.assertEqual(fallback.counts["included"], 499)
        self.assertEqual(fallback.counts["excluded"], 22)
        self.assertEqual(fallback.counts["excluded_node_types"]["killed_candidate"], 6)
        self.assertNotIn("killed_candidate", {record.node_type for record in fallback.records})
        self.assertEqual(fallback.canonical_total, 521)

    def test_shared_hygiene_patterns_are_aligned(self):
        names = {name for name, _pattern in sync.BANNED_PATTERNS}
        for name, _pattern in beadlib.BANNED_PATTERNS:
            self.assertIn(name, names)
        self.assertIn("token_like", names)
        windows = "C:" + chr(92) + "Users" + chr(92) + "someone"
        private_var = "/" + "private" + "/" + "var" + "/tmp"
        self.assertTrue(sync.banned_hits(windows))
        self.assertTrue(sync.banned_hits(private_var))
        self.assertTrue(sync.banned_hits("~" + "/state"))
        self.assertTrue(sync.banned_hits("host." + "local"))
        self.assertTrue(sync.banned_hits("person" + "@" + "example.invalid"))

    def test_execution_edges_cover_non_eval_nodes(self):
        desired = sync.build_desired_state(include_artifacts=True)
        records = {record.bead_id: record for record in desired.records}
        step3 = records["STEP-S0-00-3"]
        self.assertTrue(any(edge["to"].startswith("TC-") for edge in step3.machine["execution_edges"]))
        artifact = records["ART-s0-gate-bundle"]
        self.assertTrue(any(
            edge["to"].startswith("STEP-") for edge in artifact.machine["execution_edges"]
        ))
        self.assertTrue(any(
            edge["to"].startswith("TC-") for edge in records["EVAL-AC-01"].machine["execution_edges"]
        ))

    def test_deterministic_desired_state(self):
        first = sync.build_desired_state()
        second = sync.build_desired_state()
        self.assertEqual(
            [record.content_hash for record in first.records],
            [record.content_hash for record in second.records],
        )
        self.assertEqual([record.body for record in first.records], [record.body for record in second.records])

    def test_dynamic_edge_set_and_contract_classification(self):
        beads = sync.read_json(sync.DEFAULT_BEADS)
        payload = sync.read_json(sync.DEFAULT_PAYLOAD)
        extra_edges = [
            {"from": "STEP-S0-00-3", "to": "ACC-AC-01", "type": "depends_on"},
            {"from": "STEP-S0-00-3", "to": "ACC-AC-01", "type": "contract_check"},
            {"from": "EVAL-AC-01", "to": "STEP-S0-00-4", "type": "depends_on"},
            {"from": "ART-s0-gate-bundle", "to": "STEP-S0-00-4", "type": "depends_on"},
            {"from": "GATE-G-01", "to": "STEP-S0-00-4", "type": "depends_on"},
        ]
        for edge in extra_edges:
            if edge not in beads["edges"]:
                beads["edges"].append(edge)
        errors = sync.validate_documents(beads, payload)
        self.assertFalse([error for error in errors if error["code"] in {"EDGE_COUNT", "EDGE_TYPE"}])

        with tempfile.TemporaryDirectory() as directory:
            beads_path = Path(directory) / "beads.json"
            payload_path = Path(directory) / "github-items.json"
            sync.write_json_atomic(beads_path, beads)
            sync.write_json_atomic(payload_path, payload)
            desired = sync.build_desired_state(
                beads_path=beads_path,
                payload_path=payload_path,
                include_artifacts=True,
            )
        records = {record.bead_id: record for record in desired.records}
        step3 = records["STEP-S0-00-3"]
        self.assertIn("ACC-AC-01", step3.machine["acceptance_contracts"])
        self.assertTrue(any(edge["type"] == "depends_on" for edge in step3.machine["contract_edges"]))
        self.assertIn("STEP-S0-00-4", records["EVAL-AC-01"].machine["eval_execution"])
        self.assertIn("STEP-S0-00-4", records["ART-s0-gate-bundle"].machine["artifact_dependencies"])
        self.assertIn("STEP-S0-00-4", records["GATE-G-01"].machine["gate_all_dependencies"])
        self.assertIn("**Acceptance contracts:**", step3.generated_block)
        self.assertIn("**Eval execution:**", records["EVAL-AC-01"].generated_block)
        self.assertIn("**Artifact dependencies:**", records["ART-s0-gate-bundle"].generated_block)
        self.assertIn("**Gate dependencies:**", records["GATE-G-01"].generated_block)


class PlanTest(unittest.TestCase):
    def test_deterministic_plan(self):
        actual = make_actual(items=[])
        first = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        second = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        self.assertEqual(first.to_dict(), second.to_dict())
        self.assertEqual(
            [operation.op_key for operation in first.operations],
            [operation.op_key for operation in second.operations],
        )

    def test_existing_project_reused(self):
        actual = make_actual(items=[])
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        self.assertEqual(plan.actions()["create_project"], 0)
        self.assertEqual(plan.actions()["create_item"], 505)
        self.assertFalse(plan.errors)

    def test_missing_project_plan_is_explicit(self):
        actual = make_actual(project=None, items=[])
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        create_project = [operation for operation in plan.operations if operation.action == "create_project"]
        self.assertEqual(len(create_project), 1)
        self.assertTrue(create_project[0].explicit)
        self.assertEqual(plan.actions()["create_item"], 505)
        self.assertEqual(plan.actions()["create_field"], 8)

    def test_duplicate_identity_rejected(self):
        items = make_items(DESIRED.records[:2])
        items.append(copy.deepcopy(items[0]))
        actual = make_actual(items=items)
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        codes = {error["code"] for error in plan.errors}
        self.assertIn("DUPLICATE_IDENTITY", codes)

    def test_items_query_requests_archived_states(self):
        self.assertIn("archivedStates: [ARCHIVED, NOT_ARCHIVED]", sync.Q_ITEMS)
        self.assertIn("isArchived", sync.Q_ITEMS)
        node = {
            "id": "PVTI_test",
            "isArchived": True,
            "content": {"__typename": "DraftIssue", "id": "DI_test", "title": "t", "body": "b"},
            "fieldValues": {"nodes": []},
        }
        item = sync.ActualItem.from_graphql(node)
        self.assertTrue(item.is_archived)
        self.assertTrue(sync.ActualItem.from_dict(item.to_dict()).is_archived)
        self.assertFalse(sync.ActualItem.from_graphql({**node, "isArchived": False}).is_archived)

    def test_fully_archived_projection_plans_nothing(self):
        items = make_items(DESIRED.records)
        for item in items[:167]:
            item.is_archived = True
        actual = make_actual(items=items)
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual(plan.actions().get("create_item", 0), 0)
        self.assertEqual(plan.actions().get("update_field", 0), 0)
        self.assertEqual(plan.actions().get("update_body", 0), 0)
        self.assertEqual(plan.counts["archived_skipped"], 167)
        checks, _warnings, _plan = sync.verify_state(DESIRED, actual, sync.SyncOptions())
        self.assertEqual({check["id"]: check["status"] for check in checks}["COVERAGE"], "PASS")
        coverage = next(check for check in checks if check["id"] == "COVERAGE")
        self.assertIn("505/505", coverage["detail"])
        self.assertIn("338 active", coverage["detail"])
        self.assertIn("167 archived", coverage["detail"])

    def test_active_and_archived_twin_still_duplicates(self):
        record = DESIRED.records[0]
        desired = subset(DESIRED, [record.bead_id])
        active = make_items(desired.records)[0]
        archived = copy.deepcopy(active)
        archived.item_id = "PVTI_archived"
        archived.content_id = "DI_archived"
        archived.is_archived = True
        actual = make_actual(records=desired.records, items=[archived, active])
        plan = sync.build_plan(desired, actual, sync.SyncOptions())
        self.assertIn("DUPLICATE_IDENTITY", {error["code"] for error in plan.errors})
        checks, _warnings, _plan = sync.verify_state(desired, actual, sync.SyncOptions())
        statuses = {check["id"]: check["status"] for check in checks}
        self.assertEqual(statuses["COVERAGE"], "FAIL")
        self.assertEqual(statuses["UNIQUENESS"], "FAIL")

    def test_body_drift_preserved(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = "HUMAN TOP\n\n" + record.body.replace("**Bead state:** READY", "**Bead state:** STALE") + "\n\nHUMAN BOTTOM"
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        updates = [operation for operation in plan.operations if operation.action == "update_body"]
        self.assertEqual(len(updates), 1)
        self.assertIn("HUMAN TOP", updates[0].after)
        self.assertIn("HUMAN BOTTOM", updates[0].after)
        self.assertNotIn("STALE", updates[0].after)

    def test_invalid_machine_hash_fails_closed(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = item.body.replace(record.content_hash, "0" * 64)
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        self.assertIn("BODY_DRIFT", {error["code"] for error in plan.errors})
        forced = sync.build_plan(
            DESIRED, make_actual(items=[item]), sync.SyncOptions(force_body=True)
        )
        self.assertNotIn("BODY_DRIFT", {error["code"] for error in forced.errors})
        self.assertEqual(forced.actions()["update_body"], 1)

    def test_duplicate_markers_fail_closed(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = item.body + "\n\n" + record.machine_block
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        self.assertIn("BODY_AMBIGUOUS", {error["code"] for error in plan.errors})

    def test_machine_only_body_splices_desired_block(self):
        record = DESIRED.records[0]
        stale = copy.deepcopy(record.machine)
        stale["matrix_version"] = "stale-version"
        stale["content_hash"] = sync.compute_content_hash(stale)
        stale_block = sync.machine_block_for(stale)
        item = make_items([record])[0]
        item.body = f"HUMAN TOP\n\n{stale_block}\n\nHUMAN BOTTOM"
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        update = next(operation for operation in plan.operations if operation.action == "update_body")
        self.assertNotIn("stale-version", update.after)
        self.assertIn(record.machine_block, update.after)
        self.assertIn(record.generated_block, update.after)
        self.assertIn("HUMAN TOP", update.after)
        self.assertIn("HUMAN BOTTOM", update.after)

    def test_reversed_generated_markers_fail_closed(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = (
            "HUMAN TOP\n\n"
            f"{sync.GEN_END}\nSTALE\n{sync.GEN_BEGIN}\n\n"
            "HUMAN BOTTOM"
        )
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        self.assertIn("BODY_AMBIGUOUS", {error["code"] for error in plan.errors})
        self.assertFalse(any(operation.action == "update_body" for operation in plan.operations))
        with self.assertRaises(sync.SyncError) as context:
            sync.replace_managed(item.body, record.machine_block, record.generated_block)
        self.assertEqual(context.exception.code, "BODY_AMBIGUOUS")

    def test_unbalanced_generated_marker_cannot_gain_second_block(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = record.machine_block + f"\n\n{sync.GEN_BEGIN}\nSTALE WITHOUT END"
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        self.assertIn("BODY_AMBIGUOUS", {error["code"] for error in plan.errors})
        self.assertFalse(any(operation.action == "update_body" for operation in plan.operations))

    def test_generated_only_body_splices_desired_block(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = (
            "HUMAN TOP\n\n"
            f"{sync.GEN_BEGIN}\nSTALE GENERATED BLOCK\n{sync.GEN_END}\n\n"
            "HUMAN BOTTOM"
        )
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        update = next(operation for operation in plan.operations if operation.action == "update_body")
        self.assertNotIn("STALE GENERATED BLOCK", update.after)
        self.assertIn(record.generated_block, update.after)
        self.assertIn(record.machine_block, update.after)
        self.assertIn("HUMAN TOP", update.after)
        self.assertIn("HUMAN BOTTOM", update.after)

    def test_force_body_repairs_machine_only_drift(self):
        record = DESIRED.records[0]
        item = make_items([record])[0]
        item.body = f"HUMAN\n\n{record.machine_block.replace(record.content_hash, '0' * 64)}"
        plan = sync.build_plan(DESIRED, make_actual(items=[item]), sync.SyncOptions())
        self.assertIn("BODY_DRIFT", {error["code"] for error in plan.errors})
        forced = sync.build_plan(
            DESIRED, make_actual(items=[item]), sync.SyncOptions(force_body=True)
        )
        update = next(operation for operation in forced.operations if operation.action == "update_body")
        self.assertNotIn("0" * 64, update.after)
        self.assertIn(record.machine_block, update.after)

    def test_artifact_and_gate_metadata_is_dynamic(self):
        desired = sync.build_desired_state(include_artifacts=True)
        records = {record.bead_id: record for record in desired.records}
        artifact = records["ART-s0-gate-bundle"]
        self.assertEqual(artifact.machine["artifact_path"], "reports/s0-gate-bundle.json")
        self.assertEqual(artifact.machine["producer_function"], "FUN-FN-12")
        self.assertIn("**Artifact path:**", artifact.generated_block)
        self.assertIn("**Producer function:**", artifact.generated_block)
        gate = records["GATE-G-01"]
        self.assertTrue(gate.machine["gate_dependencies"])
        self.assertTrue(gate.machine["gate_artifact_eval_dependencies"])
        self.assertTrue(gate.machine["gate_commit_dependencies"])
        self.assertTrue(set(gate.machine["gate_commit_dependencies"]).issubset(
            set(gate.machine["gate_all_dependencies"])
        ))
        self.assertTrue(set(gate.machine["gate_artifact_eval_dependencies"]).issubset(
            set(gate.machine["gate_all_dependencies"])
        ))
        self.assertEqual(
            gate.machine["gate_dependencies"],
            gate.machine["gate_artifact_eval_dependencies"],
        )
        self.assertIn("**Gate commit dependencies:**", gate.generated_block)

    def test_field_collision_avoidance(self):
        fields = make_fields(include_status=True, omit=("Bead State",))
        actual = make_actual(fields=fields, items=[])
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        create_names = {
            operation.after["name"]
            for operation in plan.operations
            if operation.action == "create_field"
        }
        self.assertIn("Bead State", create_names)
        self.assertNotIn("Status", create_names)
        self.assertFalse(any(operation.field_name == "Status" for operation in plan.operations))

    def test_field_schema_accepts_builtin_status(self):
        fields = make_fields(include_status=True)
        actual = make_actual(fields=fields)
        checks, _warnings, _plan = sync.verify_state(DESIRED, actual, sync.SyncOptions())
        field_check = next(check for check in checks if check["id"] == "FIELD_SCHEMA")
        self.assertEqual(field_check["status"], "PASS")

    def test_blocked_parity(self):
        actual = make_actual()
        checks, _warnings, _plan = sync.verify_state(DESIRED, actual, sync.SyncOptions())
        self.assertEqual(next(check for check in checks if check["id"] == "BLOCKED_PARITY")["status"], "PASS")
        blocked = next(record for record in DESIRED.records if record.status == "BLOCKED")
        item = next(item for item in actual.items if item.fields.get("Bead ID") == blocked.bead_id)
        item.fields["Bead State"] = "READY"
        checks, _warnings, _plan = sync.verify_state(DESIRED, actual, sync.SyncOptions())
        self.assertEqual(next(check for check in checks if check["id"] == "BLOCKED_PARITY")["status"], "FAIL")

    def test_counts_reported(self):
        plan = sync.build_plan(DESIRED, make_actual(items=[]), sync.SyncOptions())
        self.assertEqual(plan.counts["desired"], 505)
        self.assertEqual(plan.counts["included"], 505)
        self.assertEqual(plan.counts["excluded"], 16)
        self.assertEqual(plan.counts["canonical_total"], 521)

    def test_unmarked_existing_project_is_not_adopted(self):
        project = replace(PROJECT, sync_marker=False)
        actual = make_actual(project=project, items=[])
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        self.assertIn("PROJECT_NOT_ADOPTED", {error["code"] for error in plan.errors})

    def test_adopt_existing_is_explicit_and_writes_marker(self):
        project = replace(PROJECT, sync_marker=False)
        actual = make_actual(project=project, items=[])
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions(adopt_existing=True))
        self.assertNotIn("PROJECT_NOT_ADOPTED", {error["code"] for error in plan.errors})
        self.assertEqual(plan.actions()["set_project_marker"], 1)
        self.assertTrue(any(
            warning["code"] == "PROJECT_ADOPTED_EXPLICITLY" for warning in plan.warnings
        ))

    def test_marked_project_with_managed_fields_is_reused(self):
        plan = sync.build_plan(DESIRED, make_actual(items=[]), sync.SyncOptions())
        self.assertNotIn("PROJECT_NOT_ADOPTED", {error["code"] for error in plan.errors})
        self.assertEqual(plan.actions()["set_project_marker"], 0)

    def test_verify_does_not_pass_field_or_body_checks_without_project(self):
        checks, _warnings, _plan = sync.verify_state(
            DESIRED,
            make_actual(project=None, fields=[], items=[]),
            sync.SyncOptions(),
        )
        by_id = {check["id"]: check for check in checks}
        self.assertEqual(by_id["FIELD_VALUES"]["status"], "FAIL")
        self.assertEqual(by_id["BODY_MARKERS"]["status"], "FAIL")

    def test_verify_does_not_pass_field_or_body_checks_when_unadopted(self):
        project = replace(PROJECT, sync_marker=False)
        checks, _warnings, _plan = sync.verify_state(
            DESIRED,
            make_actual(project=project, items=[]),
            sync.SyncOptions(),
        )
        by_id = {check["id"]: check for check in checks}
        self.assertEqual(by_id["FIELD_VALUES"]["status"], "FAIL")
        self.assertEqual(by_id["BODY_MARKERS"]["status"], "FAIL")

    def test_marked_but_foreign_populated_project_is_not_adopted(self):
        fields = make_fields(omit=tuple(sync.MANAGED_FIELD_NAMES))
        foreign = sync.ActualItem(
            item_id="PVTI_foreign",
            content_id="DI_foreign",
            content_type="DraftIssue",
            title="Unrelated issue",
            body="unrelated",
            number=None,
            state=None,
            fields={},
        )
        actual = make_actual(fields=fields, items=[foreign])
        plan = sync.build_plan(DESIRED, actual, sync.SyncOptions())
        self.assertIn("PROJECT_NOT_ADOPTED", {error["code"] for error in plan.errors})


class OwnerResolutionTest(unittest.TestCase):
    def test_user_owner_uses_repository_owner(self):
        runner = FakeRunner(project=PROJECT, fields=FIELDS, items=[], owner_type="User")
        project = sync.resolve_project(runner, sync.SyncOptions(owner="octocat", title=PROJECT.title))
        self.assertEqual(project.id, PROJECT.id)
        self.assertTrue(any(name == "ProjectsOwner" for name, _vars in runner.calls))
        self.assertIn("repositoryOwner", sync.Q_PROJECTS_OWNER)

    def test_organization_owner_uses_repository_owner(self):
        runner = FakeRunner(project=PROJECT, fields=FIELDS, items=[], owner_type="Organization")
        project = sync.resolve_project(runner, sync.SyncOptions(owner="octo-org", title=PROJECT.title))
        self.assertEqual(project.id, PROJECT.id)
        owner_id, _login = sync.resolve_owner_id(runner, "octo-org")
        self.assertEqual(owner_id, "O_owner")

    def test_unknown_owner_fails_without_top_level_not_found(self):
        runner = FakeRunner(project=PROJECT, fields=FIELDS, items=[], owner_type="Unknown")
        with self.assertRaises(sync.SyncError) as context:
            sync.resolve_project(runner, sync.SyncOptions(owner="nobody", title=PROJECT.title))
        self.assertEqual(context.exception.code, "OWNER_NOT_FOUND")
        with self.assertRaises(sync.SyncError) as context:
            sync.resolve_owner_id(runner, "nobody")
        self.assertEqual(context.exception.code, "OWNER_NOT_FOUND")

    def test_combined_user_organization_queries_are_gone(self):
        self.assertNotIn("user(login:", sync.Q_PROJECTS_OWNER)
        self.assertNotIn("organization(login:", sync.Q_PROJECTS_OWNER)
        self.assertIn("repositoryOwner(login:", sync.Q_PROJECT_NUMBER_OWNER)


class PaginationTest(unittest.TestCase):
    def test_pagination_ceiling_fails_closed(self):
        runner = FakeRunner(fields=FIELDS, items=make_items(DESIRED.records[:2]), infinite_items=True)
        options = sync.SyncOptions(max_pages=3)
        with self.assertRaises(sync.SyncError) as context:
            sync.read_actual_state(runner, options)
        self.assertEqual(context.exception.code, "PAGINATION_CEILING")


class BatchTest(unittest.TestCase):
    def test_batched_mutation_shape(self):
        records = DESIRED.records[:3]
        document, variables = sync.build_create_mutation(records)
        self.assertEqual(document.count("addProjectV2DraftIssue"), 3)
        for index in range(3):
            self.assertIn(f"c{index}:", document)
            self.assertEqual(variables[f"t{index}"], records[index].title)
            self.assertEqual(variables[f"b{index}"], records[index].body)
        field_ops = [
            {
                "target_key": records[0].key,
                "item_id": "PVTI_1",
                "field_id": "PVTF_1",
                "kind": "select",
                "value": "OPT_1",
            },
            {
                "target_key": records[0].key,
                "item_id": "PVTI_1",
                "field_id": "PVTF_2",
                "kind": "text",
                "value": "value",
            },
        ]
        document, variables = sync.build_field_mutation(field_ops)
        self.assertIn("u0:", document)
        self.assertIn("u1:", document)
        self.assertIn("singleSelectOptionId", document)
        self.assertIn("text: $v1", document)
        self.assertEqual(variables["v0"], "OPT_1")
        self.assertEqual(variables["v1"], "value")

    def test_apply_uses_batches_and_is_idempotent(self):
        records = DESIRED.records[:12]
        small = subset(DESIRED, [record.bead_id for record in records])
        runner = FakeRunner(fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            report, state, run = sync.apply_sync(small, runner, options)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            self.assertEqual(len(runner.items), 12)
            self.assertEqual(runner.batch_create_calls, 2)
            self.assertLessEqual(
                sum(1 for name, _vars in runner.calls if name == "BatchFields"),
                4,
            )
            actual = sync.read_actual_state(runner, options)
            residual = sync.build_plan(small, actual, options)
            self.assertEqual(residual.operations, [])
            self.assertEqual(len(run["operations"]), 12 + 12 * 8)

    def test_apply_creates_project_with_marker(self):
        records = DESIRED.records[:2]
        small = subset(DESIRED, [record.bead_id for record in records])
        runner = FakeRunner(project=None, fields=[], items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(
                state_path=Path(directory) / "sync-state.json",
                create_project=True,
            )
            report, _state, run = sync.apply_sync(small, runner, options)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            self.assertIsNotNone(runner.project)
            self.assertTrue(runner.project.sync_marker)
            self.assertEqual(len(runner.items), 2)
            self.assertEqual(len(runner.fields), len(sync.FIELD_SPECS))
            self.assertTrue(any(op["action"] == "create_project" for op in run["operations"]))
            self.assertTrue(any(op["action"] == "set_project_marker" for op in run["operations"]))

    def test_apply_refuses_unmarked_project_before_any_mutation(self):
        records = DESIRED.records[:3]
        small = subset(DESIRED, [record.bead_id for record in records])
        project = replace(PROJECT, sync_marker=False)
        runner = FakeRunner(project=project, fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.code, "PROJECT_NOT_ADOPTED")
            self.assertEqual(runner.items, [])
            self.assertEqual(runner.batch_create_calls, 0)
            self.assertFalse(any(name in {"CreateTextField", "CreateSelectField"} for name, _v in runner.calls))

    def test_apply_adopts_unmarked_project_with_explicit_flag(self):
        records = DESIRED.records[:2]
        small = subset(DESIRED, [record.bead_id for record in records])
        project = replace(PROJECT, sync_marker=False, readme="Human project notes")
        runner = FakeRunner(project=project, fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(
                state_path=Path(directory) / "sync-state.json",
                adopt_existing=True,
            )
            report, _state, _run = sync.apply_sync(small, runner, options)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            self.assertTrue(runner.project.sync_marker)
            self.assertIn("Human project notes", runner.project.readme)
            self.assertIn(sync.PROJECT_MARKER, runner.project.readme)

    def test_partial_failure_journal_and_resume(self):
        records = DESIRED.records[:12]
        small = subset(DESIRED, [record.bead_id for record in records])
        runner = FakeRunner(fields=make_fields(), items=[])
        runner.fail_batch_create_call = 2
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            report, state, first_run = sync.apply_sync(small, runner, options)
            self.assertEqual(report["verdict"], "FAIL")
            self.assertEqual(first_run["status"], "partial")
            self.assertTrue(any(op["status"] == "error" for op in first_run["operations"]))
            self.assertEqual(len(runner.items), 10)

            runner.fail_batch_create_call = None
            report, _state, run = sync.apply_sync(small, runner, options)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            self.assertEqual(len(runner.items), 12)
            self.assertEqual(len({item.content_id for item in runner.items}), 12)


    def test_desired_error_blocks_create_project_before_mutation(self):
        bad = replace(DESIRED, errors=[{"code": "GRAPH_DRIFT", "detail": "synthetic invalid graph"}])
        runner = FakeRunner(project=None, fields=[], items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(
                state_path=Path(directory) / "sync-state.json",
                create_project=True,
            )
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(bad, runner, options)
            self.assertEqual(context.exception.error.code, "PLAN_BLOCKED")
            self.assertFalse(any(name in {"CreateProject", "CreateTextField", "CreateSelectField", "MarkProject"} for name, _v in runner.calls))
            self.assertEqual(runner.items, [])

    def test_item_ceiling_blocks_create_project_before_mutation(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        runner = FakeRunner(project=None, fields=[], items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(
                state_path=Path(directory) / "sync-state.json",
                create_project=True,
                item_ceiling=1,
            )
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.code, "ITEM_CEILING")
            self.assertFalse(any(name == "CreateProject" for name, _v in runner.calls))
            self.assertEqual(runner.items, [])

    def test_adopt_existing_field_mismatch_blocks_marker_and_fields(self):
        fields = make_fields()
        stage = next(field for field in fields if field.name == "Stage")
        fields = [replace(field, data_type="TEXT") if field is stage else field for field in fields]
        project = replace(PROJECT, sync_marker=False)
        runner = FakeRunner(project=project, fields=fields, items=[])
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(
                state_path=Path(directory) / "sync-state.json",
                adopt_existing=True,
            )
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.code, "PLAN_BLOCKED")
            self.assertFalse(any(name in {"MarkProject", "CreateTextField", "CreateSelectField"} for name, _v in runner.calls))
            self.assertEqual(runner.items, [])

    def test_create_project_with_explicit_number_is_rejected(self):
        with mock.patch("sys.stderr", new=io.StringIO()):
            code = sync.main(["apply", "--create-project", "--project", "7", "--quiet"])
        self.assertEqual(code, sync.EXIT_USAGE)

    def test_rate_limit_preflight_blocks_before_mutation(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.rate_remaining = 1
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.code, "RATE_LIMIT_LOW")
            self.assertEqual(context.exception.error.exit_code, sync.EXIT_RATE)
            self.assertFalse(any(name in {"BatchCreate", "CreateTextField", "CreateSelectField"} for name, _v in runner.calls))

    def test_rate_limit_in_create_batch_aborts_without_followup_read(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.fail_operations["BatchCreate"] = sync.SyncError("RATE_LIMITED", "injected", sync.EXIT_RATE)
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.exit_code, sync.EXIT_RATE)
            create_index = max(i for i, (name, _v) in enumerate(runner.calls) if name == "BatchCreate")
            self.assertFalse(any(name == "Items" for name, _v in runner.calls[create_index + 1:]))
            self.assertFalse(any(name == "BatchFields" for name, _v in runner.calls))
            persisted = sync.load_state(options.state_path)
            journaled = next(iter(persisted["runs"].values()))
            self.assertTrue(any(op.get("status") == "error" for op in journaled["operations"]))

    def test_rate_limit_alias_error_in_create_batch_aborts_with_exit_six(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.error_responses["BatchCreate"] = {
            "errors": [{"message": "rate limit exceeded", "type": "RATE_LIMITED"}],
            "data": {},
        }
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.exit_code, sync.EXIT_RATE)
            create_index = max(i for i, (name, _v) in enumerate(runner.calls) if name == "BatchCreate")
            self.assertFalse(any(name == "Items" for name, _v in runner.calls[create_index + 1:]))

    def test_auth_failure_in_field_batch_aborts_without_body_or_final_read(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.fail_operations["BatchFields"] = sync.SyncError("AUTH_REQUIRED", "injected", sync.EXIT_AUTH)
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.exit_code, sync.EXIT_AUTH)
            field_index = max(i for i, (name, _v) in enumerate(runner.calls) if name == "BatchFields")
            self.assertFalse(any(name == "Items" for name, _v in runner.calls[field_index + 1:]))
            self.assertFalse(any(name == "BatchDraftBody" for name, _v in runner.calls))

    def test_rate_limit_in_body_batch_aborts_without_final_read(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        actual = make_actual(records=small.records)
        for item in actual.items:
            item.body = item.body.replace("**Bead state:** READY", "**Bead state:** STALE")
        runner = FakeRunner(fields=FIELDS, items=actual.items)
        runner.fail_operations["BatchDraftBody"] = sync.SyncError("RATE_LIMITED", "injected", sync.EXIT_RATE)
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            with self.assertRaises(sync.AppliedReportError) as context:
                sync.apply_sync(small, runner, options)
            self.assertEqual(context.exception.error.exit_code, sync.EXIT_RATE)
            body_index = max(i for i, (name, _v) in enumerate(runner.calls) if name == "BatchDraftBody")
            self.assertFalse(any(name == "Items" for name, _v in runner.calls[body_index + 1:]))
            self.assertTrue(any(name == "BatchDraftBody" for name, _v in runner.calls))


class RollbackTest(unittest.TestCase):
    def test_rollback_archives_only_journaled_drafts(self):
        records = DESIRED.records[:3]
        small = subset(DESIRED, [record.bead_id for record in records])
        runner = FakeRunner(fields=make_fields(), items=[])
        unrelated = sync.ActualItem(
            item_id="PVTI_unrelated",
            content_id="DI_unrelated",
            content_type="DraftIssue",
            title="Unrelated human item",
            body="keep me",
            number=None,
            state=None,
            fields={},
        )
        runner.items.append(unrelated)
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            _report, state, run = sync.apply_sync(small, runner, options)
            self.assertEqual(len(runner.items), 4)
            project_id = runner.project.id
            field_count = len(runner.fields)
            rollback_report, rolled = sync.rollback_sync(
                state, runner, options, run["run_id"], apply=True
            )
            self.assertEqual(rollback_report["verdict"], "PASS", rollback_report.get("errors"))
            self.assertEqual(rolled["status"], "rolled_back")
            self.assertEqual([item.item_id for item in runner.items], ["PVTI_unrelated"])
            self.assertEqual(runner.project.id, project_id)
            self.assertEqual(len(runner.fields), field_count)
            self.assertTrue(any(op["action"] == "archive_item" for op in rolled["rollback"]["operations"]))

    def test_rollback_requires_apply_for_mutation(self):
        records = DESIRED.records[:2]
        small = subset(DESIRED, [record.bead_id for record in records])
        runner = FakeRunner(fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            _report, state, run = sync.apply_sync(small, runner, options)
            before = len(runner.items)
            plan_report, _rolled = sync.rollback_sync(state, runner, options, run["run_id"], apply=False)
            self.assertTrue(plan_report["dry_run"])
            self.assertEqual(len(runner.items), before)


    def test_rollback_persists_state_and_second_rollback_is_noop(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:2]])
        runner = FakeRunner(fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            _report, state, run = sync.apply_sync(small, runner, options)
            before = state_path.read_bytes()
            dry_report, _dry_run = sync.rollback_sync(state, runner, options, run["run_id"], apply=False)
            self.assertTrue(dry_report["dry_run"])
            self.assertEqual(state_path.read_bytes(), before)
            report, _rolled = sync.rollback_sync(state, runner, options, run["run_id"], apply=True)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            reloaded = sync.load_state(state_path)
            persisted = reloaded["runs"][run["run_id"]]
            self.assertEqual(persisted["status"], "rolled_back")
            self.assertIn("rollback", persisted)
            journal_before = copy.deepcopy(persisted["rollback"])
            bytes_before = state_path.read_bytes()
            mtime_before = state_path.stat().st_mtime_ns
            calls_before = len(runner.calls)
            archive_calls = sum(1 for name, _vars in runner.calls if name == "BatchArchive")
            second_report, second_run = sync.rollback_sync(
                reloaded, runner, options, run["run_id"], apply=True
            )
            self.assertEqual(second_report["counts"]["inverse_operations"], 0)
            self.assertEqual(second_report["counts"]["applied"], 0)
            self.assertTrue(any(
                warning.get("code") == "ALREADY_ROLLED_BACK" for warning in second_report["warnings"]
            ))
            self.assertEqual(sum(1 for name, _vars in runner.calls if name == "BatchArchive"), archive_calls)
            self.assertEqual(len(runner.calls), calls_before)
            self.assertEqual(state_path.read_bytes(), bytes_before)
            self.assertEqual(state_path.stat().st_mtime_ns, mtime_before)
            reloaded_after = sync.load_state(state_path)
            self.assertEqual(reloaded_after["runs"][run["run_id"]]["rollback"], journal_before)
            self.assertEqual(second_run["status"], "rolled_back")

    def test_rollback_never_targets_archived_items_in_later_batches(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:3]])
        runner = FakeRunner(fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            _report, state, run = sync.apply_sync(small, runner, options)
            runner.mutation_targets.clear()
            report, _rolled = sync.rollback_sync(state, runner, options, run["run_id"], apply=True)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            archived = set(runner.archived_ids)
            archived_content = set(runner.archived_content_ids)
            for operation, targets in runner.mutation_targets:
                if operation in {"BatchClear", "BatchFields"}:
                    self.assertTrue(set(targets).isdisjoint(archived), (operation, targets))
                if operation in {"BatchDraftBody", "BatchIssueBody"}:
                    self.assertTrue(set(targets).isdisjoint(archived_content), (operation, targets))
            self.assertEqual(report["counts"]["archived_items"], 3)
            self.assertEqual(report["counts"]["applied"], 3)

            archived_id = sorted(archived)[0]
            document, variables = sync.build_clear_mutation(
                [{"item_id": archived_id, "field_id": make_fields()[0].id, "target_key": "x"}]
            )
            variables["project"] = runner.project.id
            response = runner.run(document, variables)
            self.assertTrue(response.get("errors"))

    def test_rollback_archive_rate_alias_aborts_and_persists_partial(self):
        small = subset(DESIRED, [record.bead_id for record in DESIRED.records[:3]])
        runner = FakeRunner(fields=make_fields(), items=[])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            _report, state, run = sync.apply_sync(small, runner, options)
            runner.error_responses["BatchArchive"] = {
                "errors": [{"message": "API rate limit exceeded", "type": "RATE_LIMITED"}],
                "data": {},
            }
            calls_before = len(runner.calls)
            with self.assertRaises(sync.SyncError) as context:
                sync.rollback_sync(state, runner, options, run["run_id"], apply=True)
            self.assertEqual(context.exception.exit_code, sync.EXIT_RATE)
            after_archive = [name for name, _v in runner.calls[calls_before:]]
            self.assertIn("BatchArchive", after_archive)
            self.assertNotIn("BatchFields", after_archive)
            self.assertNotIn("BatchClear", after_archive)
            self.assertNotIn("BatchDraftBody", after_archive)
            persisted = sync.load_state(state_path)["runs"][run["run_id"]]
            self.assertEqual(persisted["status"], "rollback_partial")
            self.assertEqual(persisted["rollback"]["status"], "partial")

    def test_rollback_field_auth_failure_aborts_before_clear_and_body(self):
        record = DESIRED.records[0]
        item = make_items([record], make_fields())[0]
        runner = FakeRunner(fields=make_fields(), items=[item])
        runner.fail_operations["BatchFields"] = sync.SyncError("AUTH_REQUIRED", "injected", sync.EXIT_AUTH)
        state = synthetic_rollback_state([
            {
                "action": "update_field",
                "target_key": record.key,
                "target_native": item.item_id,
                "field": "Stage",
                "before": "S0",
                "after": "S1",
                "status": "ok",
            }
        ])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            calls_before = len(runner.calls)
            with self.assertRaises(sync.SyncError) as context:
                sync.rollback_sync(state, runner, options, "synthetic-run", apply=True)
            self.assertEqual(context.exception.exit_code, sync.EXIT_AUTH)
            after_field = [name for name, _v in runner.calls[calls_before:]]
            self.assertIn("BatchFields", after_field)
            self.assertNotIn("BatchClear", after_field)
            self.assertNotIn("BatchDraftBody", after_field)
            persisted = sync.load_state(state_path)["runs"]["synthetic-run"]
            self.assertEqual(persisted["status"], "rollback_partial")
            self.assertTrue(persisted["rollback"]["journal"])

    def test_rollback_clear_rate_alias_aborts_before_body(self):
        record = DESIRED.records[0]
        item = make_items([record], make_fields())[0]
        runner = FakeRunner(fields=make_fields(), items=[item])
        runner.error_responses["BatchClear"] = {
            "errors": [{"message": "secondary rate limit exceeded", "type": "RATE_LIMITED"}],
            "data": {},
        }
        state = synthetic_rollback_state([
            {
                "action": "update_field",
                "target_key": record.key,
                "target_native": item.item_id,
                "field": "Stage",
                "before": None,
                "after": "S1",
                "status": "ok",
            },
            {
                "action": "update_body",
                "target_key": record.key,
                "target_native": item.item_id,
                "before": "old body",
                "after": "new body",
                "status": "ok",
            },
        ])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            calls_before = len(runner.calls)
            with self.assertRaises(sync.SyncError) as context:
                sync.rollback_sync(state, runner, options, "synthetic-run", apply=True)
            self.assertEqual(context.exception.exit_code, sync.EXIT_RATE)
            after_clear = [name for name, _v in runner.calls[calls_before:]]
            self.assertIn("BatchClear", after_clear)
            self.assertNotIn("BatchDraftBody", after_clear)
            persisted = sync.load_state(state_path)["runs"]["synthetic-run"]
            self.assertEqual(persisted["status"], "rollback_partial")

    def test_rollback_body_auth_failure_persists_partial_state(self):
        record = DESIRED.records[0]
        item = make_items([record], make_fields())[0]
        runner = FakeRunner(fields=make_fields(), items=[item])
        runner.fail_operations["BatchDraftBody"] = sync.SyncError("AUTH_REQUIRED", "injected", sync.EXIT_AUTH)
        state = synthetic_rollback_state([
            {
                "action": "update_body",
                "target_key": record.key,
                "target_native": item.item_id,
                "before": "old body",
                "after": "new body",
                "status": "ok",
            }
        ])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            options = sync.SyncOptions(state_path=state_path)
            with self.assertRaises(sync.SyncError) as context:
                sync.rollback_sync(state, runner, options, "synthetic-run", apply=True)
            self.assertEqual(context.exception.exit_code, sync.EXIT_AUTH)
            persisted = sync.load_state(state_path)["runs"]["synthetic-run"]
            self.assertEqual(persisted["status"], "rollback_partial")
            self.assertTrue(any(op.get("status") == "error" for op in persisted["rollback"]["journal"]))

    def test_cmd_rollback_propagates_auth_exit_code(self):
        record = DESIRED.records[0]
        item = make_items([record], make_fields())[0]
        runner = FakeRunner(fields=make_fields(), items=[item])
        runner.fail_operations["BatchFields"] = sync.SyncError("AUTH_REQUIRED", "injected", sync.EXIT_AUTH)
        state = synthetic_rollback_state([
            {
                "action": "update_field",
                "target_key": record.key,
                "target_native": item.item_id,
                "field": "Stage",
                "before": "S0",
                "after": "S1",
                "status": "ok",
            }
        ])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            sync.write_json_atomic(state_path, state)
            with mock.patch.object(sync, "GhGraphQLRunner", return_value=runner):
                with mock.patch("sys.stderr", new=io.StringIO()):
                    code = sync.main([
                        "rollback",
                        "--run",
                        "synthetic-run",
                        "--apply",
                        "--state",
                        str(state_path),
                        "--quiet",
                    ])
            self.assertEqual(code, sync.EXIT_AUTH)

    def test_cmd_rollback_propagates_rate_exit_code(self):
        record = DESIRED.records[0]
        item = make_items([record], make_fields())[0]
        runner = FakeRunner(fields=make_fields(), items=[item])
        runner.fail_operations["BatchFields"] = sync.SyncError("RATE_LIMITED", "injected", sync.EXIT_RATE)
        state = synthetic_rollback_state([
            {
                "action": "update_field",
                "target_key": record.key,
                "target_native": item.item_id,
                "field": "Stage",
                "before": "S0",
                "after": "S1",
                "status": "ok",
            }
        ])
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "sync-state.json"
            sync.write_json_atomic(state_path, state)
            with mock.patch.object(sync, "GhGraphQLRunner", return_value=runner):
                with mock.patch("sys.stderr", new=io.StringIO()):
                    code = sync.main([
                        "rollback",
                        "--run",
                        "synthetic-run",
                        "--apply",
                        "--state",
                        str(state_path),
                        "--quiet",
                    ])
            self.assertEqual(code, sync.EXIT_RATE)

    def test_rollback_counts_restored_fields_and_bodies(self):
        record = DESIRED.records[0]
        item = make_items([record], make_fields())[0]
        runner = FakeRunner(fields=make_fields(), items=[item])
        run = {
            "run_id": "synthetic-run",
            "mode": "apply",
            "status": "completed",
            "project": PROJECT.to_dict(),
            "operations": [
                {
                    "action": "update_field",
                    "target_key": record.key,
                    "target_native": item.item_id,
                    "field": "Stage",
                    "before": "S0",
                    "after": "S1",
                    "status": "ok",
                },
                {
                    "action": "update_body",
                    "target_key": record.key,
                    "target_native": item.item_id,
                    "before": "old body",
                    "after": "new body",
                    "status": "ok",
                },
                {
                    "action": "set_project_marker",
                    "target_key": sync.KEY_PREFIX + "PROJECT",
                    "target_native": PROJECT.id,
                    "status": "ok",
                },
            ],
        }
        state = {"schema": sync.STATE_SCHEMA, "runs": {"synthetic-run": run}}
        with tempfile.TemporaryDirectory() as directory:
            options = sync.SyncOptions(state_path=Path(directory) / "sync-state.json")
            report, _rolled = sync.rollback_sync(state, runner, options, "synthetic-run", apply=True)
            self.assertEqual(report["verdict"], "PASS", report.get("errors"))
            self.assertEqual(report["counts"]["restored_fields"], 1)
            self.assertEqual(report["counts"]["restored_bodies"], 1)
            self.assertGreaterEqual(report["counts"]["applied"], 2)
            self.assertTrue(any(
                warning.get("code") == "IRREVERSIBLE"
                and warning.get("detail", "").startswith("set_project_marker")
                for warning in report["warnings"]
            ))


class ErrorClassificationTest(unittest.TestCase):
    def test_rate_matching_requires_explicit_rate_limit_forms(self):
        non_rate = sync.alias_sync_error("accurate parse failed", "X", "target")
        self.assertEqual(non_rate.exit_code, sync.EXIT_PARTIAL)
        for message in (
            "API rate limit exceeded",
            "secondary rate limit exceeded",
            "abuse detection triggered",
            "RATE_LIMITED",
        ):
            self.assertEqual(
                sync.alias_sync_error(message, "X", "target").exit_code,
                sync.EXIT_RATE,
                message,
            )
        self.assertNotEqual(
            sync.graphql_error([{"message": "accurate parse", "type": "BAD_QUERY"}], "ctx").exit_code,
            sync.EXIT_RATE,
        )
        self.assertEqual(
            sync.graphql_error(
                [{"message": "slow down", "type": "RATE_LIMITED"}], "ctx"
            ).exit_code,
            sync.EXIT_RATE,
        )

    def test_read_meta_reraises_auth_and_rate(self):
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.fail_operations["ProjectMeta"] = sync.SyncError("AUTH_REQUIRED", "auth", sync.EXIT_AUTH)
        runner.fail_operations["ProjectMetaReadme"] = sync.SyncError("AUTH_REQUIRED", "auth", sync.EXIT_AUTH)
        with self.assertRaises(sync.SyncError) as context:
            sync.read_meta(runner, copy.deepcopy(PROJECT))
        self.assertEqual(context.exception.exit_code, sync.EXIT_AUTH)
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.fail_operations["ProjectMeta"] = sync.SyncError("RATE_LIMITED", "rate", sync.EXIT_RATE)
        runner.fail_operations["ProjectMetaReadme"] = sync.SyncError("RATE_LIMITED", "rate", sync.EXIT_RATE)
        with self.assertRaises(sync.SyncError) as context:
            sync.read_meta(runner, copy.deepcopy(PROJECT))
        self.assertEqual(context.exception.exit_code, sync.EXIT_RATE)

    def test_resolve_repo_id_reraises_auth_and_rate(self):
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.fail_operations["RepositoryId"] = sync.SyncError("AUTH_REQUIRED", "auth", sync.EXIT_AUTH)
        with self.assertRaises(sync.SyncError) as context:
            sync.resolve_repo_id(runner, sync.DEFAULT_REPO)
        self.assertEqual(context.exception.exit_code, sync.EXIT_AUTH)
        runner = FakeRunner(fields=FIELDS, items=[])
        runner.fail_operations["RepositoryId"] = sync.SyncError("RATE_LIMITED", "rate", sync.EXIT_RATE)
        with self.assertRaises(sync.SyncError) as context:
            sync.resolve_repo_id(runner, sync.DEFAULT_REPO)
        self.assertEqual(context.exception.exit_code, sync.EXIT_RATE)


class NoNetworkTest(unittest.TestCase):
    def test_offline_plan_makes_no_runner_calls(self):
        actual = make_actual()
        with tempfile.TemporaryDirectory() as directory:
            actual_path = Path(directory) / "actual.json"
            report_path = Path(directory) / "plan.json"
            sync.write_json_atomic(actual_path, actual.to_dict())
            with mock.patch.object(sync, "GhGraphQLRunner", side_effect=AssertionError("network used")):
                code = sync.main(
                    [
                        "plan",
                        "--actual",
                        str(actual_path),
                        "--report",
                        str(report_path),
                        "--quiet",
                    ]
                )
            self.assertEqual(code, sync.EXIT_OK)
            report = sync.read_json(report_path)
            self.assertEqual(report["counts"]["included"], 505)
            self.assertEqual(report["verdict"], "PASS")
            self.assertEqual(report["operations"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
