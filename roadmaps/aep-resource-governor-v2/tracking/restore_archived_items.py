#!/usr/bin/env python3
"""Restore archived GitHub Projects V2 items from a public-safe manifest.

Dry-run by default: it reads the manifest, validates it and prints the batch
plan without touching the project. Pass ``--apply`` to send
``unarchiveProjectV2Item`` mutations in batches of ten.

The manifest records stable item IDs only, so restore is independent of the
current matrix version. Restore is the inverse of the reversible S3-S6 archive
and must run before a stage is synced again.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping, Protocol, Sequence

DEFAULT_MANIFEST = Path(__file__).with_name("archive-manifest-2026-12-11.json")
DEFAULT_PROJECT_ID = "PVT_kwHOAF8vzc4Btrze"
BATCH_SIZE = 10
MANIFEST_SCHEMA = "aep-resource-governor/archive-manifest@1"
REPORT_SCHEMA = "aep-resource-governor/restore-report@1"

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_PARTIAL = 2
EXIT_AUTH = 3
EXIT_CAPABILITY = 4
EXIT_RATE = 6

OP_RE = re.compile(r"^\s*(query|mutation)\s+(\w+)", re.S)


class RestoreError(Exception):
    """A sanitized, actionable restore error."""

    def __init__(self, code: str, message: str, exit_code: int = EXIT_USAGE):
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "exit_code": self.exit_code}


class Runner(Protocol):
    def run(self, query: str, variables: Mapping[str, Any] | None = None) -> dict[str, Any]: ...


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RestoreError("MANIFEST_NOT_READABLE", f"cannot read manifest {path.name}") from exc
    except ValueError as exc:
        raise RestoreError("MANIFEST_INVALID", f"manifest {path.name} is not valid JSON") from exc
    if not isinstance(value, dict) or value.get("schema") != MANIFEST_SCHEMA:
        raise RestoreError("MANIFEST_INVALID", f"manifest schema must be {MANIFEST_SCHEMA}")
    items = value.get("items")
    if not isinstance(items, list) or not items:
        raise RestoreError("MANIFEST_INVALID", "manifest items must be a non-empty list")
    if value.get("count") != len(items):
        raise RestoreError("MANIFEST_INVALID", "manifest count does not match its items")
    seen: set[str] = set()
    for entry in items:
        if not isinstance(entry, Mapping) or not entry.get("item_id"):
            raise RestoreError("MANIFEST_INVALID", "every manifest item needs an item_id")
        item_id = str(entry["item_id"])
        if item_id in seen:
            raise RestoreError("MANIFEST_INVALID", "manifest item IDs must be unique")
        seen.add(item_id)
    return value


def build_unarchive_mutation(item_ids: Sequence[str]) -> tuple[str, dict[str, Any]]:
    declarations = ["$project: ID!"]
    fields: list[str] = []
    variables: dict[str, Any] = {"project": None}
    for index, item_id in enumerate(item_ids):
        variables[f"i{index}"] = item_id
        declarations.append(f"$i{index}: ID!")
        fields.append(
            f"a{index}: unarchiveProjectV2Item(input: {{projectId: $project, itemId: $i{index}}}) "
            "{ item { id } }"
        )
    document = (
        "mutation BatchUnarchive(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    )
    return document, variables


class GhGraphQLRunner:
    """Real runner: ``gh api graphql`` with a JSON body on stdin."""

    def __init__(self, gh_bin: str | None = None):
        self.gh_bin = gh_bin or os.environ.get("AEP_GH_BIN") or shutil.which("gh")
        if not self.gh_bin:
            raise RestoreError("GH_NOT_FOUND", "The GitHub CLI (gh) is not on PATH", EXIT_CAPABILITY)

    def run(self, query: str, variables: Mapping[str, Any] | None = None) -> dict[str, Any]:
        body = json.dumps({"query": query, "variables": dict(variables or {})}, ensure_ascii=False)
        try:
            completed = subprocess.run(
                [self.gh_bin, "api", "graphql", "--input", "-"],
                input=body,
                capture_output=True,
                text=True,
                encoding="utf-8",
                shell=False,
                timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RestoreError("GH_INVOCATION_FAILED", str(exc)[:200], EXIT_CAPABILITY) from exc
        if completed.returncode != 0:
            stderr = (completed.stderr or "").strip()[:300]
            lowered = stderr.lower()
            if "auth" in lowered or "forbidden" in lowered or "scope" in lowered:
                raise RestoreError("AUTH_REQUIRED", stderr or "GitHub authorization failed", EXIT_AUTH)
            if "rate limit" in lowered:
                raise RestoreError("RATE_LIMITED", stderr, EXIT_RATE)
            raise RestoreError("GH_API_ERROR", stderr or "gh api graphql failed", EXIT_PARTIAL)
        try:
            response = json.loads(completed.stdout or "{}")
        except ValueError as exc:
            raise RestoreError("GH_RESPONSE_INVALID", "gh returned non-JSON output", EXIT_PARTIAL) from exc
        if not isinstance(response, dict):
            raise RestoreError("GH_RESPONSE_INVALID", "gh returned an unexpected JSON shape", EXIT_PARTIAL)
        return response


def response_data(response: Mapping[str, Any], context: str) -> dict[str, Any]:
    errors = response.get("errors") or []
    if errors:
        first = errors[0] if isinstance(errors[0], Mapping) else {}
        message = str(first.get("message") or "GraphQL error")[:200]
        raise RestoreError("GRAPHQL_ERROR", f"{context}: {message}", EXIT_PARTIAL)
    data = response.get("data")
    if not isinstance(data, Mapping):
        raise RestoreError("GRAPHQL_ERROR", f"{context}: response has no data", EXIT_PARTIAL)
    return dict(data)


def batch_items(items: Sequence[Mapping[str, Any]], batch_size: int = BATCH_SIZE) -> list[list[Mapping[str, Any]]]:
    size = max(1, int(batch_size))
    return [list(items[index : index + size]) for index in range(0, len(items), size)]


def restore(
    runner: Runner,
    manifest: Mapping[str, Any],
    project_id: str = DEFAULT_PROJECT_ID,
    apply: bool = False,
    batch_size: int = BATCH_SIZE,
) -> dict[str, Any]:
    items = [entry for entry in manifest.get("items") or [] if isinstance(entry, Mapping)]
    batches = batch_items(items, batch_size)
    report: dict[str, Any] = {
        "schema": REPORT_SCHEMA,
        "mode": "apply" if apply else "dry-run",
        "project_id": project_id,
        "manifest_schema": manifest.get("schema"),
        "matrix_version": manifest.get("matrix_version"),
        "planned": len(items),
        "batches": len(batches),
        "restored": 0,
        "operations": [
            {
                "item_id": str(entry.get("item_id")),
                "bead_id": entry.get("bead_id"),
                "stage": entry.get("stage"),
                "batch": index // max(1, int(batch_size)),
                "status": "planned",
            }
            for index, entry in enumerate(items)
        ],
        "errors": [],
    }
    if not apply:
        return report
    seen: set[str] = set()
    for index, batch in enumerate(batches):
        document, variables = build_unarchive_mutation([str(entry["item_id"]) for entry in batch])
        variables["project"] = project_id
        try:
            response = runner.run(document, variables)
            data = response_data(response, f"unarchive batch {index}")
        except RestoreError as exc:
            report["errors"].append({**exc.as_dict(), "batch": index})
            break
        for key, value in data.items():
            if not re.fullmatch(r"a\d+", str(key)):
                continue
            item = (value or {}).get("item") if isinstance(value, Mapping) else None
            item_id = str((item or {}).get("id") or "")
            if item_id:
                seen.add(item_id)
    for operation in report["operations"]:
        if operation["item_id"] in seen:
            operation["status"] = "restored"
    report["restored"] = len(seen)
    return report


def _print_report(report: Mapping[str, Any], quiet: bool) -> None:
    if quiet:
        return
    print(f"mode={report['mode']} planned={report['planned']} batches={report['batches']} restored={report['restored']}")
    stages: dict[str, int] = {}
    for operation in report["operations"]:
        stage = str(operation.get("stage"))
        stages[stage] = stages.get(stage, 0) + 1
    print("by stage: " + json.dumps(stages, sort_keys=True))
    for error in report["errors"]:
        print(f"  [{error.get('code')}] batch={error.get('batch')} {error.get('message')}")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="restore_archived_items.py",
        description="Dry-run-first restore of archived GitHub Projects V2 items.",
    )
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--project", default=DEFAULT_PROJECT_ID)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--apply", action="store_true", help="execute unarchive mutations")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    try:
        manifest = load_manifest(Path(args.manifest))
        runner = GhGraphQLRunner() if args.apply else None
        report = restore(
            runner,
            manifest,
            project_id=args.project,
            apply=args.apply,
            batch_size=args.batch_size,
        )
    except RestoreError as exc:
        print(f"[{exc.code}] {exc.message}", file=sys.stderr)
        return exc.exit_code
    if args.json:
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        _print_report(report, args.quiet)
    if report["errors"]:
        return EXIT_PARTIAL
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
