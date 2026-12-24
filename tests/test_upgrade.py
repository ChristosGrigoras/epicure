"""epicure upgrade replaces a project's copy as a whole and keeps the project's edits (ADR-0005)."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import epicure

REPO = Path(__file__).resolve().parent.parent


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=check, capture_output=True, text=True)


@pytest.fixture(autouse=True)
def bytecode_on(monkeypatch):
    """Python writes its cache unless told not to, as on CI; a developer's PYTHONDONTWRITEBYTECODE would hide leftovers."""
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)


def run(script: Path, repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), "--root", str(repo), *args], capture_output=True, text=True)


@pytest.fixture
def older(tmp_path):
    """An older epicure: kit/ and templates/ as now, but with one module changed, one module the newer
    version dropped, one template different, and a MANIFEST that matches all of that."""
    root = tmp_path / "older-epicure"
    shutil.copytree(REPO / "kit", root / "kit", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(REPO / "templates", root / "templates")
    git_module = root / "kit" / "_epicure" / "git.py"
    git_module.write_text(git_module.read_text() + "\n# older\n")
    (root / "kit" / "_epicure" / "dropped.py").write_text('"""Gone in the newer version."""\n')
    (root / "templates" / "task.md").write_text((root / "templates" / "task.md").read_text() + "\nolder\n")
    (root / "kit" / "MANIFEST").write_text("\n".join(epicure.manifest_lines(root / "kit")) + "\n")
    return root / "kit" / "epicure.py"


@pytest.fixture
def project(tmp_path, older):
    """A project set up and committed with the older epicure."""
    repo = tmp_path / "project"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    (repo / "README.md").write_text("# Project\n")
    run(older, repo, "init", "--remote", "missing")
    (repo / "work" / "P-0001-adopt.md").write_text("---\nid: P-0001\ntype: plan\nstatus: draft\ntitle: Adopt\n---\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "P-0001: adopt epicure")
    return repo


def test_the_code_is_replaced_as_a_whole(project):
    done, problems = epicure.upgrade(project)
    assert problems == []
    vendored = project / ".epicure"
    assert epicure.check_manifest(vendored) == []
    assert (vendored / "MANIFEST").read_text() == (REPO / "kit" / "MANIFEST").read_text()
    assert "updated  .epicure/_epicure/git.py" in done and "updated  .epicure/MANIFEST" in done
    assert "updated  .epicure/_epicure/cli.py" not in done  # unchanged files are not listed


def test_a_dropped_module_is_removed(project):
    done, _ = epicure.upgrade(project)
    assert not (project / ".epicure" / "_epicure" / "dropped.py").exists()
    assert "removed  .epicure/_epicure/dropped.py" in done


def test_an_edited_template_is_kept_and_listed(project):
    task = project / ".epicure" / "templates" / "task.md"
    before = task.read_text()
    done, _ = epicure.upgrade(project)
    assert task.read_text() == before
    assert any(line.startswith("differs  .epicure/templates/task.md: yours is kept") for line in done)


def test_a_missing_template_and_workflow_are_added(project):
    (project / ".epicure" / "templates" / "spike.md").unlink()
    (project / ".github" / "workflows" / "epicure.yml").unlink()
    git(project, "commit", "-q", "-a", "--no-verify", "-m", "P-0001: drop two files")
    done, _ = epicure.upgrade(project)
    assert "created  .epicure/templates/spike.md" in done and "created  .github/workflows/epicure.yml" in done


def test_the_agents_section_and_hook_are_refreshed(project):
    agents = project / "AGENTS.md"
    agents.write_text(agents.read_text().replace("GOV-001 Every change", "GOV-001 Old wording"))
    hook = Path(git(project, "rev-parse", "--absolute-git-dir").stdout.strip()) / "hooks" / "commit-msg"
    hook.write_text(hook.read_text() + "# older\n")
    git(project, "commit", "-q", "-a", "--no-verify", "-m", "P-0001: older wording")
    done, _ = epicure.upgrade(project)
    assert "GOV-001 Every change" in agents.read_text() and "updated  AGENTS.md section" in done
    assert hook.read_text() == epicure.HOOK and "created  commit-msg hook" in done


def test_the_upgraded_project_runs_and_commits(project):
    epicure.upgrade(project)
    git(project, "add", ".")
    committed = git(project, "commit", "-q", "-m", "P-0001: upgrade epicure", check=False)
    assert committed.returncode == 0, committed.stderr
    assert run(project / ".epicure" / "epicure.py", project, "check").returncode == 0


def test_a_second_upgrade_changes_nothing(project):
    epicure.upgrade(project)
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "P-0001: upgrade epicure")
    result = run(REPO / "kit" / "epicure.py", project, "upgrade")
    assert result.returncode == 0, result.stderr
    assert "kept     .epicure/ code: it is already this version" in result.stdout
    assert "Next:" not in result.stdout and git(project, "status", "--porcelain").stdout == ""


def test_the_command_prints_the_next_step(project):
    result = run(REPO / "kit" / "epicure.py", project, "upgrade")
    assert result.returncode == 0, result.stderr
    assert "Next: review the changes" in result.stdout


def test_the_next_step_shows_added_files_too(project):
    """git diff alone misses a module the upgrade added, so the hint names git status as well."""
    (project / ".epicure" / "_epicure" / "upgrade.py").unlink()  # as if the older copy predates it
    git(project, "commit", "-q", "-a", "--no-verify", "-m", "P-0001: older copy without upgrade.py")
    result = run(REPO / "kit" / "epicure.py", project, "upgrade")
    assert "created  .epicure/_epicure/upgrade.py" in result.stdout
    assert "git status" in result.stdout.split("Next:", 1)[1]


def test_uncommitted_changes_in_the_copy_are_refused(project):
    (project / ".epicure" / "templates" / "bug.md").write_text("half-done edit\n")
    result = run(REPO / "kit" / "epicure.py", project, "upgrade")
    assert result.returncode == 1 and ".epicure/ has uncommitted changes" in result.stderr
    assert (project / ".epicure" / "templates" / "bug.md").read_text() == "half-done edit\n"
    assert "# older" in (project / ".epicure" / "_epicure" / "git.py").read_text()


def test_a_project_without_epicure_is_refused(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    done, problems = epicure.upgrade(tmp_path)
    assert done == [] and "no .epicure/ to upgrade" in problems[0] and "epicure init" in problems[0]


def test_running_the_projects_own_copy_is_refused(project):
    result = run(project / ".epicure" / "epicure.py", project, "upgrade")
    assert result.returncode == 1 and "this is the project's own copy" in result.stderr
    assert "python3 ~/epicure/kit/epicure.py upgrade" in result.stderr


def test_not_a_git_repo_is_refused(tmp_path):
    done, problems = epicure.upgrade(tmp_path)
    assert done == [] and "is not a git repository" in problems[0]


def test_running_epicure_leaves_no_cache_in_the_copy(project):
    """The hook has run (the fixture committed through it); nothing untracked is left behind."""
    assert run(project / ".epicure" / "epicure.py", project, "check").returncode == 0
    assert not list((project / ".epicure").rglob("__pycache__"))
    assert git(project, "status", "--porcelain").stdout == ""


def test_a_cache_left_by_an_older_copy_is_ignored_and_removed(project):
    """Copies from before the fix wrote __pycache__ into .epicure/_epicure/."""
    cache = project / ".epicure" / "_epicure" / "__pycache__"
    cache.mkdir()
    (cache / "git.cpython-312.pyc").write_bytes(b"old")
    done, problems = epicure.upgrade(project)
    assert problems == [] and not cache.exists()


def test_upgrade_warns_about_an_ignored_file_too(project):
    """upgrade writes files the same way init does, so it warns the same way."""
    git(project, "rm", "-q", "--cached", ".epicure/MANIFEST")  # as in a project whose .gitignore hid it
    (project / ".gitignore").write_text("MANIFEST\n")
    git(project, "add", ".gitignore")
    git(project, "commit", "-q", "-m", "P-0001: ignore the manifest")
    done, problems = epicure.upgrade(project)
    assert problems == []
    assert any(line.startswith("warning  .epicure/MANIFEST is ignored by git") for line in done)


def test_upgrade_reports_the_versions_it_replaced_and_installed(project):
    """A copy from before versions is unknown; a copy with one says both."""
    entry = project / ".epicure" / "epicure.py"
    entry.write_text("".join(line for line in entry.read_text().splitlines(keepends=True)
                             if not line.startswith("VERSION = ")))
    git(project, "add", "-A")
    git(project, "commit", "-q", "--no-verify", "-m", "P-0001: an older copy, without a version")
    done, problems = epicure.upgrade(project)
    assert problems == []
    assert f"version  unknown -> {epicure.VERSION}" in done
    git(project, "add", "-A")
    git(project, "commit", "-q", "--no-verify", "-m", "P-0001: upgrade")
    done, _ = epicure.upgrade(project)
    assert f"version  {epicure.VERSION} -> {epicure.VERSION}" in done
