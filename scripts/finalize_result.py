#!/usr/bin/env python3
"""Fill standard result fields from actual model and verification/export reports."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from common import (
    collect_output_contract, dump_json, expected_json_type, issue, json_sha256,
    load_json, matches_json_type, sha256_file, utc_now,
)


def resolved(path: str | Path) -> str:
    return str(Path(path).resolve())


def audit_current_chain(args: argparse.Namespace, model: dict[str, Any], model_check: dict[str, Any], verification: dict[str, Any], export: dict[str, Any]) -> list[dict[str, Any]]:
    """Small fail-closed audit; does not replace scientific or visual review."""
    errors: list[dict[str, Any]] = []
    model_path, index_path, svg_path = resolved(args.model), resolved(args.source_index), resolved(args.editable_svg)
    verification_path = resolved(args.verification)
    model_hash, index_hash, svg_hash = sha256_file(Path(model_path)), sha256_file(Path(index_path)), sha256_file(Path(svg_path))
    canonical_hash = json_sha256(model)
    if model_check.get("model") != model_path or model_check.get("input_model_file_sha256") != model_hash or model_check.get("canonical_model_sha256") != canonical_hash:
        errors.append(issue("model_check_binding_mismatch", "Model check is not bound to the current model"))
    if model_check.get("source_index") != index_path or model_check.get("source_index_file_sha256") != index_hash:
        errors.append(issue("model_check_source_index_mismatch", "Model check is not bound to the current source index"))
    if verification.get("model") != model_path or verification.get("input_model_file_sha256") != model_hash or verification.get("canonical_model_sha256") != canonical_hash:
        errors.append(issue("verification_model_binding_mismatch", "SVG verification is not bound to the current model"))
    if verification.get("svg") != svg_path or verification.get("input_svg_file_sha256") != svg_hash:
        errors.append(issue("verification_svg_binding_mismatch", "SVG verification is not bound to current SVG bytes"))
    if verification.get("source_index") != index_path or verification.get("source_index_file_sha256") != index_hash:
        errors.append(issue("verification_source_index_mismatch", "SVG verification is not bound to the current source index"))
    if export.get("input_svg") != svg_path or export.get("current_svg_sha256") != svg_hash:
        errors.append(issue("export_svg_binding_mismatch", "Export report is not bound to current SVG bytes"))
    if export.get("model") != model_path or export.get("input_model_file_sha256") != model_hash or export.get("canonical_model_sha256") != canonical_hash:
        errors.append(issue("export_model_binding_mismatch", "Export report is not bound to the current model"))
    if export.get("source_index") != index_path or export.get("source_index_file_sha256") != index_hash:
        errors.append(issue("export_source_index_mismatch", "Export report is not bound to the current source index"))
    if export.get("verification") != verification_path or export.get("verification_file_sha256") != sha256_file(Path(verification_path)):
        errors.append(issue("export_verification_binding_mismatch", "Export report is not bound to the current verification report"))
    for row in export.get("artifacts", []):
        path = Path(row.get("path", ""))
        if not path.is_file():
            errors.append(issue("export_artifact_missing", str(path)))
            continue
        if row.get("sha256") != sha256_file(path) or row.get("source_svg_sha256") != svg_hash:
            errors.append(issue("export_artifact_binding_mismatch", f"Artifact changed or belongs to another SVG: {path}"))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--source-index", required=True)
    parser.add_argument("--model-check", required=True)
    parser.add_argument("--verification", required=True)
    parser.add_argument("--export-report", required=True)
    parser.add_argument("--editable-svg", required=True)
    parser.add_argument("--edit-report")
    parser.add_argument("--visual-review", help="Validation produced by review_figure.py from actual Agent observations")
    parser.add_argument("--require-visual-review", action="store_true", help="For formal delivery, keep result partial unless current PDF/PNG observations validate")
    parser.add_argument("--values", help="Reviewed JSON object binding original output-contract fields to actual values; unknown names and type mismatches are rejected")
    args = parser.parse_args()
    original_specs = collect_output_contract(load_json(args.case).get("output_contract"))
    original_fields = list(original_specs)
    supplied = load_json(args.values) if args.values else {}
    if not isinstance(supplied, dict):
        parser.exit(2, "error: --values must contain a JSON object\n")
    unknown_supplied = sorted(set(supplied) - set(original_fields))
    if unknown_supplied:
        parser.exit(2, "error: --values contains fields outside the original output_contract: " + ", ".join(unknown_supplied) + "\n")
    for field, value in supplied.items():
        expected = expected_json_type(original_specs[field])
        if not matches_json_type(value, expected):
            parser.exit(2, f"error: supplied {field!r} does not match declared JSON type {expected!r}\n")
    case = load_json(args.case)
    if "case_id" in supplied and supplied["case_id"] != case.get("case_id", case.get("id")):
        parser.exit(2, "error: a supplied value may not change the original case_id\n")
    result_path = Path(args.result).resolve()
    result = load_json(args.result)
    model = load_json(args.model)
    index = load_json(args.source_index)
    model_check = load_json(args.model_check)
    verification = load_json(args.verification)
    export = load_json(args.export_report)
    if result.get("case_id") != model.get("case_id") or result.get("case_id") != case.get("case_id", case.get("id")):
        raise ValueError("Case, scaffold, and model case_id values differ")
    result.setdefault("null_reasons", {})
    result["sources"] = [
        {
            "path": row.get("path"), "input_path": row.get("input_path"),
            "sha256": row.get("sha256"), "status": row.get("status"),
            "extractor": row.get("extractor"), "error": row.get("error"),
        }
        for row in index.get("files", [])
    ]
    model_versions = {row.get("path"): row.get("version") for row in model.get("sources", [])}
    for source in result["sources"]:
        source["version"] = model_versions.get(source["path"])
    result["uncertainty"] = list(model.get("uncertainty", [])) + [
        {"kind": "export", "message": row.get("message"), "code": row.get("code")}
        for row in export.get("warnings", [])
    ]
    changed: list[str] = []
    type_errors: list[str] = []
    def put(field: str, value: Any) -> None:
        if field not in result:
            return
        expected = expected_json_type(original_specs.get(field))
        if not matches_json_type(value, expected):
            result[field] = None
            result["null_reasons"][field] = f"Deterministic mapping does not match declared JSON type {expected!r}; provide a reviewed --values binding or retain partial"
            type_errors.append(field)
            return
        result[field] = value
        result["null_reasons"].pop(field, None)
        if field not in changed:
            changed.append(field)
    svg_path = resolved(args.editable_svg)
    model_path = resolved(args.model)
    export_path = resolved(args.export_report)
    put("editable_source", {
        "svg": svg_path, "model": model_path, "format": "SVG + experimental-apparatus-route/v1 JSON",
        "layers": ["regions", "groups", "relations", "entities", "datasets", "charts", "legend"],
        "text_editable": True, "whole_figure_raster": False,
    })
    put("exported_artifacts", export.get("artifacts", []))
    put("export_artifact", export.get("artifacts", []))
    png = next((row.get("path") for row in export.get("artifacts", []) if row.get("format") == "png" and row.get("exists")), None)
    put("rendered_preview", png)
    if "rendered_preview" in result and png is None:
        result["null_reasons"]["rendered_preview"] = "No actual PNG was produced; see export_report.json"
    content_map = {
        "model": model_path,
        "counts": {"entities": len(model.get("entities", [])), "relations": len(model.get("relations", [])), "groups": len(model.get("groups", [])), "regions": len(model.get("regions", [])), "datasets": len(model.get("datasets", [])), "charts": len(model.get("charts", []))},
        "entities": [{"id": row.get("id"), "label": row.get("label"), "kind": row.get("kind"), "step": row.get("step"), "ports": row.get("ports", []), "evidence": row.get("evidence")} for row in model.get("entities", [])],
        "relations": [{"id": row.get("id"), "source": row.get("source"), "target": row.get("target"), "type": row.get("type"), "direction": row.get("direction"), "source_port": row.get("source_port"), "target_port": row.get("target_port"), "medium": row.get("medium"), "route": row.get("route"), "evidence": row.get("evidence")} for row in model.get("relations", [])],
        "regions": model.get("regions", []), "localizations": model.get("localizations", []),
        "groups": model.get("groups", []), "datasets": model.get("datasets", []),
        "charts": model.get("charts", []), "evidence_required": True,
    }
    put("entity_relation_table", content_map)
    put("content_map", content_map)
    binding_errors = audit_current_chain(args, model, model_check, verification, export)
    report_map: dict[str, Any] = {
        "model_check": resolved(args.model_check), "svg_verification": resolved(args.verification),
        "export_report": export_path, "model_check_ok": model_check.get("ok") is True,
        "svg_verification_ok": verification.get("ok") is True, "export_ok": export.get("ok") is True,
        "current_file_binding_ok": not binding_errors, "current_file_binding_errors": binding_errors,
    }
    if args.edit_report:
        edit = load_json(args.edit_report)
        report_map["edit_report"] = resolved(args.edit_report)
        report_map["edit_ok"] = edit.get("ok") is True
    visual_findings: list[dict[str, Any]] = []
    if args.require_visual_review:
        report_map["visual_review_required"] = True
        report_map["visual_review_ok"] = False
        if not args.visual_review:
            visual_findings.append(issue("visual_review_required", "Formal complete status requires validated observations of the current requested PDF/PNG artifacts"))
    if args.visual_review:
        visual = load_json(args.visual_review)
        visual_ok = (
            visual.get("schema_version") == "experimental-apparatus-visual-review-validation/v1"
            and visual.get("ok") is True
            and visual.get("current_svg_sha256") == sha256_file(Path(svg_path))
            and all(not row.get("issues") for row in visual.get("validated_artifacts", []))
        )
        report_map["visual_review"] = resolved(args.visual_review)
        report_map["visual_review_ok"] = visual_ok
        for row in visual.get("issues", []):
            visual_findings.append(issue("visual_validation_issue", row.get("message", str(row)), detail=row))
        for row in visual.get("validated_artifacts", []):
            for finding in row.get("issues", []):
                visual_findings.append(issue("visual_observation_issue", finding, artifact=row.get("path")))
    put("verification_report", report_map)
    put("compliance_checks", report_map)
    exceptions = list(result["uncertainty"]) + list(model_check.get("warnings", [])) + list(verification.get("warnings", [])) + binding_errors + visual_findings + list(model_check.get("completion_blockers", [])) + list(verification.get("completion_blockers", []))
    put("exceptions", exceptions)
    for field, value in supplied.items():
        result[field] = value
        result["null_reasons"].pop(field, None)
        if field not in changed:
            changed.append(field)
    for field in original_fields:
        if field not in changed and result.get(field) is None and field not in {"sources", "uncertainty", "change_records"}:
            result["null_reasons"].setdefault(field, "No deterministic semantic mapping; Agent must populate this original contract field from actual artifacts or explicitly retain the limitation")
    scientific_and_export_ok = (
        all(report_map[key] for key in ("model_check_ok", "svg_verification_ok", "export_ok", "current_file_binding_ok"))
        and report_map.get("edit_ok", True) and report_map.get("visual_review_ok", True)
        and not model_check.get("completion_blockers") and not verification.get("completion_blockers")
    )
    unresolved = [field for field in original_fields if result.get(field) is None and field not in {"uncertainty", "change_records"}]
    result["unresolved_output_contract_fields"] = sorted(set(unresolved + type_errors))
    if result["unresolved_output_contract_fields"]:
        result["status"] = "partial"
    else:
        result["status"] = "complete" if scientific_and_export_ok and png else "partial"
    if "case_id" in supplied and supplied["case_id"] != result.get("case_id"):
        parser.exit(2, "error: a supplied value may not change case_id\n")
    if "status" in supplied and supplied["status"] != result["status"]:
        parser.exit(2, "error: a supplied status contradicts actual reports and unresolved fields\n")
    records = result.setdefault("change_records", [])
    records.append({
        "timestamp_utc": utc_now(), "operation": "finalize_result_from_actual_reports",
        "inputs": [model_path, resolved(args.source_index), resolved(args.model_check), resolved(args.verification), export_path],
        "outputs": [str(result_path)], "status": "success",
        "details": f"Populated fields: {', '.join(changed)}; final status {result['status']}",
    })
    result["null_reasons"].pop("change_records", None)
    result["null_reasons"].pop("sources", None)
    result["null_reasons"].pop("uncertainty", None)
    result["null_reasons"].pop("status", None)
    dump_json(result_path, result)
    print({"result": str(result_path), "status": result["status"], "unresolved_original_fields": unresolved})
    return 0 if result["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
