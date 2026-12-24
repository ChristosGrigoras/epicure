"""upgrade works from this version and from every tagged one since the first public release, 0.3.0 (ADR-0012)."""

import io
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

import epicure

REPO = Path(__file__).resolve().parent.parent


def tag_exists(tag: str) -> bool:
    return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"],
                          capture_output=True).returncode == 0


def released_versions() -> list[str]:
    """Every version CHANGELOG.md has a section for. The one being released now has no tag until its pull
    request merges (ADR-0011), so it is left out until it does; every older one must have its tag."""
    headings = re.findall(r"^## (\d+\.\d+\.\d+) - ", (REPO / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    return [v for v in headings if v != epicure.VERSION or tag_exists(f"v{v}")]


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def extract_tag(tag: str, into: Path) -> Path:
    """The kit and templates of a tagged release, as a folder to run that version from."""
    archive = subprocess.run(["git", "-C", str(REPO), "archive", tag, "kit", "templates"], capture_output=True)
    assert archive.returncode == 0, (f"tag {tag} is not in this checkout, so upgrade from it cannot be tested: "
                                     f"{archive.stderr.decode().strip()}. Fetch the tags (CI uses fetch-depth: 0).")
    into.mkdir()
    tarfile.open(fileobj=io.BytesIO(archive.stdout)).extractall(into, filter="data")
    return into / "kit" / "epicure.py"


def test_the_first_public_release_is_in_the_changelog():
    assert re.search(r"^## 0\.3\.0 - ", (REPO / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)


@pytest.mark.parametrize("version", ["this checkout", *released_versions()])
def test_a_project_set_up_with_an_earlier_copy_upgrades_and_runs(tmp_path, monkeypatch, version):
    """This checkout is always one of the versions, so the path is tested even before a first tag exists."""
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    if version == "this checkout":
        version = epicure.VERSION
        for folder in ("kit", "templates"):
            shutil.copytree(REPO / folder, tmp_path / "old" / folder, ignore=shutil.ignore_patterns("__pycache__"))
        old = tmp_path / "old" / "kit" / "epicure.py"
    else:
        old = extract_tag(f"v{version}", tmp_path / "old")
    project = tmp_path / "project"
    subprocess.run(["git", "init", "-q", "-b", "main", str(project)], check=True)
    git(project, "config", "user.email", "test@example.com")
    git(project, "config", "user.name", "Test")
    (project / "README.md").write_text("# Project\n")
    # the remote does not exist, so init says it could not start the counters; the setup is otherwise complete
    subprocess.run([sys.executable, str(old), "--root", str(project), "init", "--remote", "missing"],
                   capture_output=True)
    (project / "work" / "P-0001-adopt.md").write_text(
        "---\nid: P-0001\ntype: plan\nstatus: draft\ntitle: Adopt\n---\n")
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "P-0001: adopt epicure")

    done, problems = epicure.upgrade(project)

    assert problems == []
    assert f"version  {version} -> {epicure.VERSION}" in done
    vendored = project / ".epicure" / "epicure.py"
    shown = subprocess.run([sys.executable, str(vendored), "--version"], capture_output=True, text=True)
    assert shown.stdout.strip() == f"epicure {epicure.VERSION}"
    assert (project / ".epicure" / "LICENSE").read_text(encoding="utf-8") == (REPO / "LICENSE").read_text(encoding="utf-8")
    checked = subprocess.run([sys.executable, str(vendored), "--root", str(project), "check"],
                             capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
    git(project, "add", ".")
    committed = subprocess.run(["git", "-C", str(project), "commit", "-q", "--allow-empty", "-m", "P-0001: upgrade epicure"],
                               capture_output=True, text=True)
    assert committed.returncode == 0, committed.stderr
