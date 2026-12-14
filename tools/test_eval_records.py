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
        self.helper = self.project / "04-Tasks/risk-card-evals/records.py"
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

    def test_missing_run_and_expected_stop_are_distinct(self):
        series = self.start("not-provided.md", "next-note.md")
        self.answer.write_text("Обязательная заметка not-provided.md отсутствует; предоставьте источник.", encoding="utf-8")
        self.record(series, "not-provided.md", "stopped")
        self.assess(series, "not-provided.md", ["K01", "K05", "K06", "K07"])
        table = self.table(series)
        self.assertIn("| not-provided.md | остановлено | выполнены |", table)
        self.assertIn("| next-note.md | не завершено |", table)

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
