#!/usr/bin/env python3
"""Dry-run-first GitHub Projects V2 synchronizer for the AEP bead graph.

Canonical source: ``beads.json`` (521 nodes, dynamic typed edge set).
Default GitHub item set: ``github-items.json`` (505 non-artifact nodes).
Default item mode: draft issues.  No repository issues are created.

The tool is deliberately dependency-free.  All GitHub traffic goes through an
injectable GraphQL runner so tests and dry runs never need credentials.  The
real runner invokes ``gh api graphql`` with a JSON stdin body; it never builds a
shell command from untrusted content.

Exit codes follow the package design: 0 success, 1 usage/graph error,
2 partial apply or verification failure, 3 authorization, 4 capability,
5 conflict/drift, 6 rate limit, 7 state/lock error.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Protocol, Sequence

sys.dont_write_bytecode = True

try:
    import beadlib as _beadlib
except ImportError:  # pragma: no cover - standalone fallback
    _beadlib = None

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_BEADS = SCRIPT_DIR / "beads.json"
DEFAULT_PAYLOAD = SCRIPT_DIR / "github-items.json"
DEFAULT_STATE = SCRIPT_DIR / "sync-state.json"
DEFAULT_REPORT_JSON = SCRIPT_DIR / "sync-report.json"
DEFAULT_REPORT_MD = SCRIPT_DIR / "sync-report.md"

DEFAULT_OWNER = "@me"
DEFAULT_TITLE = "AEP Resource Governor V2"
DEFAULT_REPO = "pratik-saptarshi/autonomous-engineering-platform"

KEY_PREFIX = "aep-rg-v2:"
MACHINE_SCHEMA = "aep-rg-v2/1"
STATE_SCHEMA = "aep-rg-v2/sync-state/1"
REPORT_SCHEMA = "aep-rg-v2/sync-report/1"

MACHINE_BEGIN = "<!-- aep-rg-v2:begin"
MACHINE_END = "aep-rg-v2:end -->"
GEN_BEGIN = "<!-- aep-rg-v2:generated:begin -->"
GEN_END = "<!-- aep-rg-v2:generated:end -->"

MACHINE_RE = re.compile(re.escape(MACHINE_BEGIN) + r"\s*(.*?)\s*" + re.escape(MACHINE_END), re.S)
GEN_RE = re.compile(re.escape(GEN_BEGIN) + r".*?" + re.escape(GEN_END), re.S)

EXPECTED_NODES = 521
EXPECTED_PAYLOAD = 505

PROJECT_MARKER = "aep-rg-v2:project-marker"
PROJECT_README = (
    "# AEP Resource Governor V2\n\n"
    f"{PROJECT_MARKER}\n\n"
    "Managed by tracking/sync_github.py. Items are a projection of beads.json; "
    "the canonical graph remains authoritative.\n"
)
SAFE_EDGE_TYPE = re.compile(r"^[a-z][a-z0-9_]*$")
RATE_LIMIT_RE = re.compile(
    r"(?:rate[\s_-]?limit|secondary[\s_-]?rate|abuse[\s_-]?detection|RATE_LIMITED|RATE_LIMIT)",
    re.IGNORECASE,
)

STATUS_VALUES = ("READY", "BLOCKED", "DRAFT", "DECISION-REQUIRED", "DONE")
EVIDENCE_VALUES = (
    "actual_os",
    "isolated_os",
    "simulated",
    "expected_fail",
    "expected_limitation",
    "not_run",
    "none",
)
NODE_TYPES = (
    "stage",
    "ruling",
    "killed_candidate",
    "capability",
    "gate",
    "feature",
    "module",
    "subfeature",
    "behavior",
    "function",
    "artifact",
    "task",
    "task_step",
    "test_case",
    "eval",
    "acceptance_criterion",
)
LEVEL_LABELS = {
    "stage": "Stage",
    "ruling": "Ruling",
    "killed_candidate": "Killed Candidate",
    "capability": "Capability",
    "gate": "Gate",
    "feature": "Feature",
    "module": "Module",
    "subfeature": "Subfeature",
    "behavior": "Behavior",
    "function": "Function",
    "artifact": "Artifact",
    "task": "Task",
    "task_step": "Task Step",
    "test_case": "Test Case",
    "eval": "Eval",
    "acceptance_criterion": "Acceptance Criterion",
}
STAGE_VALUES = ("GLOBAL", "S0", "S1", "S2", "S3", "S4", "S5", "S6")
STAGE_RANK = {value: index for index, value in enumerate(STAGE_VALUES)}

FIELD_SPECS: tuple[dict[str, Any], ...] = (
    {"name": "Stage", "data_type": "SINGLE_SELECT", "options": list(STAGE_VALUES)},
    {
        "name": "Level",
        "data_type": "SINGLE_SELECT",
        "options": [LEVEL_LABELS[node_type] for node_type in NODE_TYPES],
    },
    {"name": "Bead State", "data_type": "SINGLE_SELECT", "options": list(STATUS_VALUES)},
    {"name": "Ruling", "data_type": "TEXT", "options": []},
    {"name": "Bead ID", "data_type": "TEXT", "options": []},
    {"name": "Matrix Version", "data_type": "TEXT", "options": []},
    {"name": "Sync Key", "data_type": "TEXT", "options": []},
    {"name": "Source Row", "data_type": "TEXT", "options": []},
)
MANAGED_FIELD_NAMES = tuple(spec["name"] for spec in FIELD_SPECS)

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_PARTIAL = 2
EXIT_AUTH = 3
EXIT_CAPABILITY = 4
EXIT_CONFLICT = 5
EXIT_RATE = 6
EXIT_STATE = 7

CREATE_BATCH = 10
FIELD_BATCH = 40
BODY_BATCH = 10

TOKEN_LIKE_PATTERN = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"
)
if _beadlib is not None and hasattr(_beadlib, "BANNED_PATTERNS"):
    BANNED_PATTERNS = tuple(_beadlib.BANNED_PATTERNS) + (("token_like", TOKEN_LIKE_PATTERN),)
else:  # pragma: no cover - fallback only when beadlib is absent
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
        ("token_like", TOKEN_LIKE_PATTERN),
    )


# --------------------------------------------------------------------------- errors


class SyncError(Exception):
    """A sanitized, actionable synchronizer error."""

    def __init__(self, code: str, message: str, exit_code: int = EXIT_USAGE, detail: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.detail = detail

    def as_dict(self) -> dict[str, Any]:
        value: dict[str, Any] = {"code": self.code, "message": self.message, "exit_code": self.exit_code}
        if self.detail is not None:
            value["detail"] = self.detail
        return value


# --------------------------------------------------------------------------- helpers


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def write_json_atomic(path: Path, value: Any) -> None:
    write_text_atomic(path, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def norm_text(value: Any) -> str | None:
    if value is None:
        return None
    return str(value).strip()


def banned_hits(text: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for name, pattern in BANNED_PATTERNS:
        for match in pattern.finditer(text or ""):
            hits.append((name, match.group(0)))
    return hits


def sanitize_message(value: Any) -> str:
    text = str(value or "")
    for name, pattern in BANNED_PATTERNS:
        text = pattern.sub(f"[redacted:{name}]", text)
    return text[:600]


def stable_key(action: str, target_key: str, after: Any) -> str:
    return sha256_text(f"{action}|{target_key}|{canonical_json(after)}")[:20]


def op_key(action: str, target_key: str, after: Any) -> str:
    return stable_key(action, target_key, after)


def split_node_types(raw: Sequence[str] | None) -> tuple[str, ...]:
    values: list[str] = []
    for part in raw or ():
        for item in str(part).split(","):
            item = item.strip()
            if item:
                values.append(item)
    unknown = [item for item in values if item not in NODE_TYPES]
    if unknown:
        raise SyncError(
            "UNKNOWN_NODE_TYPE",
            "Unknown node type(s): " + ", ".join(unknown),
            EXIT_USAGE,
            {"allowed": list(NODE_TYPES)},
        )
    return tuple(dict.fromkeys(values))


def stage_rank(stage: str) -> int:
    return STAGE_RANK.get(stage, len(STAGE_VALUES))


def level_label(node_type: str) -> str:
    return LEVEL_LABELS.get(node_type, node_type.replace("_", " ").title())


def compute_content_hash(machine: Mapping[str, Any]) -> str:
    payload = {key: value for key, value in machine.items() if key != "content_hash"}
    return sha256_text(canonical_json(payload))


# --------------------------------------------------------------------------- body blocks


def machine_block_for(machine: Mapping[str, Any]) -> str:
    return f"{MACHINE_BEGIN}\n{canonical_json(machine)}\n{MACHINE_END}"


def generated_block_for(record: "DesiredRecord") -> str:
    def shown(value: Any) -> str:
        if value is None or value == "":
            return "none"
        return str(value)

    rulings = ", ".join(record.depends_on_ruling) if record.depends_on_ruling else "none"
    refs = ", ".join(record.source_refs) if record.source_refs else "none"
    edges = ", ".join(f"{edge['type']}->{edge['to']}" for edge in record.edges) or "none"
    deps = ", ".join(record.depends_on) if record.depends_on else "none"
    blockers = ", ".join(record.blocked_by) if record.blocked_by else "none"
    level_text = str(int(record.level)) if float(record.level).is_integer() else str(record.level)
    lines = [
        GEN_BEGIN,
        f"**Bead:** {record.bead_id} · **Type:** {level_label(record.node_type)} · **Level:** {level_text} · **Stage:** {record.stage}",
        f"**Bead state:** {record.status} · **Rulings:** {rulings}",
        f"**Evidence class:** {shown(record.evidence_class)} · **Eval:** {record.eval_level or 'n/a'} · **Test-first:** {record.test_first}",
    ]
    if record.eval_check:
        lines.append(f"**Eval check:** {record.eval_check}")
    if record.failure_witness:
        lines.append(f"**Failure witness:** {record.failure_witness}")
    lines.extend(
        [
            f"**Source row:** {shown(record.source_row)} · **Source refs:** {refs}",
            f"**Matrix version:** {record.matrix_version}",
            f"**Parent:** {shown(record.parent_id)}",
            f"**Dependencies:** {deps}",
            f"**Blockers:** {blockers}",
        ]
    )
    contracts = record.machine.get("acceptance_contracts") or []
    if contracts:
        lines.append(f"**Acceptance contracts:** {', '.join(contracts)}")
    eval_execution = record.machine.get("eval_execution") or []
    if eval_execution:
        lines.append(f"**Eval execution:** {', '.join(eval_execution)}")
    artifact_dependencies = record.machine.get("artifact_dependencies") or []
    if artifact_dependencies:
        lines.append(f"**Artifact dependencies:** {', '.join(artifact_dependencies)}")
    artifact_path = record.machine.get("artifact_path")
    if artifact_path:
        lines.append(f"**Artifact path:** {artifact_path}")
    producer_function = record.machine.get("producer_function")
    if producer_function:
        lines.append(f"**Producer function:** {producer_function}")
    gate_dependencies = record.machine.get("gate_dependencies") or []
    if gate_dependencies:
        lines.append(f"**Gate dependencies:** {', '.join(gate_dependencies)}")
    gate_commit_dependencies = record.machine.get("gate_commit_dependencies") or []
    if gate_commit_dependencies:
        lines.append(f"**Gate commit dependencies:** {', '.join(gate_commit_dependencies)}")
    lines.extend(
        [
            f"**Edges:** {edges}",
            f"**Sync key:** {record.key}",
            GEN_END,
        ]
    )
    return "\n".join(lines)


def extract_blocks(body: str | None) -> dict[str, Any]:
    text = body or ""
    result: dict[str, Any] = {
        "machine_text": None,
        "generated_text": None,
        "machine_data": None,
        "machine_error": None,
        "generated_error": None,
    }
    machine_begins = text.count(MACHINE_BEGIN)
    machine_ends = text.count(MACHINE_END)
    gen_begins = text.count(GEN_BEGIN)
    gen_ends = text.count(GEN_END)
    if machine_begins > 1 or machine_ends > 1 or machine_begins != machine_ends:
        result["machine_error"] = "BODY_AMBIGUOUS"
    elif machine_begins == 1 and text.find(MACHINE_END) < text.find(MACHINE_BEGIN):
        result["machine_error"] = "BODY_AMBIGUOUS"
    if gen_begins > 1 or gen_ends > 1 or gen_begins != gen_ends:
        result["generated_error"] = "BODY_AMBIGUOUS"
    elif gen_begins == 1 and text.find(GEN_END) < text.find(GEN_BEGIN):
        result["generated_error"] = "BODY_AMBIGUOUS"
    if machine_begins == 1 and machine_ends == 1 and not result["machine_error"]:
        match = MACHINE_RE.search(text)
        if not match:
            result["machine_error"] = "BODY_MALFORMED"
        else:
            result["machine_text"] = match.group(0)
            try:
                data = json.loads(match.group(1))
            except (TypeError, ValueError):
                result["machine_error"] = "BODY_MALFORMED"
                data = None
            if isinstance(data, dict):
                result["machine_data"] = data
            elif data is not None:
                result["machine_error"] = "BODY_MALFORMED"
    if gen_begins == 1 and gen_ends == 1 and not result["generated_error"]:
        match = GEN_RE.search(text)
        if not match:
            result["generated_error"] = "BODY_MALFORMED"
        else:
            result["generated_text"] = match.group(0)
    return result


def machine_hash_valid(machine: Mapping[str, Any]) -> bool:
    recorded = machine.get("content_hash")
    return isinstance(recorded, str) and recorded == compute_content_hash(machine)


def replace_managed(body: str | None, machine_text: str, generated_text: str) -> str:
    """Replace only the bounded generated/machine blocks, preserving human text."""

    text = body or ""
    spans: list[tuple[int, int, str]] = []
    machine_matches = list(MACHINE_RE.finditer(text))
    gen_matches = list(GEN_RE.finditer(text))
    if len(machine_matches) > 1 or len(gen_matches) > 1:
        raise SyncError("BODY_AMBIGUOUS", "More than one managed body block exists", EXIT_CONFLICT)
    if text.count(MACHINE_BEGIN) != text.count(MACHINE_END) or text.count(GEN_BEGIN) != text.count(GEN_END):
        raise SyncError("BODY_AMBIGUOUS", "Managed body block markers are unbalanced", EXIT_CONFLICT)
    if text.count(GEN_BEGIN) == 1 and text.count(GEN_END) == 1 and text.find(GEN_END) < text.find(GEN_BEGIN):
        raise SyncError("BODY_AMBIGUOUS", "Generated body markers are reversed", EXIT_CONFLICT)
    if text.count(MACHINE_BEGIN) == 1 and text.count(MACHINE_END) == 1 and text.find(MACHINE_END) < text.find(MACHINE_BEGIN):
        raise SyncError("BODY_AMBIGUOUS", "Machine body markers are reversed", EXIT_CONFLICT)

    if machine_matches:
        match = machine_matches[0]
        spans.append((match.start(), match.end(), machine_text))
    if gen_matches:
        match = gen_matches[0]
        spans.append((match.start(), match.end(), generated_text))

    if not spans:
        prefix = f"{generated_text}\n\n{machine_text}"
        return f"{prefix}\n\n{text}" if text.strip() else prefix

    if len(spans) == 1:
        start, end, replacement = spans[0]
        if machine_matches:
            return text[:start] + replacement + f"\n\n{generated_text}" + text[end:]
        return text[:start] + f"{machine_text}\n\n" + replacement + text[end:]

    for start, end, replacement in sorted(spans, key=lambda item: item[0], reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


def body_hash(body: str | None) -> str:
    return sha256_text(body or "")


# --------------------------------------------------------------------------- data model


@dataclass
class FieldDef:
    id: str
    name: str
    data_type: str
    options: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_graphql(cls, node: Mapping[str, Any]) -> "FieldDef":
        options: dict[str, str] = {}
        for option in node.get("options") or []:
            if isinstance(option, Mapping) and option.get("name") and option.get("id"):
                options[str(option["name"])] = str(option["id"])
        return cls(
            id=str(node.get("id") or ""),
            name=str(node.get("name") or ""),
            data_type=str(node.get("dataType") or ""),
            options=options,
        )

    @classmethod
    def from_dict(cls, node: Mapping[str, Any]) -> "FieldDef":
        options = node.get("options") or {}
        if isinstance(options, list):
            return cls.from_graphql(node)
        return cls(
            id=str(node.get("id") or ""),
            name=str(node.get("name") or ""),
            data_type=str(node.get("data_type") or node.get("dataType") or ""),
            options={str(key): str(value) for key, value in options.items()},
        )

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "data_type": self.data_type, "options": dict(self.options)}


@dataclass
class ProjectInfo:
    id: str
    number: int
    title: str
    owner: str
    linked_repos: list[str] | None = None
    sync_marker: bool = False
    readme: str | None = None
    public: bool | None = None
    meta_known: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "number": self.number,
            "title": self.title,
            "owner": self.owner,
            "linked_repos": self.linked_repos,
            "sync_marker": self.sync_marker,
            "public": self.public,
        }


@dataclass
class ActualItem:
    item_id: str
    content_id: str | None
    content_type: str
    title: str
    body: str
    number: int | None
    state: str | None
    fields: dict[str, str] = field(default_factory=dict)
    is_archived: bool = False

    @classmethod
    def from_graphql(cls, node: Mapping[str, Any]) -> "ActualItem":
        content = node.get("content") or {}
        content_type = str(content.get("__typename") or "Unknown")
        fields: dict[str, str] = {}
        for value in (node.get("fieldValues") or {}).get("nodes") or []:
            if not isinstance(value, Mapping):
                continue
            field_meta = value.get("field") or {}
            name = field_meta.get("name") if isinstance(field_meta, Mapping) else None
            if not name:
                continue
            if "text" in value and value.get("text") is not None:
                fields[str(name)] = str(value["text"])
            elif "name" in value and value.get("name") is not None:
                fields[str(name)] = str(value["name"])
            elif "number" in value and value.get("number") is not None:
                fields[str(name)] = str(value["number"])
            elif "date" in value and value.get("date") is not None:
                fields[str(name)] = str(value["date"])
        return cls(
            item_id=str(node.get("id") or ""),
            content_id=str(content.get("id")) if content.get("id") else None,
            content_type=content_type,
            title=str(content.get("title") or ""),
            body=str(content.get("body") or ""),
            number=content.get("number") if isinstance(content.get("number"), int) else None,
            state=str(content.get("state")) if content.get("state") else None,
            fields=fields,
            is_archived=bool(node.get("isArchived", False)),
        )

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "ActualItem":
        return cls(
            item_id=str(value.get("item_id") or value.get("id") or ""),
            content_id=str(value["content_id"]) if value.get("content_id") else None,
            content_type=str(value.get("content_type") or "DraftIssue"),
            title=str(value.get("title") or ""),
            body=str(value.get("body") or ""),
            number=value.get("number") if isinstance(value.get("number"), int) else None,
            state=str(value.get("state")) if value.get("state") else None,
            fields={str(key): str(val) for key, val in (value.get("fields") or {}).items()},
            is_archived=bool(value.get("is_archived", False)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "content_id": self.content_id,
            "content_type": self.content_type,
            "title": self.title,
            "body": self.body,
            "number": self.number,
            "state": self.state,
            "fields": dict(self.fields),
            "is_archived": self.is_archived,
        }


@dataclass
class ActualState:
    project: ProjectInfo | None
    fields: list[FieldDef]
    items: list[ActualItem]
    complete: bool = True
    warnings: list[dict[str, Any]] = field(default_factory=list)
    capabilities: dict[str, bool] = field(default_factory=dict)

    def field_map(self) -> dict[str, FieldDef]:
        return {item.name: item for item in self.fields}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "ActualState":
        project_value = value.get("project")
        project = None
        if isinstance(project_value, Mapping):
            project = ProjectInfo(
                id=str(project_value.get("id") or ""),
                number=int(project_value.get("number") or 0),
                title=str(project_value.get("title") or ""),
                owner=str(project_value.get("owner") or ""),
                linked_repos=list(project_value.get("linked_repos") or [])
                if project_value.get("linked_repos") is not None
                else None,
                sync_marker=bool(project_value.get("sync_marker", False)),
                readme=str(project_value["readme"]) if project_value.get("readme") is not None else None,
                public=bool(project_value["public"]) if isinstance(project_value.get("public"), bool) else None,
            )
        fields = [FieldDef.from_dict(item) for item in value.get("fields") or []]
        items = [ActualItem.from_dict(item) for item in value.get("items") or []]
        return cls(
            project=project,
            fields=fields,
            items=items,
            complete=bool(value.get("complete", True)),
            warnings=list(value.get("warnings") or []),
            capabilities=dict(value.get("capabilities") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project.to_dict() if self.project else None,
            "fields": [item.to_dict() for item in self.fields],
            "items": [item.to_dict() for item in self.items],
            "complete": self.complete,
            "warnings": list(self.warnings),
            "capabilities": dict(self.capabilities),
        }


@dataclass
class DesiredRecord:
    key: str
    bead_id: str
    node_type: str
    level: float
    stage: str
    title: str
    status: str
    parent_id: str | None
    depends_on_ruling: list[str]
    evidence_class: str | None
    eval_level: str | None
    test_first: str
    source_row: str | None
    source_refs: list[str]
    edges: list[dict[str, str]]
    depends_on: list[str]
    blocked_by: list[str]
    eval_check: str | None
    failure_witness: str | None
    matrix_version: str
    labels: list[str]
    content_state: str
    machine: dict[str, Any]
    content_hash: str
    generated_block: str
    machine_block: str
    body: str
    fields: dict[str, str]


@dataclass
class DesiredState:
    matrix_version: str
    source_sha256: str
    generated_at: str
    records: list[DesiredRecord]
    counts: dict[str, Any]
    errors: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    canonical_total: int
    excluded_node_types: tuple[str, ...]
    excluded_ids: set[str]
    include_artifacts: bool

    @property
    def by_key(self) -> dict[str, DesiredRecord]:
        return {record.key: record for record in self.records}

    @property
    def included_ids(self) -> set[str]:
        return {record.bead_id for record in self.records}


@dataclass
class Operation:
    action: str
    target_key: str
    target_native: str | None
    before: Any
    after: Any
    reversible: bool
    reason: str
    depends_on: list[str] = field(default_factory=list)
    explicit: bool = False
    field_name: str | None = None
    field_value: str | None = None

    @property
    def op_key(self) -> str:
        return op_key(self.action, self.target_key, self.after)

    def to_dict(self) -> dict[str, Any]:
        return {
            "op_key": self.op_key,
            "action": self.action,
            "target_key": self.target_key,
            "target_native": self.target_native,
            "before": self.before,
            "after": self.after,
            "reversible": self.reversible,
            "reason": self.reason,
            "depends_on": list(self.depends_on),
            "explicit": self.explicit,
            "field": self.field_name,
            "value": self.field_value,
        }


@dataclass
class Plan:
    operations: list[Operation]
    errors: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    project: ProjectInfo | None
    fields: list[FieldDef]
    counts: dict[str, Any]

    @property
    def ok(self) -> bool:
        return not self.errors

    def actions(self) -> Counter:
        return Counter(operation.action for operation in self.operations)

    def to_dict(self) -> dict[str, Any]:
        return {
            "operations": [operation.to_dict() for operation in self.operations],
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "project": self.project.to_dict() if self.project else None,
            "fields": [item.to_dict() for item in self.fields],
            "counts": dict(self.counts),
            "actions": dict(self.actions()),
        }


@dataclass
class SyncOptions:
    owner: str = DEFAULT_OWNER
    title: str = DEFAULT_TITLE
    repo: str = DEFAULT_REPO
    project_number: int | None = None
    page_size: int = 100
    max_pages: int = 100
    max_items: int = 10000
    item_ceiling: int | None = None
    force_body: bool = False
    link_repo: bool = True
    create_project: bool = False
    adopt_existing: bool = False
    continue_on_error: bool = False
    state_path: Path = DEFAULT_STATE
    run_id: str | None = None


# --------------------------------------------------------------------------- GraphQL


Q_PROJECTS_VIEWER = """
query ProjectsViewer($cursor: String) {
  viewer {
    login
    id
    projectsV2(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes { id number title }
    }
  }
}
"""

Q_PROJECTS_OWNER = """
query ProjectsOwner($login: String!, $cursor: String) {
  repositoryOwner(login: $login) {
    login
    id
    ... on User {
      projectsV2(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { id number title }
      }
    }
    ... on Organization {
      projectsV2(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { id number title }
      }
    }
  }
}
"""

Q_PROJECT_NUMBER_VIEWER = """
query ProjectNumberViewer($number: Int!) {
  viewer {
    login
    id
    projectV2(number: $number) { id number title }
  }
}
"""

Q_PROJECT_NUMBER_OWNER = """
query ProjectNumberOwner($login: String!, $number: Int!) {
  repositoryOwner(login: $login) {
    login
    id
    ... on User { projectV2(number: $number) { id number title } }
    ... on Organization { projectV2(number: $number) { id number title } }
  }
}
"""

Q_VIEWER_ID = """
query ViewerIdentity {
  viewer { id login }
}
"""

Q_OWNER_ID = """
query OwnerIdentity($login: String!) {
  repositoryOwner(login: $login) {
    id
    login
  }
}
"""

Q_FIELDS = """
query Fields($project: ID!, $cursor: String) {
  node(id: $project) {
    ... on ProjectV2 {
      fields(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          ... on ProjectV2FieldCommon { id name dataType }
          ... on ProjectV2SingleSelectField { options { id name } }
        }
      }
    }
  }
}
"""

Q_ITEMS = """
query Items($project: ID!, $cursor: String, $pageSize: Int!) {
  node(id: $project) {
    ... on ProjectV2 {
      items(first: $pageSize, after: $cursor, archivedStates: [ARCHIVED, NOT_ARCHIVED]) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          isArchived
          content {
            __typename
            ... on DraftIssue { id title body }
            ... on Issue { id number title body state }
            ... on PullRequest { id number title body state }
          }
          fieldValues(first: 50) {
            nodes {
              ... on ProjectV2ItemFieldTextValue { text field { ... on ProjectV2FieldCommon { name } } }
              ... on ProjectV2ItemFieldSingleSelectValue { name optionId field { ... on ProjectV2FieldCommon { name } } }
              ... on ProjectV2ItemFieldNumberValue { number field { ... on ProjectV2FieldCommon { name } } }
              ... on ProjectV2ItemFieldDateValue { date field { ... on ProjectV2FieldCommon { name } } }
            }
          }
        }
      }
    }
  }
}
"""

Q_META = """
query ProjectMeta($project: ID!) {
  node(id: $project) {
    ... on ProjectV2 {
      id
      number
      title
      readme
      shortDescription
      public
      repositories(first: 20) { nodes { nameWithOwner } }
    }
  }
}
"""

Q_META_README = """
query ProjectMetaReadme($project: ID!) {
  node(id: $project) {
    ... on ProjectV2 {
      id
      number
      title
      readme
      repositories(first: 20) { nodes { nameWithOwner } }
    }
  }
}
"""

M_CREATE_PROJECT = """
mutation CreateProject($owner: ID!, $title: String!) {
  createProjectV2(input: {ownerId: $owner, title: $title}) {
    projectV2 { id number title }
  }
}
"""

M_CREATE_TEXT_FIELD = """
mutation CreateTextField($project: ID!, $name: String!) {
  createProjectV2Field(input: {projectId: $project, name: $name, dataType: TEXT}) {
    projectV2Field { ... on ProjectV2FieldCommon { id name dataType } }
  }
}
"""

M_CREATE_SELECT_FIELD = """
mutation CreateSelectField($project: ID!, $name: String!, $options: [ProjectV2SingleSelectFieldOptionInput!]!) {
  createProjectV2Field(input: {projectId: $project, name: $name, dataType: SINGLE_SELECT, singleSelectOptions: $options}) {
    projectV2Field {
      ... on ProjectV2FieldCommon { id name dataType }
      ... on ProjectV2SingleSelectField { options { id name } }
    }
  }
}
"""

M_LINK_REPO = """
mutation LinkRepo($project: ID!, $repo: ID!) {
  linkProjectV2ToRepository(input: {projectId: $project, repositoryId: $repo}) {
    repository { id }
  }
}
"""

M_MARK_PROJECT = """
mutation MarkProject($project: ID!, $readme: String!) {
  updateProjectV2(input: {projectId: $project, readme: $readme}) {
    projectV2 { id readme }
  }
}
"""

Q_REPO_ID = """
query RepositoryId($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) { id nameWithOwner }
}
"""

Q_RATE_LIMIT = """
query RateLimitBudget {
  rateLimit { cost remaining limit resetAt }
}
"""

RATE_LIMIT_FLOOR = 100


def build_create_mutation(records: Sequence[DesiredRecord]) -> tuple[str, dict[str, Any]]:
    variables: dict[str, Any] = {"project": None}
    declarations = ["$project: ID!"]
    fields: list[str] = []
    for index, record in enumerate(records):
        variables[f"t{index}"] = record.title
        variables[f"b{index}"] = record.body
        declarations.extend([f"$t{index}: String!", f"$b{index}: String!"])
        fields.append(
            f"c{index}: addProjectV2DraftIssue(input: {{projectId: $project, title: $t{index}, body: $b{index}}}) "
            "{ projectItem { id } }"
        )
    document = "mutation BatchCreate(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    return document, variables


def build_field_mutation(operations: Sequence[Mapping[str, Any]]) -> tuple[str, dict[str, Any]]:
    variables: dict[str, Any] = {"project": None}
    declarations = ["$project: ID!"]
    fields: list[str] = []
    for index, operation in enumerate(operations):
        variables[f"i{index}"] = operation["item_id"]
        variables[f"f{index}"] = operation["field_id"]
        variables[f"v{index}"] = operation["value"]
        declarations.extend([f"$i{index}: ID!", f"$f{index}: ID!", f"$v{index}: String!"])
        value_key = "singleSelectOptionId" if operation["kind"] == "select" else "text"
        fields.append(
            f"u{index}: updateProjectV2ItemFieldValue(input: {{projectId: $project, itemId: $i{index}, "
            f"fieldId: $f{index}, value: {{{value_key}: $v{index}}}}}) {{ projectV2Item {{ id }} }}"
        )
    document = "mutation BatchFields(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    return document, variables


def build_clear_mutation(operations: Sequence[Mapping[str, Any]]) -> tuple[str, dict[str, Any]]:
    variables: dict[str, Any] = {"project": None}
    declarations = ["$project: ID!"]
    fields: list[str] = []
    for index, operation in enumerate(operations):
        variables[f"i{index}"] = operation["item_id"]
        variables[f"f{index}"] = operation["field_id"]
        declarations.extend([f"$i{index}: ID!", f"$f{index}: ID!"])
        fields.append(
            f"c{index}: clearProjectV2ItemFieldValue(input: {{projectId: $project, itemId: $i{index}, "
            f"fieldId: $f{index}}}) {{ projectV2Item {{ id }} }}"
        )
    document = "mutation BatchClear(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    return document, variables


def build_draft_body_mutation(operations: Sequence[Mapping[str, Any]]) -> tuple[str, dict[str, Any]]:
    variables: dict[str, Any] = {}
    declarations: list[str] = []
    fields: list[str] = []
    for index, operation in enumerate(operations):
        variables[f"d{index}"] = operation["content_id"]
        variables[f"t{index}"] = operation["title"]
        variables[f"b{index}"] = operation.get("body", operation.get("after", ""))
        declarations.extend([f"$d{index}: ID!", f"$t{index}: String!", f"$b{index}: String!"])
        fields.append(
            f"u{index}: updateProjectV2DraftIssue(input: {{draftIssueId: $d{index}, title: $t{index}, "
            f"body: $b{index}}}) {{ draftIssue {{ id }} }}"
        )
    document = "mutation BatchDraftBody(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    return document, variables


def build_issue_body_mutation(operations: Sequence[Mapping[str, Any]]) -> tuple[str, dict[str, Any]]:
    variables: dict[str, Any] = {}
    declarations: list[str] = []
    fields: list[str] = []
    for index, operation in enumerate(operations):
        variables[f"i{index}"] = operation["content_id"]
        variables[f"t{index}"] = operation["title"]
        variables[f"b{index}"] = operation.get("body", operation.get("after", ""))
        declarations.extend([f"$i{index}: ID!", f"$t{index}: String!", f"$b{index}: String!"])
        fields.append(
            f"u{index}: updateIssue(input: {{id: $i{index}, title: $t{index}, body: $b{index}}}) "
            "{ issue { id } }"
        )
    document = "mutation BatchIssueBody(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    return document, variables


def build_archive_mutation(item_ids: Sequence[str]) -> tuple[str, dict[str, Any]]:
    variables: dict[str, Any] = {"project": None}
    declarations = ["$project: ID!"]
    fields: list[str] = []
    for index, item_id in enumerate(item_ids):
        variables[f"i{index}"] = item_id
        declarations.append(f"$i{index}: ID!")
        fields.append(
            f"a{index}: archiveProjectV2Item(input: {{projectId: $project, itemId: $i{index}}}) "
            "{ item { id } }"
        )
    document = "mutation BatchArchive(" + ", ".join(declarations) + ") {\n  " + "\n  ".join(fields) + "\n}"
    return document, variables


# --------------------------------------------------------------------------- runner


class Runner(Protocol):
    def run(self, query: str, variables: Mapping[str, Any] | None = None) -> dict[str, Any]: ...


class GhGraphQLRunner:
    """Real runner: ``gh api graphql`` with a JSON body on stdin."""

    def __init__(self, gh_bin: str | None = None):
        self.gh_bin = gh_bin or os.environ.get("AEP_GH_BIN") or shutil.which("gh")
        if not self.gh_bin:
            raise SyncError("GH_NOT_FOUND", "The GitHub CLI (gh) is not on PATH", EXIT_CAPABILITY)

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
            raise SyncError("GH_INVOCATION_FAILED", sanitize_message(exc), EXIT_CAPABILITY) from exc
        if completed.returncode != 0:
            stderr = sanitize_message(completed.stderr)
            lowered = stderr.lower()
            if "auth" in lowered or "forbidden" in lowered or "scope" in lowered:
                raise SyncError("AUTH_REQUIRED", stderr or "GitHub authorization failed", EXIT_AUTH)
            if "rate limit" in lowered:
                raise SyncError("RATE_LIMITED", stderr, EXIT_RATE)
            raise SyncError("GH_API_ERROR", stderr or "gh api graphql failed", EXIT_PARTIAL)
        try:
            response = json.loads(completed.stdout or "{}")
        except ValueError as exc:
            raise SyncError("GH_RESPONSE_INVALID", "gh returned non-JSON output", EXIT_PARTIAL) from exc
        if not isinstance(response, dict):
            raise SyncError("GH_RESPONSE_INVALID", "gh returned an unexpected JSON shape", EXIT_PARTIAL)
        return response


def response_data(response: Mapping[str, Any], context: str) -> dict[str, Any]:
    errors = response.get("errors") or []
    if errors:
        raise graphql_error(errors, context)
    data = response.get("data")
    if not isinstance(data, dict):
        raise SyncError("GRAPHQL_NO_DATA", f"No data returned for {context}", EXIT_PARTIAL)
    return data


def graphql_error(errors: Sequence[Any], context: str) -> SyncError:
    codes: list[str] = []
    messages: list[str] = []
    for error in errors[:5]:
        if isinstance(error, Mapping):
            codes.append(str(error.get("type") or "GRAPHQL_ERROR"))
            messages.append(sanitize_message(error.get("message")))
        else:
            codes.append("GRAPHQL_ERROR")
            messages.append(sanitize_message(error))
    text = f"{context}: " + "; ".join(messages)
    lowered = text.lower()
    rate_types = {"RATE_LIMITED", "ABUSE_DETECTION", "SECONDARY_RATE_LIMIT"}
    if any(code.upper() in rate_types for code in codes) or RATE_LIMIT_RE.search(text):
        return SyncError("RATE_LIMITED", text, EXIT_RATE)
    if "auth" in lowered or "forbidden" in lowered or "scope" in lowered:
        return SyncError("AUTH_REQUIRED", text, EXIT_AUTH)
    return SyncError(codes[0] if codes else "GRAPHQL_ERROR", text, EXIT_PARTIAL)


def mutation_alias_errors(response: Mapping[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for error in response.get("errors") or []:
        if not isinstance(error, Mapping):
            continue
        path = error.get("path") or []
        alias = str(path[0]) if path else "_top"
        result[alias] = sanitize_message(error.get("message"))
    return result


def alias_sync_error(message: str, code: str, target: str) -> SyncError:
    lowered = (message or "").lower()
    if RATE_LIMIT_RE.search(message or ""):
        return SyncError("RATE_LIMITED", message, EXIT_RATE, {"target": target})
    if "auth" in lowered or "forbidden" in lowered or "scope" in lowered:
        return SyncError("AUTH_REQUIRED", message, EXIT_AUTH, {"target": target})
    return SyncError(code, message, EXIT_PARTIAL, {"target": target})


# --------------------------------------------------------------------------- desired state


def _payload_item(bead_id: str, payload_map: Mapping[str, Mapping[str, Any]]) -> Mapping[str, Any]:
    return payload_map.get(bead_id) or {}


def _test_first(node: Mapping[str, Any]) -> str:
    if node.get("node_type") in {"task", "task_step", "test_case"}:
        return "yes"
    return "n/a"


def _desired_fields(record: DesiredRecord) -> dict[str, str]:
    rulings = ",".join(record.depends_on_ruling) if record.depends_on_ruling else "none"
    return {
        "Stage": record.stage,
        "Level": level_label(record.node_type),
        "Bead State": record.status,
        "Ruling": rulings,
        "Bead ID": record.bead_id,
        "Matrix Version": record.matrix_version,
        "Sync Key": record.key,
        "Source Row": record.source_row or "none",
    }


def _cycle_failures(nodes: Sequence[Mapping[str, Any]], edges: Sequence[Mapping[str, Any]]) -> list[str]:
    adjacency: dict[str, list[str]] = {}
    node_ids = {str(node.get("id")) for node in nodes if isinstance(node, Mapping)}
    for edge in edges:
        if not isinstance(edge, Mapping):
            continue
        if edge.get("type") not in {"parent", "depends_on"}:
            continue
        source = str(edge.get("from"))
        target = str(edge.get("to"))
        if source in node_ids and target in node_ids:
            adjacency.setdefault(source, []).append(target)
    color: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> str | None:
        color[node] = 1
        stack.append(node)
        for target in adjacency.get(node, []):
            if color.get(target, 0) == 1:
                start = stack.index(target)
                return " -> ".join(stack[start:] + [target])
            if color.get(target, 0) == 0:
                found = visit(target, stack)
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


def validate_documents(beads: Mapping[str, Any], payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []

    def fail(code: str, detail: str) -> None:
        errors.append({"code": code, "detail": detail})

    nodes = beads.get("nodes") or []
    edges = beads.get("edges") or []
    if len(nodes) != EXPECTED_NODES:
        fail("NODE_COUNT", f"expected {EXPECTED_NODES} nodes, found {len(nodes)}")
    if payload.get("matrix_version") != beads.get("matrix_version"):
        fail("MATRIX_VERSION", "payload and beads matrix versions differ")
    source = beads.get("source") or {}
    if payload.get("source_sha256") != source.get("sha256"):
        fail("SOURCE_SHA", "payload source_sha256 does not match beads source.sha256")
    if source.get("matrix_version") not in (None, beads.get("matrix_version")):
        fail("MATRIX_VERSION", "beads source matrix version does not match the document")
    items = payload.get("items") or []
    if payload.get("item_count") != len(items):
        fail("PAYLOAD_COUNT", "payload item_count does not match items length")
    if len(items) != EXPECTED_PAYLOAD:
        fail("PAYLOAD_COUNT", f"expected {EXPECTED_PAYLOAD} payload items, found {len(items)}")

    node_ids = [str(node.get("id")) for node in nodes if isinstance(node, Mapping)]
    if len(node_ids) != len(set(node_ids)):
        fail("DUPLICATE_BEAD_ID", "beads.json contains duplicate node IDs")
    item_ids = [str(item.get("id")) for item in items if isinstance(item, Mapping)]
    if len(item_ids) != len(set(item_ids)):
        fail("DUPLICATE_PAYLOAD_ID", "github-items.json contains duplicate IDs")
    expected_payload_ids = {
        str(node.get("id"))
        for node in nodes
        if isinstance(node, Mapping) and node.get("node_type") != "artifact"
    }
    if set(item_ids) != expected_payload_ids:
        missing = sorted(expected_payload_ids - set(item_ids))[:5]
        extra = sorted(set(item_ids) - expected_payload_ids)[:5]
        fail("PAYLOAD_MISMATCH", f"payload id set differs; missing={missing} extra={extra}")

    node_map = {str(node.get("id")): node for node in nodes if isinstance(node, Mapping)}
    for edge in edges:
        if not isinstance(edge, Mapping):
            fail("EDGE_SHAPE", "edge is not an object")
            continue
        edge_type = edge.get("type")
        if not isinstance(edge_type, str) or not SAFE_EDGE_TYPE.match(edge_type):
            fail("EDGE_TYPE", f"invalid edge type {edge_type!r}")
        if edge.get("from") not in node_map or edge.get("to") not in node_map:
            fail("EDGE_TARGET", f"edge {edge.get('from')}->{edge.get('to')} does not resolve")

    blocked_edges = {(edge.get("from"), edge.get("to"), edge.get("type")) for edge in edges}
    for node in nodes:
        if not isinstance(node, Mapping):
            continue
        node_id = str(node.get("id"))
        rulings = list(node.get("depends_on_ruling") or [])
        status = node.get("status")
        if status == "BLOCKED" and not rulings:
            fail("BLOCKED_PARITY", f"{node_id} is BLOCKED without depends_on_ruling")
        if rulings and status != "BLOCKED":
            fail("BLOCKED_PARITY", f"{node_id} has rulings but status is {status}")
        if node.get("node_type") == "ruling" and status != "DECISION-REQUIRED":
            fail("RULING_STATE", f"{node_id} must be DECISION-REQUIRED")
        for ruling in rulings:
            if (node_id, f"RUL-{ruling}", "blocked_by") not in blocked_edges:
                fail("BLOCKED_EDGE", f"{node_id} lacks blocked_by edge to RUL-{ruling}")
        parent_id = node.get("parent_id")
        if parent_id:
            if str(parent_id) not in node_map:
                fail("HIERARCHY_MISSING_PARENT", f"{node_id} parent {parent_id} does not resolve")
            elif (node_id, str(parent_id), "parent") not in blocked_edges:
                fail("HIERARCHY_MISSING_PARENT", f"{node_id} has no parent edge to {parent_id}")
    for cycle in _cycle_failures(nodes, edges):
        fail("HIERARCHY_CYCLE", cycle)
    return errors


def build_desired_state(
    beads_path: Path = DEFAULT_BEADS,
    payload_path: Path = DEFAULT_PAYLOAD,
    include_artifacts: bool = False,
    exclude_node_types: Sequence[str] = (),
) -> DesiredState:
    try:
        beads = read_json(beads_path)
        payload = read_json(payload_path)
    except (OSError, ValueError) as exc:
        raise SyncError("SOURCE_NOT_READABLE", sanitize_message(exc), EXIT_USAGE) from exc
    exclusion = tuple(dict.fromkeys(exclude_node_types))
    errors = validate_documents(beads, payload)
    warnings: list[dict[str, Any]] = []

    nodes = [node for node in beads.get("nodes") or [] if isinstance(node, Mapping)]
    edges = [edge for edge in beads.get("edges") or [] if isinstance(edge, Mapping)]
    node_type_by_id = {str(node.get("id")): str(node.get("node_type")) for node in nodes}
    node_by_id = {str(node.get("id")): node for node in nodes}
    payload_map = {
        str(item.get("id")): item for item in payload.get("items") or [] if isinstance(item, Mapping)
    }
    matrix_version = str(beads.get("matrix_version") or "")
    source_sha = str((beads.get("source") or {}).get("sha256") or payload.get("source_sha256") or "")

    edges_by_from: dict[str, list[dict[str, str]]] = {}
    for edge in edges:
        edges_by_from.setdefault(str(edge.get("from")), []).append(
            {"type": str(edge.get("type")), "to": str(edge.get("to"))}
        )

    records: list[DesiredRecord] = []
    for node in nodes:
        node_type = str(node.get("node_type") or "")
        if node_type == "artifact" and not include_artifacts:
            continue
        if node_type in exclusion:
            continue
        bead_id = str(node.get("id") or "")
        item = _payload_item(bead_id, payload_map)
        metadata = node.get("metadata") if isinstance(node.get("metadata"), Mapping) else {}
        node_edges = sorted(edges_by_from.get(bead_id, []), key=lambda value: (value["type"], value["to"]))
        depends_on = [edge["to"] for edge in node_edges if edge["type"] == "depends_on"]
        blocked_by = [edge["to"] for edge in node_edges if edge["type"] == "blocked_by"]
        contract_edges = [
            edge for edge in node_edges if node_type_by_id.get(edge["to"]) == "acceptance_criterion"
        ]
        acceptance_contracts = sorted({edge["to"] for edge in contract_edges})
        execution_edges = [
            edge
            for edge in node_edges
            if edge["type"] == "depends_on"
            and node_type_by_id.get(edge["to"]) in {"task_step", "test_case"}
        ]
        eval_execution = sorted({edge["to"] for edge in execution_edges}) if node_type == "eval" else []
        artifact_dependencies = (
            sorted({edge["to"] for edge in node_edges if edge["type"] == "depends_on"})
            if node_type == "artifact"
            else []
        )
        gate_all_dependencies = (
            sorted({edge["to"] for edge in node_edges if edge["type"] == "depends_on"})
            if node_type == "gate"
            else []
        )
        gate_artifact_eval_dependencies = [
            target
            for target in gate_all_dependencies
            if node_type_by_id.get(target) in {"artifact", "eval"}
        ]
        gate_commit_dependencies = [
            target
            for target in gate_all_dependencies
            if (
                isinstance(node_by_id.get(target, {}).get("metadata"), Mapping)
                and node_by_id[target]["metadata"].get("step_number") == 5
            )
        ]
        gate_dependencies = gate_artifact_eval_dependencies
        artifact_path = metadata.get("artifact_path") if node_type == "artifact" else None
        producer_function = metadata.get("producer_function") if node_type == "artifact" else None
        dependency_edges = [
            {"type": edge["type"], "to": edge["to"], "to_type": node_type_by_id.get(edge["to"])}
            for edge in node_edges
            if edge["type"] == "depends_on"
        ]
        rulings = sorted(str(value) for value in (node.get("depends_on_ruling") or []))
        source_refs = sorted(str(value) for value in (node.get("source_refs") or []))
        eval_check = metadata.get("check") if isinstance(metadata.get("check"), str) else None
        failure_witness = (
            metadata.get("failure_witness") if isinstance(metadata.get("failure_witness"), str) else None
        )
        evidence_class = node.get("evidence_class")
        eval_level = node.get("eval_level")
        title = str(item.get("title") or f"[{node_type}] {node.get('title')}")
        content_state = str(item.get("state") or "open")
        labels = sorted(str(value) for value in (item.get("labels") or []))
        machine: dict[str, Any] = {
            "schema": MACHINE_SCHEMA,
            "key": KEY_PREFIX + bead_id,
            "bead_id": bead_id,
            "node_type": node_type,
            "level": node.get("level"),
            "stage": node.get("stage"),
            "status": node.get("status"),
            "state": content_state,
            "parent": node.get("parent_id"),
            "depends_on_ruling": rulings,
            "edges": node_edges,
            "contract_edges": contract_edges,
            "execution_edges": execution_edges,
            "acceptance_contracts": acceptance_contracts,
            "eval_execution": eval_execution,
            "artifact_dependencies": artifact_dependencies,
            "gate_dependencies": gate_dependencies,
            "gate_all_dependencies": gate_all_dependencies,
            "gate_artifact_eval_dependencies": gate_artifact_eval_dependencies,
            "gate_commit_dependencies": gate_commit_dependencies,
            "artifact_path": artifact_path,
            "producer_function": producer_function,
            "dependency_edges": dependency_edges,
            "source_row": node.get("source_row"),
            "source_refs": source_refs,
            "matrix_version": matrix_version,
            "evidence_class": evidence_class,
            "eval_level": eval_level,
            "test_first": _test_first(node),
            "eval_check": eval_check,
            "failure_witness": failure_witness,
            "labels": labels,
        }
        machine["content_hash"] = compute_content_hash(machine)
        record = DesiredRecord(
            key=KEY_PREFIX + bead_id,
            bead_id=bead_id,
            node_type=node_type,
            level=float(node.get("level") or 0),
            stage=str(node.get("stage") or "GLOBAL"),
            title=title,
            status=str(node.get("status") or ""),
            parent_id=str(node.get("parent_id")) if node.get("parent_id") else None,
            depends_on_ruling=rulings,
            evidence_class=str(evidence_class) if evidence_class else None,
            eval_level=str(eval_level) if eval_level else None,
            test_first=_test_first(node),
            source_row=str(node.get("source_row")) if node.get("source_row") else None,
            source_refs=source_refs,
            edges=node_edges,
            depends_on=depends_on,
            blocked_by=blocked_by,
            eval_check=eval_check,
            failure_witness=failure_witness,
            matrix_version=matrix_version,
            labels=labels,
            content_state=content_state,
            machine=machine,
            content_hash=str(machine["content_hash"]),
            generated_block="",
            machine_block="",
            body="",
            fields={},
        )
        record.generated_block = generated_block_for(record)
        record.machine_block = machine_block_for(record.machine)
        payload_body = str(item.get("body_markdown") or "").strip()
        parts = [record.generated_block, record.machine_block]
        if payload_body:
            parts.append(payload_body)
        record.body = "\n\n".join(parts)
        record.fields = _desired_fields(record)
        records.append(record)

    records.sort(key=lambda record: (record.level, stage_rank(record.stage), record.bead_id))

    included_by_type = Counter(record.node_type for record in records)
    included_ids = {record.bead_id for record in records}
    excluded_ids = {str(node.get("id")) for node in nodes if str(node.get("id")) not in included_ids}
    excluded_by_type = Counter(
        str(node.get("node_type")) for node in nodes if str(node.get("id")) in excluded_ids
    )
    desired_total = sum(1 for node in nodes if include_artifacts or node.get("node_type") != "artifact")
    counts = {
        "canonical_total": len(nodes),
        "desired": desired_total,
        "included": len(records),
        "excluded": len(nodes) - len(records),
        "excluded_artifacts": 0 if include_artifacts else sum(
            1 for node in nodes if node.get("node_type") == "artifact"
        ),
        "excluded_node_types": dict(sorted(excluded_by_type.items())),
        "included_node_types": dict(sorted(included_by_type.items())),
        "excluded_requested": list(exclusion),
    }
    if len(records) >= 500:
        warnings.append(
            {
                "code": "ITEM_LIMIT_PROBE",
                "detail": (
                    f"{len(records)} items are included. Current published GitHub project item "
                    "limits are far above this, but account and plan limits must be confirmed with "
                    "a live probe before apply. If a live probe finds a lower ceiling, the documented "
                    "safety fallback is --exclude-node-types killed_candidate (505 -> 499)."
                ),
            }
        )
    return DesiredState(
        matrix_version=matrix_version,
        source_sha256=source_sha,
        generated_at=str(beads.get("generated_at") or ""),
        records=records,
        counts=counts,
        errors=errors,
        warnings=warnings,
        canonical_total=len(nodes),
        excluded_node_types=exclusion,
        excluded_ids=excluded_ids,
        include_artifacts=include_artifacts,
    )


# --------------------------------------------------------------------------- actual state


def _page_info(connection: Mapping[str, Any]) -> tuple[bool, str | None]:
    page = connection.get("pageInfo") or {}
    return bool(page.get("hasNextPage")), page.get("endCursor")


def resolve_project(runner: Runner, options: SyncOptions) -> ProjectInfo | None:
    owner = options.owner
    if options.project_number is not None:
        if owner == "@me":
            response = runner.run(Q_PROJECT_NUMBER_VIEWER, {"number": options.project_number})
            data = response_data(response, "project number")
            viewer = data.get("viewer") or {}
            project = viewer.get("projectV2")
            login = viewer.get("login")
        else:
            response = runner.run(Q_PROJECT_NUMBER_OWNER, {"login": owner, "number": options.project_number})
            data = response_data(response, "project number")
            selected = data.get("repositoryOwner") or data.get("user") or data.get("organization") or {}
            project = selected.get("projectV2")
            login = selected.get("login")
        if not isinstance(project, Mapping):
            return None
        return ProjectInfo(
            id=str(project.get("id")),
            number=int(project.get("number") or options.project_number),
            title=str(project.get("title") or ""),
            owner=str(login or owner),
        )

    matches: list[dict[str, Any]] = []
    cursor: str | None = None
    login = owner
    pages = 0
    while True:
        pages += 1
        if pages > 50:
            raise SyncError("PAGINATION_CEILING", "project title lookup exceeded 50 pages", EXIT_CAPABILITY)
        if owner == "@me":
            response = runner.run(Q_PROJECTS_VIEWER, {"cursor": cursor})
            data = response_data(response, "project lookup")
            viewer = data.get("viewer") or {}
            login = str(viewer.get("login") or owner)
            connection = viewer.get("projectsV2") or {}
        else:
            response = runner.run(Q_PROJECTS_OWNER, {"login": owner, "cursor": cursor})
            data = response_data(response, "project lookup")
            selected = data.get("repositoryOwner") or data.get("user") or data.get("organization")
            if not isinstance(selected, Mapping):
                raise SyncError("OWNER_NOT_FOUND", "GitHub owner was not found", EXIT_CAPABILITY)
            login = str(selected.get("login") or owner)
            connection = selected.get("projectsV2") or {}
        for node in connection.get("nodes") or []:
            if isinstance(node, Mapping) and node.get("title") == options.title:
                matches.append(dict(node))
        has_next, cursor = _page_info(connection)
        if not has_next:
            break
        if not cursor:
            raise SyncError("PAGINATION_CEILING", "project lookup did not return an end cursor", EXIT_CAPABILITY)
    if len(matches) > 1:
        raise SyncError(
            "PROJECT_AMBIGUOUS",
            f"{len(matches)} projects share the exact title {options.title!r}; pass --project",
            EXIT_CONFLICT,
            {"project_ids": [match.get("id") for match in matches]},
        )
    if not matches:
        return None
    match = matches[0]
    return ProjectInfo(
        id=str(match.get("id")),
        number=int(match.get("number") or 0),
        title=str(match.get("title") or ""),
        owner=login,
    )


def read_fields(runner: Runner, project_id: str) -> list[FieldDef]:
    fields: list[FieldDef] = []
    cursor: str | None = None
    pages = 0
    while True:
        pages += 1
        if pages > 20:
            raise SyncError("PAGINATION_CEILING", "field read exceeded 20 pages", EXIT_CAPABILITY)
        response = runner.run(Q_FIELDS, {"project": project_id, "cursor": cursor})
        data = response_data(response, "field read")
        node = data.get("node")
        if not isinstance(node, Mapping):
            raise SyncError("PROJECT_NOT_FOUND", "project fields could not be read", EXIT_CAPABILITY)
        connection = node.get("fields") or {}
        for value in connection.get("nodes") or []:
            if isinstance(value, Mapping) and value.get("id") and value.get("name"):
                fields.append(FieldDef.from_graphql(value))
        has_next, cursor = _page_info(connection)
        if not has_next:
            break
        if not cursor:
            raise SyncError("PAGINATION_CEILING", "field read did not return an end cursor", EXIT_CAPABILITY)
    return fields


def read_items(runner: Runner, project_id: str, options: SyncOptions) -> tuple[list[ActualItem], bool, list[dict[str, Any]]]:
    items: list[ActualItem] = []
    warnings: list[dict[str, Any]] = []
    cursor: str | None = None
    pages = 0
    page_size = max(1, min(100, int(options.page_size)))
    while True:
        pages += 1
        if pages > options.max_pages:
            raise SyncError(
                "PAGINATION_CEILING",
                f"item read exceeded {options.max_pages} pages",
                EXIT_CAPABILITY,
            )
        response = runner.run(Q_ITEMS, {"project": project_id, "cursor": cursor, "pageSize": page_size})
        data = response_data(response, "item read")
        node = data.get("node")
        if not isinstance(node, Mapping):
            raise SyncError("PROJECT_NOT_FOUND", "project items could not be read", EXIT_CAPABILITY)
        connection = node.get("items") or {}
        for value in connection.get("nodes") or []:
            if isinstance(value, Mapping):
                items.append(ActualItem.from_graphql(value))
        if len(items) > options.max_items:
            raise SyncError(
                "PAGINATION_CEILING",
                f"item read exceeded {options.max_items} items",
                EXIT_CAPABILITY,
            )
        has_next, next_cursor = _page_info(connection)
        if not has_next:
            break
        if not next_cursor or next_cursor == cursor:
            raise SyncError(
                "PAGINATION_CEILING",
                "item read reported another page without advancing the cursor",
                EXIT_CAPABILITY,
            )
        cursor = next_cursor
    return items, True, warnings


def read_meta(runner: Runner, project: ProjectInfo) -> list[dict[str, Any]]:
    warnings: list[dict[str, Any]] = []
    node: Mapping[str, Any] | None = None
    last_error: str | None = None
    for query, context in ((Q_META, "project metadata"), (Q_META_README, "project README metadata")):
        try:
            response = runner.run(query, {"project": project.id})
            data = response_data(response, context)
        except SyncError as exc:
            if exc.exit_code in {EXIT_AUTH, EXIT_RATE}:
                raise
            last_error = exc.code
            continue
        candidate = data.get("node")
        if isinstance(candidate, Mapping):
            node = candidate
            break
        last_error = "project metadata missing"
    if node is None:
        project.linked_repos = None
        project.sync_marker = False
        project.meta_known = False
        warnings.append({"code": "PROJECT_META_UNAVAILABLE", "detail": last_error or "unknown"})
        return warnings
    project.meta_known = True
    repos: list[str] = []
    for repo in (node.get("repositories") or {}).get("nodes") or []:
        if isinstance(repo, Mapping) and repo.get("nameWithOwner"):
            repos.append(str(repo["nameWithOwner"]))
    project.linked_repos = repos
    readme = node.get("readme")
    description = node.get("shortDescription")
    project.readme = str(readme) if isinstance(readme, str) else ""
    project.public = bool(node["public"]) if isinstance(node.get("public"), bool) else None
    project.sync_marker = (
        (isinstance(readme, str) and PROJECT_MARKER in readme)
        or (isinstance(description, str) and PROJECT_MARKER in description)
    )
    return warnings


def read_actual_state(runner: Runner, options: SyncOptions) -> ActualState:
    project = resolve_project(runner, options)
    if project is None:
        return ActualState(project=None, fields=[], items=[], complete=True)
    fields = read_fields(runner, project.id)
    items, complete, warnings = read_items(runner, project.id, options)
    warnings.extend(read_meta(runner, project))
    return ActualState(
        project=project,
        fields=fields,
        items=items,
        complete=complete,
        warnings=warnings,
        capabilities={"project_meta": project.linked_repos is not None},
    )


# --------------------------------------------------------------------------- indexing / compare


def actual_identity(item: ActualItem) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return identity information and fail-closed errors for one item."""

    errors: list[dict[str, Any]] = []
    sync_key = norm_text(item.fields.get("Sync Key"))
    bead_id = norm_text(item.fields.get("Bead ID"))
    blocks = extract_blocks(item.body)
    machine = blocks.get("machine_data")
    machine_error = blocks.get("machine_error")
    marker_key = machine.get("key") if isinstance(machine, Mapping) else None
    marker_bead = machine.get("bead_id") if isinstance(machine, Mapping) else None

    if machine_error:
        errors.append({"code": machine_error, "target": item.item_id, "detail": "machine block is not uniquely parseable"})
    if sync_key and not sync_key.startswith(KEY_PREFIX):
        errors.append({"code": "SYNC_KEY_INVALID", "target": item.item_id, "detail": sanitize_message(sync_key)})
    if sync_key and bead_id and sync_key != KEY_PREFIX + bead_id:
        errors.append({"code": "IDENTITY_CONFLICT", "target": item.item_id, "detail": "Sync Key and Bead ID disagree"})
    if sync_key and marker_key and sync_key != marker_key:
        errors.append({"code": "IDENTITY_CONFLICT", "target": item.item_id, "detail": "Sync Key and body marker disagree"})
    if bead_id and marker_bead and bead_id != marker_bead:
        errors.append({"code": "IDENTITY_CONFLICT", "target": item.item_id, "detail": "Bead ID and body marker disagree"})
    key = sync_key or marker_key or (KEY_PREFIX + bead_id if bead_id and bead_id != "none" else None)
    bead = bead_id if bead_id and bead_id != "none" else marker_bead
    if key and not bead:
        bead = key[len(KEY_PREFIX):] if key.startswith(KEY_PREFIX) else None
    if bead and not key:
        key = KEY_PREFIX + str(bead)
    return {"key": key, "bead_id": bead, "machine": machine, "blocks": blocks}, errors


