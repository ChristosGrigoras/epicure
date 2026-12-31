"""The bug lane (GOV-004, ADR-0003)."""

import subprocess
from pathlib import Path

import pytest

import epicure


@pytest.mark.parametrize(
    ("path", "is_test"),
    [
        ("tests/test_app.py", True),
        ("services/api/tests/conftest.py", True),
        ("test/unit.js", True),
        ("pkg/parser_test.go", True),
        ("src/test_utils.py", True),
        ("web/button.test.tsx", True),
        ("src/app.py", False),
        ("testsuite/x.py", False),
        ("docs/testing.md", False),
    ],
)
def test_test_files_match_the_default_patterns(path, is_test):
    assert epicure.is_test(path, epicure.DEFAULT_TESTS) is is_test


def item(item_id: str, type: str, status: str, **extra: str) -> tuple[Path, str]:
    lines = [f"id: {item_id}", f"type: {type}", f"status: {status}", "title: An item"]
    lines += [f"{key}: {value}" for key, value in extra.items()]
    return Path(f"work/{item_id}-x.md"), "---\n" + "\n".join(lines) + "\n---\n"


def test_bug_lane_needs_no_plan_in_a_single_commit():
    work = epicure.parse_work([item("B-0001", "bug", "open", lane="bug")])
    assert epicure.check_message("B-0001: fix it", work) == []


def test_only_bugs_may_use_the_bug_lane():
    work = epicure.parse_work([item("T-0001", "task", "open", lane="bug")])
    refusals = epicure.check_message("T-0001: sneak", work)
    assert len(refusals) == 1 and "only bugs may use lane: bug" in refusals[0]


def test_refusals_mention_the_bug_lane():
    work = epicure.parse_work([item("B-0001", "bug", "open")])
    assert "lane: bug" in epicure.check_message("B-0001: fix", work)[0]


def test_check_bug_lane_needs_a_test_change():
    assert epicure.check_bug_lane({"B-0001": ["src/app.py", "tests/test_app.py"]}, epicure.DEFAULT_TESTS) == []
    refusals = epicure.check_bug_lane({"B-0001": ["src/app.py"]}, epicure.DEFAULT_TESTS)
    assert len(refusals) == 1 and refusals[0].startswith("GOV-004: B-0001 is in the bug lane")


def test_tests_key_is_read_from_config(tmp_path):
    (tmp_path / ".epicure.toml").write_text('[workspace]\ntests = ["spec/"]\n', encoding="utf-8")
    assert epicure.load_config(tmp_path).tests == ["spec/"]


# --- over a range, in a real git repo ---

BUG = "---\nid: B-0001\ntype: bug\nstatus: open\ntitle: Crash\nlane: bug\n---\n"
CONFIG = '[workspace]\nroot = ["src/", "tests/"]\n'


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def commit(repo: Path, message: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
        git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    commit(tmp_path, "B-0001: report the bug", {"work/B-0001-crash.md": BUG, ".epicure.toml": CONFIG,
                                                "src/app.py": "bug\n"})
    git(tmp_path, "checkout", "-q", "-b", "pr")
    return tmp_path


def check(repo: Path, capsys) -> tuple[int, str]:
    code = epicure.main(["--root", str(repo), "check", "--range", "main..pr", "--into-main"])
    return code, capsys.readouterr().err


def test_bug_lane_with_a_test_change_passes(repo, capsys):
    commit(repo, "B-0001: reproduce it", {"tests/test_app.py": "def test_crash(): ...\n"})
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n"})
    assert check(repo, capsys) == (0, "")


def test_bug_lane_without_a_test_change_is_refused_naming_gov004(repo, capsys):
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n"})
    code, err = check(repo, capsys)
    assert code == 1 and "GOV-004: B-0001 is in the bug lane, but no commit citing it changes a test" in err


def test_a_test_change_citing_another_item_does_not_count(repo, capsys):
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n",
                                    "work/T-0001-x.md": "---\nid: T-0001\ntype: task\nstatus: open\ntitle: X\nlane: quick\n---\n"})
    commit(repo, "T-0001: unrelated test", {"tests/test_other.py": "x\n"})
    assert "B-0001 is in the bug lane" in check(repo, capsys)[1]


def test_the_lane_set_in_the_same_commit_does_not_count(tmp_path, capsys):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    commit(tmp_path, "B-0001: report", {"work/B-0001-crash.md": BUG.replace("lane: bug\n", ""),
                                        ".epicure.toml": CONFIG, "src/app.py": "bug\n"})
    git(tmp_path, "checkout", "-q", "-b", "pr")
    commit(tmp_path, "B-0001: fix it", {"work/B-0001-crash.md": BUG, "src/app.py": "fixed\n",
                                        "tests/test_app.py": "x\n"})
    code, err = check(tmp_path, capsys)
    assert code == 1 and "GOV-004: B-0001 has no parent plan" in err


