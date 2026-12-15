"""Synchronize the runtime entry and client metadata only. Examples stay outside active projects."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ("context-layer", "practices/02-ya/02-with-skill", "practices/03-kompaniya/context-layer")
FILES = ("SKILL.md", "agents/openai.yaml")


def sync():
    for project in PROJECTS:
        for folder in (".agents", ".claude"):
            for name in FILES:
                target = ROOT / project / folder / "skills/risk-card" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / "skills/risk-card" / name, target)


if __name__ == "__main__":
    sync()
