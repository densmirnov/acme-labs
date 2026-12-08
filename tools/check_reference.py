#!/usr/bin/env python3
"""Read-only structural acceptance of the AI Native reference. No agent runs."""
from pathlib import Path
import re
import sys
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
P2 = ROOT / "practices/02-ya"
A = P2 / "01-before-skill"
B = P2 / "02-with-skill"
FULL = ROOT / "context-layer"
TEAM = ROOT / "practices/03-kompaniya/context-layer"
TEMPLATE = ROOT / "tools/workspace-templates/context-layer"
FOLDERS = ("01-Context", "02-Sources", "03-Representations", "04-Tasks", "05-Runs")
errors = []
checks = 0

def check(ok, message):
    global checks
    checks += 1
    if not ok:
        errors.append(message)

def read(path):
    try:
        data = path.read_bytes()
        text = data.decode("utf-8", errors="strict")
        check(not data.startswith(b"\xef\xbb\xbf") and "\ufffd" not in text and "\x00" not in text,
              f"UTF-8/BOM/content: {path.relative_to(ROOT)}")
        return text
    except (OSError, UnicodeError) as err:
        errors.append(f"Cannot read {path}: {err}")
        return ""

def same(a, b):
    try:
        check(a.read_bytes() == b.read_bytes(), f"Byte mismatch: {a.relative_to(ROOT)} vs {b.relative_to(ROOT)}")
    except OSError as err:
        errors.append(str(err))

def links(path, content):
    # Check relative Markdown link targets, not external URLs or heading anchors.
    for target in re.findall(r"\]\(([^\s)]+)\)", content):
        target = urllib.parse.unquote(target.split("#", 1)[0])
        if not target or urllib.parse.urlsplit(target).scheme:
            continue
        dest = (path.parent / target).resolve()
        check(dest.is_relative_to(ROOT) and dest.exists(), f"Broken relative link: {path.relative_to(ROOT)} -> {target}")

def skill(root, name):
    a = root / ".agents/skills" / name / "SKILL.md"
    c = root / ".claude/skills" / name / "SKILL.md"
    check(a.is_file() and c.is_file(), f"Missing client skill {root.relative_to(ROOT)}:{name}")
    same(a, c)
    body = read(a)
    check(body.startswith("---\n") and re.search(r"^name: " + re.escape(name) + r"$", body, re.M)
          and re.search(r"^description: .+", body, re.M), f"Invalid skill metadata: {a}")

for project in (FULL, A, B, TEAM, TEMPLATE):
    for name in ("00_START_HERE.md", "AGENTS.md"):
        check((project / name).is_file(), f"Missing entry: {project.relative_to(ROOT)}/{name}")
    for name in FOLDERS:
        check((project / name / "README.md").is_file(), f"Missing section: {project.relative_to(ROOT)}/{name}")
    check(read(project / "CLAUDE.md").strip() == "@AGENTS.md", f"Claude import: {project.relative_to(ROOT)}")

for project in (A, B, TEAM, TEMPLATE):
    for path in project.rglob("*.md"):
        content = read(path)
        links(path, content)
    check((project / "05-Runs").is_dir() and sorted(p.name for p in (project / "05-Runs").iterdir()) == ["README.md"],
          f"Fresh fixture contains non-instruction run artifacts: {project.relative_to(ROOT)}")
for path in (ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "docs/REFERENCE.md", P2 / "README.md", P2 / "ACCEPTANCE.md",
             FULL / "AGENTS.md", FULL / "04-Tasks/risk-card.md", FULL / "04-Tasks/weekly_launch_update.md",
             FULL / "04-Tasks/weekly-launch-update/README.md",
             FULL / ".agents/skills/weekly-launch-update/SKILL.md",
             FULL / ".agents/skills/risk-card/SKILL.md",
             FULL / "04-Tasks/weekly-launch-update/skill/SKILL.md"):
    links(path, read(path))
check(not (A / ".agents").exists() and not (A / ".claude").exists(), "Baseline must be without project skills")
for project, names in ((FULL, ("risk-card", "weekly-launch-update")), (B, ("risk-card",))):
    for name in names:
        skill(project, name)
first = FULL / "02-Sources/inputs/current-week-notes.md"
second = P2 / "sources/next-note.md"
for root in (A, B):
    same(first, root / "02-Sources/inputs/current-week-notes.md")
    task = read(root / "04-Tasks/risk-card.md")
    check("Активный источник: 02-Sources/inputs/current-week-notes.md." in task
          and "05-Runs/run-NN.md" in task, f"Contract parameters: {root.relative_to(ROOT)}")
    check("04-Tasks/risk-card.md" in read(root / "AGENTS.md"), f"Task route: {root.relative_to(ROOT)}")
    check("Выполни задачу risk-card" in read(root / "00_START_HERE.md"), f"Short command: {root.relative_to(ROOT)}")
same(second, B / "02-Sources/inputs/next-note.md")
a_lines, b_lines = read(first).splitlines(), read(second).splitlines()
check(len(a_lines) >= 11 and a_lines[10] == "- Владелец проверки data boundaries пока не назначен.", "First note line 11")
check(len(b_lines) >= 6 and b_lines[5] == "- Перед внешним показом нужно сверить ограничения на демонстрационные данные.", "Next note line 6")
check("## Порядок выполнения" in read(A / "04-Tasks/risk-card.md"), "Baseline procedure in task")
check("## Порядок выполнения" not in read(B / "04-Tasks/risk-card.md")
      and ".agents/skills/risk-card/SKILL.md" in read(B / "04-Tasks/risk-card.md"), "No duplicated procedure")
for name in ("approved-launch-goal.md", "current-week-notes.md", "handoff-note.md"):
    same(ROOT / "practices/03-kompaniya/sources" / name, TEAM / "02-Sources/inputs" / name)
print(f"Structural checks: {checks}; errors: {len(errors)}")
for error in errors:
    print("FAIL:", error)
if errors:
    sys.exit(1)
print("PASS: structure, UTF-8, links, source integrity, skill mirrors. Agent behavior NOT tested.")
