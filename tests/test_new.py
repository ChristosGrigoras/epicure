"""epicure new, with IDs from the epicure/ids counter branch (ADR-0001)."""

import subprocess
import threading
from pathlib import Path

import pytest

import epicure


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def clone(remote: Path, path: Path) -> Path:
    subprocess.run(["git", "clone", "-q", str(remote), str(path)], check=True, capture_output=True)
    git(path, "config", "user.email", "test@example.com")
    git(path, "config", "user.name", "Test")
    return path


@pytest.fixture
def remote(tmp_path):
    """A bare remote with main and an epicure/ids branch, as epicure init will leave it."""
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    seed = clone(bare, tmp_path / "seed")
    (seed / "work").mkdir()
    (seed / "work" / "P-0001-plan.md").write_text(
        "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: Plan\n---\n", encoding="utf-8"
    )
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "P-0001: plan")
    git(seed, "push", "-q", "origin", "main")
    git(seed, "checkout", "-q", "--orphan", "epicure/ids")
    git(seed, "rm", "-rq", "--cached", ".")
    (seed / "ids").write_text("P: 1\n", encoding="utf-8")
    git(seed, "add", "ids")
    git(seed, "commit", "-q", "-m", "epicure: start the counters")
    git(seed, "push", "-q", "origin", "epicure/ids")
    return bare


def counters(bare: Path) -> str:
    return git(bare, "show", "epicure/ids:ids")


# --- allocation ---


def test_allocates_the_next_number_per_type(remote, tmp_path):
    a = clone(remote, tmp_path / "a")
    assert epicure.allocate(a, "T") == "T-0001"
    assert epicure.allocate(a, "T") == "T-0002"
    assert epicure.allocate(a, "P") == "P-0002"
    assert counters(remote) == "P: 2\nT: 2\n"


def test_two_allocations_racing_for_the_same_number_end_with_different_numbers(remote, tmp_path, monkeypatch):
    """B fetches the counter, then A pushes before B does: B's push is refused, B fetches and retries."""
    a, b = clone(remote, tmp_path / "a"), clone(remote, tmp_path / "b")
    import _epicure.ids as ids  # allocate looks git up in its own module (ADR-0004)

    real_git = ids.git
    raced = []

    def git_with_a_racing_push(root, *args):
        if root == b and args[0] == "push" and not raced:
            raced.append(epicure.allocate(a, "T"))  # A gets in between B's fetch and B's push
        return real_git(root, *args)

    monkeypatch.setattr(ids, "git", git_with_a_racing_push)
    b_id = epicure.allocate(b, "T")
    assert raced == ["T-0001"] and b_id == "T-0002"
    assert counters(remote) == "P: 1\nT: 2\n"


def test_many_concurrent_allocations_are_all_different(remote, tmp_path):
    clones = [clone(remote, tmp_path / f"c{i}") for i in range(4)]
    ids: list[str] = []
    lock = threading.Lock()

    def take(repo: Path) -> None:
        for _ in range(3):
            item_id = epicure.allocate(repo, "T")
            with lock:
                ids.append(item_id)

    threads = [threading.Thread(target=take, args=(repo,)) for repo in clones]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(ids) == [f"T-{n:04d}" for n in range(1, 13)]


def test_unreachable_remote_is_refused(remote, tmp_path):
    a = clone(remote, tmp_path / "a")
    git(a, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    with pytest.raises(epicure.AllocationError, match="cannot reach origin"):
        epicure.allocate(a, "T")


def test_remote_without_the_counter_branch_is_refused(tmp_path):
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    a = clone(bare, tmp_path / "a")
    with pytest.raises(epicure.AllocationError, match="no epicure/ids branch; run epicure init"):
        epicure.allocate(a, "T")


def test_numbers_already_used_locally_are_skipped(remote, tmp_path):
    """Bootstrap items made by hand before the counter existed are never handed out again."""
    a = clone(remote, tmp_path / "a")
    (a / "work" / "T-0014-old.md").write_text("x", encoding="utf-8")
    assert epicure.allocate(a, "T") == "T-0015"


# --- the item file ---


def test_new_task_is_written_from_its_template(remote, tmp_path, capsys):
    a = clone(remote, tmp_path / "a")
    assert epicure.main(["--root", str(a), "new", "task", "Refuse: stray files", "--parent", "P-0001"]) == 0
    path = a / "work" / "T-0001-refuse-stray-files.md"
    assert capsys.readouterr().out.strip().endswith("work/T-0001-refuse-stray-files.md")
    item = epicure.read_item(path)
    assert (item.id, item.type, item.status, item.title, item.parent) == (
        "T-0001", "task", "open", "Refuse: stray files", "P-0001"
    )
    assert "# T-0001 Refuse: stray files" in path.read_text(encoding="utf-8")


def test_parent_line_is_left_out_without_a_parent(remote, tmp_path):
    a = clone(remote, tmp_path / "a")
    path = epicure.new_item(a, "epic", "Self-governing repos")
    assert "parent" not in epicure.read_item(path).fields


def test_new_adr_goes_in_docs_adr_with_a_date(remote, tmp_path):
    a = clone(remote, tmp_path / "a")
    path = epicure.new_item(a, "adr", "Use a library", today="2026-11-08")
    assert path == a / "docs" / "adr" / "ADR-0001-use-a-library.md"
    fields = epicure.parse_front_matter(path.read_text(encoding="utf-8"), path)
    assert fields == {"id": "ADR-0001", "status": "proposed", "title": "Use a library", "date": "2026-11-08"}


@pytest.mark.parametrize(
    ("title", "parent", "message"),
    [
        ('Say "hi"', None, "no \" in it"),
        ("two\nlines", None, "one line"),
        ("  ", None, "one line"),
        ("Fine", "P-0099", "parent P-0099 has no file"),
    ],
)
def test_bad_input_is_refused_before_any_id_is_taken(remote, tmp_path, title, parent, message):
    a = clone(remote, tmp_path / "a")
    with pytest.raises(epicure.AllocationError, match=message):
        epicure.new_item(a, "task", title, parent)
    assert counters(remote) == "P: 1\n"


def test_project_templates_override_the_shipped_ones(remote, tmp_path):
    a = clone(remote, tmp_path / "a")
    (a / ".epicure" / "templates").mkdir(parents=True)
    (a / ".epicure" / "templates" / "spike.md").write_text(
        '---\nid: {{id}}\ntype: spike\nstatus: open\ntitle: "{{title}}"\n---\n\nOur own spike format\n', encoding="utf-8"
    )
    path = epicure.new_item(a, "spike", "Try it")
    assert "Our own spike format" in path.read_text(encoding="utf-8")


def test_every_shipped_template_makes_a_valid_item(remote, tmp_path):
    a = clone(remote, tmp_path / "a")
    for kind in ("epic", "feature", "plan", "task", "spike", "bug"):
        item = epicure.read_item(epicure.new_item(a, kind, f"A {kind}", "P-0001" if kind != "epic" else None))
        assert item.type == kind
    assert epicure.read_work(a / "work").problems == []
