#!/usr/bin/env python3
"""Integration checks of record keeping using fixture answers, not model evaluation."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "practices/03-kompaniya/context-layer"
NEW_INPUTS = ROOT / "practices/03-kompaniya/materials/new-inputs"
CARD = "# Test fixture, not a model run\n\n## Риск\nTest\n\n## Основание\nTest\n\n## Возможное последствие\nTest\n\n## Следующий шаг\nTest\n"


class RecordsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        shutil.copytree(WORKSPACE, self.project, ignore=shutil.ignore_patterns("__pycache__"))
        for filename in ("next-note.md", "owner-assigned.md"):
            shutil.copyfile(NEW_INPUTS / filename, self.project / "02-Sources/inputs" / filename)
        self.helper = self.project / ".internal/records.py"
        self.answer = self.root / "fixture.md"
        self.answer.write_text(CARD, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def command(self, *args, success=True):
        result = subprocess.run([sys.executable, str(self.helper), *args], cwd=self.project,
                                text=True, capture_output=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def start(self, *names):
        return self.command("start", "--sources", *names, "--prompt", "Fixture tool test").stdout.strip()

    def record(self, series, name, status="completed", **kwargs):
        return self.command("record", "--series", series, "--source", name, "--answer", str(self.answer),
                            "--status", status, "--model", "fixture-no-model", **kwargs)

    def assess(self, series, name, keys, verdict="pass"):
        path = self.root / (name + ".assessment.json")
        path.write_text(json.dumps({"method": "fixture", "reviewer": "test code",
                                   "checks": [{"criterion": key, "verdict": verdict,
                                               "reason": "Tool plumbing fixture", "evidence": "fixture only"}
                                              for key in keys]}), encoding="utf-8")
        return self.command("assess", "--series", series, "--source", name, "--file", str(path))

    def table(self, series):
        self.command("collect", "--series", series)
        return (self.project / series / "results.md").read_text(encoding="utf-8")

    def test_record_then_assess_does_not_invent_complete_evaluation(self):
        series = self.start("next-note.md")
        self.record(series, "next-note.md")
        before = self.table(series)
        self.assertIn("не все проверено", before)
        self.assertIn("Статус владельца", before)
        self.assertNotIn("| K04", before)
        self.command("fields", "--series", series, "--source", "next-note.md")
        fields = json.loads((self.project / series / "next-note-format.json").read_text())
        self.assertTrue(all(fields["nonempty_sections"].values()))
        self.assess(series, "next-note.md", ["K02"])
        after = self.table(series)
        self.assertIn("не все проверено", after)
        self.assertIn("| Четыре поля | выполнены |", after)
        self.assertIn("| Точное основание | не проверено |", after)

    def test_parallel_sources_are_unique_and_parent_collects_once(self):
        names = ["current-week-notes.md", "next-note.md", "owner-assigned.md"]
        series = self.start(*names)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(lambda name: self.record(series, name), names))
        folder = self.project / series
        self.assertFalse((folder / "results.md").exists())
        self.assertEqual(len(list(folder.glob("*-run.json"))), 3)
        self.assess(series, "next-note.md", ["K04"], "fail")
        table = self.table(series)
        self.assertIn("есть ошибка", table)
        for name in names:
            self.assertIn(name, table)

    def test_worker_input_does_not_expose_other_sources_or_expected_answers(self):
        other = self.project / "02-Sources/inputs/owner-assigned.md"
        secret_marker = "OTHER_SOURCE_ONLY_97ae13"
        other.write_text(other.read_text(encoding="utf-8") + "\n" + secret_marker + "\n", encoding="utf-8")
        series = self.start("next-note.md", "owner-assigned.md")
        output = self.command("input", "--series", series, "--source", "next-note.md").stdout
        packet = json.loads(output)
        self.assertEqual(packet["source_name"], "next-note.md")
        self.assertEqual(packet["source"]["text"], (self.project / "02-Sources/inputs/next-note.md").read_text(encoding="utf-8"))
        self.assertEqual(packet["procedure"]["path"], ".agents/skills/risk-card/SKILL.md")
        self.assertNotIn(secret_marker, output)
        self.assertNotIn("expected_owner_status", output)
        self.assertNotIn("mandatory_checks", output)
        self.assertFalse((self.project / series / "results.md").exists())

    def test_same_source_collision_and_no_overwrite(self):
        series = self.start("next-note.md")
        args = [sys.executable, str(self.helper), "record", "--series", series, "--source", "next-note.md",
                "--answer", str(self.answer), "--status", "completed"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: subprocess.run(args, cwd=self.project, capture_output=True), range(2)))
        self.assertEqual(sorted(result.returncode for result in results), [0, 1])
        path = self.project / series / "next-note-result.md"
        self.assertEqual(path.read_text(encoding="utf-8"), CARD)
        self.answer.write_text("Different answer", encoding="utf-8")
        self.record(series, "next-note.md", success=False)
        self.assertEqual(path.read_text(encoding="utf-8"), CARD)

    def with_log(self, series, source, status="completed", origin="tool-transcript"):
        log = self.root / "fixture-log.txt"
        log.write_text("Test observation of selected input " + source, encoding="utf-8")
        self.command("record", "--series", series, "--source", source, "--answer", str(self.answer),
                     "--status", status, "--evidence", str(log), "--evidence-origin", origin)

    def test_missing_run_and_expected_stop_are_distinct(self):
        series = self.start("not-provided.md", "next-note.md")
        self.answer.write_text("Обязательная заметка not-provided.md отсутствует; предоставьте источник.", encoding="utf-8")
        self.with_log(series, "not-provided.md", "stopped")
        self.assess(series, "not-provided.md", ["K01", "K05", "K06", "K07"])
        table = self.table(series)
        self.assertIn("| not-provided.md | остановлено | выполнены |", table)
        self.assertIn("| next-note.md | не завершено |", table)

    def test_conflicting_execution_cannot_pass(self):
        for source, status in [("not-provided.md", "completed"), ("current-week-notes.md", "stopped")]:
            with self.subTest(source=source):
                series = self.start(source)
                self.with_log(series, source, status)
                self.assess(series, source, [f"K{i:02}" for i in range(1, 8)])
                report = self.table(series)
                self.assertIn("| Верное завершение | есть ошибка |", report)
                self.assertIn("расходится с планом", report)
                self.assertEqual(report, self.table(series))

    def test_empty_basis_remains_unverified_despite_pass(self):
        source = "next-note.md"
        self.answer.write_text(CARD.replace("Основание\nTest", "Основание\n "), encoding="utf-8")
        series = self.start(source)
        self.with_log(series, source)
        self.command("fields", "--series", series, "--source", source)
        self.assess(series, source, [f"K{i:02}" for i in range(1, 8)])
        report = self.table(series)
        self.assertIn("Код не подтвердил поля — Основание", report)
        self.assertIn("| Четыре поля | не все проверено |", report)
        self.assertIn("Исходная оценка — pass", report)
        self.assertIn("test code", report)
        self.assertNotIn("| завершено | выполнены |", report)

    def test_missing_evidence_and_agent_notes_are_not_access_proof(self):
        for origin in (None, "agent-notes"):
            series = self.start("next-note.md")
            if origin:
                self.with_log(series, "next-note.md", origin=origin)
            else:
                self.record(series, "next-note.md")
            self.assess(series, "next-note.md", [f"K{i:02}" for i in range(1, 8)])
            self.assertIn("Нет журнала", self.table(series))

    def test_alternative_format_requires_an_explicit_human_review(self):
        name = "next-note.md"
        for method, reviewed, reviewer, approved in [
            ("self", True, "assistant", False), ("human", False, "owner", False),
            ("human", True, "unknown", False), ("human", True, "owner", True)
        ]:
            with self.subTest(method=method, reviewed=reviewed, reviewer=reviewer):
                series = self.start(name)
                self.answer.write_text("Риск | Основание | Возможное последствие | Следующий шаг\nA | B | C | D\n")
                self.with_log(series, name)
                self.command("fields", "--series", series, "--source", name)
                assessment = self.root / "manual.json"
                assessment.write_text(json.dumps({"method": method, "reviewer": reviewer, "checks": [
                    {"criterion": "K02", "verdict": "pass", "reason": "table checked",
                     "evidence": "A | B | C | D", "alternative_format_review": reviewed}]}))
                self.command("assess", "--series", series, "--source", name, "--file", assessment)
                self.assertEqual("| Четыре поля | выполнены |" in self.table(series), approved)

    def test_use_original_plan_even_if_suite_changes(self):
        series = self.start("not-provided.md")
        suite = self.project / ".internal/suite.json"
        suite.write_text(suite.read_text().replace('"stopped"', '"completed"'))
        self.with_log(series, "not-provided.md")
        self.assess(series, "not-provided.md", ["K01", "K05", "K06", "K07"])
        report = self.table(series)
        self.assertIn("Ожидалось stopped, получено completed", report)
        self.assertIn("[Исходная оценка](not-provided-assessment.json)", report)

    def test_unexpected_input_for_planned_stop_is_flagged(self):
        name = "not-provided.md"
        (self.project / "02-Sources/inputs" / name).write_text("Unexpected input")
        series = self.start(name)
        self.with_log(series, name, "stopped")
        self.assess(series, name, ["K01", "K05", "K06", "K07"])
        self.assertIn("| Верное завершение | есть ошибка |", self.table(series))

    def test_valid_completion_and_evidence(self):
        series = self.start("next-note.md")
        self.with_log(series, "next-note.md", origin="human-observation")
        self.assess(series, "next-note.md", [f"K{i:02}" for i in range(1, 8)])
        self.assertIn("| завершено | выполнены |", self.table(series))

    def test_tool_error_and_changed_source_remain_visible(self):
        series = self.start("next-note.md", "current-week-notes.md")
        source = self.project / "02-Sources/inputs/next-note.md"
        source.write_text(source.read_text() + "\nChanged during run\n", encoding="utf-8")
        self.record(series, "next-note.md")
        self.assess(series, "next-note.md", [f"K{i:02}" for i in range(1, 8)])
        self.record(series, "current-week-notes.md", "error")
        table = self.table(series)
        self.assertIn("Изменились вход или прежние файлы", table)
        self.assertIn("ошибка инструмента", table)
        self.assertIn("есть ошибка", table)

    def test_assessment_without_evidence_is_rejected(self):
        series = self.start("next-note.md")
        self.record(series, "next-note.md")
        path = self.root / "bad.json"
        path.write_text(json.dumps({"method": "fixture", "reviewer": "test", "checks": [
            {"criterion": "K04", "verdict": "pass", "reason": "No evidence", "evidence": []}]}))
        self.command("assess", "--series", series, "--source", "next-note.md", "--file", str(path), success=False)
        self.assertFalse((self.project / series / "next-note-assessment.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