# --- ADR-0010: a test change already merged counts ---


def close(repo: Path) -> None:
    """A pull request that only sets the bug to done, cut from main after the fix merged."""
    git(repo, "checkout", "-q", "-b", "close", "main")
    commit(repo, "B-0001: close the bug", {"work/B-0001-crash.md": BUG.replace("status: open", "status: done")})


def check_close(repo: Path, capsys) -> tuple[int, str]:
    code = epicure.main(["--root", str(repo), "check", "--range", "main..close", "--into-main"])
    return code, capsys.readouterr().err


def test_a_close_after_the_fix_and_its_test_merged_passes(repo, capsys):
    commit(repo, "B-0001: reproduce it", {"tests/test_app.py": "def test_crash(): ...\n"})
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n"})
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "Merge the fix", "pr")
    close(repo)
    assert check_close(repo, capsys) == (0, "")


def test_a_close_with_no_test_anywhere_is_still_refused(repo, capsys):
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n"})
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "Merge the fix", "pr")
    close(repo)
    code, err = check_close(repo, capsys)
    assert code == 1 and "GOV-004: B-0001 is in the bug lane, but no commit citing it changes a test" in err


def test_a_merged_test_citing_another_item_does_not_count(repo, capsys):
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n",
                                    "work/T-0001-x.md": "---\nid: T-0001\ntype: task\nstatus: open\ntitle: X\nlane: quick\n---\n"})
    commit(repo, "T-0001: unrelated test", {"tests/test_other.py": "x\n"})
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "Merge the fix", "pr")
    close(repo)
    assert "B-0001 is in the bug lane" in check_close(repo, capsys)[1]


# --- B-0003: closing needs a test whichever item the commit cites ---

EPIC = "---\nid: E-0001\ntype: epic\nstatus: open\ntitle: An epic\n---\n"
DONE = BUG.replace("status: open", "status: done")
CRASH = "work/B-0001-crash.md"


@pytest.fixture
def with_epic(repo):
    """The repo with an open E-0001 on main, on a new branch `close`."""
    git(repo, "checkout", "-q", "main")
    commit(repo, "E-0001: open the epic", {"work/E-0001-x.md": EPIC})
    git(repo, "checkout", "-q", "-b", "close")
    return repo


def test_a_close_citing_another_item_still_needs_a_test(with_epic, capsys):
    commit(with_epic, "E-0001: close B-0001", {CRASH: DONE})
    code, err = check_close(with_epic, capsys)
    assert code == 1 and "B-0001 is in the bug lane" in err


def test_a_close_citing_another_item_passes_with_a_test_in_the_range(with_epic, capsys):
    commit(with_epic, "B-0001: reproduce it", {"tests/test_app.py": "def test_crash(): ...\n"})
    commit(with_epic, "E-0001: close B-0001", {CRASH: DONE})
    assert check_close(with_epic, capsys) == (0, "")


def test_a_close_citing_another_item_passes_with_a_test_before_the_range(with_epic, capsys):
    git(with_epic, "checkout", "-q", "main")
    commit(with_epic, "B-0001: reproduce it", {"tests/test_app.py": "def test_crash(): ...\n"})
    git(with_epic, "checkout", "-q", "-B", "close")
    commit(with_epic, "E-0001: close B-0001", {CRASH: DONE})
    assert check_close(with_epic, capsys) == (0, "")


def test_a_test_in_the_closing_commit_does_not_count_when_it_cites_another_item(with_epic, capsys):
    commit(with_epic, "E-0001: close B-0001", {CRASH: DONE, "tests/test_other.py": "x\n"})
    assert "B-0001 is in the bug lane" in check_close(with_epic, capsys)[1]


@pytest.mark.parametrize("files", [
    {CRASH: DONE.replace("lane: bug\n", "")},
    {"work/B-0002-slow.md": DONE.replace("B-0001", "B-0002")},
], ids=["taking the lane away at once", "filing it as done"])
def test_other_ways_to_close_under_another_item_need_a_test(with_epic, capsys, files):
    commit(with_epic, "E-0001: tidy up", files)
    assert "is in the bug lane, but no commit citing it changes a test" in check_close(with_epic, capsys)[1]


def test_dropping_under_another_item_needs_no_test(with_epic, capsys):
    """A report made by mistake has no fix to test."""
    commit(with_epic, "E-0001: drop B-0001", {CRASH: BUG.replace("status: open", "status: dropped")})
    assert check_close(with_epic, capsys) == (0, "")


