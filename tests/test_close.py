"""epicure close sets an item's status and ticks its boxes, and touches nothing else."""

import subprocess

import pytest

import epicure
from _epicure.close import close_text
from test_init import git, repo  # noqa: F401  (the repo fixture)

TASK = """---
id: T-0001
type: task
status: open
title: "Do it"
parent: P-0001
---

# T-0001 Do it

Some text with a - [ ] box that is not a criterion.

## Done when

- [ ] it works
- [x] already ticked
* [ ] a star bullet

## Notes

- [ ] a box under another heading stays as it is
"""


def test_a_task_gets_done_and_its_boxes_under_done_when_are_ticked():
    text, ticked = close_text(TASK, "done")
    assert "status: done" in text and "status: open" not in text
    assert "- [x] it works" in text and "* [x] a star bullet" in text
    assert ticked == ["it works", "a star bullet"]


def test_boxes_elsewhere_and_all_other_bytes_are_left_alone():
    text, _ = close_text(TASK, "done")
    assert "box that is not a criterion" in text and "- [ ] a box under another heading stays as it is" in text
    expected = (TASK.replace("status: open", "status: done").replace("- [ ] it works", "- [x] it works")
                .replace("* [ ] a star", "* [x] a star"))
    assert text == expected


def test_acceptance_criteria_is_a_criteria_heading_too():
    text, ticked = close_text("---\nid: F-0001\nstatus: draft\n---\n## Acceptance criteria\n\n- [ ] one\n", "done")
    assert ticked == ["one"] and "- [x] one" in text


def test_dropped_sets_the_status_and_ticks_nothing():
    text, ticked = close_text(TASK, "dropped")
    assert "status: dropped" in text and ticked == [] and "- [ ] it works" in text


def test_windows_line_endings_are_kept():
    text, _ = close_text(TASK.replace("\n", "\r\n"), "done")
    assert "status: done\r\n" in text and "- [x] it works\r\n" in text and "\n" not in text.replace("\r\n", "")


LANES = {"task": "lane: quick\n", "bug": "lane: bug\n"}  # so GOV-004 needs no approved plan in the fixture


def item(kind: str, item_id: str, status: str) -> str:
    parent_line = LANES.get(kind, "")
    return (f'---\nid: {item_id}\ntype: {kind}\nstatus: {status}\ntitle: "T {item_id}"\n{parent_line}---\n\n'
            "## Done when\n\n- [ ] it is done\n")


@pytest.mark.parametrize("kind,item_id,status,noun", [("task", "T-0002", "open", "task"),
                                                       ("bug", "B-0002", "open", "bug"),
                                                       ("plan", "P-0002", "approved", "plan"),
                                                       ("feature", "F-0002", "draft", "feature")])
def test_each_kind_of_item_closes_and_the_printed_subject_passes_the_hook(repo, kind, item_id, status, noun, capsys):
    (repo / "work").mkdir()
    (repo / "work" / f"{item_id}-x.md").write_text(item(kind, item_id, status))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "first work")
    assert epicure.main(["--root", str(repo), "close", item_id]) == 0
    out = capsys.readouterr().out
    assert f"{item_id}: status set to done" in out and "ticked: it is done" in out
    subject = out.split("like:\n  ", 1)[1].splitlines()[0]
    assert subject == f"{item_id}: mark the {noun} done"
    message = repo / "msg.txt"
    message.write_text(subject + "\n")
    git(repo, "add", f"work/{item_id}-x.md")
    assert epicure.main(["--root", str(repo), "check", "--commit-msg", str(message)]) == 0
    assert "last commit that can cite" in out


def test_dropped_from_the_command_and_an_unknown_id(repo, capsys):
    (repo / "work").mkdir()
    (repo / "work" / "T-0003-x.md").write_text(item("task", "T-0003", "open"))
    assert epicure.main(["--root", str(repo), "close", "T-0003", "--dropped"]) == 0
    assert "status: dropped" in (repo / "work" / "T-0003-x.md").read_text()
    assert "ticked" not in capsys.readouterr().out
    assert epicure.main(["--root", str(repo), "close", "T-9999"]) == 1
    assert "T-9999 has no file in work/" in capsys.readouterr().err


