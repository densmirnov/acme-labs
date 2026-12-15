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
TEMPLATE = ROOT / "tools/workspace-templates/context-layer"
PROJECTS = (FULL, A, B, TEAM, TEMPLATE)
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


def links(path, content):
    # Check relative Markdown targets, not external URLs or heading anchors.
    for target in re.findall(r"\]\(([^\s)]+)\)", content):
        target = urllib.parse.unquote(target.split("#", 1)[0])
        if not target or urllib.parse.urlsplit(target).scheme:
            continue
        dest = (path.parent / target).resolve()
        check(dest.is_relative_to(ROOT) and dest.exists(), f"Broken relative link: {label(path)} -> {target}")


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

suite_path = TEAM / "04-Tasks/risk-card-evals/suite.json"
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
payloads = {path.stem: load_json(path) for path in (calibration / "payloads").glob("*.json")}
check(set(payloads) == {"note-and-card-a", "note-and-card-b", "card-without-note"}, "Three descriptive judge examples")
for name, payload in payloads.items():
    check(isinstance(payload, dict), "Invalid judge payload: " + name)
    if not isinstance(payload, dict):
        continue
    check(payload.get("evaluation_id") == name and payload.get("artifact_type") == "illustrative_fixture", "Judge fixture label: " + name)
    check(isinstance(payload.get("criteria"), list) and bool(payload["criteria"]) and payload["criteria"][0].get("criterion") == "K04" and bool(payload["criteria"][0].get("text")), "Standalone criterion in judge payload: " + name)
    check(payload.get("criteria_version") == "1.1.0", "Judge criteria version: " + name)
    check(payload.get("criterion_ids") == ["K04"] and not {"checks", "verdict", "expected_verdict", "answer_key"}.intersection(payload), "No answer key in payload: " + name)
    source = payload.get("source")
    if name == "card-without-note":
        check(source is None, "Missing evidence must remain absent for the judge")
    elif isinstance(source, dict):
        filename = Path(source.get("path", "")).name
        original = TEAM / "02-Sources/inputs" / filename if filename == "current-week-notes.md" else P3 / "materials/new-inputs" / filename
        check(source.get("text") == read(original), "Judge source exact copy: " + name)
    else:
        check(False, "Judge source not found: " + name)
if all(isinstance(payloads.get(name), dict) for name in ("note-and-card-a", "card-without-note")):
    check(payloads["note-and-card-a"].get("output") == payloads["card-without-note"].get("output"), "Missing-evidence example uses same card")
key = read(calibration / "answer-key.md")
for name, verdict in (("note-and-card-a", "pass"), ("note-and-card-b", "fail"), ("card-without-note", "insufficient_data")):
    check(f"| {name} | `{verdict}` |" in key, "Judge key: " + name)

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

# The public participant route is short; prepared show files live in a single separate folder.
presenter = ROOT / "presenter/practice-03"
for relative in ("README.md", "results-template.md", "results-example.md", "judge-preparation.md",
                 "filled-checks/current-week-notes.md", "filled-checks/next-note.md", "filled-checks/owner-assigned.md"):
    check((presenter / relative).is_file(), "Missing prepared show file: " + relative)
for name in ("05-start", "10-run", "11-check-judge", "11-assess", "12-parallel", "13-collect", "14-install", "15-improve"):
    check("```text\n" in read(presenter / "prompts" / (name + ".md")), "Missing short prompt: " + name)
check("не отчет о фактическом запуске" in read(presenter / "results-example.md"), "Prepared table must be clearly labeled")
check(not (TEAM / "04-Tasks/risk-card-evals/demo").exists(), "Remove obsolete long-prompt walkthrough")
entries = [ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "docs/REFERENCE.md", P3 / "README.md", P3 / "AGENTS.md", TEAM / "AGENTS.md", TEAM / "00_START_HERE.md"]
entries += list((TEAM / "04-Tasks").rglob("*.md")) + list(portable.rglob("*.md")) + list(presenter.rglob("*.md"))
for path in entries:
    text = read(path)
    check(re.search(r"\b(?:D01|D02|R01|S01)\b|attempts/(?:baseline|candidate)/", text) is None,
          "Obsolete case addressing or run tree: " + label(path))
    check("risk-card-evals/demo" not in text, "Obsolete navigation: " + label(path))
check("Code → Download ZIP" in read(ROOT / "README.md") and "весь репозиторий" in read(P3 / "README.md"), "Complete download instructions")
check("общую таблицу пока не собирай" in read(presenter / "prompts/12-parallel.md"), "Parallel workers do not build the common table")
check("Собери результаты" in read(presenter / "prompts/13-collect.md"), "Separate collection step")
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
