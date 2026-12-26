"""Approvals and approver lists are checked wherever in the history they change (ADR-0006, ADR-0007, B-0001)."""

import subprocess

import pytest

import epicure
from test_approvals import APPROVAL, check, commit, delegated, front_matter, git, keys, pytestmark, repo  # noqa: F401

APPROVED = front_matter("P-0001", "plan", "approved", **APPROVAL)
UNSIGNED = "approves or accepts P-0001"


def approve(project):
    (project / "work" / "P-0001-plan.md").write_text(APPROVED)


def branch(project, name, start="main"):
    git(project, "switch", "-q", "-c", name, start)


def change(project, name, message=None):
    (project / "docs" / name).write_text("x\n")
    return commit(project, message or f"P-0001: add {name}")


def merge(project, other, message=None, signed_by=None, edit=None):
    """Merge `other`, with `edit` changing files inside the merge commit itself, which then cites P-0001. The hook is
    off, as with --no-verify: these tests are about the range check."""
    message = message or ("P-0001: merge" if edit else "Merge")
    git(project, "config", "core.hooksPath", "/dev/null")
    git(project, "merge", "-q", "--no-ff", "--no-commit", other, check=False)
    if edit:
        edit()
    return commit(project, message, signed_by)


@pytest.fixture
def forked(delegated):  # noqa: F811
    """`main`, and the branch `pr` checked out, each with a commit of its own. Alice owns; the agent may approve."""
    project, line = delegated
    branch(project, "pr")
    change(project, "pr.md")
    git(project, "switch", "-q", "main")
    change(project, "main.md")
    git(project, "switch", "-q", "pr")
    return project, line


def test_an_unsigned_approval_inside_a_merge_commit_is_refused(forked):
    project, _ = forked
    merge(project, "main", edit=lambda: approve(project))
    refusals = check(project, "main")
    assert len(refusals) == 1 and UNSIGNED in refusals[0]


@pytest.mark.parametrize("name", ["owners", "approvers"])
def test_an_unsigned_list_change_inside_a_merge_commit_is_refused(forked, name):
    project, line = forked
    merge(project, "main", edit=lambda: (project / ".epicure" / name).write_text(line["mallory"]))
    refusals = check(project, "main")
    assert len(refusals) == 1 and f"changes .epicure/{name}" in refusals[0]


def test_an_unsigned_approval_in_a_commit_without_a_parent_is_refused(forked):
    project, _ = forked
    git(project, "switch", "-q", "--orphan", "other")
    git(project, "checkout", "-q", "main", "--", "work")
    approve(project)
    commit(project, "P-0001: another beginning")
    git(project, "switch", "-q", "pr")
    git(project, "merge", "-q", "--allow-unrelated-histories", "-X", "theirs", "-m", "Merge", "other")
    assert any(UNSIGNED in refusal for refusal in check(project, "main"))


def test_a_removed_key_cannot_approve_from_an_older_branch(forked, keys):  # noqa: F811
    project, line = forked
    git(project, "switch", "-q", "main")
    (project / ".epicure" / "approvers").write_text(line["alice"])
    commit(project, "P-0001: end the delegation", keys["alice"])
    git(project, "switch", "-q", "pr")
    approve(project)
    commit(project, "P-0001: approve", keys["agent"])
    refusals = check(project, "main")
    assert len(refusals) == 1 and UNSIGNED in refusals[0] and "changed since" in refusals[0]
    merge(project, "main")  # bringing the branch up to date does not make the approval good
    assert any(UNSIGNED in refusal for refusal in check(project, "main"))


def test_a_removed_owner_cannot_change_the_lists_from_an_older_branch(forked, keys):  # noqa: F811
    project, line = forked
    git(project, "switch", "-q", "main")
    (project / ".epicure" / "owners").write_text(line["mallory"])
    commit(project, "P-0001: hand over", keys["alice"])
    git(project, "switch", "-q", "pr")
    (project / ".epicure" / "approvers").write_text(line["alice"] + line["agent"] + line["mallory"])
    commit(project, "P-0001: add mallory", keys["alice"])
    assert any("changes .epicure/approvers" in refusal for refusal in check(project, "main"))


def test_a_branch_older_than_the_lists_is_checked_against_them(repo, keys):  # noqa: F811
    lists = repo / ".epicure" / "approvers"
    text = lists.read_text()
    lists.unlink()
    commit(repo, "P-0001: drop the approvers", keys["alice"])
    branch(repo, "pr")
    approve(repo)
    commit(repo, "P-0001: approve")
    git(repo, "switch", "-q", "main")
    lists.write_text(text)
    commit(repo, "P-0001: list the approvers")
    git(repo, "switch", "-q", "pr")
    assert any(UNSIGNED in refusal for refusal in check(repo, "main"))


def test_a_merge_that_keeps_a_removed_key_is_refused(forked, keys):  # noqa: F811
    project, line = forked
    git(project, "switch", "-q", "main")
    (project / ".epicure" / "approvers").write_text(line["alice"])
    commit(project, "P-0001: end the delegation", keys["alice"])
    git(project, "switch", "-q", "pr")
    merge(project, "main",
          edit=lambda: (project / ".epicure" / "approvers").write_text(line["alice"] + line["agent"]))
    assert any("changes .epicure/approvers" in refusal for refusal in check(project, "main"))


