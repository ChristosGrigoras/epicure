"""A split project whose repos use SHA-256 commits, which are 64 characters long (ADR-0008)."""

import subprocess
from pathlib import Path

import pytest

import epicure

PLAN = "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: A plan\n---\n"
TASK = "---\nid: T-0001\ntype: task\nstatus: open\ntitle: A task\nparent: P-0001\n---\n"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def new_repo(path: Path, *options: str) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", *options, str(path)], check=True)
    return path


@pytest.fixture(params=[("sha256", "sha256"), ("sha1", "sha256"), ("sha256", "sha1")],
                ids=lambda formats: f"code-{formats[0]}-work-{formats[1]}")
def split(request, tmp_path, monkeypatch):
    """A split project set up by init. The trailer names a work-repo commit, so its length follows that repo."""
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "t")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "t@example.com")
    code_format, work_format = request.param
    remote = new_repo(tmp_path / "work.git", "--bare", f"--object-format={work_format}")
    work = new_repo(tmp_path / "work", f"--object-format={work_format}")
    code = new_repo(tmp_path / "code", f"--object-format={code_format}")
    git(work, "remote", "add", "origin", str(remote))
    (work / "work").mkdir()
    (work / "work" / "P-0001-plan.md").write_text(PLAN)
    (work / "work" / "T-0001-task.md").write_text(TASK)
    (code / "app.py").write_text("print(1)\n")
    git(code, "add", "-A")
    git(code, "commit", "-q", "-m", "setup")
    done, problems = epicure.init_split(code, work)
    assert problems == [], done
    for repo, message in ((work, "P-0001: adopt epicure"), (code, "setup epicure")):
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--no-verify", "-m", message)
    monkeypatch.setenv("EPICURE_WORK", str(work))
    return code, work, {"sha1": 40, "sha256": 64}[work_format]


def test_the_hook_writes_a_trailer_that_the_range_check_accepts(split, capsys):
    code, work, length = split
    (code / "app.py").write_text("print(2)\n")
    git(code, "commit", "-q", "-a", "-m", "T-0001: change the app")
    sha = git(work, "rev-parse", "HEAD")
    assert len(sha) == length
    assert git(code, "log", "-1", "--format=%B").endswith(f"Epicure-Work: {sha}")
    status = epicure.main(["--root", str(code), "check", "--range", "HEAD~1..HEAD"])
    assert status == 0, capsys.readouterr().err


@pytest.mark.parametrize("length", [40, 64])
def test_a_trailer_of_either_length_is_read(length):
    assert epicure.trailer_shas(f"T-0001: change\n\nEpicure-Work: {'a' * length}\n") == ["a" * length]


@pytest.mark.parametrize("length", [7, 39, 41, 63, 65, 80])
def test_a_trailer_of_any_other_length_is_not(length):
    assert epicure.trailer_shas(f"T-0001: change\n\nEpicure-Work: {'a' * length}\n") == []
