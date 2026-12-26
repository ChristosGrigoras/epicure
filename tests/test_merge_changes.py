"""Changes made inside a merge commit, beyond what its parents bring, are checked like any other (B-0002)."""

import re

import pytest

from test_approvals import check, commit, delegated, git, keys, pytestmark, repo  # noqa: F401
from test_approvals_history import branch, change, forked, merge  # noqa: F401

not_yet = pytest.mark.xfail(strict=True, reason="B-0002 is open: the range check skips a merge commit's own changes")


@not_yet
def test_code_added_inside_a_merge_commit_needs_a_work_item(forked):  # noqa: F811
    project, _ = forked
    merge(project, "main", edit=lambda: (project / "docs" / "extra.md").write_text("x\n"))
    assert any("GOV-001" in refusal for refusal in check(project, "main"))


@pytest.fixture
def watching(forked):  # noqa: F811
    """`forked`, where docs/deps.txt is a watched dependency file."""
    project, _ = forked
    config = project / ".epicure.toml"
    config.write_text(re.sub(r"(?m)^watch = .*$", 'watch = ["docs/deps.txt"]', config.read_text()))
    commit(project, "P-0001: watch the dependencies")
    return project


def add_dependency(project):
    (project / "docs" / "deps.txt").write_text("requests\n")


def test_a_dependency_added_in_an_ordinary_commit_needs_an_adr(watching):
    add_dependency(watching)
    commit(watching, "P-0001: add requests")
    assert any("GOV-002" in refusal for refusal in check(watching, "main"))


@not_yet
def test_a_dependency_added_inside_a_merge_commit_needs_an_adr(watching):
    merge(watching, "main", edit=lambda: add_dependency(watching))
    assert any("GOV-002" in refusal for refusal in check(watching, "main"))


@not_yet
def test_a_merge_that_drops_what_the_other_side_brought_needs_a_work_item(forked):  # noqa: F811
    project, _ = forked
    git(project, "merge", "-q", "-s", "ours", "-m", "Merge", "main")
    assert not (project / "docs" / "main.md").exists()
    assert any("GOV-001" in refusal for refusal in check(project, "main"))


# What must keep passing.

def test_a_merge_that_only_joins_its_parents_passes(forked):  # noqa: F811
    project, _ = forked
    merge(project, "main")
    assert (project / "docs" / "main.md").exists() and check(project, "main") == []


def test_a_merge_that_only_resolves_a_conflict_passes(forked):  # noqa: F811
    project, _ = forked
    shared = project / "docs" / "shared.md"
    for name in ("main", "pr"):
        git(project, "switch", "-q", name)
        shared.write_text(f"{name}\n")
        change(project, f"{name}-2.md")
    merge(project, "main", edit=lambda: shared.write_text("main and pr\n"))
    assert check(project, "main") == []
