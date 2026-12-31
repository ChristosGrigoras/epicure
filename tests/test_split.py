"""A split project's hook writes the Epicure-Work trailer, and --range reads items at that commit
(ADR-0008)."""

import subprocess
from pathlib import Path

import pytest

import epicure

PLAN = "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: A plan\n---\n"


def task(status: str) -> str:
    return (f"---\nid: T-0001\ntype: task\nstatus: {status}\ntitle: A task\nparent: P-0001\n---\n")


def run(cwd: Path, *args: str) -> str:
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@x", "PATH": "/usr/bin:/bin"}
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                          env=env).stdout.strip()


def commit_all(repo: Path, message: str) -> str:
    run(repo, "add", "-A")
    run(repo, "commit", "-q", "-m", message)
    return run(repo, "rev-parse", "HEAD")


@pytest.fixture
def split(tmp_path, monkeypatch):
    """A code repo with a [work] remote, and a work repo holding P-0001 and an open T-0001."""
    work = tmp_path / "work-repo"
    code = tmp_path / "code"
    for repo in (work, code):
        repo.mkdir()
        run(repo, "init", "-q")
    (work / "work").mkdir()
    (work / "work" / "P-0001-plan.md").write_text(PLAN)
    (work / "work" / "T-0001-task.md").write_text(task("open"))
    work_sha = commit_all(work, "P-0001: the work items")
    (code / ".epicure.toml").write_text('[work]\nremote = "git@example.com:org/work.git"\n'
                                        '[workspace]\nroot = ["app.py", ".epicure.toml"]\n')
    (code / "app.py").write_text("print(1)\n")
    base = commit_all(code, "setup")
    monkeypatch.setenv("EPICURE_WORK", str(work))
    return {"work": work, "code": code, "work_sha": work_sha, "base": base}


def hook(code: Path, message: str, tmp_path: Path) -> tuple[int, str]:
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(message, encoding="utf-8")
    status = epicure.main(["--root", str(code), "check", "--commit-msg", str(path)])
    return status, path.read_text(encoding="utf-8")


def test_hook_writes_the_trailer_naming_the_work_repo_head(split, tmp_path, capsys):
    status, message = hook(split["code"], "T-0001: change the app\n", tmp_path)
    assert status == 0
    assert message == f"T-0001: change the app\n\nEpicure-Work: {split['work_sha']}\n"