def index_actual_items(
    actual: ActualState, desired: DesiredState
) -> tuple[dict[str, ActualItem], list[dict[str, Any]], list[dict[str, Any]]]:
    index: dict[str, ActualItem] = {}
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    seen: dict[str, list[str]] = {}
    for item in actual.items:
        identity, item_errors = actual_identity(item)
        errors.extend(item_errors)
        key = identity.get("key")
        if not key:
            continue
        seen.setdefault(str(key), []).append(item.item_id)
        existing = index.get(str(key))
        # A restored (active) twin outranks an archived one for comparison, but
        # both stay in ``seen`` so DUPLICATE_IDENTITY still fires.
        if existing is None or (existing.is_archived and not item.is_archived):
            index[str(key)] = item
    for key, item_ids in sorted(seen.items()):
        if len(item_ids) > 1:
            errors.append(
                {
                    "code": "DUPLICATE_IDENTITY",
                    "target": key,
                    "detail": "multiple project items share this identity",
                    "item_ids": item_ids,
                }
            )
    desired_keys = set(desired.by_key)
    for key in sorted(set(index) - desired_keys):
        bead = key[len(KEY_PREFIX):] if key.startswith(KEY_PREFIX) else key
        is_excluded = bead in desired.excluded_ids
        warnings.append(
            {
                "code": "EXCLUDED_ITEM_PRESENT" if is_excluded else "ORPHAN",
                "target": key,
                "detail": "project item is not in the included desired set",
                "item_id": index[key].item_id,
            }
        )
    return index, errors, warnings


