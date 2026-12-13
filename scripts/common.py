#!/usr/bin/env python3
"""Shared standard-library helpers for apparatus and technical-route figures."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "experimental-apparatus-route/v1"
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
RELATION_TYPES = {
    "activates", "inhibits", "binds", "modifies", "transports",
    "precedes", "indirect", "associated", "controls",
}
DIRECTIONS = {"forward", "reverse", "bidirectional", "undirected", "unknown"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def json_sha256(value: Any) -> str:
    """Stable digest of semantic JSON, independent of formatting and key order."""
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def dump_json(path: str | Path, data: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def norm_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def issue(code: str, message: str, path: str | None = None, **extra: Any) -> dict[str, Any]:
    row: dict[str, Any] = {"code": code, "message": message}
    if path:
        row["path"] = path
    row.update(extra)
    return row


def valid_id(value: Any) -> bool:
    return isinstance(value, str) and bool(ID_RE.fullmatch(value))


def evidence_attr(evidence: list[dict[str, Any]]) -> str:
    return json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def collect_output_contract(contract: Any) -> dict[str, Any]:
    """Return original field specifications without inventing schema keywords as fields.

    Supported inputs are a direct field map, JSON-Schema-style ``properties``, a
    ``fields`` object config, or a list of names/``{"name": ...}`` records.
    Unknown specifications remain available to the caller; only names and JSON
    types receive deterministic handling here.
    """
    if isinstance(contract, dict):
        if isinstance(contract.get("properties"), dict):
            return dict(contract["properties"])
        if isinstance(contract.get("fields"), dict):
            return dict(contract["fields"])
        return dict(contract)
    if isinstance(contract, list):
        fields: dict[str, Any] = {}
        for item in contract:
            if isinstance(item, str):
                fields[item] = {}
            elif isinstance(item, dict) and isinstance(item.get("name"), str):
                fields[item["name"]] = item
        return fields
    if isinstance(contract, str):
        return {contract: {}}
    return {}


def collect_output_fields(contract: Any) -> list[str]:
    return list(dict.fromkeys(field for field in collect_output_contract(contract) if field))


def expected_json_type(spec: Any) -> str | list[str] | None:
    if isinstance(spec, dict) and isinstance(spec.get("type"), (str, list)):
        return spec["type"]
    return None


def matches_json_type(value: Any, expected: str | list[str] | None) -> bool:
    """Check a declared top-level JSON type; nested schemas require Agent review."""
    if expected is None:
        return True
    if isinstance(expected, list):
        return bool(expected) and all(isinstance(item, str) for item in expected) and any(matches_json_type(value, item) for item in expected)
    checks = {
        "string": lambda: isinstance(value, str),
        "object": lambda: isinstance(value, dict),
        "array": lambda: isinstance(value, list),
        "number": lambda: isinstance(value, (int, float)) and not isinstance(value, bool),
        "integer": lambda: isinstance(value, int) and not isinstance(value, bool),
        "boolean": lambda: isinstance(value, bool),
        "null": lambda: value is None,
    }
    return checks[expected]() if expected in checks else False


def default_fields() -> list[str]:
    return [
        "case_id", "status", "editable_source", "export_artifact", "content_map",
        "compliance_checks", "exceptions", "exported_artifacts", "rendered_preview",
        "entity_relation_table", "verification_report", "sources", "uncertainty",
        "change_records", "null_reasons",
    ]