def test_hook_refuses_an_item_that_is_closed_in_the_work_repo(split, tmp_path, capsys):
    (split["work"] / "work" / "T-0001-task.md").write_text(task("done"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "T-0001: close the task")
    status, message = hook(split["code"], "T-0001: a late change\n", tmp_path)
    assert status == 1
    assert "Epicure-Work" not in message
    assert "done" in capsys.readouterr().err


def test_a_commit_with_its_trailer_passes_the_range_check(split, tmp_path, capsys):
    status, message = hook(split["code"], "T-0001: change the app\n", tmp_path)
    (split["code"] / "app.py").write_text("print(2)\n")
    commit_all(split["code"], message.rstrip("\n"))
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 0


def test_a_commit_without_the_trailer_is_refused(split, capsys):
    (split["code"] / "app.py").write_text("print(3)\n")
    commit_all(split["code"], "T-0001: no trailer here")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 1
    assert "this one has none" in capsys.readouterr().err


def test_a_trailer_naming_a_commit_the_work_repo_lacks_asks_for_a_push(split, capsys):
    (split["code"] / "app.py").write_text("print(4)\n")
    commit_all(split["code"], "T-0001: change\n\nEpicure-Work: " + "a" * 40)
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 1
    assert "Push the work repo, then re-run" in capsys.readouterr().err


def test_closing_in_the_work_repo_after_the_code_commit_is_allowed(split, tmp_path, capsys):
    """ADR-0008: the code commit cites the item while open; the work repo closes it afterwards."""
    _, message = hook(split["code"], "T-0001: change the app\n", tmp_path)
    (split["code"] / "app.py").write_text("print(5)\n")
    commit_all(split["code"], message.rstrip("\n"))
    (split["work"] / "work" / "T-0001-task.md").write_text(task("done"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "T-0001: close the task")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 0


def test_a_split_check_without_a_work_checkout_is_not_checked_and_passes(tmp_path, monkeypatch, capsys):
    """Without a work checkout the check says NOT CHECKED and passes; CI still checks."""
    monkeypatch.delenv("EPICURE_WORK", raising=False)
    code = tmp_path / "code"
    code.mkdir()
    run(code, "init", "-q")
    (code / ".epicure.toml").write_text('[work]\nremote = "git@example.com:org/work.git"\n')
    commit_all(code, "setup")  # a range reads the config at its tip
    assert epicure.main(["--root", str(code), "check", "--range", "HEAD..HEAD"]) == 0
    assert "NOT CHECKED" in capsys.readouterr().err


def test_with_trailer_replaces_an_earlier_trailer():
    message = "T-0001: change\n\nEpicure-Work: " + "a" * 40 + "\n"
    assert epicure.with_trailer(message, "b" * 40) == "T-0001: change\n\nEpicure-Work: " + "b" * 40 + "\n"


def test_trailer_shas_reads_each_trailer_line():
    message = "T-0001: change\n\nEpicure-Work: " + "c" * 40 + "\n"
    assert epicure.trailer_shas(message) == ["c" * 40]
    assert epicure.trailer_shas("T-0001: no trailer\n") == []


def test_quick_lane_counts_only_code_files_in_a_split_project(split, tmp_path, capsys):
    """The quick-lane item lives in the work repo; a one-file code change passes, two files do not."""
    (split["work"] / "work" / "T-0001-task.md").write_text(task("open").replace("parent: P-0001",
                                                                             "parent: P-0001\nlane: quick"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "T-0001: make the task quick")
    work_sha = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "app.py").write_text("print(6)\n")
    commit_all(split["code"], f"T-0001: one file\n\nEpicure-Work: {work_sha}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 0

    (split["code"] / "app.py").write_text("print(7)\n")
    (split["code"] / "other.py").write_text("x = 1\n")
    commit_all(split["code"], f"T-0001: two files\n\nEpicure-Work: {work_sha}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 1
    assert "quick lane, but this commit changes 2 files" in capsys.readouterr().err


def spike(status: str) -> str:
    return f"---\nid: S-0001\ntype: spike\nstatus: {status}\ntitle: A spike\n---\n"


def test_a_spike_code_commit_is_refused_on_its_way_to_main_in_a_split_project(split, tmp_path, capsys):
    """A spike's code stays out of main; the spike rule sees the code repo's changes."""
    (split["work"] / "work" / "S-0001-spike.md").write_text(spike("open"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "S-0001: open the spike")
    work_sha = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "app.py").write_text("print(8)\n")
    commit_all(split["code"], f"S-0001: try it\n\nEpicure-Work: {work_sha}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD",
                         "--into-main"]) == 1
    assert "its code never reaches main" in capsys.readouterr().err


def test_a_spike_commit_with_no_code_passes_into_main_in_a_split_project(split, tmp_path, capsys):
    (split["work"] / "work" / "S-0001-spike.md").write_text(spike("open"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "S-0001: open the spike")
    work_sha = run(split["work"], "rev-parse", "HEAD")
    run(split["code"], "commit", "-q", "--allow-empty", "-m", f"S-0001: note\n\nEpicure-Work: {work_sha}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD",
                         "--into-main"]) == 0


def test_the_work_repo_refuses_a_spike_commit_that_changes_other_items(split, capsys):
    """The work repo runs the same rules on its own commits: a spike commit may change only its own file."""
    (split["work"] / "work" / "S-0001-spike.md").write_text(spike("open"))
    base = run(split["work"], "rev-parse", "HEAD")
    (split["work"] / "work" / "S-0001-spike.md").write_text(spike("open") + "\nthe answer\n")
    (split["work"] / "work" / "T-0001-task.md").write_text(task("done"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "S-0001: answer, and close another task")
    assert epicure.main(["--root", str(split["work"]), "check", "--range", f"{base}..HEAD", "--into-main"]) == 1
    assert "its code never reaches main" in capsys.readouterr().err


def test_a_dependency_change_cites_an_adr_that_lives_in_the_work_repo(split, tmp_path, capsys):
    """GOV-002 finds the ADR in the work repo at the state the commit names, not in the code repo."""
    (split["code"] / ".epicure.toml").write_text(
        '[work]\nremote = "git@example.com:org/work.git"\n'
        '[workspace]\nroot = ["app.py", ".epicure.toml", "pyproject.toml"]\n')
    (split["work"] / "docs" / "adr").mkdir(parents=True)
    (split["work"] / "docs" / "adr" / "ADR-0001-deps.md").write_text("---\nid: ADR-0001\nstatus: accepted\n---\n")
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "P-0001: add ADR-0001")
    work_sha = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "pyproject.toml").write_text("[project]\n")
    commit_all(split["code"], f"T-0001: add a dependency\n\nEpicure-Work: {work_sha}\nADR-0001 covers it")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 0

    mid = run(split["code"], "rev-parse", "HEAD")
    (split["code"] / "pyproject.toml").write_text("[project]\nx = 1\n")
    commit_all(split["code"], f"T-0001: another dependency\n\nEpicure-Work: {work_sha}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{mid}..HEAD"]) == 1
    assert "GOV-002: this range changes pyproject.toml" in capsys.readouterr().err


def test_a_cited_adr_in_the_work_repo_must_be_accepted_there(split, tmp_path, capsys):
    """The status is read in the work repo, at the newest state the range names."""
    (split["code"] / ".epicure.toml").write_text(
        '[work]\nremote = "git@example.com:org/work.git"\n'
        '[workspace]\nroot = ["app.py", ".epicure.toml", "pyproject.toml"]\n')
    adr = split["work"] / "docs" / "adr" / "ADR-0001-deps.md"
    adr.parent.mkdir(parents=True)
    adr.write_text("---\nid: ADR-0001\nstatus: proposed\n---\n")
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "P-0001: propose ADR-0001")
    proposed = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "pyproject.toml").write_text("[project]\n")
    commit_all(split["code"], f"T-0001: add a dependency\n\nEpicure-Work: {proposed}\nADR-0001 covers it")
    args = ["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]
    assert epicure.main(args) == 1
    assert "ADR-0001 (proposed)" in capsys.readouterr().err
    adr.write_text("---\nid: ADR-0001\nstatus: accepted\n---\n")
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "P-0001: accept ADR-0001")
    accepted = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "app.py").write_text("print(2)\n")
    commit_all(split["code"], f"T-0001: use it\n\nEpicure-Work: {accepted}")
    assert epicure.main(args) == 0


