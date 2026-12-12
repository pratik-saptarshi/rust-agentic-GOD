#!/usr/bin/env python3
"""Unit tests for the dry-run-first archived-item restore script.

Run from this directory with bytecode disabled:

    python3 -B -m unittest test_restore_archived_items.py -v

The tests never call GitHub.  FakeRunner implements the small GraphQL surface
used by restore_archived_items.py and records every request so batching and
dry-run behaviour can be asserted.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import restore_archived_items as restore

MANIFEST = restore.load_manifest(Path(restore.DEFAULT_MANIFEST))


class FakeRunner:
    """A deterministic in-memory unarchive runner."""

    def __init__(self, fail_batch: int | None = None):
        self.calls: list[tuple[str, dict]] = []
        self.documents: list[str] = []
        self.fail_batch = fail_batch
        self.unarchived: list[str] = []

    def run(self, query: str, variables: dict | None = None) -> dict:
        variables = dict(variables or {})
        match = restore.OP_RE.match(query)
        if not match:
            raise AssertionError("query has no operation name")
        operation = match.group(2)
        self.calls.append((operation, variables))
        self.documents.append(query)
        if operation != "BatchUnarchive":
            raise AssertionError(f"unexpected operation {operation}")
        if self.fail_batch == len(self.calls) - 1:
            return {"errors": [{"message": "injected failure"}], "data": {}}
        data = {}
        for key in sorted(variables):
            if not re.fullmatch(r"i\d+", key):
                continue
            index = key[1:]
            item_id = variables[key]
            self.unarchived.append(item_id)
            data[f"a{index}"] = {"item": {"id": item_id}}
        return {"data": data}


class ManifestTest(unittest.TestCase):
    def test_manifest_shape(self):
        self.assertEqual(MANIFEST["schema"], restore.MANIFEST_SCHEMA)
        self.assertEqual(MANIFEST["project_id"], restore.DEFAULT_PROJECT_ID)
        self.assertEqual(MANIFEST["project_number"], 4)
        self.assertEqual(MANIFEST["matrix_version"], "2026-11-27.3")
        self.assertEqual(MANIFEST["count"], 167)
        self.assertEqual(len(MANIFEST["items"]), 167)

    def test_manifest_stage_projection(self):
        stages: dict[str, int] = {}
        for entry in MANIFEST["items"]:
            stages[entry["stage"]] = stages.get(entry["stage"], 0) + 1
            self.assertTrue(entry["bead_id"])
            self.assertTrue(entry["sync_key"].startswith("aep-rg-v2:"))
            self.assertFalse(entry["bead_id"].startswith("STG-"))
        self.assertEqual(stages, {"S3": 56, "S4": 25, "S5": 46, "S6": 40})

    def test_manifest_item_ids_unique(self):
        ids = [entry["item_id"] for entry in MANIFEST["items"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_manifest_rejects_tampering(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            path.write_text(json.dumps({"schema": restore.MANIFEST_SCHEMA, "count": 1, "items": []}))
            with self.assertRaises(restore.RestoreError) as context:
                restore.load_manifest(path)
            self.assertEqual(context.exception.code, "MANIFEST_INVALID")


class RestoreTest(unittest.TestCase):
    def test_dry_run_makes_no_calls(self):
        runner = FakeRunner()
        report = restore.restore(runner, MANIFEST, apply=False)
        self.assertEqual(runner.calls, [])
        self.assertEqual(report["mode"], "dry-run")
        self.assertEqual(report["planned"], 167)
        self.assertEqual(report["batches"], 17)
        self.assertEqual(report["restored"], 0)
        self.assertTrue(all(operation["status"] == "planned" for operation in report["operations"]))

    def test_apply_batches_of_ten(self):
        runner = FakeRunner()
        report = restore.restore(runner, MANIFEST, apply=True)
        self.assertEqual(len(runner.calls), 17)
        self.assertEqual(len(runner.calls[0][1]) - 1, 10)
        self.assertEqual(len(runner.calls[-1][1]) - 1, 7)
        self.assertEqual(report["restored"], 167)
        self.assertEqual(report["errors"], [])
        self.assertEqual(runner.unarchived, [entry["item_id"] for entry in MANIFEST["items"]])

    def test_apply_targets_manifest_ids_and_project(self):
        runner = FakeRunner()
        restore.restore(runner, MANIFEST, project_id="PVT_test", apply=True)
        _operation, variables = runner.calls[0]
        self.assertIn("unarchiveProjectV2Item", runner.documents[0])
        self.assertEqual(variables["project"], "PVT_test")
        self.assertEqual(variables["i0"], MANIFEST["items"][0]["item_id"])

    def test_apply_aborts_on_error_and_reports_partial(self):
        runner = FakeRunner(fail_batch=1)
        report = restore.restore(runner, MANIFEST, apply=True)
        self.assertEqual(len(runner.calls), 2)
        self.assertEqual(report["restored"], 10)
        self.assertEqual(report["errors"][0]["code"], "GRAPHQL_ERROR")
        self.assertEqual(report["errors"][0]["batch"], 1)

    def test_custom_batch_size(self):
        runner = FakeRunner()
        report = restore.restore(runner, MANIFEST, apply=True, batch_size=50)
        self.assertEqual(report["batches"], 4)
        self.assertEqual(len(runner.calls), 4)
        self.assertEqual(report["restored"], 167)


if __name__ == "__main__":
    unittest.main()