def field_value_equal(name: str, actual: str | None, desired: str) -> bool:
    return norm_text(actual) == desired


def compare_item(
    record: DesiredRecord,
    item: ActualItem,
    field_map: Mapping[str, FieldDef],
    force_body: bool,
) -> tuple[list[Operation], list[dict[str, Any]]]:
    operations: list[Operation] = []
    errors: list[dict[str, Any]] = []
    for name, desired_value in record.fields.items():
        if name not in field_map:
            continue
        actual_value = item.fields.get(name)
        if not field_value_equal(name, actual_value, desired_value):
            operations.append(
                Operation(
                    action="update_field",
                    target_key=record.key,
                    target_native=item.item_id,
                    before=actual_value,
                    after=desired_value,
                    reversible=True,
                    reason="managed field differs",
                    field_name=name,
                    field_value=desired_value,
                )
            )
    blocks = extract_blocks(item.body)
    if blocks.get("machine_error") or blocks.get("generated_error"):
        code = str(blocks.get("machine_error") or blocks.get("generated_error"))
        errors.append({"code": code, "target": record.key, "detail": "managed body markers are malformed or ambiguous"})
        return operations, errors
    machine = blocks.get("machine_data")
    machine_error = blocks.get("machine_error")
    generated_text = blocks.get("generated_text")
    if machine_error == "BODY_DRIFT":
        errors.append({"code": "BODY_DRIFT", "target": record.key, "detail": "machine block content hash mismatch"})
        return operations, errors
    if machine_error:
        errors.append({"code": machine_error, "target": record.key, "detail": "machine block is malformed"})
        return operations, errors
    if isinstance(machine, Mapping) and machine_hash_valid(machine) is False and not force_body:
        errors.append({"code": "BODY_DRIFT", "target": record.key, "detail": "machine block content hash mismatch"})
        return operations, errors
    needs_body = False
    if not isinstance(machine, Mapping):
        needs_body = True
    elif machine != record.machine:
        needs_body = True
    if generated_text is None:
        needs_body = True
    elif generated_text != record.generated_block:
        needs_body = True
    if needs_body:
        try:
            new_body = replace_managed(item.body, record.machine_block, record.generated_block)
        except SyncError as exc:
            errors.append({"code": exc.code, "target": record.key, "detail": exc.message})
            return operations, errors
        operations.append(
            Operation(
                action="update_body",
                target_key=record.key,
                target_native=item.item_id,
                before=item.body,
                after=new_body,
                reversible=True,
                reason="managed body block differs",
            )
        )
    return operations, errors


