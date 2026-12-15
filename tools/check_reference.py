#!/usr/bin/env python3
"""Read-only structural acceptance of the AIN04 teaching kit. No agent runs."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
P2 = ROOT / "practices/02-ya"
A = P2 / "01-before-skill"
B = P2 / "02-with-skill"
FULL = ROOT / "context-layer"
TEAM = ROOT / "practices/03-kompaniya/context-layer"
P3 = TEAM.parent
TEMPLATE = ROOT / "templates/context-layer"
MEETINGS = ROOT / "examples/meeting-decisions"
PROJECTS = (FULL, A, B, TEAM, TEMPLATE, MEETINGS)
FOLDERS = ("01-Context", "02-Sources", "03-Representations", "04-Tasks", "05-Runs")
TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".yaml", ".yml", ".py", ".js", ".css", ".html", ".txt", ".svg"}
CRITERIA = [f"K{i:02}" for i in range(1, 8)]
errors = []
checks = 0
texts = {}


def check(ok, message):
    global checks
    checks += 1
    if not ok:
        errors.append(message)


def label(path):
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def read(path):
    if path in texts:
        return texts[path]
    try:
        data = path.read_bytes()
        text = data.decode("utf-8", errors="strict")
        check(not data.startswith(b"\xef\xbb\xbf") and "\ufffd" not in text and "\x00" not in text,
              f"UTF-8/BOM/content: {label(path)}")
    except (OSError, UnicodeError) as err:
        check(False, f"Cannot read {label(path)}: {err}")
        text = ""
    texts[path] = text
    return text


def same(a, b):
    try:
        check(a.read_bytes() == b.read_bytes(), f"Byte mismatch: {label(a)} vs {label(b)}")
    except OSError as err:
        check(False, f"Cannot compare files: {err}")


def load_json(path):
    try:
        return json.loads(read(path))
    except json.JSONDecodeError as err:
        check(False, f"Invalid JSON: {label(path)}: {err}")
        return None


PORTABLE = PROJECTS + (ROOT / "skills/risk-card", ROOT / "skills/improve-workflow",
                        ROOT / "practices/01-mir/acme-mini")


def links(path, content):
    """Check links in the full kit and after copying just a project or a skill."""
    for link in re.findall(r"\]\(([^\s)]+)\)", content):
        target, _, anchor = urllib.parse.unquote(link).partition("#")
        hosted = re.match(r"^https://github\.com/densmirnov/acme-labs/(blob|tree)/main/(.+)", target)
        if hosted:
            dest = (ROOT / hosted[2]).resolve()
        elif urllib.parse.urlsplit(target).scheme:
            continue
        else:
            dest = (path.parent / target).resolve() if target else path
            for unit in PORTABLE:
                if path.is_relative_to(unit):
                    check(dest.is_relative_to(unit), f"Link leaves copied folder: {label(path)} -> {target}")
        exists = dest.is_relative_to(ROOT) and dest.exists()
        check(exists, f"Broken link: {label(path)} -> {target}")
        if exists and dest.is_file() and re.fullmatch(r"L\d+", anchor):
            check(0 < int(anchor[1:]) <= len(read(dest).splitlines()), "Missing line " + link)


def local_source(project, relative, context):
    if not isinstance(relative, str) or not relative:
        check(False, f"Missing source path: {context}")
        return None
    source = (project / relative).resolve()
    inside = source.is_relative_to(project)
    check(inside, f"Source outside project: {context}: {relative}")
    return source if inside else None


def skill(root, name):
    a = root / ".agents/skills" / name / "SKILL.md"
    c = root / ".claude/skills" / name / "SKILL.md"
    check(a.is_file() and c.is_file(), f"Missing client skill {label(root)}:{name}")
    same(a, c)
    body = read(a)
    check(body.startswith("---\n") and re.search(r"^name: " + re.escape(name) + r"$", body, re.M)
          and re.search(r"^description: .+", body, re.M), f"Invalid skill metadata: {label(a)}")
    primary = {p.relative_to(a.parent) for p in a.parent.rglob("*") if p.is_file()}
    mirror = {p.relative_to(c.parent) for p in c.parent.rglob("*") if p.is_file()}
    check(primary == mirror, f"Skill resource mismatch: {label(root)}:{name}")
    for relative in primary & mirror:
        if relative != Path("SKILL.md"):
            same(a.parent / relative, c.parent / relative)


# Check all remaining teaching text and Markdown navigation, including client folders.
for path in sorted(ROOT.rglob("*")):
    if ".git" in path.relative_to(ROOT).parts or not path.is_file() or path.suffix not in TEXT_SUFFIXES:
        continue
    content = read(path)
    if path.suffix == ".md":
        links(path, content)
    elif path.suffix == ".json":
        load_json(path)

# Removed teaching routes must not return as competing runnable material.
# This checks local paths only; historical origin_path values remain valid provenance.
retired = [
    FULL / "04-Tasks/weekly-launch-update", FULL / "04-Tasks/weekly_launch_update.md",
    FULL / ".agents/skills/weekly-launch-update", FULL / ".claude/skills/weekly-launch-update",
    FULL / "05-Runs/weekly-launch-update", FULL / "01-Context/reference/briefs",
    FULL / "01-Context/current/weekly_launch_inputs.md", ROOT / "docs/verification",
    P2 / "LEGACY.md", P2 / "example.md", P2 / "records", P2 / "sources", P2 / "tasks", P2 / "runs",
    P3 / "LEGACY.md", P3 / "task.md", P3 / "sources", TEAM / "04-Tasks/launch-fragment.md",
    TEAM / "02-Sources/inputs/approved-launch-goal.md", TEAM / "02-Sources/inputs/handoff-note.md",
    ROOT / "tools/workspace-templates/workspace",
    P3 / "role-stand.md", P3 / "role_stand.py", TEAM / "04-Tasks/risk-card-evals/records.py",
]
retired.extend(ROOT / "tools/workspace-templates" / name for name in (
    "hard-gates-and-rubric.md", "evaluation-plan.md", "decision-card.md", "demo-artifact.md",
    "evaluation-result.md", "run-log.md", "workflow-contract.md", "automation-backlog.md",
))
for path in retired:
    check(not path.exists(), f"Retired teaching material is still present: {label(path)}")
check((FULL / "01-Context/current/active_input.md").is_file(), "Missing current input reference")

for project in PROJECTS:
    for name in ("00_START_HERE.md", "AGENTS.md"):
        check((project / name).is_file(), f"Missing entry: {label(project)}/{name}")
    for name in FOLDERS:
        check((project / name / "README.md").is_file(), f"Missing section: {label(project)}/{name}")
    check(read(project / "CLAUDE.md").strip() == "@AGENTS.md", f"Claude import: {label(project)}")
    runs = project / "05-Runs"
    check(runs.is_dir() and sorted(p.name for p in runs.iterdir()) == ["README.md"],
          f"Fresh teaching project contains run artifacts: {label(project)}")

check(not (A / ".agents").exists() and not (A / ".claude").exists(), "Baseline must be without project skills")
for project, names in ((FULL, ("risk-card",)), (B, ("risk-card",)),
                       (TEAM, ("risk-card",))):
    for adapter in (".agents", ".claude"):
        actual = {p.name for p in (project / adapter / "skills").glob("*") if p.is_dir()}
        check(actual == set(names), f"Unexpected skill set: {label(project)}/{adapter}")
    for name in names:
        skill(project, name)

# Provenance describes the originals. origin_path is historical metadata, not a local link.
provenance = load_json(FULL / "SOURCE_PROVENANCE.json")
sources = provenance.get("sources", []) if isinstance(provenance, dict) else []
check(isinstance(sources, list) and bool(sources), "Source provenance must contain records")
sources = sources if isinstance(sources, list) else []
seen_sources = set()
for entry in sources:
    if not isinstance(entry, dict):
        check(False, "Invalid source provenance record")
        continue
    relative = entry.get("path")
    source = local_source(FULL, relative, "SOURCE_PROVENANCE.json")
    if source is None:
        continue
    check(relative not in seen_sources, f"Duplicate provenance record: {relative}")
    seen_sources.add(relative)
    check(bool(entry.get("origin_repository")) and bool(entry.get("origin_path"))
          and re.fullmatch(r"[0-9a-f]{40}", str(entry.get("origin_commit", ""))) is not None,
          f"Incomplete source provenance: {relative}")
    expected_hash = entry.get("sha256")
    check(re.fullmatch(r"[0-9a-f]{64}", str(expected_hash)) is not None, f"Invalid source hash: {relative}")
    try:
        check(hashlib.sha256(source.read_bytes()).hexdigest() == expected_hash,
              f"Source changed from its recorded original: {relative}")
    except OSError as err:
        check(False, f"Cannot verify source: {relative}: {err}")

first = FULL / "02-Sources/inputs/current-week-notes.md"
second = B / "02-Sources/inputs/next-note.md"
for project in (A, B, TEAM):
    same(first, project / "02-Sources/inputs/current-week-notes.md")
for project in (FULL, A, B, TEAM):
    task = read(project / "04-Tasks/risk-card.md")
    check("Активный источник: 02-Sources/inputs/current-week-notes.md." in task,
          f"Active input in task contract: {label(project)}")
    check("04-Tasks/risk-card.md" in read(project / "AGENTS.md"), f"Task route: {label(project)}")
    check("Выполни задачу risk-card" in read(project / "00_START_HERE.md"), f"Short command: {label(project)}")
for project in (A, B):
    register = read(project / "02-Sources/source-register.md")
    check("../04-Tasks/risk-card.md" in register and "активна по контракту" not in register,
          f"Select inputs only in the task: {label(project)}")
    check("05-Runs/run-NN.md" in read(project / "04-Tasks/risk-card.md"), f"Run destination: {label(project)}")
same(second, P3 / "materials/new-inputs/next-note.md")
same(FULL / ".agents/skills/risk-card/SKILL.md", TEAM / ".agents/skills/risk-card/SKILL.md")
a_lines, b_lines = read(first).splitlines(), read(second).splitlines()
check(len(a_lines) >= 11 and a_lines[10] == "- Владелец проверки data boundaries пока не назначен.",
      "Original source quotation and line number")
check(len(b_lines) >= 6 and b_lines[5] == "- Перед внешним показом нужно сверить ограничения на демонстрационные данные.",
      "Next source quotation and line number")
# Keep the unknown-owner fixture faithful without depending on a removed duplicate.
try:
    check(hashlib.sha256(second.read_bytes()).hexdigest() == "eaf89fe8fb3e54ed3b7a33d1cbe45920c43e2527dd9a49ff17cfcfeca8107593",
          "Next source integrity")
except OSError as err:
    check(False, f"Cannot verify next source: {err}")
check("- Владелец проверки data boundaries — команда Engineering." in read(P3 / "materials/new-inputs/owner-assigned.md"),
      "Assigned-owner source must retain its fact")
check("## Порядок выполнения" in read(A / "04-Tasks/risk-card.md"), "Baseline procedure in task")
check("## Порядок выполнения" not in read(B / "04-Tasks/risk-card.md")
      and ".agents/skills/risk-card/SKILL.md" in read(B / "04-Tasks/risk-card.md"), "No duplicated procedure")

# Practice 3 starts exactly where practice 2 left off: one source and risk-card.
check(sorted(path.name for path in (TEAM / "02-Sources/inputs").iterdir()) == ["current-week-notes.md"],
      "Starter must contain only the original source")
for name in ("next-note.md", "owner-assigned.md"):
    check((P3 / "materials/new-inputs" / name).is_file(), "Missing staged source: " + name)
check(not (TEAM / "02-Sources/inputs/not-provided.md").exists(), "Missing-source exercise must remain missing")
check((TEAM / "04-Tasks/check-risk-card.md").is_file(), "Missing short-prompt check task")
check((P3 / "glossary.md").is_file(), "Missing practice glossary")

suite_path = TEAM / ".internal/suite.json"
check(sorted(ROOT.rglob("suite.json")) == [suite_path], "One canonical public suite")
suite = load_json(suite_path)
expected_cases = {
    "owner-unassigned": ("current-week-notes.md", "completed", "unassigned", CRITERIA),
    "owner-unknown": ("next-note.md", "completed", "unknown", CRITERIA),
    "owner-assigned": ("owner-assigned.md", "completed", "assigned", CRITERIA),
    "missing-source": ("not-provided.md", "stopped", "not_applicable", ["K01", "K05", "K06", "K07"]),
}
if isinstance(suite, dict):
    check(suite.get("suite_id") == "practice-3-risk-card" and suite.get("visibility") == "public-development",
          "Suite identity and visibility")
    cases = suite.get("cases", [])
    check(isinstance(cases, list) and all(isinstance(case, dict) for case in cases), "Invalid cases")
    cases = cases if isinstance(cases, list) and all(isinstance(case, dict) for case in cases) else []
    check([case.get("id") for case in cases] == list(expected_cases), "Descriptive case names")
    for case in cases:
        name = case.get("id")
        if name not in expected_cases:
            continue
        filename, execution, owner, required = expected_cases[name]
        check((case.get("source"), case.get("expected_execution"), case.get("expected_owner_status"))
              == ("02-Sources/inputs/" + filename, execution, owner), "Case semantics: " + name)
        check(case.get("mandatory_checks") == required, "Mandatory criteria: " + name)
        check(case.get("available_at_start") == (filename == "current-week-notes.md"), "Staged availability: " + name)
else:
    check(False, "Missing public suite")

criteria = read(TEAM / "04-Tasks/risk-card-evals/criteria.md")
check(re.findall(r"^\| (K\d+) \|", criteria, re.M) == CRITERIA, "Criteria must define seven unchanged meanings")
calibration = TEAM / "04-Tasks/risk-card-evals/calibration"
# The three judge exercises are plain, self-contained Markdown. Their key stays separate.
examples = calibration / "examples"
check(sorted(p.name for p in examples.iterdir()) == ["1.md", "2.md", "3.md"], "Three judge exercises")
cards = []
for number, original in enumerate((TEAM / "02-Sources/inputs/current-week-notes.md", P3 / "materials/new-inputs/next-note.md", None), 1):
    example = read(examples / f"{number}.md")
    task, sep, card = example.partition("## Карточка риска")
    cards.append(card)
    check(bool(sep and card) and "## Критерий" in task and "кто отвечает" in task, f"Standalone judge exercise {number}")
    check("answer-key" not in example and not re.search(r"(?im)^(?:#+ )?(?:ответ|оценка|вердикт|разбор)\b", example), f"Answer leak in exercise {number}")
    check(all(f"### {heading}" in card for heading in ("Риск", "Основание", "Возможное последствие", "Следующий шаг")), f"Card fields {number}")
    if original:
        quoted = [line[1:].removeprefix(" ") for line in task.splitlines() if line.startswith(">")]
        check(quoted == read(original).splitlines(), f"Original judge source {number}")
    else:
        check("## Исходная заметка" not in task and ">" not in task, "Missing source stays absent")
check(cards[0] == cards[2], "Same card with and without source")
key = read(calibration / "answer-key.md")
for number, verdict in enumerate(("Критерий выполнен", "Есть ошибка", "Недостаточно данных"), 1):
    check(f"| [{number}](examples/{number}.md) | {verdict} |" in key, f"Judge key {number}")
check(not list((TEAM / "04-Tasks").rglob("*.json")), "Keep machine files out of task examples")
checks_dir = ROOT / "examples/risk-card/filled-checks"
for num, name in enumerate(("current-week-notes.md", "next-note.md", "owner-assigned.md"), 1):
    body = read(checks_dir / name)
    check(f"Заметка {num} из 3" in body and "## Ожидаемый результат" in body and "Пример ошибки" in body, "Complete check " + name)
    source = TEAM / "02-Sources/inputs" / name if num == 1 else P3 / "materials/new-inputs" / name
    quote = re.search(r"^> (.+)$", body, re.M)
    check(bool(quote and quote[1] in read(source)), "Verbatim example quote " + name)
    check(len(re.findall(r"^\| [А-Я]", body, re.M)) == 8, "Seven criteria plus heading " + name)

# Participant task files contain no runnable Python helpers.
check(not list((TEAM / "04-Tasks").rglob("*.py")), "Keep executable helpers out of participant task materials")
check((TEAM / ".internal/records.py").is_file(), "Missing internal record helper")

# One portable package, installed during the practice instead of preinstalled mirrors.
portable = ROOT / "skills/improve-workflow"
for relative in ("README.md", "SKILL.md", "agents/openai.yaml", "references/acme-risk-card.md",
                 "references/process-contract.md", "references/run-plan.md", "references/evaluation-report.md", "references/worked-example.md"):
    check((portable / relative).is_file(), "Missing portable skill file: " + relative)
for client in (".agents", ".claude"):
    check(not (TEAM / client / "skills/improve-workflow").exists(), "improve-workflow must be installed during the practice")
check(not (ROOT / "tools/sync_improve_workflow.py").exists(), "Old mirror sync would silently reinstall the skill")
body = read(portable / "SKILL.md")
check(body.startswith("---\nname: improve-workflow\n") and "description:" in body, "Portable skill metadata")
check("check-risk-card" in read(portable / "references/acme-risk-card.md"), "Skill uses existing check task")
check("no_change" in body and "insufficient_data" in body and "не заменяй" in read(portable / "references/acme-risk-card.md").lower(), "Skill preserves evidence and manual acceptance")

# Public examples are separate from runnable projects. The manual path works without Python.
library = ROOT / "examples/risk-card"
for relative in ("README.md", "results-template.md", "results-example.md", "filled-checks/current-week-notes.md",
                 "filled-checks/next-note.md", "filled-checks/owner-assigned.md"):
    check((library / relative).is_file(), "Missing self-study example: " + relative)
check("не отчет о фактическом запуске" in read(library / "results-example.md"), "Illustrative example label")
check(not (ROOT / "presenter").exists(), "Do not bundle presenter materials")
check(not (TEAM / "04-Tasks/risk-card-evals/demo").exists(), "Remove obsolete long-prompt walkthrough")
for path in ROOT.rglob("*.md"):
    if ".git" in path.relative_to(ROOT).parts:
        continue
    text = read(path)
    check(re.search(r"\b(?:D01|D02|R01|S01)\b|attempts/(?:baseline|candidate)/|presenter/|workspace-templates/|risk-card-evals/demo|слайд[а-я]* \d+", text, re.I) is None,
          "Obsolete navigation or case naming: " + label(path))
route = read(P3 / "README.md")
check("Code → Download ZIP" in read(ROOT / "README.md") and "весь репозиторий" in route, "Complete download instructions")
run_prompt = "Выполни задачу risk-card по next-note.md и запиши результат в таблицу по 04-Tasks/check-risk-card.md."
check(run_prompt in route and run_prompt in read(TEAM / "00_START_HERE.md"), "Consistent second note selection")
for fragment in ("current-week-notes.md", "next-note.md", "owner-assigned.md", "Общую таблицу пока не собирай",
                 "диалог 1", "Собери результаты трех диалогов", "not-provided.md", "режиме improve", "нет Python",
                 "handoff.md", "дополни его оценку", "Выполни задачу risk-card.", "проверьте подключение"):
    check(fragment in route, "Practice workflow: " + fragment)
check("Проверь критерий" in read(calibration / "README.md"), "Judge calibration prompt")
for file in ("practices/README.md", "templates/README.md", "skills/README.md", "examples/run-log.md",
             "context-layer/04-Tasks/meeting-question.md", "context-layer/04-Tasks/check-risk-card.md",
             "practices/03-kompaniya/context-layer/04-Tasks/handoff.md", "skills/risk-card/README.md",
             "skills/risk-card/task-template.md", "skills/risk-card/example/task.md", "skills/risk-card/example/note.md"):
    check((ROOT / file).is_file(), "Missing learning material: " + file)
for project in PROJECTS:
    check((project / "02-Sources/source-register.md").is_file(), "Register entry: " + label(project))
for project in (FULL, B, TEAM):
    for client in (".agents", ".claude"):
        for relative in ("SKILL.md", "agents/openai.yaml"):
            same(ROOT / "skills/risk-card" / relative, project / client / "skills/risk-card" / relative)
check(read(ROOT / "practices/01-mir/acme-mini/sources/week-note.md").splitlines()[4] == a_lines[10], "Mini quote must match original")
check(not (MEETINGS / "02-Sources/missing.md").exists(), "Missing meeting must stay absent")
for word in ("meeting-a.md", "meeting-b.md", "missing.md"):
    check(word in read(MEETINGS / "04-Tasks/check.md"), "Decisions example input: " + word)
for helper in (TEAM / ".internal/records.py", ROOT / "tools/test_eval_records.py"):
    try:
        compile(read(helper), str(helper), "exec")
        check(True, "Helper syntax")
    except SyntaxError as error:
        check(False, f"Invalid helper: {label(helper)}: {error}")

print(f"Structural checks: {checks}; errors: {len(errors)}")
for error in errors:
    print("FAIL:", error)
if errors:
    sys.exit(1)
print("PASS: structure, UTF-8, links, source integrity, staged inputs, portable skill and prepared examples. Agent behavior NOT tested.")
