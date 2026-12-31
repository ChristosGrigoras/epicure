"""A work repo looks for a bug-lane test in its project's code repo, through EPICURE_CODE (ADR-0015)."""

import pytest

import epicure
from test_split import commit_all, run

URL = "git@example.com:org/work.git"
CODE_CONFIG = f'[work]\nremote = "{URL}"\n[workspace]\ntests = ["spec/"]\n'
CLOSED, OPEN = "done", "open"


def bug(status: str, item_id: str = "B-0001") -> str:
    return f"---\nid: {item_id}\ntype: bug\nstatus: {status}\ntitle: A bug\nlane: bug\n---\n"


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A work repo where B-0001 is open, and a code repo that names it, with a fix for the bug but no test yet."""
    work, code = tmp_path / "work-repo", tmp_path / "code"
    for repo in (work, code):
        repo.mkdir()
        run(repo, "init", "-q", "-b", "main")
    run(work, "remote", "add", "origin", "https://example.com/org/work")  # as CI clones it
    (work / "work").mkdir()
    (work / ".epicure.toml").write_text("[workspace]\nroot = []\n")
    (work / "work" / "B-0001-bug.md").write_text(bug(OPEN))
    commit_all(work, "B-0001: report the bug")
    (code / ".epicure.toml").write_text(CODE_CONFIG)
    (code / "app.py").write_text("print('fixed')\n")
    commit_all(code, "B-0001: fix it")
    monkeypatch.setenv("EPICURE_CODE", str(code))
    return work, code


def add_test(code, subject="B-0001: reproduce it", folder="spec"):
    (code / folder).mkdir(exist_ok=True)
    (code / folder / "bug.py").write_text("def test_bug(): ...\n")
    commit_all(code, subject)


def close(work, capsys, status=CLOSED) -> tuple[int, str]:
    (work / "work" / "B-0001-bug.md").write_text(bug(status))
    commit_all(work, "B-0001: close the bug")
    code = epicure.main(["--root", str(work), "check", "--range", "HEAD~1..HEAD", "--into-main"])
    return code, capsys.readouterr().err


def refused(result: tuple[int, str], saying: str) -> bool:
    code, err = result
    return code == 1 and "GOV-004: B-0001 is in the bug lane" in err and saying in err


def test_a_close_passes_when_the_code_repo_has_the_test(project, capsys):
    """The code repo's own test patterns decide: spec/ is not one of the work repo's."""
    add_test(project[1])
    assert close(project[0], capsys) == (0, "")


@pytest.mark.parametrize("given", [{}, {"subject": "B-0002: another bug"}, {"folder": "tests"}],
                         ids=["no test", "cites another bug", "not a test file there"])
def test_a_close_with_no_test_in_the_code_repo_is_refused(project, capsys, given):
    if given:
        add_test(project[1], **given)
    assert refused(close(project[0], capsys), "has none either. If the fix is not merged there yet")


def test_a_test_that_is_not_merged_does_not_count(project, capsys):
    run(project[1], "switch", "-q", "-c", "fix")
    add_test(project[1])
    run(project[1], "switch", "-q", "main")
    assert refused(close(project[0], capsys), "not merged")


@pytest.mark.parametrize("value", [None, ""])
def test_a_close_without_epicure_code_is_refused_and_says_what_to_set(project, monkeypatch, capsys, value):
    add_test(project[1])
    monkeypatch.delenv("EPICURE_CODE") if value is None else monkeypatch.setenv("EPICURE_CODE", value)
    assert refused(close(project[0], capsys), "set EPICURE_CODE to a checkout of it")


def test_a_code_repo_that_names_another_work_repo_does_not_count(project, capsys):
    add_test(project[1])
    (project[1] / ".epicure.toml").write_text(CODE_CONFIG.replace("org/work", "org/other-work"))
    commit_all(project[1], "T-0001: move the work items")
    assert refused(close(project[0], capsys), "not this repo's origin")


def test_the_committed_config_decides_not_the_working_tree(project, capsys):
    add_test(project[1])
    (project[1] / ".epicure.toml").write_text('[workspace]\ntests = ["spec/"]\n')
    commit_all(project[1], "T-0001: no longer split")
    (project[1] / ".epicure.toml").write_text(CODE_CONFIG)
    assert refused(close(project[0], capsys), "has no [work] remote in its committed .epicure.toml")


def test_a_config_that_cannot_be_read_does_not_count(project, capsys):
    add_test(project[1])
    (project[1] / ".epicure.toml").write_text(CODE_CONFIG + "[typo]\n")
    commit_all(project[1], "T-0001: a typo")
    assert refused(close(project[0], capsys), "unknown section [typo]")


def test_a_folder_that_is_not_a_checkout_does_not_count(project, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("EPICURE_CODE", str(tmp_path / "nowhere"))
    assert refused(close(project[0], capsys), "is not a git checkout")


def test_a_work_repo_without_an_origin_is_refused(project, capsys):
    add_test(project[1])
    run(project[0], "remote", "remove", "origin")
    assert refused(close(project[0], capsys), "has no origin remote")


def test_a_shallow_code_checkout_does_not_count(project, monkeypatch, tmp_path, capsys):
    """Its oldest commit looks as if it added every file, so an untested fix would pass for a tested one."""
    add_test(project[1], subject="T-0001: a test for something else")
    (project[1] / "app.py").write_text("print('fixed again')\n")
    commit_all(project[1], "B-0001: fix it better")
    run(tmp_path, "clone", "-q", "--depth", "1", project[1].as_uri(), "shallow")
    monkeypatch.setenv("EPICURE_CODE", str(tmp_path / "shallow"))
    assert refused(close(project[0], capsys), "shallow clone")


def test_an_unsplit_project_is_not_helped_by_epicure_code(project, tmp_path, capsys):
    """Another project's code repo has a test for its own B-0001. It says nothing about this one."""
    add_test(project[1])
    run(project[0], "remote", "set-url", "origin", "https://example.com/someone/app")
    assert refused(close(project[0], capsys), "not this repo's origin")