def build_plan(desired: DesiredState, actual: ActualState, options: SyncOptions) -> Plan:
    errors: list[dict[str, Any]] = list(desired.errors)
    warnings: list[dict[str, Any]] = list(desired.warnings) + list(actual.warnings)
    operations: list[Operation] = []
    field_map = actual.field_map()
    archived_skipped = 0

    if options.item_ceiling is not None and len(desired.records) > options.item_ceiling:
        errors.append(
            {
                "code": "ITEM_CEILING",
                "detail": (
                    f"included {len(desired.records)} items exceed the opt-in --item-ceiling "
                    f"{options.item_ceiling}; probe the live account limit. The documented safety "
                    "fallback is --exclude-node-types killed_candidate (505 -> 499), while the "
                    "canonical graph and Beads import remain complete."
                ),
            }
        )

    if not actual.complete:
        errors.append({"code": "READ_INCOMPLETE", "detail": "the actual project read is incomplete"})

    if actual.project is None:
        operations.append(
            Operation(
                action="create_project",
                target_key=KEY_PREFIX + "PROJECT",
                target_native=None,
                before=None,
                after={"owner": options.owner, "title": options.title},
                reversible=False,
                reason="exact-title project is missing",
                explicit=True,
            )
        )
        operations.append(
            Operation(
                action="set_project_marker",
                target_key=KEY_PREFIX + "PROJECT",
                target_native=None,
                before={"sync_marker": False},
                after={"readme": PROJECT_README},
                reversible=False,
                reason="new project must carry the sync marker",
            )
        )
        for spec in FIELD_SPECS:
            operations.append(
                Operation(
                    action="create_field",
                    target_key=KEY_PREFIX + "FIELD:" + spec["name"],
                    target_native=None,
                    before=None,
                    after={"name": spec["name"], "data_type": spec["data_type"], "options": list(spec["options"])},
                    reversible=False,
                    reason="required custom field is missing",
                )
            )
        for record in desired.records:
            operations.append(_create_item_operation(record))
        counts = dict(desired.counts)
        counts.update(
            {
                "archived_skipped": 0,
                "planned_operations": len(operations),
                "actions": dict(Counter(op.action for op in operations)),
            }
        )
        return Plan(operations, errors, warnings, None, [], counts)
    adopted = project_is_adopted(actual.project, field_map, actual.items)
    if not adopted and not options.adopt_existing:
        errors.append(
            {
                "code": "PROJECT_NOT_ADOPTED",
                "detail": (
                    f"project {options.title!r} already exists but lacks the {PROJECT_MARKER} "
                    "README marker or the expected managed fields. Pass --adopt-existing to "
                    "adopt it explicitly; the tool will not populate a project by title alone."
                ),
            }
        )
        counts = dict(desired.counts)
        counts.update({"actual_managed": len(actual.items), "archived_skipped": 0, "planned_operations": 0, "actions": {}})
        return Plan(operations, errors, warnings, actual.project, actual.fields, counts)
    elif options.adopt_existing and not adopted:
        warnings.append(
            {
                "code": "PROJECT_ADOPTED_EXPLICITLY",
                "detail": f"--adopt-existing was supplied for project {actual.project.id}",
            }
        )
    if options.adopt_existing and not actual.project.sync_marker:
        operations.append(
            Operation(
                action="set_project_marker",
                target_key=KEY_PREFIX + "PROJECT",
                target_native=actual.project.id,
                before={"sync_marker": False},
                after={"readme": PROJECT_README},
                reversible=False,
                reason="adopted project must carry the sync marker",
            )
        )

    for spec in FIELD_SPECS:
        name = str(spec["name"])
        existing = field_map.get(name)
        if existing is None:
            operations.append(
                Operation(
                    action="create_field",
                    target_key=KEY_PREFIX + "FIELD:" + name,
                    target_native=None,
                    before=None,
                    after={"name": name, "data_type": spec["data_type"], "options": list(spec["options"])},
                    reversible=False,
                    reason="required custom field is missing",
                )
            )
            continue
        if existing.data_type != spec["data_type"]:
            errors.append(
                {
                    "code": "FIELD_TYPE_MISMATCH",
                    "target": name,
                    "detail": f"expected {spec['data_type']}, found {existing.data_type}",
                }
            )
            continue
        if spec["data_type"] == "SINGLE_SELECT":
            for option in spec["options"]:
                if option not in existing.options:
                    errors.append(
                        {
                            "code": "FIELD_OPTION_MISSING",
                            "target": name,
                            "detail": f"option {option!r} is missing",
                        }
                    )

    if options.link_repo and actual.project.linked_repos is not None:
        if options.repo not in actual.project.linked_repos:
            operations.append(
                Operation(
                    action="link_project",
                    target_key=KEY_PREFIX + "PROJECT",
                    target_native=actual.project.id,
                    before=list(actual.project.linked_repos),
                    after={"repo": options.repo},
                    reversible=False,
                    reason="repository is not linked to the project",
                )
            )
    elif options.link_repo and actual.project.linked_repos is None:
        warnings.append({"code": "PROJECT_LINK_UNKNOWN", "detail": "linked repositories could not be read"})

    index, index_errors, index_warnings = index_actual_items(actual, desired)
    errors.extend(index_errors)
    warnings.extend(index_warnings)

    for record in desired.records:
        item = index.get(record.key)
        if item is None:
            operations.append(_create_item_operation(record))
            continue
        if item.is_archived:
            # Restore-before-sync: an archived twin is intentionally out of the
            # active surface, so no create/update/clear/body operation is planned.
            archived_skipped += 1
            continue
        item_operations, item_errors = compare_item(record, item, field_map, options.force_body)
        operations.extend(item_operations)
        errors.extend(item_errors)

    counts = dict(desired.counts)
    counts.update(
        {
            "actual_managed": len(index),
            "actual_archived": sum(1 for item in index.values() if item.is_archived),
            "archived_skipped": archived_skipped,
            "planned_operations": len(operations),
            "actions": dict(Counter(op.action for op in operations)),
        }
    )
    return Plan(operations, errors, warnings, actual.project, actual.fields, counts)


