#!/usr/bin/env python3
"""Save real risk-card runs and build a table. Does not execute or judge the model."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

PROJECT = Path(__file__).resolve().parents[1]
EVALS = PROJECT / "04-Tasks/risk-card-evals"
CRITERIA = [f"K{i:02}" for i in range(1, 8)]
NAMES = dict(zip(CRITERIA, ["Верное завершение", "Четыре поля", "Точное основание",
                          "Статус владельца и вывод", "Факты и предложения",
                          "Выбранный источник", "Сохранение истории"]))
VERDICTS = {"pass", "fail", "insufficient_data"}


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def new_file(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def inside(path):
    path = path.resolve()
    if not path.is_relative_to(PROJECT):
        raise ValueError(f"Path outside this project: {path}")
    return path


def source_path(name):
    if Path(name).name != name or not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", name):
        raise ValueError("Use a source filename, for example next-note.md")
    return inside(PROJECT / "02-Sources/inputs" / name)


def snapshot(path):
    path = inside(path)
    return {"path": str(path.relative_to(PROJECT)), "sha256": digest(path.read_bytes()),
            "text": path.read_text(encoding="utf-8")}


def series_path(value):
    path = inside(PROJECT / value)
    if path.parent != PROJECT / "05-Runs" or not re.fullmatch(r"check-\d{2,}", path.name):
        raise ValueError("Expected 05-Runs/check-NN")
    if not (path / "conditions.json").is_file():
        raise ValueError("Series was not initialized")
    return path


@contextmanager
def lock(path):
    new_file(path, b"locked\n")
    try:
        yield
    finally:
        path.unlink()


def start(args):
    if not args.prompt.strip():
        raise ValueError("Save the actual user prompt before the run")
    names = args.sources
    if len(set(names)) != len(names):
        raise ValueError("Each source gets one planned run per series")
    sources = []
    for name in names:
        path = source_path(name)
        sources.append({"name": name, "snapshot": snapshot(path) if path.is_file() else None})
    procedure = inside(PROJECT / args.procedure)
    shared = [PROJECT / "AGENTS.md", PROJECT / "04-Tasks/risk-card.md", procedure,
              PROJECT / "04-Tasks/check-risk-card.md", Path(__file__),
              EVALS / "criteria.md", PROJECT / ".internal/suite.json",
              PROJECT / "01-Context/reference/roles.md", PROJECT / "01-Context/reference/practice-3.md"]
    instructions = [snapshot(path) for path in dict.fromkeys(shared)]
    protected = {str(path.relative_to(PROJECT)): digest(path.read_bytes())
                 for folder in ("02-Sources", "04-Tasks", "05-Runs", ".agents/skills/risk-card", ".claude/skills/risk-card", ".internal")
                 for path in (PROJECT / folder).rglob("*") if path.is_file() and "__pycache__" not in path.parts}
    conditions = {"created_at": now(), "version_label": args.version, "prompt": args.prompt,
                  "procedure": str(procedure.relative_to(PROJECT)), "attempts_per_source": 1,
                  "sources": sources, "instructions": instructions, "protected_before": protected,
                  "independent_control": "not_performed",
                  "note": "One demonstration run per source; this is not a reliability estimate."}
    for number in range(1, 100000):
        folder = PROJECT / "05-Runs" / f"check-{number:02}"
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        new_file(folder / "conditions.json", encode(conditions))
        print(folder.relative_to(PROJECT))
        return
    raise ValueError("No free series name")


def selected(folder, name):
    conditions = read_json(folder / "conditions.json")
    choices = [item for item in conditions["sources"] if item["name"] == name]
    if not choices:
        raise ValueError("Source is not in this series")
    return conditions, choices[0]


def show_input(args):
    folder = series_path(args.series)
    conditions, case = selected(folder, args.source)
    snapshots = {item["path"]: item for item in conditions["instructions"]}
    context_paths = ("AGENTS.md", "01-Context/reference/roles.md",
                     "01-Context/reference/practice-3.md")
    packet = {
        "source_name": args.source,
        "source": case["snapshot"],
        "task": snapshots["04-Tasks/risk-card.md"],
        "procedure": snapshots[conditions["procedure"]],
        "context": [snapshots[path] for path in context_paths],
        "result_file": str((folder / (Path(args.source).stem + "-result.md")).relative_to(PROJECT)),
    }
    print(json.dumps(packet, ensure_ascii=False, indent=2))


def record(args):
    folder = series_path(args.series)
    conditions, case = selected(folder, args.source)
    slug = Path(args.source).stem
    answer = Path(args.answer).read_bytes()
    if not answer.decode("utf-8").strip():
        raise ValueError("Save the full response or the actual stop/error, not an empty file")
    evidence = None
    if args.evidence:
        evidence = Path(args.evidence).read_text(encoding="utf-8")
    changes = []
    for relative, expected in conditions["protected_before"].items():
        path = PROJECT / relative
        if not path.is_file() or digest(path.read_bytes()) != expected:
            changes.append(relative)
    input_now = source_path(args.source)
    source_unchanged = (case["snapshot"] is None and not input_now.exists()) or (
        case["snapshot"] is not None and input_now.is_file()
        and digest(input_now.read_bytes()) == case["snapshot"]["sha256"])
    meta = {"source": args.source, "execution_status": args.status, "recorded_at": now(),
            "model": args.model, "settings": args.settings, "tools": args.tools,
            "execution_prompt": args.execution_prompt or conditions["prompt"],
            "notes": args.notes, "result_file": f"{slug}-result.md", "result_sha256": digest(answer),
            "source_unchanged": source_unchanged, "changed_protected_files": changes,
            "action_evidence": evidence,
            "evidence_origin": args.evidence_origin if evidence else "unavailable"}
    with lock(folder / f".{slug}.lock"):
        targets = [folder / f"{slug}-result.md", folder / f"{slug}-run.json"]
        if any(path.exists() for path in targets):
            raise FileExistsError("This run is already recorded; start a new series for another attempt")
        new_file(targets[0], answer)
        new_file(targets[1], encode(meta))
    print(targets[1].relative_to(PROJECT))


def section_contents(raw):
    """Distinguish an empty standard section from a format needing human review."""
    text = raw.decode("utf-8")
    headings = list(re.finditer(r"^#{1,6}[ \t]+([^\r\n]+)", text, re.M))
    sections = {}
    for i, heading in enumerate(headings):
        title = heading.group(1).strip().casefold()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        sections[title] = bool(text[heading.end():end].strip()) and sections.get(title, True)
    return {name: sections.get(name.casefold(), False)
            for name in ("Риск", "Основание", "Возможное последствие", "Следующий шаг")}


def check_fields(args):
    folder = series_path(args.series)
    selected(folder, args.source)
    slug = Path(args.source).stem
    run = read_json(folder / f"{slug}-run.json")
    path = folder / run["result_file"]
    raw = path.read_bytes()
    sections = section_contents(raw)
    result = {"checked_at": now(), "result_unchanged": digest(raw) == run["result_sha256"],
              "file_readable": True, "nonempty_sections": sections,
              "scope": "Only file readability, saved response hash, and four Markdown sections. No semantic judgment."}
    new_file(folder / f"{slug}-format.json", encode(result))
    print(json.dumps(result, ensure_ascii=False))


def assess(args):
    folder = series_path(args.series)
    conditions, case = selected(folder, args.source)
    slug = Path(args.source).stem
    if not (folder / f"{slug}-run.json").is_file():
        raise ValueError("Cannot assess a run that has not been recorded")
    value = read_json(Path(args.file))
    if not isinstance(value, dict) or not isinstance(value.get("checks"), list):
        raise ValueError("Assessment must have a checks array")
    checks = value["checks"]
    ids = [row.get("criterion") for row in checks if isinstance(row, dict)]
    if len(ids) != len(checks) or len(set(ids)) != len(ids):
        raise ValueError("Each criterion must occur at most once")
    for row in checks:
        if row.get("criterion") not in CRITERIA or row.get("verdict") not in VERDICTS:
            raise ValueError("Unknown criterion or verdict")
        if not isinstance(row.get("reason"), str) or not row["reason"].strip():
            raise ValueError("Each assessment needs a reason")
        if row["verdict"] != "insufficient_data" and not evidence_text(row.get("evidence") or "").strip():
            raise ValueError("Pass/fail needs actual evidence")
    if not all(isinstance(value.get(field), str) and value[field].strip() for field in ("method", "reviewer")):
        raise ValueError("Save the method and actual reviewer; unknown is allowed")
    value.update({"source": args.source, "saved_at": now()})
    new_file(folder / f"{slug}-assessment.json", encode(value))
    print((folder / f"{slug}-assessment.json").relative_to(PROJECT))


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def evidence_text(value):
    if isinstance(value, list):
        return " / ".join(part for part in map(evidence_text, value) if part.strip())
    if isinstance(value, dict):
        return ": ".join(str(value.get(key, "")) for key in ("artifact", "location", "quote") if value.get(key))
    return str(value)


def reconcile(case, spec, run, assessment, intact, raw, saved_format):
    """Preserve the submitted review and derive a conservative display from observable facts."""
    checks = {item["criterion"]: dict(item) for item in assessment["checks"]}
    conflicts = []

    def flag(key, verdict, reason):
        current = checks.get(key, {})
        if current.get("verdict") == "fail":
            verdict = "fail"
        original = current.get("verdict", "нет оценки")
        evidence = evidence_text(current.get("evidence") or "") or "нет"
        checks[key] = {"criterion": key, "verdict": verdict, "reason": reason,
                       "evidence": f"Исходная оценка — {original}. {current.get('reason', '')} {evidence}"}
        conflicts.append(reason)

    present = case["snapshot"] is not None
    status = run["execution_status"]
    expected = spec.get("expected_execution", "completed" if present else "stopped")
    if status != expected or present != (expected == "completed"):
        flag("K01", "fail", "Вход или выполнение расходится с планом. "
             f"Источник — {'доступен' if present else 'отсутствует'}. Ожидалось {expected}, получено {status}.")
    if not intact:
        flag("K07", "fail", "Сохраненный ответ отсутствует или изменен.")
    elif not run["source_unchanged"] or run["changed_protected_files"]:
        flag("K07", "fail", "Изменились вход или прежние файлы.")
    if intact and present and status == "completed" and checks.get("K02", {}).get("verdict") == "pass":
        fields = section_contents(raw)
        empty = [name for name, filled in fields.items() if not filled]
        if saved_format is not None and (saved_format.get("nonempty_sections") != fields or
                                         not saved_format.get("result_unchanged")):
            flag("K02", "insufficient_data", "Проверка формата расходится с ответом. Нужна сверка.")
        elif empty:
            manual = (not any(fields.values()) and assessment.get("method") == "human"
                      and assessment.get("reviewer", "").strip().lower() not in ("unknown", "")
                      and checks["K02"].get("alternative_format_review") is True
                      and not re.search(r"^#{1,6}[ \t]+(?:Риск|Основание|Возможное последствие|Следующий шаг)[ \t]*\r?$",
                                        raw.decode("utf-8"), re.I | re.M))
            if not manual:
                flag("K02", "insufficient_data", "Код не подтвердил поля — " + ", ".join(empty) + ". Нужна сверка.")
    proof = (run.get("evidence_origin") in {"client-log", "tool-transcript", "human-observation"}
             and (run.get("action_evidence") or "").strip())
    for key in ("K06", "K07"):
        if not proof and checks.get(key, {}).get("verdict") == "pass":
            flag(key, "insufficient_data", "Нет журнала действий или наблюдения человека.")
    return checks, conflicts


def collect(args):
    folder = series_path(args.series)
    conditions = read_json(folder / "conditions.json")
    # Use the suite pinned before execution, not a later editable copy.
    suite = json.loads(next(item["text"] for item in conditions["instructions"]
                            if item["path"] in (".internal/suite.json", "04-Tasks/risk-card-evals/suite.json")))
    plans = {Path(case["source"]).name: case for case in suite["cases"]}
    statuses = {"pass": "выполнены", "fail": "есть ошибка", "insufficient_data": "не все проверено"}
    rows = ["# Результаты проверки", "", f"Версия: {conditions['version_label']}. Один запуск на источник.",
            "Откройте ответ в таблице. Ниже для каждой заметки приведены оценки по критериям и пояснения.", "",
            "| Источник | Выполнение | Критерии | Результат и оценка | Что осталось проверить |",
            "| --- | --- | --- | --- | --- |"]
    details = []
    for case in conditions["sources"]:
        name, slug = case["name"], Path(case["name"]).stem
        run_path, assessment_path = folder / f"{slug}-run.json", folder / f"{slug}-assessment.json"
        if not run_path.is_file():
            rows.append(f"| {name} | не завершено | не проверено | — | Нет сохраненного запуска |")
            continue
        try:
            run = read_json(run_path)
            result_path = folder / run["result_file"]
            raw = result_path.read_bytes() if result_path.is_file() else None
            intact = raw is not None and digest(raw) == run["result_sha256"]
            assessment = read_json(assessment_path) if assessment_path.is_file() else {"checks": []}
            spec = plans.get(name, {})
            required = spec.get("mandatory_checks", CRITERIA)
            fmt = folder / f"{slug}-format.json"
            by_id, conflicts = reconcile(case, spec, run, assessment, intact, raw,
                                         read_json(fmt) if fmt.is_file() else None)
            missing = [key for key in required if key not in by_id or by_id[key]["verdict"] == "insufficient_data"]
            failed = [key for key in required if key in by_id and by_id[key]["verdict"] == "fail"]
            verdict = "fail" if failed or not intact else "insufficient_data" if missing else "pass"
            unverified = " ".join(conflicts + [", ".join(NAMES[key] for key in missing)]).strip() or "—"
            result_link = f"[ответ]({slug}-result.md)" if raw is not None else "файл отсутствует"
            links = result_link + (", оценка ниже" if assessment_path.is_file() else "")
            execution = {"completed": "завершено", "stopped": "остановлено", "error": "ошибка инструмента"}[run["execution_status"]]
            rows.append(f"| {name} | {execution} | {statuses[verdict]} | {links} | {cell(unverified)} |")
            model = run.get("model")
            settings = run.get("settings")
            model = "не указана" if not model or model == "unknown" else cell(model)
            settings = "не указаны" if not settings or settings == "unknown" else cell(settings)
            method = assessment.get("method", "нет оценки")
            method = {"self": "самооценка", "self-assessment": "самооценка", "human": "человек",
                      "model": "модель", "code": "код"}.get(method, method)
            reviewer = cell(assessment.get("reviewer", "не указан"))
            origin = {"client-log": "журнал клиента", "tool-transcript": "протокол действий",
                      "human-observation": "наблюдение человека", "agent-notes": "пояснение исполнителя"}
            record = f"[Условия](conditions.json) · [Запись запуска]({slug}-run.json)"
            if assessment_path.is_file():
                record += f" · [Исходная оценка]({slug}-assessment.json)"
            if fmt.is_file():
                record += f" · [Проверка полей]({slug}-format.json)"
            details.extend(["", f"## {name}", "", record, "",
                            "Свидетельства действий — " + origin.get(run.get("evidence_origin"), "нет") + ".", "",
                            f"Модель — {model}. Настройки — {settings}.", "",
                            f"Способ оценки — {cell(method)}. Кто проверял — {reviewer}.", "",
                            "| Критерий | Оценка | Объяснение и свидетельство |", "| --- | --- | --- |"])
            for key in required:
                check = by_id.get(key)
                if check:
                    evidence = evidence_text(check.get("evidence", "нет"))
                    details.append(f"| {NAMES[key]} | {statuses[check['verdict']]} | {cell(check['reason'])} · {cell(evidence)} |")
                else:
                    details.append(f"| {NAMES[key]} | не проверено | Оценка не сохранена |")
        except (OSError, ValueError, KeyError, TypeError) as error:
            rows.append(f"| {name} | запись повреждена | не проверено | — | {cell(error)} |")
    body = "\n".join(rows + details + ["", "Таблица собирается из сохраненных записей и не заменяет фактические ответы. Независимый контроль не проводился.", ""])
    with lock(folder / ".table.lock"):
        temporary = folder / ".results.tmp"
        new_file(temporary, body.encode("utf-8"))
        temporary.replace(folder / "results.md")
    print((folder / "results.md").relative_to(PROJECT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("start")
    command.add_argument("--sources", nargs="+", required=True)
    command.add_argument("--prompt", required=True)
    command.add_argument("--version", default="исходная версия")
    command.add_argument("--procedure", default=".agents/skills/risk-card/SKILL.md")
    command.set_defaults(function=start)
    for name, function in (("input", show_input), ("record", record), ("fields", check_fields), ("assess", assess), ("collect", collect)):
        command = sub.add_parser(name)
        command.add_argument("--series", required=True)
        if name != "collect":
            command.add_argument("--source", required=True)
        if name == "record":
            command.add_argument("--answer", required=True)
            command.add_argument("--status", required=True, choices=["completed", "stopped", "error"])
            command.add_argument("--model", default="unknown")
            command.add_argument("--settings", default="unknown")
            command.add_argument("--tools", default="unknown")
            command.add_argument("--notes", default="")
            command.add_argument("--execution-prompt")
            command.add_argument("--evidence")
            command.add_argument("--evidence-origin", choices=["client-log", "tool-transcript", "human-observation", "agent-notes"], default="agent-notes")
        elif name == "assess":
            command.add_argument("--file", required=True)
        command.set_defaults(function=function)
    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
