"""Refusing `git commit --amend` of a closing commit says how to amend it.

git does not tell the commit-msg hook that a commit is an amend, so the hook cannot accept one without
also accepting a new commit on a task that was just closed. It keeps refusing, and says what to do.
"""

import subprocess
from pathlib import Path

import pytest

import epicure


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=check, capture_output=True, text=True)


def set_status(path: Path, status: str) -> None:
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("status: open", f"status: {status}", 1), encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    """A project with the hook, an approved plan P-0001 and an open task T-0002 under it, all committed."""
    project = tmp_path / "project"
    subprocess.run(["git", "init", "-q", "-b", "main", str(project)], check=True)
    git(project, "config", "user.email", "test@example.com")
    git(project, "config", "user.name", "Test")
    (project / "README.md").write_text("# Project\n")
    epicure.init(project, remote="missing")  # no remote: IDs are not allocated here
    work = project / "work"
    (work / "P-0001-plan.md").write_text("---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: Plan\n---\n")
    (work / "T-0002-task.md").write_text(
        "---\nid: T-0002\ntype: task\nstatus: open\ntitle: Task\nparent: P-0001\n---\n")
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "P-0001: adopt epicure")
    return project


def close_task(repo: Path) -> subprocess.CompletedProcess:
    set_status(repo / "work" / "T-0002-task.md", "done")
    (repo / "README.md").write_text("# Project\n\nDone.\n")
    git(repo, "add", ".")
    return git(repo, "commit", "-q", "-m", "T-0002: finish", check=False)


HINT = "run git reset --soft HEAD^ and commit again"


def test_amending_the_commit_that_closes_a_task_says_how(repo):
    assert close_task(repo).returncode == 0
    amended = git(repo, "commit", "-q", "--amend", "-m", "T-0002: finish, reworded", check=False)
    assert amended.returncode != 0 and "T-0002 is a task with status done" in amended.stderr
    assert HINT in amended.stderr


def test_the_hinted_way_works(repo):
    assert close_task(repo).returncode == 0
    (repo / "README.md").write_text("# Project\n\nDone, and said so.\n")
    git(repo, "add", ".")
    git(repo, "reset", "-q", "--soft", "HEAD^")
    redone = git(repo, "commit", "-q", "-m", "T-0002: finish, reworded", check=False)
    assert redone.returncode == 0, redone.stderr
    assert git(repo, "log", "--format=%s").stdout.splitlines() == ["T-0002: finish, reworded", "P-0001: adopt epicure"]


def test_no_hint_when_the_amend_would_be_refused_anyway(repo):
    """Citing a different task that is done is wrong whether or not this is an amend."""
    (repo / "work" / "T-0003-other.md").write_text(
        "---\nid: T-0003\ntype: task\nstatus: done\ntitle: Other\nparent: P-0001\n---\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "--no-verify", "-m", "T-0002: add a finished task by mistake")
    amended = git(repo, "commit", "-q", "--amend", "-m", "T-0003: cite it", check=False)
    assert amended.returncode != 0 and "T-0003 is a task with status done" in amended.stderr
    assert HINT not in amended.stderr


def test_a_new_commit_after_closing_is_still_refused(repo):
    """It looks like an amend to the hook, so it gets the hint too, but it is refused all the same."""
    assert close_task(repo).returncode == 0
    (repo / "README.md").write_text("# Project\n\nMore.\n")
    git(repo, "add", ".")
    refused = git(repo, "commit", "-q", "-m", "T-0002: one more thing", check=False)
    assert refused.returncode != 0 and "T-0002 is a task with status done" in refused.stderr


def test_a_refused_first_commit_is_refused_not_crashed(tmp_path, capsys):
    """With no HEAD yet there is nothing to amend; asking for HEAD's message crashed the hook."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "T-0042-x.md").write_text(
        "---\nid: T-0042\ntype: task\nstatus: done\ntitle: X\nlane: quick\n---\n")
    git(tmp_path, "add", ".")
    message = tmp_path / "msg"
    message.write_text("T-0042: do it\n")
    assert epicure.main(["--root", str(tmp_path), "check", "--commit-msg", str(message)]) == 1
    assert "T-0042 is new in this commit" in capsys.readouterr().err