def project_is_adopted(
    project: ProjectInfo,
    field_map: Mapping[str, FieldDef],
    items: Sequence[ActualItem],
) -> bool:
    """A marker alone is not enough for a populated foreign project.

    An empty marker-bearing project may be bootstrapped by field creation.  A
    populated project must also expose at least one expected managed field.
    """

    if not project.sync_marker:
        return False
    if bool(items) is False:
        return True
    return any(name in field_map for name in MANAGED_FIELD_NAMES)


def _create_item_operation(record: DesiredRecord) -> Operation:
    return Operation(
        action="create_item",
        target_key=record.key,
        target_native=None,
        before=None,
        after={
            "title": record.title,
            "fields": dict(record.fields),
            "content_hash": record.content_hash,
            "content_type": "DraftIssue",
        },
        reversible=True,
        reason="desired item is missing",
    )


# --------------------------------------------------------------------------- state / journal


def empty_state() -> dict[str, Any]:
    return {"schema": STATE_SCHEMA, "updated_at": now_utc(), "runs": {}}


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return empty_state()
    try:
        value = read_json(path)
    except (OSError, ValueError) as exc:
        raise SyncError("STATE_INVALID", "sync state is not readable JSON", EXIT_STATE) from exc
    if not isinstance(value, dict) or not isinstance(value.get("runs"), dict):
        raise SyncError("STATE_INVALID", "sync state does not match the expected shape", EXIT_STATE)
    return value


def save_state(path: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = now_utc()
    try:
        write_json_atomic(path, state)
    except OSError as exc:
        raise SyncError("STATE_NOT_WRITABLE", sanitize_message(exc), EXIT_STATE) from exc


@contextmanager
def state_lock(path: Path, force: bool = False):
    lock_path = path.with_name(path.name + ".lock")
    if force and lock_path.exists():
        try:
            lock_path.unlink()
        except OSError:
            pass
    try:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise SyncError("LOCK_HELD", "another apply holds the state lock", EXIT_STATE) from exc
    except OSError as exc:
        raise SyncError("STATE_NOT_WRITABLE", sanitize_message(exc), EXIT_STATE) from exc
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"run": uuid.uuid4().hex, "started_at": now_utc()}) + "\n")
        yield
    finally:
        try:
            lock_path.unlink()
        except OSError:
            pass


def new_run(run_id: str, options: SyncOptions, mode: str) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "mode": mode,
        "started_at": now_utc(),
        "finished_at": None,
        "status": "running",
        "project": None,
        "counts": {},
        "operations": [],
        "errors": [],
        "warnings": [],
    }


def journal_operation(
    run: dict[str, Any],
    action: str,
    target_key: str,
    target_native: str | None,
    before: Any,
    after: Any,
    status: str,
    reason: str,
    field_name: str | None = None,
    before_hash: str | None = None,
    after_hash: str | None = None,
    error_code: str | None = None,
) -> dict[str, Any]:
    record = {
        "op_key": op_key(action, target_key, after),
        "provider": "github",
        "action": action,
        "target_key": target_key,
        "target_native": target_native,
        "before": before,
        "after": after,
        "before_hash": before_hash,
        "after_hash": after_hash,
        "status": status,
        "completion": "applied" if status == "ok" else "failed",
        "attempt": 1,
        "ts": now_utc(),
        "reason": reason,
        "field": field_name,
        "error_code": error_code,
    }
    run["operations"].append(record)
    return record


# --------------------------------------------------------------------------- apply


def resolve_owner_id(runner: Runner, owner: str) -> tuple[str, str]:
    if owner == "@me":
        response = runner.run(Q_VIEWER_ID, {})
        data = response_data(response, "viewer identity")
        viewer = data.get("viewer") or {}
        if not viewer.get("id"):
            raise SyncError("AUTH_REQUIRED", "viewer identity is unavailable", EXIT_AUTH)
        return str(viewer["id"]), str(viewer.get("login") or owner)
    response = runner.run(Q_OWNER_ID, {"login": owner})
    data = response_data(response, "owner identity")
    selected = data.get("repositoryOwner") or data.get("user") or data.get("organization")
    if not isinstance(selected, Mapping) or not selected.get("id"):
        raise SyncError("OWNER_NOT_FOUND", "GitHub owner was not found", EXIT_CAPABILITY)
    return str(selected["id"]), str(selected.get("login") or owner)


def resolve_repo_id(runner: Runner, repo: str) -> str | None:
    if "/" not in repo:
        return None
    owner, name = repo.split("/", 1)
    response = runner.run(Q_REPO_ID, {"owner": owner, "name": name})
    try:
        data = response_data(response, "repository identity")
    except SyncError as exc:
        if exc.exit_code in {EXIT_AUTH, EXIT_RATE}:
            raise
        return None
    repository = data.get("repository")
    if not isinstance(repository, Mapping) or not repository.get("id"):
        return None
    return str(repository["id"])


def rate_limit_preflight(runner: Runner, floor: int = RATE_LIMIT_FLOOR) -> None:
    """Fail before mutation when the GraphQL budget is visibly exhausted."""

    try:
        response = runner.run(Q_RATE_LIMIT, {})
        data = response_data(response, "rate limit")
    except SyncError as exc:
        if exc.exit_code in {EXIT_AUTH, EXIT_RATE}:
            raise
        return
    rate = data.get("rateLimit")
    if not isinstance(rate, Mapping):
        return
    remaining = rate.get("remaining")
    if isinstance(remaining, int) and remaining < floor:
        raise SyncError(
            "RATE_LIMIT_LOW",
            f"GraphQL budget remaining={remaining} is below the safe floor {floor}",
            EXIT_RATE,
            {"remaining": remaining, "reset_at": rate.get("resetAt")},
        )


def create_project(runner: Runner, options: SyncOptions) -> dict[str, Any]:
    owner_id, _login = resolve_owner_id(runner, options.owner)
    response = runner.run(M_CREATE_PROJECT, {"owner": owner_id, "title": options.title})
    data = response_data(response, "create project")
    project = (data.get("createProjectV2") or {}).get("projectV2")
    if not isinstance(project, Mapping):
        raise SyncError("PROJECT_CREATE_FAILED", "project creation returned no project", EXIT_PARTIAL)
    return dict(project)


def ensure_project_marker(
    runner: Runner,
    actual: ActualState,
    run: dict[str, Any],
    allow_unknown_readme: bool = False,
) -> SyncError | None:
    if actual.project is None or actual.project.sync_marker:
        return None
    if not actual.project.meta_known and not allow_unknown_readme:
        warning = SyncError(
            "PROJECT_MARKER_SKIPPED",
            "project README could not be read; refusing to overwrite it with a marker",
            EXIT_CAPABILITY,
        )
        run["warnings"].append({"code": warning.code, "detail": warning.message})
        return warning
    existing = (actual.project.readme or "").rstrip()
    readme = (
        f"{existing}\n\n{PROJECT_README}"
        if existing
        else PROJECT_README
    )
    try:
        response = runner.run(
            M_MARK_PROJECT,
            {"project": actual.project.id, "readme": readme},
        )
        response_data(response, "project marker")
        actual.project.sync_marker = True
        journal_operation(
            run,
            "set_project_marker",
            KEY_PREFIX + "PROJECT",
            actual.project.id,
            {"sync_marker": False},
            {"readme": PROJECT_MARKER},
            "ok",
            "project sync marker written",
        )
        return None
    except SyncError as exc:
        journal_operation(
            run,
            "set_project_marker",
            KEY_PREFIX + "PROJECT",
            actual.project.id,
            {"sync_marker": False},
            {"readme": PROJECT_MARKER},
            "error",
            "project marker write failed",
            error_code=exc.code,
        )
        run["warnings"].append({"code": "PROJECT_MARKER_FAILED", "detail": exc.code})
        return exc


def ensure_fields(
    runner: Runner,
    actual: ActualState,
    run: dict[str, Any],
) -> list[SyncError]:
    errors: list[SyncError] = []
    field_map = actual.field_map()
    assert actual.project is not None
    for spec in FIELD_SPECS:
        name = str(spec["name"])
        existing = field_map.get(name)
        if existing is not None:
            if existing.data_type != spec["data_type"]:
                errors.append(
                    SyncError(
                        "FIELD_TYPE_MISMATCH",
                        f"field {name} is {existing.data_type}, expected {spec['data_type']}",
                        EXIT_CONFLICT,
                    )
                )
            elif spec["data_type"] == "SINGLE_SELECT":
                missing = [option for option in spec["options"] if option not in existing.options]
                if missing:
                    errors.append(
                        SyncError(
                            "FIELD_OPTION_MISSING",
                            f"field {name} is missing options: {', '.join(missing)}",
                            EXIT_CONFLICT,
                        )
                    )
            continue
        before = None
        try:
            if spec["data_type"] == "TEXT":
                response = runner.run(M_CREATE_TEXT_FIELD, {"project": actual.project.id, "name": name})
            else:
                options = [
                    {"name": option, "color": "GRAY", "description": ""}
                    for option in spec["options"]
                ]
                response = runner.run(
                    M_CREATE_SELECT_FIELD,
                    {"project": actual.project.id, "name": name, "options": options},
                )
            data = response_data(response, f"create field {name}")
            created = (data.get("createProjectV2Field") or {}).get("projectV2Field")
            after = {"name": name, "data_type": spec["data_type"], "options": list(spec["options"])}
            journal_operation(
                run,
                "create_field",
                KEY_PREFIX + "FIELD:" + name,
                str(created.get("id")) if isinstance(created, Mapping) else None,
                before,
                after,
                "ok",
                "required custom field created",
            )
        except SyncError as exc:
            errors.append(exc)
            journal_operation(
                run,
                "create_field",
                KEY_PREFIX + "FIELD:" + name,
                None,
                before,
                {"name": name, "data_type": spec["data_type"]},
                "error",
                "field creation failed",
                error_code=exc.code,
            )
            break
    return errors


def link_project(runner: Runner, actual: ActualState, options: SyncOptions, run: dict[str, Any]) -> SyncError | None:
    assert actual.project is not None
    repo_id = resolve_repo_id(runner, options.repo)
    if not repo_id:
        warning = SyncError("REPO_NOT_FOUND", "repository could not be resolved for linking", EXIT_CAPABILITY)
        run["warnings"].append({"code": warning.code, "detail": warning.message})
        return warning
    try:
        response = runner.run(M_LINK_REPO, {"project": actual.project.id, "repo": repo_id})
        response_data(response, "link repository")
        journal_operation(
            run,
            "link_project",
            KEY_PREFIX + "PROJECT",
            actual.project.id,
            actual.project.linked_repos,
            {"repo": options.repo},
            "ok",
            "repository linked to project",
        )
        return None
    except SyncError as exc:
        journal_operation(
            run,
            "link_project",
            KEY_PREFIX + "PROJECT",
            actual.project.id,
            actual.project.linked_repos,
            {"repo": options.repo},
            "error",
            "repository link failed",
            error_code=exc.code,
        )
        run["warnings"].append({"code": "PROJECT_LINK_FAILED", "detail": exc.code})
        return exc


def execute_create_batch(
    runner: Runner,
    project_id: str,
    records: Sequence[DesiredRecord],
    run: dict[str, Any],
) -> list[SyncError]:
    document, variables = build_create_mutation(records)
    variables["project"] = project_id
    errors: list[SyncError] = []
    try:
        response = runner.run(document, variables)
    except SyncError as exc:
        for record in records:
            journal_operation(
                run,
                "create_item",
                record.key,
                None,
                None,
                {"content_hash": record.content_hash, "content_type": "DraftIssue"},
                "error",
                "draft item creation failed",
                after_hash=record.content_hash,
                error_code=exc.code,
            )
            errors.append(exc)
        return errors
    alias_errors = mutation_alias_errors(response)
    data = response.get("data") if isinstance(response.get("data"), dict) else {}
    for index, record in enumerate(records):
        alias = f"c{index}"
        payload = data.get(alias) if isinstance(data, dict) else None
        item_id = None
        if isinstance(payload, Mapping):
            item = payload.get("projectItem")
            if isinstance(item, Mapping):
                item_id = str(item.get("id") or "") or None
        if alias in alias_errors or not item_id:
            message = alias_errors.get(alias) or alias_errors.get("_top") or "create response missing projectItem"
            error = alias_sync_error(message, "CREATE_ITEM_FAILED", record.key)
            journal_operation(
                run,
                "create_item",
                record.key,
                None,
                None,
                {"content_hash": record.content_hash, "content_type": "DraftIssue"},
                "error",
                "draft item creation failed",
                after_hash=record.content_hash,
                error_code=error.code,
            )
            errors.append(error)
            continue
        journal_operation(
            run,
            "create_item",
            record.key,
            item_id,
            None,
            {
                "item_id": item_id,
                "content_hash": record.content_hash,
                "content_type": "DraftIssue",
                "title": record.title,
                "fields": dict(record.fields),
            },
            "ok",
            "draft item created",
            after_hash=record.content_hash,
        )
    return errors


