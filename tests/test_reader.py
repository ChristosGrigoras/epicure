"""The work-item reader and the check skeleton."""

from pathlib import Path

import pytest

import epicure

GOOD = """---
id: T-0042
type: task
status: open
title: "Refuse: commits # with unknown IDs"
parent: P-0007
---

# T-0042
"""


def write(work: Path, name: str, text: str) -> Path:
    work.mkdir(exist_ok=True)
    path = work / name
    path.write_text(text, encoding="utf-8")
    return path


def item_text(item_id: str = "T-0042", **overrides: str) -> str:
    fields = {"id": item_id, "type": "task", "status": "open", "title": "A task", "lane": "quick", **overrides}
    body = "\n".join(f"{key}: {value}" for key, value in fields.items())
    return f"---\n{body}\n---\n\nBody\n"


# --- front matter ---


def test_parses_flat_front_matter_and_strips_quotes(tmp_path):
    fields = epicure.parse_front_matter(GOOD, tmp_path / "x.md")
    assert fields == {
        "id": "T-0042",
        "type": "task",
        "status": "open",
        "title": "Refuse: commits # with unknown IDs",
        "parent": "P-0007",
    }


def test_blank_lines_are_allowed(tmp_path):
    assert epicure.parse_front_matter("---\nid: T-0001\n\ntype: task\n---\n", tmp_path / "x.md") == {
        "id": "T-0001",
        "type": "task",
    }


@pytest.mark.parametrize(
    ("text", "line", "message"),
    [
        ("", 1, "must start with '---'"),
        ("# Title\n---\nid: T-0001\n---\n", 1, "must start with '---'"),
        ("---\nid: T-0001\n", 2, "never closed"),
        ("---\nid T-0001\n---\n", 2, "expected 'key: value'"),
        ("---\nId: T-0001\n---\n", 2, "lowercase"),
        ("---\nid: T-0001\nid: T-0002\n---\n", 3, "appears twice"),
        ("---\nid:\n---\n", 2, "needs a value"),
        ("---\nid:T-0001\n---\n", 2, "needs a value"),
        ("---\nparent: P-0001\n  child: P-0002\n---\n", 3, "indented"),
        ("---\nparent: [P-0001, P-0002]\n---\n", 2, "lists"),
        ("---\nparent: - P-0001\n---\n", 2, "lists"),
        ("---\nparent: P-0001  # the plan\n---\n", 2, "'#'"),
        ("---\ntitle: Plan: v0.1\n---\n", 2, "': '"),
        ('---\ntitle: "unclosed\n---\n', 2, "quotes"),
        ('---\ntitle: "say "hi""\n---\n', 2, "quotes"),
    ],
)
def test_malformed_front_matter_is_refused_with_line(tmp_path, text, line, message):
    with pytest.raises(epicure.FrontMatterError) as error:
        epicure.parse_front_matter(text, tmp_path / "x.md")
    assert error.value.line == line
    assert message in str(error.value)


# --- work items ---


def test_reads_every_item_in_work(tmp_path):
    work = tmp_path / "work"
    write(work, "T-0042-a.md", GOOD)
    write(work, "P-0007-plan.md", item_text("P-0007", type="plan", status="approved"))
    result = epicure.read_work(work)
    assert result.problems == []
    assert set(result.items) == {"T-0042", "P-0007"}
    assert result.items["T-0042"].parent == "P-0007"
    assert result.items["P-0007"].type == "plan"


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("T-0042-a.md", "---\nid: T-0042\ntype: task\nstatus: open\n---\n", "missing title"),
        ("T-0042-a.md", item_text("T-42"), "four digits"),
        ("T-0042-a.md", item_text(type="story"), "type 'story'"),
        ("T-0042-a.md", item_text(status="closed"), "status 'closed'"),
        ("T-0043-a.md", item_text(), "file name must start with 'T-0042-'"),
    ],
)
def test_invalid_items_become_problems(tmp_path, name, text, message):
    work = tmp_path / "work"
    write(work, name, text)
    result = epicure.read_work(work)
    assert result.items == {}
    assert len(result.problems) == 1 and message in result.problems[0]


def test_duplicate_ids_are_problems_and_not_items(tmp_path):
    work = tmp_path / "work"
    write(work, "T-0042-a.md", item_text())
    write(work, "T-0042-b.md", item_text())
    result = epicure.read_work(work)
    assert "T-0042" not in result.items
    assert "T-0042" in result.duplicates
    assert "more than one file" in result.problems[0]


def test_missing_work_folder_is_a_problem(tmp_path):
    assert "no work/ folder" in epicure.read_work(tmp_path / "work").problems[0]


# --- check skeleton ---


def test_commit_subject_skips_git_comments():
    assert epicure.commit_subject("# Please enter a message\n\nT-0042: x\n# more\n") == "T-0042: x"


@pytest.mark.parametrize(
    ("message", "refused"),
    [
        ("T-0042: refuse unknown IDs\n", None),
        ("T-9999: invented\n", "T-9999 has no file"),
        ("T-0043: duplicated\n", "more than one file"),
    ],
)
def test_check_message_refuses_unknown_and_duplicate_ids(tmp_path, message, refused):
    work = tmp_path / "work"
    write(work, "T-0042-a.md", item_text())
    write(work, "T-0043-a.md", item_text("T-0043"))
    write(work, "T-0043-b.md", item_text("T-0043"))
    refusals = epicure.check_message(message, epicure.read_work(work))
    if refused is None:
        assert refusals == []
    else:
        assert len(refusals) == 1 and refusals[0].startswith("GOV-001:") and refused in refusals[0]


def test_cli_exit_codes(tmp_path, capsys):
    write(tmp_path / "work", "T-0042-a.md", item_text())
    msg = tmp_path / "COMMIT_EDITMSG"
    msg.write_text("T-0042: fine\n", encoding="utf-8")
    assert epicure.main(["--root", str(tmp_path), "check", "--commit-msg", str(msg)]) == 0
    msg.write_text("T-9999: invented\n", encoding="utf-8")
    assert epicure.main(["--root", str(tmp_path), "check", "--commit-msg", str(msg)]) == 1
    assert "epicure: GOV-001: T-9999 has no file" in capsys.readouterr().err


def test_cli_refuses_malformed_work(tmp_path, capsys):
    write(tmp_path / "work", "T-0042-a.md", "no front matter\n")
    assert epicure.main(["--root", str(tmp_path), "check"]) == 1
    assert "line 1" in capsys.readouterr().err