def write_item(repo, text: str, item_id: str) -> None:
    (repo / "work").mkdir(exist_ok=True)
    (repo / "work" / f"{item_id}-x.md").write_text(text)


def commit_all(repo, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", message)


def snapshot_work(repo) -> dict[str, str]:
    return {p.name: p.read_text() for p in sorted((repo / "work").glob("*.md"))}


@pytest.mark.parametrize("status", ["done", "dropped"])
def test_an_item_that_is_already_closed_is_refused_and_nothing_changes(repo, capsys, status):
    write_item(repo, item("task", "T-0004", status), "T-0004")
    before = snapshot_work(repo)
    assert epicure.main(["--root", str(repo), "close", "T-0004"]) == 1
    assert f"T-0004 is already {status}" in capsys.readouterr().err
    assert snapshot_work(repo) == before


@pytest.mark.parametrize("kind", ["plan", "epic", "feature"])
def test_a_parent_with_an_unfinished_child_is_refused_and_names_it(repo, capsys, kind):
    write_item(repo, item(kind, "P-0005", "approved" if kind == "plan" else "draft"), "P-0005")
    write_item(repo, item("task", "T-0005", "open") + "parent: nope\n", "T-0005")  # not a child
    (repo / "work" / "T-0006-x.md").write_text(item("task", "T-0006", "open").replace("lane: quick", "parent: P-0005"))
    (repo / "work" / "T-0007-x.md").write_text(
        item("task", "T-0007", "done").replace("lane: quick", "parent: P-0005"))
    before = snapshot_work(repo)
    assert epicure.main(["--root", str(repo), "close", "P-0005"]) == 1
    err = capsys.readouterr().err
    assert "T-0006" in err and "T-0007" not in err and "T-0005" not in err
    assert snapshot_work(repo) == before


def test_a_parent_whose_children_are_all_finished_closes(repo):
    write_item(repo, item("plan", "P-0006", "approved"), "P-0006")
    (repo / "work" / "T-0008-x.md").write_text(item("task", "T-0008", "done").replace("lane: quick", "parent: P-0006"))
    assert epicure.main(["--root", str(repo), "close", "P-0006"]) == 0


def bug_text() -> str:
    return item("bug", "B-0003", "open")


def test_a_bug_lane_bug_with_no_test_in_its_history_closes_with_a_warning(repo, capsys):
    write_item(repo, bug_text(), "B-0003")
    commit_all(repo, "B-0003: report the bug")
    assert epicure.main(["--root", str(repo), "close", "B-0003"]) == 0
    out = capsys.readouterr().out
    assert "warning: B-0003 is a lane: bug bug" in out and "status: done" in (repo / "work" / "B-0003-x.md").read_text()


def test_a_bug_lane_bug_with_a_test_already_merged_gets_no_warning(repo, capsys):
    write_item(repo, bug_text(), "B-0003")
    commit_all(repo, "B-0003: report the bug")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_bug.py").write_text("def test_it(): ...\n")
    commit_all(repo, "B-0003: the test that reproduces it")
    assert epicure.main(["--root", str(repo), "close", "B-0003"]) == 0
    assert "warning" not in capsys.readouterr().out


def test_a_test_written_but_not_committed_yet_counts(repo, capsys):
    write_item(repo, bug_text(), "B-0003")
    commit_all(repo, "B-0003: report the bug")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_bug.py").write_text("def test_it(): ...\n")
    assert epicure.main(["--root", str(repo), "close", "B-0003"]) == 0
    assert "warning" not in capsys.readouterr().out


def test_dropping_a_bug_lane_bug_does_not_warn(repo, capsys):
    write_item(repo, bug_text(), "B-0003")
    commit_all(repo, "B-0003: report the bug")
    assert epicure.main(["--root", str(repo), "close", "B-0003", "--dropped"]) == 0
    assert "warning" not in capsys.readouterr().out


def test_in_a_split_code_repo_it_refuses_and_says_to_run_it_in_the_work_repo(repo, capsys):
    write_item(repo, item("task", "T-0009", "open"), "T-0009")
    (repo / ".epicure.toml").write_text('[work]\nremote = "git@example.com:o/work.git"\n')
    before = snapshot_work(repo)
    assert epicure.main(["--root", str(repo), "close", "T-0009"]) == 1
    assert "work repo" in capsys.readouterr().err and snapshot_work(repo) == before