def test_a_squash_merge_with_repeated_trailers_checks_the_last_one(split, tmp_path, capsys):
    """A squash merge repeats each commit's trailer; the last names the state checked."""
    first = split["work_sha"]
    (split["work"] / "work" / "T-0002-task.md").write_text(task("open").replace("T-0001", "T-0002")
                                                          .replace("parent: P-0001", "parent: P-0001"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "P-0001: add T-0002")
    second = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "app.py").write_text("print(9)\n")
    commit_all(split["code"], f"T-0001: squashed\n\nEpicure-Work: {first}\nEpicure-Work: {second}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 0


def test_trailers_out_of_history_order_are_refused(split, capsys):
    first = split["work_sha"]
    (split["work"] / "work" / "T-0002-task.md").write_text(task("open").replace("T-0001", "T-0002"))
    run(split["work"], "add", "-A")
    run(split["work"], "commit", "-q", "-m", "P-0001: add T-0002")
    second = run(split["work"], "rev-parse", "HEAD")
    (split["code"] / "app.py").write_text("print(10)\n")
    commit_all(split["code"], f"T-0001: squashed\n\nEpicure-Work: {second}\nEpicure-Work: {first}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 1
    assert "not in the order of the work repo's history" in capsys.readouterr().err


def test_epicure_new_refuses_in_a_split_code_repo_and_creates_nothing(split, capsys):
    """A work item made in the code repo would be committed to the public repo."""
    assert epicure.main(["--root", str(split["code"]), "new", "task", "A new task", "--parent", "P-0001"]) == 1
    assert "run new there" in capsys.readouterr().err
    assert not (split["code"] / "work").exists()


def test_an_unsigned_approval_in_the_work_repo_is_refused_through_the_code_commit(split, capsys):
    """The code repo checks the approvals of the work-repo state its trailer names."""
    work = split["work"]
    (work / ".epicure").mkdir()
    (work / ".epicure" / "approvers").write_text("claude-agent@epicure ssh-ed25519 AAAAC3NzaFAKEKEY\n")
    (work / "work" / "P-0002-plan.md").write_text("---\nid: P-0002\ntype: plan\nstatus: proposed\ntitle: Next\n---\n")
    run(work, "add", "-A")
    run(work, "commit", "-q", "-m", "P-0002: propose the next plan")
    proposed = run(work, "rev-parse", "HEAD")
    (work / "work" / "P-0002-plan.md").write_text(
        "---\nid: P-0002\ntype: plan\nstatus: approved\ntitle: Next\napproved_by: x\napproved_on: 2026-11-09\n---\n")
    run(work, "add", "-A")
    run(work, "commit", "-q", "-m", "P-0002: approve the next plan")
    granted = run(work, "rev-parse", "HEAD")

    (split["code"] / "app.py").write_text("print(11)\n")
    commit_all(split["code"], f"T-0001: uses the proposed state\n\nEpicure-Work: {proposed}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 0

    mid = run(split["code"], "rev-parse", "HEAD")
    (split["code"] / "app.py").write_text("print(12)\n")
    commit_all(split["code"], f"T-0001: uses the unsigned approval\n\nEpicure-Work: {granted}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{mid}..HEAD"]) == 1
    assert "ADR-0006" in capsys.readouterr().err


def test_a_later_bug_commit_counts_a_test_already_in_the_code_history(split, capsys):
    """ADR-0010: in a split project the bug's earlier code commit with a test counts too."""
    bug = "---\nid: B-0001\ntype: bug\nstatus: open\ntitle: A bug\nlane: bug\n---\n"
    (split["work"] / "work" / "B-0001-bug.md").write_text(bug)
    work_sha = commit_all(split["work"], "B-0001: report the bug")
    (split["code"] / ".epicure.toml").write_text('[work]\nremote = "git@example.com:org/work.git"\n'
                                                '[workspace]\nroot = ["app.py", ".epicure.toml", "tests/"]\n')
    (split["code"] / "tests").mkdir()
    (split["code"] / "tests" / "test_app.py").write_text("def test_bug(): ...\n")
    (split["code"] / "app.py").write_text("print('fixed')\n")
    base = commit_all(split["code"], f"B-0001: fix it with a test\n\nEpicure-Work: {work_sha}")
    (split["code"] / "app.py").write_text("print('fixed, tidier')\n")
    commit_all(split["code"], f"B-0001: tidy the fix\n\nEpicure-Work: {work_sha}")
    status = epicure.main(["--root", str(split["code"]), "check", "--range", f"{base}..HEAD"])
    assert status == 0, capsys.readouterr().err


def test_a_bug_commit_in_the_code_repo_needs_a_test_even_when_it_changes_only_a_work_folder(split, capsys):
    """ADR-0015: a work/ folder in the code repo may hold code, so nothing there counts as filing."""
    (split["work"] / "work" / "B-0001-bug.md").write_text(
        "---\nid: B-0001\ntype: bug\nstatus: open\ntitle: A bug\nlane: bug\n---\n")
    work_sha = commit_all(split["work"], "B-0001: report the bug")
    (split["code"] / "work").mkdir()
    (split["code"] / "work" / "job.py").write_text("print('fixed')\n")
    commit_all(split["code"], f"B-0001: fix it\n\nEpicure-Work: {work_sha}")
    assert epicure.main(["--root", str(split["code"]), "check", "--range", f"{split['base']}..HEAD"]) == 1
    assert "B-0001 is in the bug lane" in capsys.readouterr().err


# --- Whether a range is split is read from the config at its tip, whatever is checked out ---

UNSPLIT = '[workspace]\nroot = ["app.py", ".epicure.toml"]\n'


@pytest.mark.parametrize("checkout", ["main", "pr"])
def test_a_range_that_makes_the_project_split_is_checked_as_split(split, capsys, checkout):
    code = split["code"]
    config = (code / ".epicure.toml").read_text()
    (code / ".epicure.toml").write_text(UNSPLIT)
    commit_all(code, "not split yet")
    run(code, "branch", "-M", "main")
    run(code, "checkout", "-q", "-b", "pr")
    (code / ".epicure.toml").write_text(config)
    commit_all(code, f"T-0001: move the work items out\n\nEpicure-Work: {split['work_sha']}")
    run(code, "checkout", "-q", checkout)
    status = epicure.main(["--root", str(code), "check", "--range", "main..pr"])
    assert status == 0, capsys.readouterr().err


@pytest.mark.parametrize("checkout", ["main", "pr"])
def test_a_range_that_ends_the_split_is_checked_as_unsplit(split, monkeypatch, capsys, checkout):
    """From a split checkout without EPICURE_WORK this passed as NOT CHECKED."""
    monkeypatch.delenv("EPICURE_WORK")
    code = split["code"]
    run(code, "branch", "-M", "main")
    run(code, "checkout", "-q", "-b", "pr")
    (code / ".epicure.toml").write_text(UNSPLIT)
    commit_all(code, "T-9999: cite an item that does not exist")
    run(code, "checkout", "-q", checkout)
    assert epicure.main(["--root", str(code), "check", "--range", "main..pr"]) == 1
    err = capsys.readouterr().err
    assert "GOV-001: T-9999 has no file in work/" in err and "NOT CHECKED" not in err


def test_a_merge_in_a_split_project_is_checked_only_for_its_own_changes(split, tmp_path, capsys):
    """B-0002: the hook writes the trailer when a merge has changes of its own, and CI asks for it."""
    code = split["code"]
    base = run(code, "rev-parse", "HEAD").strip()
    for name in ("pr", "other"):
        run(code, "switch", "-q", "-c", name, base)
        (code / f"{name}.txt").write_text("x\n")
        _, message = hook(code, f"T-0001: add {name}", tmp_path)
        commit_all(code, message)
    run(code, "switch", "-q", "pr")
    run(code, "merge", "-q", "--no-commit", "--no-ff", "other")
    assert hook(code, "Merge other", tmp_path) == (0, "Merge other")
    (code / "extra.txt").write_text("x\n")
    run(code, "add", "-A")
    assert hook(code, "Merge other", tmp_path)[0] == 1
    status, message = hook(code, "T-0001: merge other and add extra", tmp_path)
    assert status == 0 and "Epicure-Work: " in message
    commit_all(code, "Merge other")
    capsys.readouterr()
    check = ["--root", str(code), "check", "--range", f"{base}..HEAD"]
    epicure.main(check)
    assert "extra.txt itself" in capsys.readouterr().err
    run(code, "commit", "-q", "--amend", "-m", message)
    epicure.main(check)
    assert "GOV-001" not in capsys.readouterr().err
