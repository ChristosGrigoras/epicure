"""epicure status lists the unfinished work items by status."""

from pathlib import Path

import pytest

import epicure
from _epicure.status import by_status, children_of


def item(item_id: str, type_: str, status: str, parent: str = "", title: str = "") -> str:
    parent_line = f"parent: {parent}\n" if parent else ""
    return f'---\nid: {item_id}\ntype: {type_}\nstatus: {status}\ntitle: "{title or item_id + " title"}"\n{parent_line}---\n'


def write(folder: Path, *items: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for text in items:
        item_id = text.split("id: ", 1)[1].split("\n", 1)[0]
        (folder / f"{item_id}-x.md").write_text(text, encoding="utf-8")


def work_of(*items: str) -> epicure.Work:
    return epicure.parse_work((Path(f"work/{text.split('id: ', 1)[1].split(chr(10), 1)[0]}-x.md"), text)
                              for text in items)


ITEMS = (
    item("F-0001", "feature", "draft"),
    item("P-0001", "plan", "approved", "F-0001"),
    item("T-0001", "task", "open", "P-0001"),
    item("T-0002", "task", "done", "P-0001"),
    item("B-0001", "bug", "dropped"),
)


def test_unfinished_items_are_grouped_in_the_order_work_moves():
    groups = by_status(work_of(*ITEMS))
    assert [(status, [i.id for i in items]) for status, items in groups] == [
        ("draft", ["F-0001"]), ("approved", ["P-0001"]), ("open", ["T-0001"])]


def test_finished_items_come_last_and_only_with_all():
    groups = by_status(work_of(*ITEMS), include_finished=True)
    assert [status for status, _ in groups] == ["draft", "approved", "open", "done", "dropped"]


def test_a_group_is_sorted_by_id():
    groups = by_status(work_of(item("T-0010", "task", "open"), item("T-0002", "task", "open")))
    assert [i.id for i in groups[0][1]] == ["T-0002", "T-0010"]


def test_children_are_found_by_parent():
    children = children_of(work_of(*ITEMS))
    assert sorted(c.id for c in children["P-0001"]) == ["T-0001", "T-0002"]


def test_the_command_prints_id_type_title_and_parent(tmp_path, capsys):
    write(tmp_path / "work", *ITEMS)
    assert epicure.main(["--root", str(tmp_path), "status"]) == 0
    out = capsys.readouterr().out
    assert "approved (1)" in out
    assert "  P-0001  plan     P-0001 title  [F-0001]" in out
    assert "T-0002" not in out and "B-0001" not in out


def test_all_adds_done_and_dropped(tmp_path, capsys):
    write(tmp_path / "work", *ITEMS)
    assert epicure.main(["--root", str(tmp_path), "status", "--all"]) == 0
    out = capsys.readouterr().out
    assert "done (1)" in out and "dropped (1)" in out


def test_nothing_unfinished_says_so(tmp_path, capsys):
    write(tmp_path / "work", item("T-0001", "task", "done"))
    assert epicure.main(["--root", str(tmp_path), "status"]) == 0
    assert "Nothing is unfinished." in capsys.readouterr().out


def test_a_broken_file_is_reported_and_the_rest_still_listed(tmp_path, capsys):
    write(tmp_path / "work", item("T-0001", "task", "open"))
    (tmp_path / "work" / "T-0002-bad.md").write_text("no front matter\n", encoding="utf-8")
    assert epicure.main(["--root", str(tmp_path), "status"]) == 0
    captured = capsys.readouterr()
    assert "T-0001" in captured.out and "T-0002" in captured.err


def test_no_work_folder_is_an_error(tmp_path, capsys):
    assert epicure.main(["--root", str(tmp_path), "status"]) == 1
    assert "no work/ folder" in capsys.readouterr().err


def test_a_split_project_reads_the_work_repo(tmp_path, capsys, monkeypatch):
    code, work_repo = tmp_path / "code", tmp_path / "work-repo"
    code.mkdir()
    (code / ".epicure.toml").write_text('[work]\nremote = "git@example.com:o/w.git"\n', encoding="utf-8")
    write(work_repo / "work", item("T-0001", "task", "open", title="In the work repo"))
    monkeypatch.setenv(epicure.WORK_ENV, str(work_repo))
    assert epicure.main(["--root", str(code), "status"]) == 0
    assert "In the work repo" in capsys.readouterr().out


def test_a_split_project_without_the_work_repo_says_so(tmp_path, capsys, monkeypatch):
    (tmp_path / ".epicure.toml").write_text('[work]\nremote = "git@example.com:o/w.git"\n', encoding="utf-8")
    monkeypatch.delenv(epicure.WORK_ENV, raising=False)
    assert epicure.main(["--root", str(tmp_path), "status"]) == 1
    assert epicure.WORK_ENV in capsys.readouterr().err


# Stale statuses

from _epicure.status import stale  # noqa: E402


def test_an_approved_plan_whose_tasks_are_all_done_is_flagged():
    flags = stale(work_of(item("P-0001", "plan", "approved"), item("T-0001", "task", "done", "P-0001"),
                          item("B-0001", "bug", "dropped", "P-0001")))
    assert len(flags) == 1 and flags[0].startswith("P-0001 is approved") and "2 tasks and bugs" in flags[0]


@pytest.mark.parametrize("items", [
    (item("P-0001", "plan", "approved"),),  # just approved: no tasks yet
    (item("P-0001", "plan", "approved"), item("T-0001", "task", "done", "P-0001"),
     item("T-0002", "task", "open", "P-0001")),  # one still open
    (item("P-0001", "plan", "done"), item("T-0001", "task", "done", "P-0001")),  # already closed
])
def test_a_plan_that_is_not_stale_is_not_flagged(items):
    assert stale(work_of(*items)) == []


def test_a_feature_whose_plans_are_all_done_is_flagged():
    flags = stale(work_of(item("F-0001", "feature", "draft"), item("P-0001", "plan", "done", "F-0001")))
    assert len(flags) == 1 and flags[0].startswith("F-0001 is draft") and "feature" in flags[0]


def test_an_epic_is_checked_the_same_way():
    flags = stale(work_of(item("E-0001", "epic", "open"), item("F-0001", "feature", "dropped", "E-0001")))
    assert len(flags) == 1 and flags[0].startswith("E-0001")


@pytest.mark.parametrize("items", [
    (item("F-0001", "feature", "draft"),),  # no children
    (item("F-0001", "feature", "draft"), item("P-0001", "plan", "done", "F-0001"),
     item("P-0002", "plan", "proposed", "F-0001")),  # one plan still to do
    (item("F-0001", "feature", "done"), item("P-0001", "plan", "done", "F-0001")),
])
def test_a_feature_that_is_not_stale_is_not_flagged(items):
    assert stale(work_of(*items)) == []


def test_an_open_task_under_a_finished_plan_is_flagged():
    flags = stale(work_of(item("P-0001", "plan", "done"), item("T-0001", "task", "open", "P-0001")))
    assert flags == ["T-0001 is open, but its plan P-0001 is done."]


def test_an_open_task_under_an_approved_plan_is_not_flagged():
    assert stale(work_of(item("P-0001", "plan", "approved"), item("T-0001", "task", "open", "P-0001"))) == []


def test_the_command_prints_the_flags_after_the_groups(tmp_path, capsys):
    write(tmp_path / "work", item("P-0001", "plan", "done"), item("T-0001", "task", "open", "P-0001"))
    assert epicure.main(["--root", str(tmp_path), "status"]) == 0
    out = capsys.readouterr().out
    assert out.index("open (1)") < out.index("Possibly stale")
    assert "T-0001 is open, but its plan P-0001 is done." in out