def test_a_bug_that_was_already_done_may_be_edited(with_epic, capsys):
    git(with_epic, "checkout", "-q", "main")
    commit(with_epic, "E-0001: close B-0001 before this was checked", {CRASH: DONE})
    git(with_epic, "checkout", "-q", "-B", "close")
    commit(with_epic, "E-0001: tidy the wording", {CRASH: DONE + "\nClearer.\n"})
    assert check_close(with_epic, capsys) == (0, "")


def test_merging_main_does_not_close_the_bugs_that_main_closed(with_epic, capsys):
    commit(with_epic, "E-0001: something else", {"src/other.py": "x\n"})
    git(with_epic, "checkout", "-q", "main")
    commit(with_epic, "E-0001: close B-0001 before this was checked", {CRASH: DONE})
    git(with_epic, "checkout", "-q", "close")
    git(with_epic, "merge", "-q", "--no-commit", "--no-ff", "main")
    commit(with_epic, "E-0001: merge main, with a change of its own", {"src/extra.py": "x\n"})
    assert check_close(with_epic, capsys) == (0, "")


def test_a_merge_that_closes_a_bug_itself_needs_a_test(with_epic, capsys):
    commit(with_epic, "E-0001: something else", {"src/other.py": "x\n"})
    git(with_epic, "checkout", "-q", "main")
    commit(with_epic, "E-0001: meanwhile", {"src/main.py": "x\n"})
    git(with_epic, "checkout", "-q", "close")
    git(with_epic, "merge", "-q", "--no-commit", "--no-ff", "main")
    commit(with_epic, "E-0001: merge main", {CRASH: DONE})
    assert "B-0001 is in the bug lane" in check_close(with_epic, capsys)[1]


def test_a_bug_with_a_plan_closes_without_a_test(with_epic, capsys):
    commit(with_epic, "E-0001: close B-0002", {
        "work/B-0002-slow.md": DONE.replace("B-0001", "B-0002").replace("lane: bug", "parent: P-0001")})
    assert check_close(with_epic, capsys) == (0, "")


# --- ADR-0015: filing a bug or editing its report needs no test ---


def test_filing_a_bug_on_its_own_passes(repo, capsys):
    other = BUG.replace("B-0001", "B-0002")
    commit(repo, "B-0002: file it", {"work/B-0002-slow.md": other})
    commit(repo, "B-0002: say how to reproduce it", {"work/B-0002-slow.md": other + "\nSteps.\n"})
    assert check(repo, capsys) == (0, "")


def test_filing_a_bug_together_with_a_fix_needs_a_test(repo, capsys):
    commit(repo, "B-0002: file it and fix it", {"work/B-0002-slow.md": BUG.replace("B-0001", "B-0002"),
                                                "src/app.py": "fixed\n"})
    assert "B-0002 is in the bug lane" in check(repo, capsys)[1]


def test_a_fix_after_a_report_edit_still_needs_a_test(repo, capsys):
    commit(repo, "B-0001: edit the report", {"work/B-0001-crash.md": BUG + "\nMore.\n"})
    commit(repo, "B-0001: fix it", {"src/app.py": "fixed\n"})
    assert "B-0001 is in the bug lane" in check(repo, capsys)[1]


@pytest.mark.parametrize("status", ["done", "dropped"])
def test_closing_or_dropping_needs_a_test(repo, capsys, status):
    commit(repo, "B-0001: close it", {"work/B-0001-crash.md": BUG.replace("status: open", f"status: {status}")})
    code, err = check(repo, capsys)
    assert code == 1 and "B-0001 is in the bug lane" in err


def test_closing_and_leaving_the_lane_at_once_needs_a_test(repo, capsys):
    text = BUG.replace("status: open", "status: done").replace("lane: bug\n", "")
    commit(repo, "B-0001: close it", {"work/B-0001-crash.md": text})
    assert "B-0001 is in the bug lane" in check(repo, capsys)[1]


def test_deleting_the_bugs_file_needs_a_test(repo, capsys):
    git(repo, "rm", "-q", "work/B-0001-crash.md")
    git(repo, "commit", "-q", "-m", "B-0001: remove the report")
    assert "B-0001 is in the bug lane" in check(repo, capsys)[1]


# --- a --range with no `..` is refused, not a crash ---


@pytest.mark.parametrize("given", ["HEAD", "main", "main...pr"])
def test_a_range_without_two_dots_is_refused_with_its_syntax(repo, capsys, given):
    code = epicure.main(["--root", str(repo), "check", "--range", given])
    err = capsys.readouterr().err
    assert code == 1
    assert "BASE..TIP" in err and "Traceback" not in err