def execute_field_batch(
    runner: Runner,
    project_id: str,
    operations: Sequence[Mapping[str, Any]],
    run: dict[str, Any],
) -> list[SyncError]:
    if not operations:
        return []
    document, variables = build_field_mutation(operations)
    variables["project"] = project_id
    errors: list[SyncError] = []
    try:
        response = runner.run(document, variables)
    except SyncError as exc:
        for operation in operations:
            journal_operation(
                run,
                "update_field",
                operation["target_key"],
                operation["item_id"],
                operation.get("before"),
                operation["value"],
                "error",
                "field update failed",
                field_name=operation["field_name"],
                error_code=exc.code,
            )
            errors.append(exc)
        return errors
    alias_errors = mutation_alias_errors(response)
    data = response.get("data") if isinstance(response.get("data"), dict) else {}
    for index, operation in enumerate(operations):
        alias = f"u{index}"
        if alias in alias_errors or not isinstance(data.get(alias), Mapping):
            message = alias_errors.get(alias) or alias_errors.get("_top") or "field response missing"
            error = alias_sync_error(message, "FIELD_UPDATE_FAILED", operation["target_key"])
            journal_operation(
                run,
                "update_field",
                operation["target_key"],
                operation["item_id"],
                operation.get("before"),
                operation["value"],
                "error",
                "field update failed",
                field_name=operation["field_name"],
                error_code=error.code,
            )
            errors.append(error)
            continue
        journal_operation(
            run,
            "update_field",
            operation["target_key"],
            operation["item_id"],
            operation.get("before"),
            operation["value"],
            "ok",
            "managed field updated",
            field_name=operation["field_name"],
        )
    return errors


def execute_body_batch(
    runner: Runner,
    operations: Sequence[Mapping[str, Any]],
    run: dict[str, Any],
) -> list[SyncError]:
    if not operations:
        return []
    errors: list[SyncError] = []
    drafts = [operation for operation in operations if operation["content_type"] == "DraftIssue"]
    issues = [operation for operation in operations if operation["content_type"] != "DraftIssue"]
    for group, builder, alias_prefix in (
        (drafts, build_draft_body_mutation, "u"),
        (issues, build_issue_body_mutation, "u"),
    ):
        if not group:
            continue
        document, variables = builder(group)
        try:
            response = runner.run(document, variables)
        except SyncError as exc:
            for operation in group:
                journal_operation(
                    run,
                    "update_body",
                    operation["target_key"],
                    operation["item_id"],
                    operation.get("before"),
                    operation["after"],
                    "error",
                    "body update failed",
                    before_hash=body_hash(operation.get("before")),
                    after_hash=body_hash(operation["after"]),
                    error_code=exc.code,
                )
                errors.append(exc)
            continue
        alias_errors = mutation_alias_errors(response)
        data = response.get("data") if isinstance(response.get("data"), dict) else {}
        for index, operation in enumerate(group):
            alias = f"{alias_prefix}{index}"
            if alias in alias_errors or not isinstance(data.get(alias), Mapping):
                message = alias_errors.get(alias) or alias_errors.get("_top") or "body response missing"
                error = alias_sync_error(message, "BODY_UPDATE_FAILED", operation["target_key"])
                journal_operation(
                    run,
                    "update_body",
                    operation["target_key"],
                    operation["item_id"],
                    operation.get("before"),
                    operation["after"],
                    "error",
                    "body update failed",
                    before_hash=body_hash(operation.get("before")),
                    after_hash=body_hash(operation["after"]),
                    error_code=error.code,
                )
                errors.append(error)
                continue
            journal_operation(
                run,
                "update_body",
                operation["target_key"],
                operation["item_id"],
                operation.get("before"),
                operation["after"],
                "ok",
                "managed body updated",
                before_hash=body_hash(operation.get("before")),
                after_hash=body_hash(operation["after"]),
            )
        if any(error.exit_code in {EXIT_AUTH, EXIT_RATE} for error in errors):
            break
    return errors


def _fatal_batch_error(errors: Sequence[SyncError]) -> SyncError | None:
    for error in errors:
        if error.exit_code in {EXIT_AUTH, EXIT_RATE}:
            return error
    return None


def _chunks(values: Sequence[Any], size: int) -> Iterable[Sequence[Any]]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def _raise_plan_blocked(plan: Plan, message: str = "plan contains fail-closed errors") -> None:
    for preferred in ("PROJECT_NOT_ADOPTED", "ITEM_CEILING"):
        match = next((error for error in plan.errors if error.get("code") == preferred), None)
        if match is not None:
            raise SyncError(preferred, str(match.get("detail") or message), EXIT_CONFLICT, plan.errors)
    raise SyncError("PLAN_BLOCKED", message, EXIT_CONFLICT, plan.errors)


def apply_sync(
    desired: DesiredState,
    runner: Runner,
    options: SyncOptions,
    state: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    state = state or load_state(options.state_path)
    run_id = options.run_id or uuid.uuid4().hex
    existing_run = (state.get("runs") or {}).get(run_id)
    if isinstance(existing_run, Mapping) and existing_run.get("mode") == "apply":
        run = dict(existing_run)
        run["status"] = "running"
        run["finished_at"] = None
        run["errors"] = []
        run["warnings"] = []
    else:
        run = new_run(run_id, options, "apply")
    state.setdefault("runs", {})[run_id] = run
    errors: list[dict[str, Any]] = []

    try:
        actual = read_actual_state(runner, options)
        created_now = False
        if actual.project is None and not options.create_project:
            raise SyncError(
                "PROJECT_NOT_FOUND",
                f"no project titled {options.title!r}; create it explicitly or pass --create-project",
                EXIT_USAGE,
            )

        run_options = copy.copy(options)
        if actual.project is None:
            run_options.adopt_existing = True
        preflight = build_plan(desired, actual, run_options)
        if preflight.errors:
            for error in preflight.errors:
                errors.append(error)
            _raise_plan_blocked(preflight)
        rate_limit_preflight(runner)

        if actual.project is None:
            created = create_project(runner, options)
            created_now = True
            journal_operation(
                run,
                "create_project",
                KEY_PREFIX + "PROJECT",
                str(created.get("id") or ""),
                None,
                {"title": options.title, "owner": options.owner},
                "ok",
                "project created explicitly",
            )
            actual = read_actual_state(runner, options)
            if actual.project is None:
                raise SyncError("PROJECT_CREATE_FAILED", "created project could not be re-read", EXIT_PARTIAL)

        if created_now or options.adopt_existing:
            run_options.adopt_existing = True
        marker_error = ensure_project_marker(runner, actual, run, allow_unknown_readme=created_now)
        save_state(options.state_path, state)
        if marker_error is not None and marker_error.exit_code in {EXIT_AUTH, EXIT_RATE}:
            raise marker_error
        actual = read_actual_state(runner, options)
        run["project"] = actual.project.to_dict() if actual.project else None
        save_state(options.state_path, state)

        field_errors = ensure_fields(runner, actual, run)
        save_state(options.state_path, state)
        if field_errors:
            first = field_errors[0]
            errors.append(first.as_dict())
            raise first

        actual = read_actual_state(runner, options)
        plan = build_plan(desired, actual, run_options)
        if plan.errors:
            for error in plan.errors:
                errors.append(error)
            _raise_plan_blocked(plan)

        if options.link_repo and any(op.action == "link_project" for op in plan.operations):
            link_error = link_project(runner, actual, options, run)
            save_state(options.state_path, state)
            if link_error is not None and link_error.exit_code in {EXIT_AUTH, EXIT_RATE}:
                raise link_error
            actual = read_actual_state(runner, options)

        index, _index_errors, _index_warnings = index_actual_items(actual, desired)
        missing = [record for record in desired.records if record.key not in index]
        for chunk in _chunks(missing, CREATE_BATCH):
            chunk_errors = execute_create_batch(runner, actual.project.id, chunk, run)  # type: ignore[union-attr]
            save_state(options.state_path, state)
            if chunk_errors:
                fatal = _fatal_batch_error(chunk_errors)
                if fatal is not None:
                    raise fatal
                errors.extend(error.as_dict() for error in chunk_errors)
                if not options.continue_on_error:
                    break

        actual = read_actual_state(runner, options)
        post_create = build_plan(desired, actual, run_options)
        if post_create.errors:
            errors.extend(post_create.errors)
            if not options.continue_on_error:
                raise SyncError("PLAN_BLOCKED", "items are still incomplete after create", EXIT_PARTIAL, post_create.errors)

        field_ops: list[dict[str, Any]] = []
        body_ops: list[dict[str, Any]] = []
        field_map = actual.field_map()
        index, _index_errors, _index_warnings = index_actual_items(actual, desired)
        for operation in post_create.operations:
            if operation.action == "update_field":
                field_def = field_map.get(operation.field_name or "")
                if not field_def:
                    errors.append(
                        {"code": "FIELD_MISSING", "target": operation.target_key, "detail": operation.field_name}
                    )
                    continue
                kind = "select" if field_def.data_type == "SINGLE_SELECT" else "text"
                value = operation.field_value or ""
                if kind == "select" and value not in field_def.options:
                    errors.append(
                        {
                            "code": "FIELD_OPTION_MISSING",
                            "target": operation.field_name,
                            "detail": value,
                        }
                    )
                    continue
                field_ops.append(
                    {
                        "target_key": operation.target_key,
                        "item_id": operation.target_native,
                        "field_name": operation.field_name,
                        "field_id": field_def.id,
                        "kind": kind,
                        "value": value if kind == "text" else field_def.options[value],
                        "before": operation.before,
                    }
                )
            elif operation.action == "update_body":
                item = index.get(operation.target_key)
                if item is None or not item.content_id:
                    errors.append(
                        {"code": "BODY_TARGET_MISSING", "target": operation.target_key, "detail": "content id is unavailable"}
                    )
                    continue
                body_ops.append(
                    {
                        "target_key": operation.target_key,
                        "item_id": item.item_id,
                        "content_id": item.content_id,
                        "content_type": item.content_type,
                        "title": desired.by_key[operation.target_key].title,
                        "before": operation.before,
                        "after": operation.after,
                    }
                )

        for chunk in _chunks(field_ops, FIELD_BATCH):
            chunk_errors = execute_field_batch(runner, actual.project.id, chunk, run)  # type: ignore[union-attr]
            save_state(options.state_path, state)
            if chunk_errors:
                fatal = _fatal_batch_error(chunk_errors)
                if fatal is not None:
                    raise fatal
                errors.extend(error.as_dict() for error in chunk_errors)
                if not options.continue_on_error:
                    break

        if not errors or options.continue_on_error:
            for chunk in _chunks(body_ops, BODY_BATCH):
                chunk_errors = execute_body_batch(runner, chunk, run)
                save_state(options.state_path, state)
                if chunk_errors:
                    fatal = _fatal_batch_error(chunk_errors)
                    if fatal is not None:
                        raise fatal
                    errors.extend(error.as_dict() for error in chunk_errors)
                    if not options.continue_on_error:
                        break

        final_actual = read_actual_state(runner, options)
        final_plan = build_plan(desired, final_actual, run_options)
        residual = [
            operation
            for operation in final_plan.operations
            if operation.action not in {"link_project", "set_project_marker"}
        ]
        if residual:
            errors.append(
                {
                    "code": "APPLY_INCOMPLETE",
                    "detail": f"{len(residual)} operation(s) remain after apply",
                    "operations": [operation.to_dict() for operation in residual[:20]],
                }
            )
        if final_plan.errors:
            errors.extend(final_plan.errors)

        run["status"] = "completed" if not errors else "partial"
        run["finished_at"] = now_utc()
        run["counts"] = final_plan.counts
        run["errors"] = errors
        run["warnings"] = final_plan.warnings
        save_state(options.state_path, state)
        report = build_report("apply", desired, final_plan, run, errors, dry_run=False, state_path=options.state_path)
        return report, state, run
    except SyncError as exc:
        errors.append(exc.as_dict())
        run["status"] = "partial"
        run["finished_at"] = now_utc()
        run["errors"] = errors
        save_state(options.state_path, state)
        report = build_failure_report("apply", desired, options, run, errors, exc)
        raise AppliedReportError(report, state, exc) from exc
    except Exception as exc:  # pragma: no cover - defensive guard
        wrapped = SyncError("INTERNAL_ERROR", sanitize_message(exc), EXIT_PARTIAL)
        errors.append(wrapped.as_dict())
        run["status"] = "failed"
        run["finished_at"] = now_utc()
        run["errors"] = errors
        save_state(options.state_path, state)
        report = build_failure_report("apply", desired, options, run, errors, wrapped)
        raise AppliedReportError(report, state, wrapped) from exc


class AppliedReportError(Exception):
    """Carries the report produced before an apply failure."""

    def __init__(self, report: dict[str, Any], state: dict[str, Any], error: SyncError):
        super().__init__(error.message)
        self.report = report
        self.state = state
        self.error = error


# --------------------------------------------------------------------------- verification


def _check(check_id: str, passed: bool, detail: str, failures: Sequence[str] = ()) -> dict[str, Any]:
    return {
        "id": check_id,
        "status": "PASS" if passed else "FAIL",
        "detail": detail if passed else "; ".join(list(failures)[:10]) or detail,
        "failure_count": 0 if passed else max(1, len(failures)),
    }


def verify_state(desired: DesiredState, actual: ActualState, options: SyncOptions) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Plan]:
    plan = build_plan(desired, actual, options)
    checks: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = list(plan.warnings)

    source_errors = list(desired.errors)
    checks.append(
        _check(
            "SOURCE_INTEGRITY",
            not source_errors,
            f"{len(desired.records)} included, {desired.canonical_total} canonical, matrix {desired.matrix_version}",
            [f"{item.get('code')}: {item.get('detail')}" for item in source_errors],
        )
    )

    if actual.project is None:
        checks.append(_check("PROJECT_IDENTITY", False, "project not found", ["project not found"]))
    else:
        identity_ok = actual.project.title == options.title
        failures: list[str] = []
        if not identity_ok:
            failures.append(f"expected title {options.title!r}, found {actual.project.title!r}")
        if not actual.project.sync_marker and not options.adopt_existing:
            identity_ok = False
            failures.append(
                f"project lacks {PROJECT_MARKER} in its README and --adopt-existing was not supplied"
            )
        if actual.project.public is True:
            identity_ok = False
            failures.append("project is public; the default target is private")
        checks.append(
            _check(
                "PROJECT_IDENTITY",
                identity_ok,
                f"title={actual.project.title!r} number={actual.project.number} marker={actual.project.sync_marker}",
                failures,
            )
        )
        if options.link_repo and actual.project.linked_repos is not None:
            linked = options.repo in actual.project.linked_repos
            if not linked:
                warnings.append({"code": "PROJECT_LINK_MISSING", "detail": options.repo})
        elif options.link_repo:
            warnings.append({"code": "PROJECT_LINK_UNKNOWN", "detail": "linked repositories could not be read"})

    field_map = actual.field_map()
    field_failures: list[str] = []
    for spec in FIELD_SPECS:
        name = str(spec["name"])
        existing = field_map.get(name)
        if existing is None:
            field_failures.append(f"{name} is missing")
            continue
        if existing.data_type != spec["data_type"]:
            field_failures.append(f"{name} is {existing.data_type}, expected {spec['data_type']}")
        if spec["data_type"] == "SINGLE_SELECT":
            missing = [option for option in spec["options"] if option not in existing.options]
            if missing:
                field_failures.append(f"{name} is missing options {missing}")
    checks.append(
        _check(
            "FIELD_SCHEMA",
            not field_failures,
            "required fields present; built-in Status untouched",
            field_failures,
        )
    )

    index, index_errors, _index_warnings = index_actual_items(actual, desired)
    included_keys = set(desired.by_key)
    missing_keys = sorted(included_keys - set(index))
    extra_keys = sorted(set(index) - included_keys)
    duplicate_errors = [error for error in index_errors if error.get("code") == "DUPLICATE_IDENTITY"]
    coverage_ok = not missing_keys and not duplicate_errors
    matched_items = [index[key] for key in included_keys if key in index]
    archived_matched = sum(1 for item in matched_items if item.is_archived)
    active_matched = len(matched_items) - archived_matched
    detail = f"{len(included_keys) - len(missing_keys)}/{len(included_keys)}"
    if archived_matched:
        detail += f" ({active_matched} active, {archived_matched} archived)"
    if desired.counts.get("excluded"):
        detail += f" ({desired.counts['excluded']} excluded)"
    if extra_keys:
        detail += f"; {len(extra_keys)} extra"
    coverage_failures = [f"missing {key}" for key in missing_keys[:5]]
    coverage_failures += [f"duplicate {error.get('target')}" for error in duplicate_errors[:5]]
    checks.append(_check("COVERAGE", coverage_ok, detail, coverage_failures))

    checks.append(
        _check(
            "UNIQUENESS",
            not duplicate_errors and not [error for error in index_errors if error.get("code") == "IDENTITY_CONFLICT"],
            f"{len(index)} managed identities",
            [f"{error.get('code')}: {error.get('target')}" for error in index_errors],
        )
    )

    matrix_bad = [
        record.key
        for record in desired.records
        if record.key in index
        and not index[record.key].is_archived
        and norm_text(index[record.key].fields.get("Matrix Version")) != record.matrix_version
    ]
    checks.append(
        _check(
            "MATRIX_VERSION",
            not matrix_bad,
            f"expected {desired.matrix_version}",
            matrix_bad,
        )
    )

    plan_blocked = actual.project is None or any(
        error.get("code") in {"PROJECT_NOT_ADOPTED", "READ_INCOMPLETE"} for error in plan.errors
    )
    field_mismatches = [
        operation for operation in plan.operations if operation.action == "update_field"
    ]
    checks.append(
        _check(
            "FIELD_VALUES",
            not plan_blocked and not field_mismatches,
            f"{len(index)} items match managed fields",
            ["project is missing or not adopted"]
            if plan_blocked
            else [f"{operation.target_key}:{operation.field_name}" for operation in field_mismatches],
        )
    )

    body_operations = [operation for operation in plan.operations if operation.action == "update_body"]
    body_errors = [error for error in plan.errors if error.get("code") in {"BODY_AMBIGUOUS", "BODY_DRIFT", "BODY_MALFORMED"}]
    checks.append(
        _check(
            "BODY_MARKERS",
            not plan_blocked and not body_operations and not body_errors,
            "one machine block and one generated block per item",
            ["project is missing or not adopted"]
            if plan_blocked
            else [f"{error.get('code')}: {error.get('target')}" for error in body_errors]
            + [f"body drift: {operation.target_key}" for operation in body_operations],
        )
    )

    edge_failures: list[str] = []
    for record in desired.records:
        item = index.get(record.key)
        if item is None or item.is_archived:
            continue
        machine = extract_blocks(item.body).get("machine_data")
        if not isinstance(machine, Mapping):
            edge_failures.append(f"{record.key}: machine block missing")
            continue
        if machine.get("edges") != record.edges:
            edge_failures.append(f"{record.key}: typed edges differ")
        if machine.get("parent") != record.parent_id:
            edge_failures.append(f"{record.key}: parent differs")
        if machine.get("depends_on_ruling") != record.depends_on_ruling:
            edge_failures.append(f"{record.key}: rulings differ")
    checks.append(
        _check(
            "EDGE_PARITY",
            not edge_failures,
            f"{sum(len(record.edges) for record in desired.records)} typed edges in body blocks",
            edge_failures,
        )
    )

    blocked_failures: list[str] = []
    for record in desired.records:
        if record.status == "BLOCKED" and not record.depends_on_ruling:
            blocked_failures.append(f"{record.key}: BLOCKED without ruling")
        if record.depends_on_ruling and record.status != "BLOCKED":
            blocked_failures.append(f"{record.key}: rulings but not BLOCKED")
        if record.node_type == "ruling" and record.status != "DECISION-REQUIRED":
            blocked_failures.append(f"{record.key}: ruling is not DECISION-REQUIRED")
        if record.depends_on_ruling:
            expected = {f"RUL-{ruling}" for ruling in record.depends_on_ruling}
            if not expected.issubset(set(record.blocked_by)):
                blocked_failures.append(f"{record.key}: blocked_by edges incomplete")
            item = index.get(record.key)
            if item is not None and not item.is_archived:
                if norm_text(item.fields.get("Bead State")) != record.status:
                    blocked_failures.append(f"{record.key}: project Bead State differs")
                ruling_field = norm_text(item.fields.get("Ruling")) or "none"
                if ruling_field == "none":
                    blocked_failures.append(f"{record.key}: Ruling field is empty")
    checks.append(
        _check(
            "BLOCKED_PARITY",
            not blocked_failures,
            "BLOCKED iff depends_on_ruling is non-empty",
            blocked_failures,
        )
    )

    hygiene_failures: list[str] = []
    for record in desired.records:
        hits = banned_hits(record.body)
        if hits:
            hygiene_failures.append(f"{record.key}: {hits[0][0]}")
    for item in index.values():
        hits = banned_hits(item.body)
        if hits:
            hygiene_failures.append(f"{item.item_id}: {hits[0][0]}")
    checks.append(
        _check(
            "HYGIENE",
            not hygiene_failures,
            "no token, private path, endpoint, UUID or email in generated bodies",
            hygiene_failures,
        )
    )

    excluded_present = [
        warning for warning in plan.warnings if warning.get("code") == "EXCLUDED_ITEM_PRESENT"
    ]
    checks.append(
        _check(
            "EXCLUSIONS",
            True,
            f"included={len(desired.records)} excluded={desired.counts.get('excluded', 0)} "
            f"by_type={desired.counts.get('excluded_node_types', {})}",
            [],
        )
    )
    if excluded_present:
        warnings.extend(excluded_present)

    if index_errors and not duplicate_errors:
        warnings.append({"code": "IDENTITY_WARNINGS", "detail": [error.get("code") for error in index_errors]})
    return checks, warnings, plan