def test_the_code_repos_own_check_does_not_use_epicure_code(project, monkeypatch, capsys):
    work, code = project
    monkeypatch.setenv("EPICURE_WORK", str(work))
    (code / "app.py").write_text("print('fixed again')\n")
    commit_all(code, f"B-0001: fix it better\n\nEpicure-Work: {run(work, 'rev-parse', 'HEAD')}")
    assert epicure.main(["--root", str(code), "check", "--range", "HEAD~1..HEAD"]) == 1
    err = capsys.readouterr().err
    assert "B-0001 is in the bug lane" in err and "EPICURE_CODE" not in err


def test_epicure_close_warns_only_when_the_code_repo_has_no_test(project, capsys):
    work, code = project
    path = work / "work" / "B-0001-bug.md"
    assert epicure.main(["--root", str(work), "close", "B-0001"]) == 0
    out = "".join(capsys.readouterr())
    assert "warning: B-0001" in out and "has none either" in out
    path.write_text(bug(OPEN))
    add_test(code)
    assert epicure.main(["--root", str(work), "close", "B-0001"]) == 0
    assert "warning" not in "".join(capsys.readouterr()) and "status: done" in path.read_text()


def test_a_close_citing_another_item_looks_in_the_code_repo_too(project, capsys):
    """B-0003: in a work repo too, a close needs a test whichever item it cites."""
    work, code = project
    (work / "work" / "E-0001-epic.md").write_text("---\nid: E-0001\ntype: epic\nstatus: open\ntitle: An epic\n---\n")
    commit_all(work, "E-0001: open the epic")
    (work / "work" / "B-0001-bug.md").write_text(bug(CLOSED))
    commit_all(work, "E-0001: close B-0001")
    check = ["--root", str(work), "check", "--range", "HEAD~1..HEAD"]
    assert epicure.main(check) == 1
    assert "B-0001 is in the bug lane" in capsys.readouterr().err
    add_test(code)
    assert epicure.main(check) == 0
