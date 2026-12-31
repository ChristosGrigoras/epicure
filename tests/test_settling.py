"""PRIVATE until released. Only a key that could already change the lists may settle a refused change of them."""

import pytest

from _epicure.settling import history_refusals
from test_approvals import commit, delegated, front_matter, git, keys, pytestmark, repo  # noqa: F401
from test_approvals_history import APPROVED, approve, branch, check, forked, merge, split  # noqa: F401


@pytest.fixture
def work(split):  # noqa: F811
    """The work repo with `main` checked out, the keys' lines, and the refusals of a code commit naming a state."""
    project, line, refusals = split
    git(project, "switch", "-q", "main")
    return project, line, refusals


def lists(project, message, signed_by=None, **text):
    for name, value in text.items():
        path = project / ".epicure" / name
        path.unlink(missing_ok=True) if value is None else path.write_text(value)
    return commit(project, f"P-0001: {message}", signed_by)


def take_over(project, line, keys):  # noqa: F811
    """Mallory adds her key unsigned, changes a list again with it, and approves the plan."""
    lists(project, "add mallory", owners=line["alice"] + line["mallory"])
    lists(project, "tidy", keys["mallory"], approvers=line["alice"] + line["agent"] + line["mallory"])
    approve(project)
    return commit(project, "P-0001: approve", keys["mallory"])


# Attacks: each must be refused.

def test_the_first_step_alone_is_refused(work):
    project, line, refusals = work
    assert refusals(lists(project, "add mallory", owners=line["alice"] + line["mallory"]))


def test_a_key_may_not_settle_its_own_addition(work, keys):  # noqa: F811
    project, line, refusals = work
    assert refusals(take_over(project, line, keys))


def test_nor_from_a_branch_that_never_reaches_main(work, keys):  # noqa: F811
    project, line, refusals = work
    branch(project, "side")
    sha = take_over(project, line, keys)
    git(project, "switch", "-q", "main")
    assert refusals(sha)


def test_deleting_the_lists_and_making_new_ones_is_refused(work, keys):  # noqa: F811
    """Creating the lists needs no signature, so no key is needed at all until the approval."""
    project, line, refusals = work
    lists(project, "drop the lists", owners=None, approvers=None)
    lists(project, "new lists", owners=line["mallory"], approvers=line["mallory"])
    approve(project)
    assert refusals(commit(project, "P-0001: approve", keys["mallory"]))


def test_approving_while_the_lists_are_away_is_refused(work):
    """Nothing is signed, and the lists end as they began."""
    project, line, refusals = work
    owners, approvers = ((project / ".epicure" / name).read_text() for name in ("owners", "approvers"))
    lists(project, "drop the lists", owners=None, approvers=None)
    approve(project)
    commit(project, "P-0001: approve")
    assert refusals(lists(project, "bring them back", owners=owners, approvers=approvers))


def test_an_approver_may_not_take_control_by_removing_the_owners(work, keys):  # noqa: F811
    """ADR-0007: an agent's key may approve, but never change who may."""
    project, line, refusals = work
    lists(project, "drop the owners", keys["agent"], owners=None)
    assert refusals(lists(project, "the agent owns", keys["agent"], owners=line["agent"]))


def test_an_approval_by_a_key_the_owner_then_removes_is_refused(work, keys):  # noqa: F811
    """The owner settles the lists by taking mallory out. That must not bless what she approved meanwhile."""
    project, line, refusals = work
    lists(project, "add mallory", approvers=line["alice"] + line["mallory"])
    approve(project)
    commit(project, "P-0001: approve", keys["mallory"])
    found = refusals(lists(project, "take mallory out", keys["alice"], approvers=line["alice"]))
    assert any("approves or accepts P-0001" in refusal for refusal in found)


def test_an_owner_who_changes_another_list_does_not_settle_it_unseen(work, keys):  # noqa: F811
    """Alice signs a change of the approvers, and has not noticed that mallory is in the owners."""
    project, line, refusals = work
    lists(project, "add mallory", owners=line["alice"] + line["mallory"])
    lists(project, "end the delegation", keys["alice"], approvers=line["alice"])
    approve(project)
    assert refusals(commit(project, "P-0001: approve", keys["mallory"]))


def begin_apart(project, line, keys, start):  # noqa: F811
    """Mallory begins lists of her own, on a line without the project's lists, and approves the plan there."""
    git(project, "switch", "-q", *(["-c", "apart", start] if start else ["--orphan", "apart"]))
    git(project, "checkout", "-q", "main", "--", ".")
    lists(project, "my lists", owners=line["mallory"], approvers=line["mallory"])
    approve(project)
    sha = commit(project, "P-0001: approve", keys["mallory"])
    git(project, "switch", "-q", "main")
    return sha


@pytest.mark.parametrize("from_before", [False, True], ids=["unrelated", "from before the lists"])
@pytest.mark.parametrize("side", [None, "ours", "theirs"])
def test_lists_that_begin_on_another_line_are_refused(work, keys, from_before, side):  # noqa: F811
    """Two lines that each begin the lists must not cancel each other out and leave none in force."""
    project, line, refusals = work
    first = git(project, "rev-list", "--max-parents=0", "main").stdout.strip()
    sha = begin_apart(project, line, keys, first if from_before else None)
    if side:
        git(project, "config", "core.hooksPath", "/dev/null")
        git(project, "merge", "-q", "--allow-unrelated-histories", "-X", side, "-m", "Merge", "apart")
        sha = git(project, "rev-parse", "HEAD").stdout.strip()
        assert len(git(project, "rev-list", "--parents", "-1", sha).stdout.split()) == 3
    found = refusals(sha)
    assert any("approves or accepts P-0001" in refusal for refusal in found)
    assert any("changes .epicure/approvers" in refusal for refusal in found)


