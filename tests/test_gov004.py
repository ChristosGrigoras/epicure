"""GOV-004, plan before build."""

import subprocess
from pathlib import Path

import pytest

import epicure


def item(item_id: str, type: str, status: str, **extra: str) -> tuple[Path, str]:
    lines = [f"id: {item_id}", f"type: {type}", f"status: {status}", "title: An item"]
    lines += [f"{key}: {value}" for key, value in extra.items()]
    return Path(f"work/{item_id}-x.md"), "---\n" + "\n".join(lines) + "\n---\n"


WORK = epicure.parse_work(
    [
        item("P-0001", "plan", "approved"),
        item("P-0002", "plan", "draft"),
        item("P-0003", "plan", "proposed"),
        item("P-0004", "plan", "done"),
        item("T-0001", "plan", "approved"),  # a plan whose ID has a T prefix
        item("F-0001", "feature", "open"),
        item("T-0010", "task", "open", parent="P-0001"),
        item("T-0011", "task", "open", parent="T-0001"),
        item("T-0012", "task", "open", lane="quick"),
        item("T-0013", "task", "open", parent="P-0002", lane="quick"),
        item("B-0001", "bug", "open", parent="P-0001"),
        item("S-0001", "spike", "open"),
        item("T-0020", "task", "open", parent="P-0002"),
        item("T-0021", "task", "open", parent="P-0003"),
        item("T-0022", "task", "open", parent="P-0004"),
        item("T-0023", "task", "open"),
        item("T-0024", "task", "open", parent="P-0099"),
        item("T-0025", "task", "open", parent="F-0001"),
        item("T-0026", "task", "open", lane="slow"),
        item("B-0002", "bug", "open", parent="P-0002"),
    ]
)


@pytest.mark.parametrize(
    "message",
    [
        "T-0010: task under an approved plan",
        "T-0011: plan found by its type, not its prefix",
        "T-0012: quick lane needs no plan",
        "T-0013: quick lane even under an unapproved plan",
        "B-0001: bug under an approved plan",
        "S-0001: spikes need no plan",
        "P-0002: writing a plan needs no plan",
        "F-0001: features are not checked",
    ],
)
def test_planned_work_passes(message):
    assert epicure.check_message(message, WORK) == []


@pytest.mark.parametrize(
    ("message", "refused"),
    [
        ("T-0020: plan is draft", "plan P-0002, which is draft, not approved"),
        ("T-0021: plan is proposed", "plan P-0003, which is proposed, not approved"),
        ("T-0022: plan is done", "plan P-0004, which is done, not approved"),
        ("T-0023: no parent", "has no parent plan"),
        ("T-0024: parent missing", "P-0099, which has no file"),
        ("T-0025: parent is a feature", "F-0001, which is a feature, not a plan"),
        ("T-0026: lane must be exactly quick", "has no parent plan"),
        ("B-0002: bug under a draft plan", "plan P-0002, which is draft"),
    ],
)
def test_unplanned_work_is_refused_naming_gov004(message, refused):
    refusals = epicure.check_message(message, WORK)
    assert len(refusals) == 1
    assert refusals[0].startswith("GOV-004:") and refused in refusals[0]
    assert "never set status: approved yourself" in refusals[0]


def test_plan_status_is_read_before_the_commit():
    """A commit that approves the plan cannot also be the first build commit under it."""
    before = epicure.parse_work([item("P-0001", "plan", "proposed"), item("T-0001", "task", "open", parent="P-0001")])
    after = epicure.parse_work([item("P-0001", "plan", "approved"), item("T-0001", "task", "open", parent="P-0001")])
    assert epicure.check_message("T-0001: build", after, before) != []
    assert epicure.check_message("T-0001: build", after, after) == []


def test_lane_added_in_the_same_commit_does_not_count():
    before = epicure.parse_work([item("T-0001", "task", "open")])
    after = epicure.parse_work([item("T-0001", "task", "open", lane="quick")])
    assert epicure.check_message("T-0001: sneak it in", after, before) != []


SPIKE = epicure.parse_work([item("S-0001", "spike", "open")]).items["S-0001"]


def test_spike_answer_alone_may_reach_main():
    assert epicure.check_spike_to_main(SPIKE, ["work/S-0001-x.md"]) == []


def test_spike_code_on_its_way_to_main_is_refused():
    refusals = epicure.check_spike_to_main(SPIKE, ["work/S-0001-x.md", "src/prototype.py"])
    assert len(refusals) == 1
    assert refusals[0].startswith("GOV-004:") and "src/prototype.py" in refusals[0]


def test_spike_rule_ignores_other_types():
    task = epicure.parse_work([item("T-0001", "task", "open", lane="quick")]).items["T-0001"]
    assert epicure.check_spike_to_main(task, ["src/app.py"]) == []


QUICK = epicure.parse_work([item("T-0001", "task", "open", lane="quick")]).items["T-0001"]
PLAIN = epicure.parse_work([item("T-0001", "task", "open")]).items["T-0001"]


def test_quick_lane_commit_with_one_code_file_passes():
    """One code file, and the work items it touches, is what the quick lane allows."""
    assert epicure.check_quick_lane(QUICK, ["work/T-0001-x.md", "src/app.py"]) == []


def test_quick_lane_commit_with_two_code_files_is_refused():
    refusals = epicure.check_quick_lane(QUICK, ["work/T-0001-x.md", "src/app.py", "src/other.py"])
    assert len(refusals) == 1
    assert refusals[0].startswith("GOV-004:") and "src/other.py" in refusals[0]


def test_the_one_file_rule_ignores_items_outside_the_quick_lane():
    assert epicure.check_quick_lane(PLAIN, ["src/app.py", "src/other.py"]) == []


def test_a_quick_lane_range_with_two_code_files_is_refused(tmp_path):
    """check --range is what CI runs, so it must refuse the commit, not only the rule function."""
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    (tmp_path / "README.md").write_text("base\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "T-0001-x.md").write_text(
        "---\nid: T-0001\ntype: task\nstatus: open\ntitle: X\nlane: quick\n---\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    (tmp_path / "src" / "other.py").write_text("b = 2\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "T-0001: two files in the quick lane")
    refusals = epicure.check_range(tmp_path, "HEAD~1..HEAD", epicure.load_config(tmp_path))
    assert any("src/other.py" in refusal for refusal in refusals), refusals
