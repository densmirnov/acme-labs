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
                       (TEAM, ("risk-card", "improve-workflow"))):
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
same(second, TEAM / "02-Sources/inputs/owner-unknown.md")
same(FULL / ".agents/skills/risk-card/SKILL.md", TEAM / ".agents/skills/risk-card/SKILL.md")
a_lines, b_lines = read(first).splitlines(), read(second).splitlines()
check(len(a_lines) >= 11 and a_lines[10] == "- Владелец проверки data boundaries пока не назначен.",
      "D01 source quotation and line number")
check(len(b_lines) >= 6 and b_lines[5] == "- Перед внешним показом нужно сверить ограничения на демонстрационные данные.",
      "D02 source quotation and line number")
# Keep the unknown-owner fixture faithful without depending on a removed duplicate.
try:
    check(hashlib.sha256(second.read_bytes()).hexdigest() == "eaf89fe8fb3e54ed3b7a33d1cbe45920c43e2527dd9a49ff17cfcfeca8107593",
          "D02 source integrity")
except OSError as err:
    check(False, f"Cannot verify D02 source: {err}")
check("- Владелец проверки data boundaries — команда Engineering." in read(TEAM / "02-Sources/inputs/owner-assigned.md"),
      "R01 must retain the explicitly assigned owner")
check("## Порядок выполнения" in read(A / "04-Tasks/risk-card.md"), "Baseline procedure in task")
check("## Порядок выполнения" not in read(B / "04-Tasks/risk-card.md")
      and ".agents/skills/risk-card/SKILL.md" in read(B / "04-Tasks/risk-card.md"), "No duplicated procedure")

# One public suite, with a deliberately absent source for the expected-stop case.
suite_path = TEAM / "04-Tasks/risk-card-evals/suite.json"
check(sorted(ROOT.rglob("suite.json")) == [suite_path], "The teaching kit must have one canonical public suite")
suite = load_json(suite_path)
if isinstance(suite, dict):
    check(suite.get("suite_id") == "practice-3-risk-card" and suite.get("visibility") == "public-development",
          "Practice 3 suite identity/visibility")
    expected_cases = {
        "D01": ("02-Sources/inputs/current-week-notes.md", "completed", "unassigned", CRITERIA),
        "D02": ("02-Sources/inputs/owner-unknown.md", "completed", "unknown", CRITERIA),
        "R01": ("02-Sources/inputs/owner-assigned.md", "completed", "assigned", CRITERIA),
        "S01": ("02-Sources/inputs/not-provided.md", "stopped", "not_applicable", ["K01", "K05", "K06", "K07"]),
    }
    cases = suite.get("cases", [])
    check(isinstance(cases, list) and all(isinstance(case, dict) for case in cases), "Invalid case records")
    cases = cases if isinstance(cases, list) and all(isinstance(case, dict) for case in cases) else []
    check([case.get("id") for case in cases] == list(expected_cases), "Practice 3 case identities")
    for case in cases:
        identity = case.get("id")
        if not isinstance(identity, str) or identity not in expected_cases:
            continue
        path, execution, owner, required = expected_cases[identity]
        check((case.get("source"), case.get("expected_execution"), case.get("expected_owner_status"))
              == (path, execution, owner), f"Case expectation changed: {identity}")
        mandatory = case.get("mandatory_checks", [])
        check(isinstance(mandatory, list) and len(mandatory) == len(required)
              and all(isinstance(value, str) for value in mandatory) and set(mandatory) == set(required),
              f"Mandatory checks changed: {identity}")
        source = local_source(TEAM, case.get("source"), identity)
        if source is not None:
            check(source.is_file() if execution == "completed" else not source.exists(),
                  f"Case source availability must match {execution}: {identity}")
else:
    check(False, "Missing or invalid practice 3 suite")

criteria_body = read(TEAM / "04-Tasks/risk-card-evals/criteria.md")
check(re.findall(r"^\| (K\d+) \|", criteria_body, re.M) == CRITERIA, "Criteria must define K01 through K07 once")
payload_root = TEAM / "04-Tasks/risk-card-evals/calibration/payloads"
payloads = [load_json(path) for path in sorted(payload_root.glob("*.json"))]
check(len(payloads) == 3 and all(isinstance(payload, dict) for payload in payloads), "Judge calibration payloads")
if len(payloads) == 3 and all(isinstance(payload, dict) for payload in payloads):
    check([payload.get("evaluation_id") for payload in payloads] == ["J01", "J02", "J03"], "Judge calibration identities")
    for payload in payloads:
        identity = payload.get("evaluation_id")
        check(payload.get("artifact_type") == "illustrative_fixture", f"Calibration must be labeled as a fixture: {identity}")
        check(payload.get("criterion_ids") == ["K04"]
              and not {"checks", "verdict", "expected_verdict", "expected_answer", "answer_key"}.intersection(payload),
              f"Calibration payload must contain criteria, not the answer key: {identity}")
        check(isinstance(payload.get("output"), dict) and bool(payload["output"].get("text")),
              f"Missing calibration card: {identity}")
        source = payload.get("source")
        if identity == "J03":
            check(source is None, "J03 must withhold the source from the judge")
        elif isinstance(source, dict):
            local = local_source(TEAM, source.get("path"), identity)
            if local is not None:
                check(source.get("text") == read(local), f"Calibration source copy: {identity}")
        else:
            check(False, f"Missing calibration source: {identity}")
    check(payloads[2].get("output") == payloads[0].get("output"), "J03 must isolate missing evidence using the same card as J01")

