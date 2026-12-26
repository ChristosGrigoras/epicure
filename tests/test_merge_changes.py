"""Changes made inside a merge commit, beyond what its parents bring, are checked like any other (B-0002)."""

import re
import subprocess

import pytest

import epicure
from test_approvals import check, commit, delegated, git, keys, pytestmark, repo  # noqa: F401
from test_approvals_history import branch, change, forked, merge  # noqa: F401

def test_code_added_inside_a_merge_commit_needs_a_work_item(forked):  # noqa: F811
    project, _ = forked
    merge(project, "main", "Merge", edit=lambda: (project / "docs" / "extra.md").write_text("x\n"))
    assert any("GOV-001" in refusal for refusal in check(project, "main"))


@pytest.fixture
def watching(forked):  # noqa: F811
    """`forked`, where docs/deps.txt is a watched dependency file."""
    project, _ = forked
    config = project / ".epicure.toml"
    config.write_text(re.sub(r"(?m)^watch = .*$", 'watch = ["docs/deps.txt"]', config.read_text()))
    commit(project, "P-0001: watch the dependencies")
    return project


def conflict(project):
    """Make docs/shared.md conflict between `main` and `pr`, and leave `pr` checked out."""
    for name in ("main", "pr"):
        git(project, "switch", "-q", name)
        (project / "docs" / "shared.md").write_text(f"{name}\n")
        commit(project, f"P-0001: shared, as {name} has it")


def add_dependency(project):
    (project / "docs" / "deps.txt").write_text("requests\n")


def test_a_dependency_added_in_an_ordinary_commit_needs_an_adr(watching):
    add_dependency(watching)
    commit(watching, "P-0001: add requests")
    assert any("GOV-002" in refusal for refusal in check(watching, "main"))


def test_a_dependency_added_inside_a_merge_commit_needs_an_adr(watching):
    merge(watching, "main", "Merge", edit=lambda: add_dependency(watching))
    assert any("GOV-002" in refusal for refusal in check(watching, "main"))


def test_a_merge_that_drops_what_the_other_side_brought_needs_a_work_item(forked):  # noqa: F811
    project, _ = forked
    git(project, "config", "core.hooksPath", "/dev/null")
    git(project, "merge", "-q", "-s", "ours", "-m", "Merge", "main")
    assert not (project / "docs" / "main.md").exists()
    assert any("GOV-001" in refusal for refusal in check(project, "main"))


def test_a_merge_with_changes_of_its_own_passes_when_it_cites_a_work_item(forked):  # noqa: F811
    project, _ = forked
    merge(project, "main", "P-0001: merge main and add extra",
          edit=lambda: (project / "docs" / "extra.md").write_text("x\n"))
    assert check(project, "main") == []


def test_an_edit_beside_a_conflict_needs_a_work_item(forked):  # noqa: F811
    project, _ = forked
    conflict(project)

    def edit():
        (project / "docs" / "shared.md").write_text("main and pr\n")
        (project / "docs" / "extra.md").write_text("x\n")

    merge(project, "main", "Merge", edit=edit)
    refusals = check(project, "main")
    assert len(refusals) == 1 and "docs/extra.md" in refusals[0] and "shared.md" not in refusals[0]


def test_a_change_inside_a_merge_of_three_branches_needs_a_work_item(forked):  # noqa: F811
    project, _ = forked
    branch(project, "third", "pr")
    change(project, "third.md")
    git(project, "switch", "-q", "pr")
    change(project, "pr-2.md")
    git(project, "merge", "-q", "-m", "Merge", "main", "third")
    assert len(git(project, "log", "-1", "--format=%P").stdout.split()) == 3
    assert check(project, "main") == []
    (project / "docs" / "extra.md").write_text("x\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "--amend", "--no-verify", "-m", "Merge")
    refusals = check(project, "main")
    assert len(refusals) == 1 and "docs/extra.md" in refusals[0]


# The commit-msg hook.

def hook(project, tmp_path, message="Merge main"):
    git(project, "add", "-A")
    file = tmp_path / "message"
    file.write_text(message + "\n")
    return epicure.main(["--root", str(project), "check", "--commit-msg", str(file)])


def test_the_hook_refuses_a_change_added_to_a_merge(forked, tmp_path, capsys):  # noqa: F811
    project, _ = forked
    git(project, "merge", "-q", "--no-ff", "--no-commit", "main")
    assert hook(project, tmp_path) == 0
    (project / "docs" / "extra.md").write_text("x\n")
    assert hook(project, tmp_path) == 1
    assert "docs/extra.md" in capsys.readouterr().err
    assert hook(project, tmp_path, "P-0001: merge main and add extra") == 0


def test_the_hook_lets_a_resolved_conflict_through(forked, tmp_path):  # noqa: F811
    project, _ = forked
    conflict(project)
    git(project, "merge", "-q", "main", check=False)
    (project / "docs" / "shared.md").write_text("main and pr\n")
    assert hook(project, tmp_path) == 0


def test_with_an_old_git_the_hook_says_so_and_ci_refuses(forked, tmp_path, capsys, monkeypatch):  # noqa: F811
    project, _ = forked
    real = subprocess.run

    def old_git(command, *args, **kwargs):
        if "merge-tree" in command:
            return subprocess.CompletedProcess(command, 129, "", "usage: git merge-tree")
        return real(command, *args, **kwargs)

    git(project, "merge", "-q", "--no-ff", "--no-commit", "main")
    monkeypatch.setattr(subprocess, "run", old_git)
    assert hook(project, tmp_path) == 0
    assert "NOT CHECKED" in capsys.readouterr().err
    commit(project, "Merge")
    assert epicure.main(["--root", str(project), "check", "--range", "main..HEAD"]) == 1
    assert "git 2.38" in capsys.readouterr().err


# What must keep passing.

def test_a_merge_of_a_file_both_sides_changed_in_different_places_passes(forked):  # noqa: F811
    project, _ = forked
    shared = project / "docs" / "shared.md"
    lines = [f"{n}\n" for n in range(20)]
    git(project, "switch", "-q", "main")
    shared.write_text("".join(lines))
    change(project, "shared-start.md")
    git(project, "switch", "-q", "pr")
    merge(project, "main")
    shared.write_text("pr\n" + "".join(lines))
    git(project, "mv", "docs/pr.md", "docs/renamed.md")
    commit(project, "P-0001: change the start")
    git(project, "switch", "-q", "main")
    shared.write_text("".join(lines) + "main\n")
    commit(project, "P-0001: change the end")
    git(project, "switch", "-q", "pr")
    merge(project, "main")
    assert shared.read_text().startswith("pr\n") and shared.read_text().endswith("main\n")
    assert check(project, "main") == []


def test_a_merge_that_only_joins_its_parents_passes(forked):  # noqa: F811
    project, _ = forked
    merge(project, "main")
    assert (project / "docs" / "main.md").exists() and check(project, "main") == []


def test_a_merge_that_only_resolves_a_conflict_passes(forked):  # noqa: F811
    project, _ = forked
    conflict(project)
    merge(project, "main", "Merge", edit=lambda: (project / "docs" / "shared.md").write_text("main and pr\n"))
    assert check(project, "main") == []