def verify_sync(
    desired: DesiredState, actual: ActualState, options: SyncOptions
) -> tuple[dict[str, Any], list[dict[str, Any]], Plan]:
    checks, warnings, plan = verify_state(desired, actual, options)
    errors = [
        {"code": check["id"], "detail": check["detail"]}
        for check in checks
        if check["status"] != "PASS"
    ]
    run = {
        "run_id": uuid.uuid4().hex,
        "mode": "verify",
        "started_at": now_utc(),
        "finished_at": now_utc(),
        "status": "completed" if not errors else "failed",
        "project": actual.project.to_dict() if actual.project else None,
        "counts": plan.counts,
        "operations": [],
        "errors": errors,
        "warnings": warnings,
    }
    report = build_report("verify", desired, plan, run, errors, dry_run=True, checks=checks)
    return report, checks, plan


# --------------------------------------------------------------------------- rollback


def _latest_run(state: Mapping[str, Any]) -> dict[str, Any] | None:
    runs = [run for run in (state.get("runs") or {}).values() if isinstance(run, Mapping)]
    candidates = [run for run in runs if run.get("mode") == "apply"]
    if not candidates:
        return None
    return sorted(candidates, key=lambda run: str(run.get("started_at") or ""))[-1]


def build_rollback_plan(
    state: Mapping[str, Any],
    run_id: str | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    runs = state.get("runs") or {}
    run = runs.get(run_id) if run_id else _latest_run(state)
    if not isinstance(run, Mapping):
        raise SyncError("RUN_NOT_FOUND", "no journaled apply run was found", EXIT_USAGE)
    if run.get("status") == "rolled_back":
        return dict(run), [], [{"code": "ALREADY_ROLLED_BACK", "detail": "run is already rolled back"}]
    inverse: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for operation in reversed(run.get("operations") or []):
        if not isinstance(operation, Mapping) or operation.get("status") != "ok":
            continue
        action = operation.get("action")
        if action == "create_item":
            after = operation.get("after") or {}
            if after.get("content_type") != "DraftIssue":
                warnings.append({"code": "IRREVERSIBLE", "detail": "issue creation is not auto-deleted"})
                continue
            inverse.append(
                {
                    "action": "archive_item",
                    "target_key": operation.get("target_key"),
                    "target_native": operation.get("target_native"),
                    "before": after,
                    "after": None,
                }
            )
        elif action == "update_field":
            inverse.append(
                {
                    "action": "restore_field",
                    "target_key": operation.get("target_key"),
                    "target_native": operation.get("target_native"),
                    "field": operation.get("field"),
                    "before": operation.get("before"),
                    "after": operation.get("after"),
                }
            )
        elif action == "update_body":
            inverse.append(
                {
                    "action": "restore_body",
                    "target_key": operation.get("target_key"),
                    "target_native": operation.get("target_native"),
                    "before": operation.get("before"),
                    "after": operation.get("after"),
                }
            )
        elif action in {"create_project", "create_field", "link_project", "set_project_marker"}:
            warnings.append(
                {
                    "code": "IRREVERSIBLE",
                    "detail": f"{action} is never deleted or renamed by rollback",
                    "target": operation.get("target_key"),
                }
            )
    return dict(run), inverse, warnings


def rollback_sync(
    state: dict[str, Any],
    runner: Runner,
    options: SyncOptions,
    run_id: str | None,
    apply: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    run, inverse, warnings = build_rollback_plan(state, run_id)
    if any(warning.get("code") == "ALREADY_ROLLED_BACK" for warning in warnings):
        report = {
            "schema": REPORT_SCHEMA,
            "generated_at": now_utc(),
            "command": "rollback",
            "dry_run": not apply,
            "run_id": run.get("run_id"),
            "verdict": "PASS",
            "project": run.get("project"),
            "counts": {
                "inverse_operations": 0,
                "archived_items": 0,
                "restored_fields": 0,
                "cleared_fields": 0,
                "restored_bodies": 0,
                "applied": 0,
            },
            "operations": [],
            "errors": [],
            "warnings": warnings,
            "checks": [],
        }
        return report, run
    applied: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    rollback_journal: dict[str, Any] = {"operations": []}
    archived_ok: set[str] = set()
    restored_fields = 0
    cleared_fields = 0
    restored_bodies = 0
    fatal_error: SyncError | None = None
    if apply and inverse:
        actual = read_actual_state(runner, options)
        if actual.project is None:
            raise SyncError("PROJECT_NOT_FOUND", "rollback target project is missing", EXIT_USAGE)
        journal_project = (run.get("project") or {}).get("id")
        if journal_project and journal_project != actual.project.id:
            raise SyncError("ROLLBACK_PROJECT_MISMATCH", "journaled project does not match the current project", EXIT_CONFLICT)
        remaining_index = {item.item_id: item for item in actual.items}
        archive_ids = []
        for operation in inverse:
            if operation["action"] == "archive_item":
                item = remaining_index.get(str(operation.get("target_native") or ""))
                if item and item.content_type == "DraftIssue":
                    archive_ids.append(item.item_id)
                else:
                    warnings.append({"code": "SKIPPED", "detail": "draft item is already absent"})
        for chunk in _chunks(archive_ids, BODY_BATCH):
            document, variables = build_archive_mutation(chunk)
            variables["project"] = actual.project.id
            try:
                response = runner.run(document, variables)
                alias_errors = mutation_alias_errors(response)
                data = response.get("data") if isinstance(response.get("data"), dict) else {}
                for index_value, item_id in enumerate(chunk):
                    alias = f"a{index_value}"
                    if alias in alias_errors or not isinstance(data.get(alias), Mapping):
                        message = alias_errors.get(alias) or alias_errors.get("_top") or "archive response missing"
                        error = alias_sync_error(message, "ARCHIVE_FAILED", item_id)
                        errors.append(error.as_dict())
                        journal_operation(
                            rollback_journal,
                            "archive_item",
                            str(item_id),
                            item_id,
                            None,
                            None,
                            "error",
                            "rollback archive failed",
                            error_code=error.code,
                        )
                        if error.exit_code in {EXIT_AUTH, EXIT_RATE}:
                            fatal_error = error
                            break
                        continue
                    archived_ok.add(item_id)
                    remaining_index.pop(item_id, None)
                    applied.append({"action": "archive_item", "item_id": item_id, "status": "ok"})
            except SyncError as exc:
                errors.append(exc.as_dict())
                if exc.exit_code in {EXIT_AUTH, EXIT_RATE}:
                    fatal_error = exc
                break
            if fatal_error is not None:
                break

        if fatal_error is None:
            field_ops: list[dict[str, Any]] = []
            clear_ops: list[dict[str, Any]] = []
            field_map = actual.field_map()
            for operation in inverse:
                if operation["action"] != "restore_field":
                    continue
                item_id = str(operation.get("target_native") or "")
                if item_id not in remaining_index:
                    warnings.append({"code": "SKIPPED", "detail": "field target is archived or absent"})
                    continue
                field_name = operation.get("field")
                field_def = field_map.get(str(field_name)) if field_name else None
                if not field_def:
                    errors.append({"code": "FIELD_MISSING", "detail": f"cannot restore {field_name}"})
                    continue
                before = operation.get("before")
                if before in (None, ""):
                    clear_ops.append(
                        {"item_id": item_id, "field_id": field_def.id, "target_key": operation.get("target_key")}
                    )
                else:
                    field_ops.append(
                        {
                            "target_key": operation.get("target_key"),
                            "item_id": item_id,
                            "field_name": field_name,
                            "field_id": field_def.id,
                            "kind": "select" if field_def.data_type == "SINGLE_SELECT" else "text",
                            "value": field_def.options.get(str(before), str(before))
                            if field_def.data_type == "SINGLE_SELECT"
                            else str(before),
                            "before": operation.get("after"),
                        }
                    )
            for chunk in _chunks(field_ops, FIELD_BATCH):
                chunk_errors = execute_field_batch(runner, actual.project.id, chunk, rollback_journal)  # type: ignore[union-attr]
                restored_fields += max(0, len(chunk) - len(chunk_errors))
                errors.extend(error.as_dict() for error in chunk_errors)
                fatal_error = _fatal_batch_error(chunk_errors)
                if fatal_error is not None:
                    break

        if fatal_error is None:
            for chunk in _chunks(clear_ops, FIELD_BATCH):
                document, variables = build_clear_mutation(chunk)
                variables["project"] = actual.project.id
                try:
                    response = runner.run(document, variables)
                    alias_errors = mutation_alias_errors(response)
                    data = response.get("data") if isinstance(response.get("data"), dict) else {}
                    for index_value, item in enumerate(chunk):
                        alias = f"c{index_value}"
                        if alias in alias_errors or not isinstance(data.get(alias), Mapping):
                            message = alias_errors.get(alias) or alias_errors.get("_top") or "clear response missing"
                            error = alias_sync_error(message, "CLEAR_FAILED", str(item.get("target_key") or ""))
                            errors.append(error.as_dict())
                            journal_operation(
                                rollback_journal,
                                "clear_field",
                                str(item.get("target_key") or ""),
                                item.get("item_id"),
                                None,
                                None,
                                "error",
                                "rollback clear failed",
                                error_code=error.code,
                            )
                            if error.exit_code in {EXIT_AUTH, EXIT_RATE}:
                                fatal_error = error
                                break
                            continue
                        cleared_fields += 1
                        applied.append({"action": "clear_field", **item, "status": "ok"})
                except SyncError as exc:
                    errors.append(exc.as_dict())
                    if exc.exit_code in {EXIT_AUTH, EXIT_RATE}:
                        fatal_error = exc
                    break
                if fatal_error is not None:
                    break

        if fatal_error is None:
            body_ops: list[dict[str, Any]] = []
            for operation in inverse:
                if operation["action"] != "restore_body":
                    continue
                item = remaining_index.get(str(operation.get("target_native") or ""))
                if not item or not item.content_id:
                    warnings.append({"code": "SKIPPED", "detail": "body target is archived or absent"})
                    continue
                body_ops.append(
                    {
                        "target_key": operation.get("target_key"),
                        "item_id": item.item_id,
                        "content_id": item.content_id,
                        "content_type": item.content_type,
                        "title": item.title,
                        "before": item.body,
                        "after": operation.get("before") or "",
                    }
                )
            for chunk in _chunks(body_ops, BODY_BATCH):
                chunk_errors = execute_body_batch(runner, chunk, rollback_journal)
                restored_bodies += max(0, len(chunk) - len(chunk_errors))
                errors.extend(error.as_dict() for error in chunk_errors)
                fatal_error = _fatal_batch_error(chunk_errors)
                if fatal_error is not None:
                    break

    run["rollback"] = {
        "attempted_at": now_utc(),
        "applied": bool(apply),
        "operations": applied,
        "journal": rollback_journal["operations"],
        "errors": errors,
        "warnings": warnings,
        "inverse_plan": inverse if not apply else [],
        "counts": {
            "archived_items": len(archived_ok),
            "restored_fields": restored_fields,
            "cleared_fields": cleared_fields,
            "restored_bodies": restored_bodies,
        },
    }
    if fatal_error is not None:
        run["status"] = "rollback_partial"
        run["rollback"]["status"] = "partial"
        run["finished_at"] = now_utc()
    elif apply and not errors:
        run["status"] = "rolled_back"
        run["finished_at"] = now_utc()
    if apply:
        state.setdefault("runs", {})[str(run.get("run_id"))] = run
        save_state(options.state_path, state)
    if fatal_error is not None:
        raise fatal_error
    report = {
        "schema": REPORT_SCHEMA,
        "generated_at": now_utc(),
        "command": "rollback",
        "dry_run": not apply,
        "run_id": run.get("run_id"),
        "verdict": "PASS" if not errors else "FAIL",
        "project": run.get("project"),
        "counts": {
            "inverse_operations": len(inverse),
            "archived_items": len(archived_ok),
            "restored_fields": restored_fields,
            "cleared_fields": cleared_fields,
            "restored_bodies": restored_bodies,
            "applied": len(archived_ok) + cleared_fields + restored_fields + restored_bodies,
        },
        "operations": inverse,
        "errors": errors,
        "warnings": warnings,
        "checks": [],
    }
    return report, run


# --------------------------------------------------------------------------- reports


def build_report(
    command: str,
    desired: DesiredState,
    plan: Plan,
    run: Mapping[str, Any],
    errors: Sequence[Mapping[str, Any]],
    dry_run: bool,
    checks: Sequence[Mapping[str, Any]] | None = None,
    state_path: Path | None = None,
) -> dict[str, Any]:
    error_list = [dict(error) for error in errors]
    verdict = "PASS" if not error_list else "FAIL"
    warning_list: list[dict[str, Any]] = []
    for warning in list(plan.warnings) + list(run.get("warnings") or []):
        if warning not in warning_list:
            warning_list.append(dict(warning))
    return {
        "schema": REPORT_SCHEMA,
        "generated_at": now_utc(),
        "command": command,
        "dry_run": dry_run,
        "run_id": run.get("run_id"),
        "verdict": verdict,
        "matrix_version": desired.matrix_version,
        "source_sha256": desired.source_sha256,
        "project": run.get("project") or (plan.project.to_dict() if plan.project else None),
        "counts": dict(plan.counts),
        "actions": dict(plan.actions()),
        "checks": [dict(check) for check in checks or []],
        "operations": [operation.to_dict() for operation in plan.operations],
        "errors": error_list,
        "warnings": warning_list,
        "state_path": str(state_path.relative_to(SCRIPT_DIR)) if state_path and SCRIPT_DIR in state_path.parents else None,
    }


def build_failure_report(
    command: str,
    desired: DesiredState | None,
    options: SyncOptions,
    run: Mapping[str, Any],
    errors: Sequence[Mapping[str, Any]],
    error: SyncError,
) -> dict[str, Any]:
    return {
        "schema": REPORT_SCHEMA,
        "generated_at": now_utc(),
        "command": command,
        "dry_run": False,
        "run_id": run.get("run_id"),
        "verdict": "FAIL",
        "matrix_version": desired.matrix_version if desired else None,
        "project": run.get("project"),
        "counts": dict(run.get("counts") or {}),
        "actions": {},
        "checks": [],
        "operations": [],
        "errors": [dict(item) for item in errors],
        "warnings": [],
        "error": error.as_dict(),
    }


def report_markdown(report: Mapping[str, Any]) -> str:
    lines = [
        "# AEP Resource Governor V2 — GitHub sync report",
        "",
        f"- Generated: `{report.get('generated_at')}`",
        f"- Command: `{report.get('command')}`",
        f"- Dry run: `{report.get('dry_run')}`",
        f"- Run ID: `{report.get('run_id')}`",
        f"- Verdict: **{report.get('verdict')}**",
        f"- Matrix version: `{report.get('matrix_version')}`",
    ]
    project = report.get("project") or {}
    if project:
        lines.append(
            f"- Project: `{project.get('title')}` number `{project.get('number')}` owner `{project.get('owner')}`"
        )
    counts = report.get("counts") or {}
    if counts:
        lines.extend(
            [
                "",
                "## Counts",
                "",
                f"- Canonical nodes: `{counts.get('canonical_total')}`",
                f"- Desired: `{counts.get('desired')}`",
                f"- Included: `{counts.get('included')}`",
                f"- Excluded: `{counts.get('excluded')}`",
                f"- Excluded by type: `{json.dumps(counts.get('excluded_node_types', {}), sort_keys=True)}`",
                f"- Actual managed: `{counts.get('actual_managed', 'n/a')}`",
            ]
        )
    checks = report.get("checks") or []
    if checks:
        lines.extend(["", "## Checks", "", "| Check | Status | Detail |", "| --- | --- | --- |"])
        for check in checks:
            detail = str(check.get("detail") or "").replace("|", "\\|")
            lines.append(f"| `{check.get('id')}` | {check.get('status')} | {detail} |")
    operations = report.get("operations") or []
    if operations:
        lines.extend(["", "## Operations", "", "| Action | Target | Reason |", "| --- | --- | --- |"])
        for operation in operations[:200]:
            lines.append(
                f"| `{operation.get('action')}` | `{operation.get('target_key')}` | {operation.get('reason')} |"
            )
        if len(operations) > 200:
            lines.append(f"| … | {len(operations) - 200} more | |")
    errors = report.get("errors") or []
    if errors:
        lines.extend(["", "## Errors", ""])
        for error in errors[:50]:
            lines.append(f"- `{error.get('code')}`: {error.get('detail') or error.get('message')}")
    warnings = report.get("warnings") or []
    if warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in warnings[:50]:
            lines.append(f"- `{warning.get('code')}`: {warning.get('detail')}")
    lines.append("")
    return "\n".join(lines)


def write_reports(report: Mapping[str, Any], json_path: Path | None, md_path: Path | None) -> None:
    try:
        if json_path is not None:
            write_json_atomic(json_path, report)
        if md_path is not None:
            write_text_atomic(md_path, report_markdown(report))
    except OSError as exc:
        raise SyncError("REPORT_NOT_WRITABLE", sanitize_message(exc), EXIT_STATE) from exc


# --------------------------------------------------------------------------- CLI


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--beads", default=str(DEFAULT_BEADS), help="canonical beads.json path")
    parser.add_argument("--payload", default=str(DEFAULT_PAYLOAD), help="offline github-items.json path")
    parser.add_argument("--owner", default=os.environ.get("AEP_RG_PROJECT_OWNER", DEFAULT_OWNER))
    parser.add_argument("--title", default=os.environ.get("AEP_RG_PROJECT_TITLE", DEFAULT_TITLE))
    parser.add_argument("--repo", default=os.environ.get("AEP_RG_REPO", DEFAULT_REPO))
    parser.add_argument("--project", type=int, default=None, help="explicit project number")
    parser.add_argument("--include-artifacts", action="store_true", help="include the 16 artifact nodes")
    parser.add_argument(
        "--exclude-node-types",
        action="append",
        default=[],
        metavar="TYPE[,TYPE]",
        help="exclude node types (repeatable or comma-separated); fallback: killed_candidate",
    )
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--max-pages", type=int, default=100)
    parser.add_argument("--max-items", type=int, default=10000)
    parser.add_argument("--item-ceiling", type=int, default=None, help="fail if included items exceed this count")
    parser.add_argument("--force-body", action="store_true", help="overwrite a drifted machine block")
    parser.add_argument(
        "--adopt-existing",
        action="store_true",
        help="explicitly adopt an exact-title project that lacks the sync README marker",
    )
    parser.add_argument("--no-link-repo", action="store_true", help="do not link the repository")
    parser.add_argument("--actual", default=None, help="offline actual-state JSON for read-only plan/verify")
    parser.add_argument("--offline", action="store_true", help="require --actual and make no network calls")
    parser.add_argument("--report", default=None, help="write JSON report to this path")
    parser.add_argument("--markdown", default=None, help="write Markdown report to this path")
    parser.add_argument("--json", action="store_true", help="print the report JSON to stdout")
    parser.add_argument("--quiet", action="store_true")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sync_github.py",
        description="Dry-run-first GitHub Projects V2 synchronizer for the AEP bead graph.",
    )
    parser.add_argument("--version", action="version", version="aep-rg-v2 sync 1.0.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("plan", help="read-only plan")
    _add_common(plan_parser)
    plan_parser.add_argument("--state", default=None, help="ignored for plan; accepted for symmetry")

    apply_parser = subparsers.add_parser("apply", help="apply or dry-run apply")
    _add_common(apply_parser)
    apply_parser.add_argument("--apply", action="store_true", help="execute mutations")
    apply_parser.add_argument("--create-project", action="store_true", help="create the project if missing")
    apply_parser.add_argument("--continue-on-error", action="store_true")
    apply_parser.add_argument("--state", default=str(DEFAULT_STATE))
    apply_parser.add_argument("--force-unlock", action="store_true")
    apply_parser.add_argument("--resume", default=None, help="reuse a run id when resuming a partial apply")

    verify_parser = subparsers.add_parser("verify", help="read-only verification")
    _add_common(verify_parser)
    verify_parser.add_argument("--state", default=str(DEFAULT_STATE))

    rollback_parser = subparsers.add_parser("rollback", help="journal-driven rollback")
    rollback_parser.add_argument("--run", default=None, help="run id; defaults to the latest apply")
    rollback_parser.add_argument("--apply", action="store_true", help="execute the inverse plan")
    rollback_parser.add_argument("--state", default=str(DEFAULT_STATE))
    rollback_parser.add_argument("--owner", default=os.environ.get("AEP_RG_PROJECT_OWNER", DEFAULT_OWNER))
    rollback_parser.add_argument("--title", default=os.environ.get("AEP_RG_PROJECT_TITLE", DEFAULT_TITLE))
    rollback_parser.add_argument("--repo", default=os.environ.get("AEP_RG_REPO", DEFAULT_REPO))
    rollback_parser.add_argument("--project", type=int, default=None)
    rollback_parser.add_argument("--page-size", type=int, default=100)
    rollback_parser.add_argument("--max-pages", type=int, default=100)
    rollback_parser.add_argument("--max-items", type=int, default=10000)
    rollback_parser.add_argument("--report", default=None)
    rollback_parser.add_argument("--markdown", default=None)
    rollback_parser.add_argument("--json", action="store_true")
    rollback_parser.add_argument("--quiet", action="store_true")
    return parser


def options_from_args(args: argparse.Namespace) -> SyncOptions:
    return SyncOptions(
        owner=args.owner,
        title=args.title,
        repo=args.repo,
        project_number=args.project,
        page_size=args.page_size,
        max_pages=args.max_pages,
        max_items=args.max_items,
        item_ceiling=getattr(args, "item_ceiling", None),
        force_body=getattr(args, "force_body", False),
        link_repo=not getattr(args, "no_link_repo", False),
        create_project=getattr(args, "create_project", False),
        adopt_existing=getattr(args, "adopt_existing", False),
        continue_on_error=getattr(args, "continue_on_error", False),
        state_path=Path(getattr(args, "state", None) or DEFAULT_STATE),
        run_id=getattr(args, "resume", None) or None,
    )


def load_actual_for_args(args: argparse.Namespace, runner: Runner | None = None) -> ActualState:
    if getattr(args, "actual", None):
        try:
            return ActualState.from_dict(read_json(Path(args.actual)))
        except (OSError, ValueError) as exc:
            raise SyncError("ACTUAL_NOT_READABLE", sanitize_message(exc), EXIT_USAGE) from exc
    if getattr(args, "offline", False):
        raise SyncError("OFFLINE_REQUIRES_ACTUAL", "--offline requires --actual", EXIT_USAGE)
    if runner is None:
        runner = GhGraphQLRunner()
    return read_actual_state(runner, options_from_args(args))


def _load_desired(args: argparse.Namespace) -> DesiredState:
    exclude = split_node_types(args.exclude_node_types)
    return build_desired_state(
        beads_path=Path(args.beads),
        payload_path=Path(args.payload),
        include_artifacts=bool(args.include_artifacts),
        exclude_node_types=exclude,
    )


def _report_paths(args: argparse.Namespace, command: str) -> tuple[Path | None, Path | None]:
    json_path = Path(args.report) if getattr(args, "report", None) else None
    md_path = Path(args.markdown) if getattr(args, "markdown", None) else None
    if command in {"apply", "verify"}:
        if json_path is None:
            json_path = DEFAULT_REPORT_JSON
        if md_path is None:
            md_path = DEFAULT_REPORT_MD
    return json_path, md_path


def _print_plan(plan: Plan, desired: DesiredState, quiet: bool) -> None:
    if quiet:
        return
    print(f"desired={desired.counts.get('desired')} included={desired.counts.get('included')} excluded={desired.counts.get('excluded')}")
    print(
        f"canonical={desired.counts.get('canonical_total')} "
        f"excluded_by_type={json.dumps(desired.counts.get('excluded_node_types', {}), sort_keys=True)}"
    )
    print(f"operations={len(plan.operations)} errors={len(plan.errors)} warnings={len(plan.warnings)}")
    if plan.counts.get("archived_skipped"):
        print(f"archived_skipped={plan.counts['archived_skipped']} (restore-before-sync)")
    for action, count in sorted(plan.actions().items()):
        print(f"  {action}: {count}")
    if plan.errors:
        print("errors:")
        for error in plan.errors[:20]:
            print(f"  [{error.get('code')}] {error.get('detail')}")


def cmd_plan(args: argparse.Namespace) -> int:
    desired = _load_desired(args)
    options = options_from_args(args)
    actual = load_actual_for_args(args)
    plan = build_plan(desired, actual, options)
    run = {
        "run_id": uuid.uuid4().hex,
        "mode": "plan",
        "started_at": now_utc(),
        "project": actual.project.to_dict() if actual.project else None,
        "counts": plan.counts,
    }
    report = build_report("plan", desired, plan, run, plan.errors, dry_run=True)
    json_path, md_path = _report_paths(args, "plan")
    if json_path or md_path:
        write_reports(report, json_path, md_path)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        _print_plan(plan, desired, args.quiet)
    return EXIT_OK if plan.ok else EXIT_CONFLICT


def cmd_apply(args: argparse.Namespace) -> int:
    if args.create_project and args.project is not None:
        raise SyncError(
            "PROJECT_FLAG_CONFLICT",
            "--create-project cannot be combined with --project",
            EXIT_USAGE,
        )
    desired = _load_desired(args)
    options = options_from_args(args)
    json_path, md_path = _report_paths(args, "apply")
    if not args.apply and not args.report and not args.markdown:
        json_path, md_path = None, None

    if not args.apply:
        actual = load_actual_for_args(args)
        plan = build_plan(desired, actual, options)
        run = {
            "run_id": uuid.uuid4().hex,
            "mode": "apply-dry-run",
            "started_at": now_utc(),
            "project": actual.project.to_dict() if actual.project else None,
            "counts": plan.counts,
        }
        report = build_report("apply", desired, plan, run, plan.errors, dry_run=True)
        if json_path or md_path:
            write_reports(report, json_path, md_path)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
        else:
            print("DRY RUN: no mutation was sent. Pass --apply to execute.")
            _print_plan(plan, desired, args.quiet)
        return EXIT_OK if plan.ok else EXIT_CONFLICT

    if args.actual or args.offline:
        raise SyncError("OFFLINE_APPLY_UNSUPPORTED", "--actual/--offline cannot be used with apply --apply", EXIT_USAGE)

    runner = GhGraphQLRunner()
    state = load_state(options.state_path)
    with state_lock(options.state_path, force=args.force_unlock):
        try:
            report, state, run = apply_sync(desired, runner, options, state)
            write_reports(report, json_path, md_path)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
            elif not args.quiet:
                print(
                    f"apply {report.get('verdict')}: {len(run.get('operations') or [])} journaled operations, "
                    f"{len(report.get('errors') or [])} errors"
                )
            return EXIT_OK if report.get("verdict") == "PASS" else EXIT_PARTIAL
        except AppliedReportError as exc:
            write_reports(exc.report, json_path, md_path)
            if args.json:
                print(json.dumps(exc.report, ensure_ascii=False, sort_keys=True, indent=2))
            else:
                print(f"ERROR [{exc.error.code}]: {exc.error.message}", file=sys.stderr)
            return exc.error.exit_code
    return EXIT_OK


def cmd_verify(args: argparse.Namespace) -> int:
    desired = _load_desired(args)
    options = options_from_args(args)
    actual = load_actual_for_args(args)
    report, checks, plan = verify_sync(desired, actual, options)
    json_path, md_path = _report_paths(args, "verify")
    if json_path or md_path:
        write_reports(report, json_path, md_path)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    elif not args.quiet:
        print(f"verify {report.get('verdict')}")
        for check in checks:
            print(f"  [{check['status']}] {check['id']}: {check['detail']}")
    return EXIT_OK if report.get("verdict") == "PASS" else EXIT_PARTIAL


def cmd_rollback(args: argparse.Namespace) -> int:
    options = options_from_args(args)
    state = load_state(options.state_path)
    if not args.apply:
        run, inverse, warnings = build_rollback_plan(state, args.run)
        report = {
            "schema": REPORT_SCHEMA,
            "generated_at": now_utc(),
            "command": "rollback",
            "dry_run": True,
            "run_id": run.get("run_id"),
            "verdict": "PASS",
            "project": run.get("project"),
            "counts": {"inverse_operations": len(inverse)},
            "operations": inverse,
            "errors": [],
            "warnings": warnings,
            "checks": [],
        }
        json_path, md_path = _report_paths(args, "rollback")
        if json_path or md_path:
            write_reports(report, json_path, md_path)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
        elif not args.quiet:
            print(f"DRY RUN: {len(inverse)} inverse operation(s); pass --apply to execute")
        return EXIT_OK

    runner = GhGraphQLRunner()
    with state_lock(options.state_path):
        report, run = rollback_sync(state, runner, options, args.run, apply=True)
        json_path, md_path = _report_paths(args, "rollback")
        if json_path or md_path:
            write_reports(report, json_path, md_path)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
        elif not args.quiet:
            print(f"rollback {report.get('verdict')}")
        return EXIT_OK if report.get("verdict") == "PASS" else EXIT_PARTIAL


def main(argv: Sequence[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            return cmd_plan(args)
        if args.command == "apply":
            return cmd_apply(args)
        if args.command == "verify":
            return cmd_verify(args)
        if args.command == "rollback":
            return cmd_rollback(args)
        parser.error("unknown command")
        return EXIT_USAGE
    except SyncError as exc:
        print(f"ERROR [{exc.code}]: {exc.message}", file=sys.stderr)
        return exc.exit_code
    except BrokenPipeError:
        return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
