"""A real git commit through the split hook gets its trailer, even when git pins the commit to the code
repo with GIT_DIR and GIT_INDEX_FILE, as a hook run does (ADR-0008)."""

import os
import subprocess
from pathlib import Path

import pytest

import epicure

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@x"}
PLAN = "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: A plan\n---\n"
TASK = "---\nid: T-0001\ntype: task\nstatus: open\ntitle: A task\nparent: P-0001\n---\n"


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    """The tests need a git identity even on a runner with none configured."""
    for name, value in ENV.items():
        if name.startswith("GIT_"):
            monkeypatch.setenv(name, value)


def run(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                          env=ENV).stdout.strip()


def pinned_env(repo: Path) -> dict[str, str]:
    """The variables git sets for a hook run in `repo`: they pin every git command to that repo."""
    git_dir = run(repo, "rev-parse", "--absolute-git-dir")
    return {**ENV, "GIT_DIR": git_dir, "GIT_INDEX_FILE": f"{git_dir}/index"}


def commit_through_hook(repo: Path, message: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", message], capture_output=True, text=True,
                          env=pinned_env(repo))


@pytest.fixture
def split(tmp_path):
    """A work repo holding P-0001 and an open T-0001, set up as the split hook's work repo, and a code repo
    with a linked worktree."""
    remote = tmp_path / "work-remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, env=ENV)
    work = tmp_path / "work"
    code = tmp_path / "code"
    for repo in (work, code):
        repo.mkdir()
        run(repo, "init", "-q")
    run(work, "remote", "add", "origin", str(remote))
    (work / "work").mkdir()
    (work / "work" / "P-0001-plan.md").write_text(PLAN)
    (work / "work" / "T-0001-task.md").write_text(TASK)
    run(work, "add", "-A")
    run(work, "commit", "-q", "--no-verify", "-m", "P-0001: the work items")
    (code / "app.py").write_text("print(1)\n")
    run(code, "add", "-A")
    run(code, "commit", "-q", "--no-verify", "-m", "setup")
    done, problems = epicure.init_split(code, work)
    assert problems == [], done
    run(code, "add", "-A")
    run(code, "commit", "-q", "--no-verify", "-m", "setup epicure")
    worktree = tmp_path / "worktree"
    run(code, "worktree", "add", "-q", "-b", "feature", str(worktree))
    return {"work": work, "code": code, "worktree": worktree}


@pytest.mark.parametrize("where", ["code", "worktree"])
def test_a_real_commit_through_the_split_hook_gets_the_trailer(split, where):
    repo = split[where]
    (repo / "app.py").write_text("print(2)\n")
    run(repo, "add", "-A")
    committed = commit_through_hook(repo, "T-0001: change the app")
    assert committed.returncode == 0, committed.stderr
    message = run(repo, "log", "-1", "--format=%B")
    assert f"Epicure-Work: {run(split['work'], 'rev-parse', 'HEAD')}" in message


@pytest.mark.parametrize("where", ["code", "worktree"])
def test_a_real_commit_citing_a_missing_item_is_still_refused(split, where):
    repo = split[where]
    (repo / "app.py").write_text("print(3)\n")
    run(repo, "add", "-A")
    refused = commit_through_hook(repo, "T-9999: change the app")
    assert refused.returncode != 0
    assert "has no file in work/" in refused.stderr


def test_git_calls_drop_the_location_variables_and_keep_the_index_file(monkeypatch):
    """A hook's GIT_DIR must not pin a call to the code repo, but the unsplit hook needs GIT_INDEX_FILE."""
    from _epicure.git import git_env

    monkeypatch.setenv("GIT_DIR", "/elsewhere/.git")
    monkeypatch.setenv("GIT_INDEX_FILE", "/tmp/temporary-index")
    env = git_env()
    assert "GIT_DIR" not in env
    assert env["GIT_INDEX_FILE"] == "/tmp/temporary-index"