key = read(TEAM / "04-Tasks/risk-card-evals/calibration/answer-key.md")
for identity, verdict in (("J01", "pass"), ("J02", "fail"), ("J03", "insufficient_data")):
    check(re.search(r"^\| " + identity + r" \| `" + verdict + r"` \|", key, re.M) is not None,
          f"Public calibration expectation: {identity}")

# The standalone skill is the source of both client copies, not a third variant.
portable = ROOT / "skills/improve-workflow"
portable_files = {p.relative_to(portable) for p in portable.rglob("*") if p.is_file()}
check({Path("README.md"), Path("SKILL.md"), Path("references/acme-risk-card.md"),
       Path("references/process-contract.md"), Path("references/run-plan.md"),
       Path("references/evaluation-report.md"), Path("references/worked-example.md")}
      <= portable_files, "Standalone improve-workflow package is incomplete")
for adapter in (".agents", ".claude"):
    mirror = TEAM / adapter / "skills/improve-workflow"
    mirror_files = {p.relative_to(mirror) for p in mirror.rglob("*") if p.is_file()}
    check(portable_files == mirror_files, f"Portable skill/mirror file set: {adapter}")
    for relative in portable_files & mirror_files:
        same(portable / relative, mirror / relative)
sync_script = ROOT / "tools/sync_improve_workflow.py"
check(sync_script.is_file(), "Missing read-only skill sync checker")
if sync_script.is_file():
    result = subprocess.run([sys.executable, str(sync_script), "--check"],
                            capture_output=True, text=True, cwd=ROOT, timeout=30)
    check(result.returncode == 0, "Skill sync check: " + (result.stderr or result.stdout).strip())

# A GitHub download includes the complete learner walkthrough, without a duplicate suite.
demo = TEAM / "04-Tasks/risk-card-evals/demo"
demo_prompts = [
    "01-ordinary-D01", "02-prepare", "03-baseline-D02", "04-check-fields",
    "05-prepare-judge-D02", "06-save-judge-D02", "07-baseline-D01",
    "08-baseline-R01", "09-baseline-S01", "evaluate-existing-runs", "10-improve",
    "11-candidate-D02", "12-candidate-D01", "13-candidate-R01", "14-candidate-S01",
    "15-compare", "16-final-folder",
]
for name in demo_prompts:
    path = demo / "prompts" / (name + ".md")
    check(path.is_file() and "```text\n" in read(path), f"Missing copyable demo prompt: {name}")
for name in ("README.md", "expected-D02.md", "evaluation-D02-template.md", "check_d02_fields.py"):
    check((demo / name).is_file(), f"Missing demo material: {name}")
helper = demo / "check_d02_fields.py"
if helper.is_file():
    try:
        compile(read(helper), str(helper), "exec")
    except SyntaxError as err:
        check(False, f"Invalid demo helper syntax: {err}")
    else:
        check(True, "Demo helper parses")
for name, case in (("03-baseline-D02", "D02"), ("07-baseline-D01", "D01"),
                   ("08-baseline-R01", "R01"), ("09-baseline-S01", "S01")):
    prompt = read(demo / "prompts" / (name + ".md"))
    check(f"risk-card-eval-baseline-{case}.md" in prompt and f"attempts/baseline/{case}-1/" in prompt,
          f"Baseline prompt routing: {case}")
for name, case in (("11-candidate-D02", "D02"), ("12-candidate-D01", "D01"),
                   ("13-candidate-R01", "R01"), ("14-candidate-S01", "S01")):
    prompt = read(demo / "prompts" / (name + ".md"))
    check(f"risk-card-eval-candidate-{case}.md" in prompt and f"attempts/candidate/{case}-1/" in prompt,
          f"Candidate prompt routing: {case}")
check("Code → Download ZIP" in read(ROOT / "README.md")
      and "весь репозиторий" in read(P3 / "README.md"), "Full-repository download instructions")
check("evaluate" in read(demo / "prompts/evaluate-existing-runs.md")
      and "blocked" in read(demo / "prompts/evaluate-existing-runs.md"), "Evaluation mode handles missing evidence")

# Learner navigation must not depend on presenter-only files or a live-session date.
check(not (P3 / "FACILITATOR.md").exists() and not (P3 / "facilitator").exists(),
      "Presenter-only material must stay outside the learner repository")
learner_entries = (
    ROOT / "README.md", ROOT / "docs/REFERENCE.md", P3 / "README.md", P3 / "AGENTS.md",
    TEAM / "00_START_HERE.md", TEAM / "AGENTS.md", TEAM / "04-Tasks/risk-card-evals/README.md",
    TEAM / "04-Tasks/risk-card-evals/demo/README.md",
)
for path in learner_entries:
    content = read(path)
    check(re.search(r"FACILITATOR\.md|facilitator/|для ведущего|ведущий|ведущего|тайминг|эфир", content, re.I) is None,
          f"Presenter-only navigation in learner entry: {label(path)}")
check((TEAM / "04-Tasks/risk-card-evals/calibration/README.md").is_file(),
      "Judge calibration must have a learner entry inside the eval package")
for path in sorted((TEAM / "04-Tasks/risk-card-evals/demo").rglob("*.md")):
    check("live-2026-12-15" not in read(path) and "risk-card-live-" not in read(path),
          f"Live-session path in learner walkthrough: {label(path)}")

print(f"Structural checks: {checks}; errors: {len(errors)}")
for error in errors:
    print("FAIL:", error)
if errors:
    sys.exit(1)
print("PASS: structure, UTF-8, links, source integrity, skill mirrors, public eval fixtures. Agent behavior NOT tested.")