def test_a_merge_that_restores_a_withdrawn_approval_is_refused(repo, keys):  # noqa: F811
    approve(repo)
    commit(repo, "P-0001: approve", keys["alice"])
    branch(repo, "pr")
    change(repo, "pr.md")
    git(repo, "switch", "-q", "main")
    (repo / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "proposed"))
    commit(repo, "P-0001: withdraw the approval")
    git(repo, "switch", "-q", "pr")
    merge(repo, "main", edit=lambda: approve(repo))
    assert any(UNSIGNED in refusal for refusal in check(repo, "main"))


# What must keep passing.

def test_a_signed_approval_survives_merges_in_both_directions(forked, keys):  # noqa: F811
    project, _ = forked
    approve(project)
    commit(project, "P-0001: approve", keys["alice"])
    merge(project, "main")
    assert check(project, "main") == []
    start = git(project, "rev-parse", "main").stdout.strip()
    git(project, "switch", "-q", "main")
    change(project, "more.md")
    merge(project, "pr")
    assert check(project, start) == []


def test_lists_changed_on_both_sides_merge_without_a_new_signature(forked, keys, tmp_path):  # noqa: F811
    project, line = forked
    lists = project / ".epicure"
    (lists / "owners").write_text(line["mallory"] + line["alice"])
    commit(project, "P-0001: add an owner", keys["alice"])
    git(project, "switch", "-q", "main")
    (lists / "approvers").write_text(line["alice"])
    commit(project, "P-0001: end the delegation", keys["alice"])
    git(project, "switch", "-q", "pr")
    merge(project, "main")
    assert (lists / "approvers").read_text() == line["alice"]
    assert check(project, "main") == []


def test_an_approver_may_approve_inside_a_signed_merge(forked, keys):  # noqa: F811
    project, _ = forked
    merge(project, "main", signed_by=keys["alice"], edit=lambda: approve(project))
    assert check(project, "main") == []


def test_a_key_added_on_the_branch_by_an_owner_may_approve_there(forked, keys):  # noqa: F811
    project, line = forked
    (project / ".epicure" / "approvers").write_text(line["alice"] + line["agent"] + line["mallory"])
    commit(project, "P-0001: add mallory", keys["alice"])
    approve(project)
    commit(project, "P-0001: approve", keys["mallory"])
    assert check(project, "main") == []


# A split project reads the approvals in its work repo's history.

@pytest.fixture
def split(forked, tmp_path):
    """A code repo whose commit names the work repo state it is given; returns the refusals of its check."""
    project, line = forked
    code = tmp_path / "code"
    subprocess.run(["git", "init", "-q", "-b", "main", str(code)], check=True)
    for name in ("user.email", "user.name"):
        git(code, "config", name, "a@example.com")
    (code / ".epicure.toml").write_text('[work]\nremote = "x"\n[workspace]\nroot = ["app.py"]\n')
    commit(code, "setup")

    def refusals(sha):
        (code / "app.py").write_text(sha)
        commit(code, f"P-0001: use it\n\nEpicure-Work: {sha}")
        found = epicure.check_range(code, "HEAD~1..HEAD", epicure.load_config(code), work_root=project)
        return [refusal for refusal in found if "work repo " in refusal]

    return project, line, refusals


def test_split_an_unsigned_approval_inside_a_work_repo_merge_is_refused(split):
    project, _, refusals = split
    assert refusals(merge(project, "main")) == []
    git(project, "reset", "-q", "--hard", "HEAD~1")
    assert any(UNSIGNED in refusal for refusal in refusals(merge(project, "main", edit=lambda: approve(project))))


def test_split_an_unrelated_work_repo_history_is_refused(split):
    project, _, refusals = split
    git(project, "switch", "-q", "--orphan", "other")
    (project / "work").mkdir(exist_ok=True)
    approve(project)
    sha = commit(project, "P-0001: another beginning")
    git(project, "switch", "-q", "main")
    assert any(UNSIGNED in refusal for refusal in refusals(sha))


def test_split_a_removed_key_is_refused_until_the_plan_is_approved_again(split, keys):  # noqa: F811
    project, line, refusals = split
    approve(project)
    commit(project, "P-0001: approve", keys["agent"])
    git(project, "switch", "-q", "main")
    (project / ".epicure" / "approvers").write_text(line["alice"])
    commit(project, "P-0001: end the delegation", keys["alice"])
    assert any(UNSIGNED in refusal for refusal in refusals(merge(project, "pr")))
    (project / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "proposed"))
    commit(project, "P-0001: ask again")
    approve(project)
    assert refusals(commit(project, "P-0001: approve", keys["alice"])) == []


def test_split_an_old_approval_stays_good_after_its_key_is_removed(split, keys):  # noqa: F811
    project, line, refusals = split
    git(project, "switch", "-q", "main")
    approve(project)
    commit(project, "P-0001: approve", keys["agent"])
    (project / ".epicure" / "approvers").write_text(line["alice"])
    assert refusals(commit(project, "P-0001: end the delegation", keys["alice"])) == []
