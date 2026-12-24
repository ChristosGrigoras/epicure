"""The real commit-msg hook reads the commit's own index, with `git commit -a` too, in the main checkout and
in a linked worktree (ADR-0012)."""

import pytest

import epicure
from test_init import git, repo  # noqa: F401  (the repo fixture)

PLAN = "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: plan\n---\n"
TASK = '---\nid: T-0001\ntype: task\nstatus: open\ntitle: task\nparent: P-0001\n---\n'
BROKEN = TASK.replace("status: open", "status: bogus")


@pytest.fixture(params=["main checkout", "linked worktree"])
def checkout(repo, tmp_path, request):
    """A set-up project with a tracked task file, and the folder to commit in."""
    epicure.init(repo)
    (repo / "work" / "P-0001-plan.md").write_text(PLAN)
    (repo / "work" / "T-0001-task.md").write_text(TASK)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "T-0001: set up")
    if request.param == "main checkout":
        return repo
    linked = tmp_path / "linked"
    git(repo, "worktree", "add", "-q", "-b", "linked", str(linked))
    return linked


def commit(folder, *flags):
    return git(folder, "commit", "-q", *flags, "-m", "T-0001: change", check=False)


def test_commit_a_checks_the_edit_it_is_about_to_commit(checkout):
    """-a stages the edit in a temporary index (GIT_INDEX_FILE), and the hook has to read that one."""
    (checkout / "work" / "T-0001-task.md").write_text(BROKEN)
    (checkout / "README.md").write_text("# changed\n")
    before = git(checkout, "rev-parse", "HEAD").stdout
    refused = commit(checkout, "-a")
    assert refused.returncode != 0 and "bogus" in refused.stderr
    assert git(checkout, "rev-parse", "HEAD").stdout == before


def test_a_plain_commit_checks_only_what_is_staged(checkout):
    """The same edit, left unstaged, is not part of the commit, so the hook must not see it."""
    (checkout / "work" / "T-0001-task.md").write_text(BROKEN)
    (checkout / "README.md").write_text("# changed\n")
    git(checkout, "add", "README.md")
    committed = commit(checkout)
    assert committed.returncode == 0, committed.stderr
