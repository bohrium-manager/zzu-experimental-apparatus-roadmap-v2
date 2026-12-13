#!/usr/bin/env python3
"""Regression checks on the disclosed synthetic apparatus interface example."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLE = ROOT / "examples" / "minimal"
SVG_NS = "http://www.w3.org/2000/svg"


class SkillRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="experimental-apparatus-self-test-")
        self.work = Path(self.temp.name)
        self.env = dict(os.environ)
        self.env["PYTHONPATH"] = str(SCRIPTS)
        self.index = self.work / "source_index.json"
        self.run_script("source_index.py", "--input", str(EXAMPLE / "sources.txt"), "--out", str(self.index))

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_script(self, name: str, *args: str, expect: int = 0) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True, env=self.env, timeout=120, check=False)
        if proc.returncode != expect:
            self.fail(f"{name} returned {proc.returncode}, expected {expect}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
        return proc

    def write_model(self, model: dict, name: str = "model.json") -> Path:
        path = self.work / name
        path.write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def model(self) -> dict:
        return json.loads((EXAMPLE / "model.json").read_text(encoding="utf-8"))

    def render(self, model_path: Path) -> tuple[Path, Path]:
        svg, verification = self.work / "figure.svg", self.work / "verification.json"
        self.run_script("make_schematic.py", str(model_path), "--source-index", str(self.index), "--out", str(svg), "--report", str(self.work / "layout.json"))
        self.run_script("verify_svg.py", str(model_path), "--svg", str(svg), "--source-index", str(self.index), "--out", str(verification))
        return svg, verification

    def test_apparatus_ports_steps_and_media_pass(self) -> None:
        model_path = self.write_model(self.model())
        check = self.work / "model_check.json"
        self.run_script("model_check.py", str(model_path), "--index", str(self.index), "--out", str(check))
        counts = json.loads(check.read_text(encoding="utf-8"))["counts"]
        svg, verification = self.render(model_path)
        report = json.loads(verification.read_text(encoding="utf-8"))
        self.assertTrue(report["ok"])
        self.assertEqual((counts["ports"], counts["numbered_steps"]), (10, 5))
        checks = {row["check"]: row for row in report["checks"]}
        self.assertTrue(checks["apparatus_ports_alignment"]["ok"])
        self.assertTrue(checks["step_number_visibility"]["ok"])
        # Adjacent horizontal interfaces keep relation text below the boxes and
        # facing port names inside their respective nodes.
        root = ET.parse(svg).getroot()
        relation = root.find(f".//{{{SVG_NS}}}g[@data-relation-id='F3']")
        edge_label = relation.find(f"{{{SVG_NS}}}text[@data-role='edge-label']")
        bottoms = []
        for node_id in ("R1", "W1"):
            node = root.find(f".//{{{SVG_NS}}}g[@data-node-id='{node_id}']")
            box = node.find(f"{{{SVG_NS}}}rect[@data-role='node-box']")
            bottoms.append(float(box.get("y")) + float(box.get("height")))
        self.assertGreater(float(edge_label.get("y")), max(bottoms))
        self.assertEqual(root.find(f".//{{{SVG_NS}}}g[@data-node-id='R1']/{{{SVG_NS}}}text[@data-port-id='out']").get("text-anchor"), "end")
        self.assertEqual(root.find(f".//{{{SVG_NS}}}g[@data-node-id='W1']/{{{SVG_NS}}}text[@data-port-id='in']").get("text-anchor"), "start")
        self.assertEqual(root.find(f".//{{{SVG_NS}}}g[@data-node-id='FT1']/{{{SVG_NS}}}text[@data-port-id='return']").get("text-anchor"), "end")
        self.assertEqual(root.find(f".//{{{SVG_NS}}}g[@data-node-id='FT1']/{{{SVG_NS}}}text[@data-port-id='out']").get("text-anchor"), "start")

    def test_changed_quote_and_source_hash_are_rejected(self) -> None:
        model = self.model()
        model["relations"][0]["evidence"][0]["quote"] = "invented unsupported connection"
        proc = self.run_script("model_check.py", self.write_model(model), "--index", str(self.index), expect=1)
        self.assertIn("evidence_quote_not_found", proc.stdout)
        model = self.model()
        model["sources"][0]["sha256"] = "0" * 64
        proc = self.run_script("model_check.py", self.write_model(model), "--index", str(self.index), expect=1)
        self.assertIn("source_hash_mismatch", proc.stdout)

    def test_duplicate_steps_and_missing_ports_are_rejected(self) -> None:
        model = self.model()
        model["entities"][1]["step"] = model["entities"][0]["step"]
        proc = self.run_script("model_check.py", self.write_model(model), "--index", str(self.index), expect=1)
        self.assertIn("step_number_duplicate", proc.stdout)
        model = self.model()
        del model["relations"][0]["target_port"]
        proc = self.run_script("model_check.py", self.write_model(model), "--index", str(self.index), expect=1)
        self.assertIn("connection_ports_required", proc.stdout)

    def test_port_marker_and_connection_endpoint_tampering_are_rejected(self) -> None:
        model_path = self.write_model(self.model())
        svg, _ = self.render(model_path)
        tree = ET.parse(svg)
        root = tree.getroot()
        node = root.find(f".//{{{SVG_NS}}}g[@data-node-id='FT1']")
        marker = node.find(f"{{{SVG_NS}}}circle[@data-port-id='out']")
        original_cy = marker.get("cy")
        marker.set("cy", str(float(original_cy) + 3))
        tree.write(svg, encoding="utf-8", xml_declaration=True)
        proc = self.run_script("verify_svg.py", str(model_path), "--svg", str(svg), "--out", str(self.work / "tampered-port.json"), expect=1)
        self.assertIn("port_alignment_failed", proc.stdout)
        marker.set("cy", original_cy)
        edge = root.find(f".//{{{SVG_NS}}}g[@data-relation-id='F1']")
        line = edge.find(f"{{{SVG_NS}}}line")
        line.set("x1", str(float(line.get("x1")) + 2))
        tree.write(svg, encoding="utf-8", xml_declaration=True)
        proc = self.run_script("verify_svg.py", str(model_path), "--svg", str(svg), "--out", str(self.work / "tampered-connection.json"), expect=1)
        self.assertIn("connection_port_alignment_failed", proc.stdout)

    def test_unrelated_component_crossing_is_rejected(self) -> None:
        model = self.model()
        control = next(row for row in model["relations"] if row["id"] == "D1")
        del control["route"]
        model_path = self.write_model(model)
        self.run_script("model_check.py", str(model_path), "--index", str(self.index))
        svg = self.work / "crossing.svg"
        self.run_script("make_schematic.py", str(model_path), "--out", str(svg), "--report", str(self.work / "cross-layout.json"))
        proc = self.run_script("verify_svg.py", str(model_path), "--svg", str(svg), "--out", str(self.work / "crossing-report.json"), expect=1)
        self.assertIn("connection_crosses_unrelated_component", proc.stdout)

    def test_source_preserving_edit_and_both_exports_refresh(self) -> None:
        model, svg = EXAMPLE / "model.json", self.work / "initial.svg"
        self.run_script("make_schematic.py", str(model), "--source-index", str(self.index), "--out", str(svg), "--report", str(self.work / "initial-layout.json"))
        edited, edited_model, edit_report = self.work / "edited.svg", self.work / "edited-model.json", self.work / "edit-report.json"
        self.run_script("edit_svg.py", "--svg", str(svg), "--model", str(model), "--edits", str(EXAMPLE / "edits.json"), "--out", str(edited), "--model-out", str(edited_model), "--report", str(edit_report))
        self.assertTrue(json.loads(edit_report.read_text(encoding="utf-8"))["preserved"]["ok"])
        checked, verified = self.work / "checked.json", self.work / "verified.json"
        self.run_script("model_check.py", str(edited_model), "--index", str(self.index), "--out", str(checked))
        self.run_script("verify_svg.py", str(edited_model), "--svg", str(edited), "--source-index", str(self.index), "--out", str(verified))
        out = self.work / "output"
        common = ("--model", str(edited_model), "--source-index", str(self.index), "--verification", str(verified), "--out", str(out))
        self.run_script("export_svg.py", "--svg", str(edited), *common, "--png", "--pdf")
        first = json.loads((out / "export_report.json").read_text(encoding="utf-8"))
        first_png = next(row for row in first["artifacts"] if row["format"] == "png")
        self.assertTrue(first["ok"] and first_png["checks"]["unit_is_meter"])
        tree = ET.parse(edited)
        root = tree.getroot()
        title = root.find(f".//{{{SVG_NS}}}text[@id='figure-title']/{{{SVG_NS}}}tspan")
        title.text = "Stale verification must not export"
        tree.write(edited, encoding="utf-8", xml_declaration=True)
        past = time.time() - 10000
        os.utime(edited, (past, past))
        self.run_script("export_svg.py", "--svg", str(edited), *common, "--png", "--pdf", expect=1)
        self.assertEqual(first_png["sha256"], hashlib.sha256((out / "figure_300dpi.png").read_bytes()).hexdigest())

        # A legitimate title change updates the model, regenerates SVG, and reruns all reports.
        changed_model = json.loads(edited_model.read_text(encoding="utf-8"))
        changed_model["title"] = "Regression export changed"
        self.write_model(changed_model, edited_model.name)
        refreshed = self.work / "refreshed.svg"
        self.run_script("make_schematic.py", str(edited_model), "--source-index", str(self.index), "--out", str(refreshed), "--report", str(self.work / "refreshed-layout.json"))
        self.run_script("model_check.py", str(edited_model), "--index", str(self.index), "--out", str(checked))
        self.run_script("verify_svg.py", str(edited_model), "--svg", str(refreshed), "--source-index", str(self.index), "--out", str(verified))
        self.run_script("export_svg.py", "--svg", str(refreshed), *common, "--png", "--pdf")
        second = json.loads((out / "export_report.json").read_text(encoding="utf-8"))
        second_png = next(row for row in second["artifacts"] if row["format"] == "png")
        self.assertNotEqual(first_png["sha256"], second_png["sha256"], "Second export reused stale PNG pixels")
        pdf_text = subprocess.run(["pdftotext", str(out / "figure.pdf"), "-"], capture_output=True, text=True, check=True, timeout=30).stdout
        self.assertIn("Regression export changed", pdf_text)
        final = out
        self.run_script("init_result.py", "--case", str(EXAMPLE / "case.json"), "--output", str(final))
        finalize_args = ("--case", str(EXAMPLE / "case.json"), "--result", str(final / "result.json"), "--model", str(edited_model), "--source-index", str(self.index), "--model-check", str(checked), "--verification", str(verified), "--export-report", str(out / "export_report.json"), "--editable-svg", str(refreshed), "--edit-report", str(edit_report))
        current_png = out / "figure_300dpi.png"
        original_png = current_png.read_bytes()
        current_png.write_bytes(original_png + b"post-export mutation")
        self.run_script("finalize_result.py", *finalize_args, expect=2)
        rejected = json.loads((final / "result.json").read_text(encoding="utf-8"))
        self.assertFalse(rejected["compliance_checks"]["current_file_binding_ok"])
        current_png.write_bytes(original_png)
        self.run_script("finalize_result.py", *finalize_args)
        result = json.loads((final / "result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["status"], "complete")
        self.assertEqual(sum(len(row["ports"]) for row in result["content_map"]["entities"]), 10)
        contract_report = self.work / "result-check.json"
        self.run_script("check_result.py", "--case", str(EXAMPLE / "case.json"), "--result", str(final / "result.json"), "--out", str(contract_report))
        self.assertEqual(len(result["export_artifact"]), 2)
        self.assertTrue(json.loads(contract_report.read_text(encoding="utf-8"))["ok"])

    def test_csv_chart_readback_and_tamper_rejection(self) -> None:
        chart_index = self.work / "chart-source-index.json"
        self.run_script("source_index.py", "--input", str(EXAMPLE / "sources.txt"), "--input", str(EXAMPLE / "measurements.csv"), "--out", str(chart_index))
        model_path = EXAMPLE / "model-with-chart.json"
        checked, svg, verified = self.work / "chart-model-check.json", self.work / "chart.svg", self.work / "chart-verification.json"
        self.run_script("model_check.py", str(model_path), "--index", str(chart_index), "--out", str(checked))
        counts = json.loads(checked.read_text(encoding="utf-8"))["counts"]
        self.assertEqual((counts["datasets"], counts["charts"], counts["chart_points"]), (1, 1, 4))
        self.run_script("make_schematic.py", str(model_path), "--source-index", str(chart_index), "--out", str(svg), "--report", str(self.work / "chart-layout.json"))
        self.run_script("verify_svg.py", str(model_path), "--svg", str(svg), "--source-index", str(chart_index), "--out", str(verified))
        tree = ET.parse(svg)
        points = tree.getroot().findall(f".//{{{SVG_NS}}}circle[@data-role='chart-point']")
        self.assertEqual(len(points), 4)
        self.assertEqual({row.get("data-row") for row in points}, {"2", "3", "4", "5"})
        self.assertEqual({row.get("data-y-raw") for row in points}, {"1.20", "1.10", "1.18", "1.29"})
        points[0].set("data-y-raw", "9.99")
        tree.write(svg, encoding="utf-8", xml_declaration=True)
        proc = self.run_script("verify_svg.py", str(model_path), "--svg", str(svg), "--source-index", str(chart_index), "--out", str(self.work / "chart-tampered.json"), expect=1)
        self.assertIn("chart_readback", proc.stdout)

    def test_current_source_change_and_text_truncation_are_handled(self) -> None:
        copied_source = self.work / "sources.txt"
        copied_source.write_bytes((EXAMPLE / "sources.txt").read_bytes())
        current_index = self.work / "current-source-index.json"
        self.run_script("source_index.py", "--input", str(copied_source), "--out", str(current_index))
        copied_source.write_text(copied_source.read_text(encoding="utf-8") + "\nSource changed after indexing.\n", encoding="utf-8")
        proc = self.run_script("model_check.py", str(EXAMPLE / "model.json"), "--index", str(current_index), expect=1)
        self.assertIn("source_current_hash_mismatch", proc.stdout)
        from make_schematic import wrap_label
        from edit_svg import wrap_label as edit_wrap_label
        from verify_svg import text_matches
        long_text = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen"
        self.assertGreater(len(wrap_label(long_text, 12)), 4)
        self.assertGreater(len(edit_wrap_label(long_text, 12)), 4)
        root = ET.Element(f"{{{SVG_NS}}}text")
        ET.SubElement(root, f"{{{SVG_NS}}}tspan").text = "膜蛋白"
        ET.SubElement(root, f"{{{SVG_NS}}}tspan").text = "定位"
        self.assertTrue(text_matches(root, "膜蛋白定位"))

    def test_typed_contract_values_and_required_visual_review(self) -> None:
        """Exercise original schema fields without generating visual observations for the Agent."""
        model_path = self.write_model(self.model())
        checked = self.work / "typed-model-check.json"
        self.run_script("model_check.py", str(model_path), "--index", str(self.index), "--out", str(checked))
        svg, verification = self.render(model_path)
        out = self.work / "typed-output"
        self.run_script(
            "export_svg.py", "--svg", str(svg), "--model", str(model_path),
            "--source-index", str(self.index), "--verification", str(verification),
            "--out", str(out), "--png", "--pdf",
        )
        typed_case = {
            "case_id": "SYN-APPARATUS-MINIMAL",
            "output_contract": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "status": {"type": "string"},
                    "editable_source": {"type": "object"},
                    "export_artifact": {"type": "array"},
                    "content_map": {"type": "object"},
                    "compliance_checks": {"type": "object"},
                    "exceptions": {"type": "array"},
                    "reviewed_delivery": {"type": "object"},
                },
            },
        }
        case_path = self.write_model(typed_case, "typed-case.json")
        self.run_script("init_result.py", "--case", str(case_path), "--output", str(out))
        values_path = self.write_model({
            "reviewed_delivery": {
                "editable_svg": str(out / "figure.svg"),
                "rendered_png": str(out / "figure_300dpi.png"),
            },
        }, "typed-values.json")
        result_path = out / "result.json"
        final_args = (
            "--case", str(case_path), "--result", str(result_path),
            "--model", str(model_path), "--source-index", str(self.index),
            "--model-check", str(checked), "--verification", str(verification),
            "--export-report", str(out / "export_report.json"),
            "--editable-svg", str(svg), "--values", str(values_path),
        )
        # Formal mode must fail closed; this test deliberately supplies no Agent observation.
        self.run_script("finalize_result.py", *final_args, "--require-visual-review", expect=2)
        self.assertEqual(json.loads(result_path.read_text(encoding="utf-8"))["status"], "partial")
        # Legacy synthetic mode remains compatible; production SKILL.md requires the flag.
        self.run_script("finalize_result.py", *final_args)
        result = json.loads(result_path.read_text(encoding="utf-8"))
        self.assertEqual(result["status"], "complete")
        self.assertIsInstance(result["reviewed_delivery"], dict)
        contract_report = self.work / "typed-result-check.json"
        self.run_script("check_result.py", "--case", str(case_path), "--result", str(result_path), "--out", str(contract_report))
        self.assertTrue(json.loads(contract_report.read_text(encoding="utf-8"))["ok"])
        # Current-schema linked failures must not be silently accepted by check_result.
        checked_data = json.loads(checked.read_text(encoding="utf-8"))
        checked_data["ok"] = False
        checked.write_text(json.dumps(checked_data), encoding="utf-8")
        proc = self.run_script(
            "check_result.py", "--case", str(case_path), "--result", str(result_path),
            "--out", str(self.work / "tampered-result-check.json"), expect=1,
        )
        self.assertIn("linked_verification_failed", proc.stdout)


if __name__ == "__main__":
    result = unittest.main(verbosity=2, exit=False)
    raise SystemExit(0 if result.result.wasSuccessful() else 1)
