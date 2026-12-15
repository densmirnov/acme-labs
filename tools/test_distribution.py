"""Verify the ZIP of the Git index, including hidden files. Never edit the user's working copy."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def fingerprint(root):
    return {p.relative_to(root): hashlib.sha256(p.read_bytes()).digest()
            for p in root.rglob("*") if p.is_file()}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        bundle = base / "acme.zip"
        if len(sys.argv) > 1:
            bundle = Path(sys.argv[1]).resolve()
        else:
            tree = subprocess.check_output(["git", "write-tree"], cwd=ROOT, text=True).strip()
            subprocess.run(["git", "archive", "--format=zip", "--prefix=acme-labs/",
                            f"--output={bundle}", tree], cwd=ROOT, check=True)
        unzip = base / "unpacked"
        with zipfile.ZipFile(bundle) as z:
            assert z.testzip() is None, "Damaged ZIP"
            z.extractall(unzip)
        kit, = unzip.iterdir()
        subprocess.run([sys.executable, "tools/check_reference.py"], cwd=kit, check=True)
        before = fingerprint(kit)
        subprocess.run([sys.executable, "tools/sync_risk_card.py"], cwd=kit, check=True)
        assert before == fingerprint(kit), "Synchronizing a release must change nothing"
        for client in (".agents", ".claude"):
            project = base / ("new project " + client)
            shutil.copytree(kit / "templates/context-layer", project)
            for name in ("risk-card", "improve-workflow"):
                package = kit / "skills" / name
                dest = project / client / "skills" / name
                shutil.copytree(package, dest)
                assert fingerprint(package) == fingerprint(dest)
                assert (dest / "SKILL.md").is_file()
            assert not (project / ".internal").exists()
            assert not (project / "04-Tasks/risk-card.md").exists()
        p3 = kit / "practices/03-kompaniya"
        team = base / "practice 3"
        shutil.copytree(p3 / "context-layer", team)
        assert len(list((team / "02-Sources/inputs").iterdir())) == 1
        for name in ("next-note.md", "owner-assigned.md"):
            shutil.copyfile(p3 / "materials/new-inputs" / name, team / "02-Sources/inputs" / name)
        assert len(list((team / "02-Sources/inputs").iterdir())) == 3
        assert not (team / "02-Sources/inputs/not-provided.md").exists()
        subprocess.run([sys.executable, "tools/test_eval_records.py"], cwd=kit, check=True)
        print(f"PASS: ZIP, {len(before)} files, two client layouts, synchronized skills, staged inputs and record tests")


if __name__ == "__main__":
    main()
