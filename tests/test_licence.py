"""epicure's licence text travels with every copy of its code (ADR-0013)."""

import subprocess
import tomllib
from pathlib import Path

import pytest

import epicure

REPO = Path(__file__).resolve().parent.parent
TEXT = (REPO / "LICENSE").read_text(encoding="utf-8")


@pytest.fixture
def project(tmp_path):
    repo = tmp_path / "project"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    for name, value in (("user.name", "Test"), ("user.email", "test@example.com")):
        subprocess.run(["git", "-C", str(repo), "config", name, value], check=True)
    return repo


def commit(repo: Path) -> None:
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "--no-verify", "-m", "setup"], check=True)


def test_the_kit_ships_the_licence_of_the_repo():
    assert "Apache License" in TEXT and "Version 2.0, January 2004" in TEXT
    assert (REPO / "kit" / "LICENSE").read_text(encoding="utf-8") == TEXT


def test_pyproject_states_the_licence():
    data = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert data["license"] == "Apache-2.0" and data["license-files"] == ["LICENSE"]


def test_init_installs_the_licence_inside_epicure_only(project):
    done, _ = epicure.init(project, "missing")
    assert "created  .epicure/LICENSE" in done
    assert (project / ".epicure" / "LICENSE").read_text(encoding="utf-8") == TEXT
    assert not (project / "LICENSE").exists()


def test_upgrade_adds_the_licence_to_a_copy_without_one_and_leaves_the_projects_own(project):
    (project / "LICENSE").write_text("the project's own terms\n")
    epicure.init(project, "missing")
    (project / ".epicure" / "LICENSE").unlink()
    commit(project)
    done, problems = epicure.upgrade(project)
    assert problems == [] and "created  .epicure/LICENSE" in done
    assert (project / ".epicure" / "LICENSE").read_text(encoding="utf-8") == TEXT
    assert (project / "LICENSE").read_text() == "the project's own terms\n"


def test_a_vendored_copy_can_install_another_project(project, tmp_path):
    """init run from a project's own copy finds the licence there too."""
    epicure.init(project, "missing")
    other = tmp_path / "other"
    subprocess.run(["git", "init", "-q", "-b", "main", str(other)], check=True)
    subprocess.run(["python3", str(project / ".epicure" / "epicure.py"), "--root", str(other), "init", "--remote",
                    "missing"], capture_output=True)
    assert (other / ".epicure" / "LICENSE").read_text(encoding="utf-8") == TEXT