def test_a_removed_owner_may_not_undo_the_removal_from_an_old_branch(work, keys):  # noqa: F811
    """Mallory was an owner. On a branch from before her removal she takes alice out, and merges that."""
    project, line, refusals = work
    lists(project, "mallory owns too", keys["alice"], owners=line["alice"] + line["mallory"])
    branch(project, "old")
    lists(project, "take alice out", keys["mallory"], owners=line["mallory"])
    git(project, "switch", "-q", "main")
    removal = lists(project, "take mallory out", keys["alice"], owners=line["alice"])
    merge(project, "old", signed_by=keys["mallory"],
          edit=lambda: (project / ".epicure" / "owners").write_text(line["mallory"]))
    lists(project, "settle it", keys["mallory"], owners=line["mallory"] + "# mine\n")
    approve(project)
    found = refusals(commit(project, "P-0001: approve", keys["mallory"]))
    assert any("approves or accepts P-0001" in refusal for refusal in found)
    assert not any(removal[:7] in refusal.split(" ADR-")[0] for refusal in found)


def test_unsplit_every_step_is_refused_by_itself(work, keys):  # noqa: F811
    project, line, _ = work
    branch(project, "unsplit")
    take_over(project, line, keys)
    assert any("changes .epicure/owners" in refusal for refusal in check(project, "main"))


# What must work.

def test_the_owner_may_settle_a_refused_change(work, keys):  # noqa: F811
    project, line, refusals = work
    lists(project, "add mallory", owners=line["alice"] + line["mallory"])
    assert refusals(lists(project, "take mallory out", keys["alice"], owners=line["alice"])) == []


def test_an_owner_who_was_taken_out_may_restore_the_lists(work, keys):  # noqa: F811
    project, line, refusals = work
    lists(project, "mallory takes over", owners=line["mallory"])
    assert refusals(lists(project, "restore", keys["alice"], owners=line["alice"])) == []


def test_a_recovery_that_the_old_owner_settles_keeps_its_approvals(work, keys):  # noqa: F811
    """An unsigned commit replaces the lost keys, the new agent key approves, and the old owner's key comes back and
    takes the temporary one out. Approvals by a key that is still listed then stand."""
    project, line, refusals = work
    lists(project, "recover", owners=line["mallory"], approvers=line["mallory"] + line["agent"] + "# recovered\n")
    approve(project)
    commit(project, "P-0001: approve", keys["agent"])
    lists(project, "bring alice back", keys["mallory"], owners=line["mallory"] + line["alice"])
    assert refusals(lists(project, "end the recovery", keys["alice"], owners=line["alice"],
                          approvers=line["alice"] + line["agent"])) == []


def test_settling_reaches_a_line_only_when_it_is_merged_there(work, keys):  # noqa: F811
    project, line, refusals = work
    refused = lists(project, "add mallory", owners=line["alice"] + line["mallory"])
    branch(project, "later")
    (project / "docs" / "later.md").write_text("later\n")
    commit(project, "P-0001: later")
    git(project, "switch", "-q", "main")
    settled = lists(project, "take mallory out", keys["alice"], owners=line["alice"])
    assert refusals(settled) == []
    assert refusals(refused)
    assert refusals(merge(project, "later")) == []


def test_a_commit_range_that_names_a_refused_and_a_settled_state_is_refused(work, keys):  # noqa: F811
    project, line, _ = work
    refused = lists(project, "add mallory", owners=line["alice"] + line["mallory"])
    settled = lists(project, "take mallory out", keys["alice"], owners=line["alice"])
    assert len(history_refusals(project, [refused, settled])) == 1
    assert len(history_refusals(project, [settled, refused])) == 1
    assert history_refusals(project, [settled]) == []


def test_an_owner_may_repair_lists_that_do_not_go_together(work, keys):  # noqa: F811
    """A mode without the people it needs was signed by an owner, so repairing it need not change the mode again."""
    project, line, refusals = work
    config = project / ".epicure.toml"
    config.write_text(config.read_text() + '\n[approvals]\nmode = "personal"\n')
    assert any("after this commit" in refusal for refusal in refusals(commit(project, "P-0001: mode", keys["alice"])))
    assert refusals(lists(project, "people", keys["alice"], people=line["alice"])) == []


def test_the_refusals_say_what_settles_them(work, keys):  # noqa: F811
    project, line, refusals = work
    refused = lists(project, "add mallory", owners=line["alice"] + line["mallory"])
    lists(project, "end the delegation", keys["alice"], approvers=line["alice"])
    approve(project)
    found = "\n".join(refusals(commit(project, "P-0001: approve", keys["mallory"])))
    assert f"an earlier commit, {refused[:7]}, changed .epicure/owners and was refused" in found
    assert "the lists from before it count (ADR-0016)" in found
