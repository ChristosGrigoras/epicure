"""GOV-001, every change traces to a work item."""

import subprocess
from pathlib import Path

import pytest

import epicure


def item_text(item_id: str, type: str = "task", status: str = "open") -> str:
    # Tasks and bugs here are in the quick lane, so these tests see GOV-001 only (GOV-004 is in test_gov004).
    lane = "lane: quick\n" if type in ("task", "bug") else ""
    return f"---\nid: {item_id}\ntype: {type}\nstatus: {status}\ntitle: An item\n{lane}---\n"


def work_of(*items: tuple[str, str, str]) -> epicure.Work:
    return epicure.parse_work((Path(f"work/{i}-x.md"), item_text(i, t, s)) for i, t, s in items)


# --- the rule, on its own ---

WORK = work_of(
    ("T-0001", "task", "open"),
    ("T-0002", "task", "done"),
    ("T-0003", "task", "dropped"),
    ("T-0004", "task", "draft"),
    ("B-0001", "bug", "open"),
    ("S-0001", "spike", "open"),
    ("P-0001", "plan", "draft"),
    ("P-0002", "plan", "proposed"),
    ("P-0003", "plan", "approved"),
    ("P-0004", "plan", "done"),
    ("E-0001", "epic", "open"),
    ("F-0001", "feature", "draft"),
    ("F-0002", "feature", "done"),
)


@pytest.mark.parametrize(
    "message",
    ["T-0001: open task", "B-0001: open bug", "S-0001: open spike", "P-0001: draft plan", "P-0002: proposed plan",
     "P-0003: approved plan", "E-0001: open epic", "F-0001: draft feature",
     "T-0001: subject\n\nBody citing T-9999 is not checked"],
)
def test_citable_items_pass(message):
    assert epicure.check_message(message, WORK) == []


@pytest.mark.parametrize(
    ("message", "refused"),
    [
        ("fix the thing", "must start with a work item ID"),
        ("", "must start with a work item ID"),
        ("T-0001 missing colon", "must start with a work item ID"),
        ("see T-0001: not at the start", "must start with a work item ID"),
        ("T-9999: invented", "T-9999 has no file"),
        ("T-0002: done task", "status done"),
        ("T-0003: dropped task", "status dropped"),
        ("T-0004: draft task", "status draft"),
        ("P-0004: done plan", "status done"),
        ("F-0002: done feature", "status done"),
    ],
)
def test_refusals_name_gov001(message, refused):
    refusals = epicure.check_message(message, WORK)
    assert len(refusals) == 1
    assert refusals[0].startswith("GOV-001:") and refused in refusals[0]


def test_done_task_hint_says_create_a_new_item():
    assert "create a new task or bug" in epicure.check_message("T-0002: more", WORK)[0]


def test_status_is_read_before_the_commit():
    before = work_of(("T-0001", "task", "open"))
    after = work_of(("T-0001", "task", "done"))
    assert epicure.check_message("T-0001: close it", after, before) == []
    assert epicure.check_message("T-0001: more after closing", after, after) != []


def test_item_created_by_the_commit_is_read_after():
    assert epicure.check_message("T-0001: create it", work_of(("T-0001", "task", "open")), epicure.Work()) == []


# --- the commit-msg hook path, in a real git repo ---


def run(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    run(tmp_path, "init", "-q", "-b", "main")
    run(tmp_path, "config", "user.email", "test@example.com")
    run(tmp_path, "config", "user.name", "Test")
    return tmp_path


def stage(repo: Path, name: str, text: str) -> None:
    path = repo / "work" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    run(repo, "add", str(path))


def hook(repo: Path, message: str) -> int:
    msg = repo / ".git" / "COMMIT_EDITMSG"
    msg.write_text(message, encoding="utf-8")
    return epicure.main(["--root", str(repo), "check", "--commit-msg", str(msg)])


def test_first_commit_creating_its_item_passes(repo):
    stage(repo, "T-0001-a.md", item_text("T-0001"))
    assert hook(repo, "T-0001: start\n") == 0


def test_closing_commit_passes_and_later_commits_are_refused(repo, capsys):
    stage(repo, "T-0001-a.md", item_text("T-0001"))
    run(repo, "commit", "-q", "-m", "T-0001: start")
    stage(repo, "T-0001-a.md", item_text("T-0001", status="done"))
    assert hook(repo, "T-0001: close\n") == 0
    run(repo, "commit", "-q", "-m", "T-0001: close")
    (repo / "notes.txt").write_text("x")
    run(repo, "add", "notes.txt")
    assert hook(repo, "T-0001: more\n") == 1
    assert "GOV-001: T-0001 is a task with status done" in capsys.readouterr().err


def test_index_not_working_tree_is_what_counts(repo):
    stage(repo, "T-0001-a.md", item_text("T-0001"))
    run(repo, "commit", "-q", "-m", "T-0001: start")
    (repo / "work" / "T-0002-b.md").write_text(item_text("T-0002"), encoding="utf-8")  # not staged
    assert hook(repo, "T-0002: unstaged item\n") == 1


def test_merge_commits_are_not_checked(repo):
    stage(repo, "T-0001-a.md", item_text("T-0001"))
    run(repo, "commit", "-q", "-m", "T-0001: start")
    run(repo, "checkout", "-q", "-b", "side")
    (repo / "a.txt").write_text("a")
    run(repo, "add", "a.txt")
    run(repo, "commit", "-q", "-m", "T-0001: side")
    run(repo, "checkout", "-q", "main")
    (repo / "b.txt").write_text("b")
    run(repo, "add", "b.txt")
    run(repo, "commit", "-q", "-m", "T-0001: main")
    run(repo, "merge", "-q", "--no-commit", "--no-ff", "side")
    assert hook(repo, "Merge branch 'side'\n") == 0


def test_an_item_created_as_done_is_told_to_commit_it_open_first(repo, capsys):
    """The usual advice (create a new task) would be refused the same way."""
    stage(repo, "T-0001-a.md", item_text("T-0001"))
    run(repo, "commit", "-q", "-m", "T-0001: start")
    stage(repo, "T-0002-b.md", item_text("T-0002", status="done"))
    assert hook(repo, "T-0002: do it and close it\n") == 1
    err = capsys.readouterr().err
    assert "T-0002 is new in this commit" in err and "commit it while open first" in err
    assert "create a new task" not in err


def test_an_existing_done_item_still_gets_the_usual_advice(repo, capsys):
    stage(repo, "T-0001-a.md", item_text("T-0001", status="done"))
    run(repo, "commit", "-q", "--no-verify", "-m", "T-0001: start")
    assert hook(repo, "T-0001: more\n") == 1
    err = capsys.readouterr().err
    assert "create a new task or bug" in err and "new in this commit" not in err


# --- A project may keep its own prefix after the ID ---

@pytest.mark.parametrize("message", [
    "T-0001: feat: add the parser",
    "T-0001: fix(parser): handle empty input",
    "T-0001: feat!: drop the old flag\n\nBREAKING CHANGE: the flag is gone",
    "B-0001: [ci] speed up the build",
])
def test_a_conventional_commit_prefix_after_the_id_passes(message):
    assert epicure.check_message(message, WORK) == []


@pytest.mark.parametrize("message", ["feat: T-0001: add the parser", "feat(T-0001): add the parser"])
def test_the_id_must_still_come_first(message):
    refusals = epicure.check_message(message, WORK)
    assert len(refusals) == 1 and refusals[0].startswith("GOV-001:")
