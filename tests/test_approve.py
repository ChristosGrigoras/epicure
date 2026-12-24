"""epicure approve sets the approval fields and makes the signed commit (ADR-0006)."""

import datetime
import subprocess
import sys
from pathlib import Path

import pytest

import epicure
from test_approvals import front_matter, git, key, pytestmark  # noqa: F401  (pytestmark: needs ssh-keygen)

REPO = Path(__file__).resolve().parent.parent
DAY = datetime.date(2026, 11, 8)


@pytest.fixture
def repo(tmp_path):
    """A project whose approver, Alice, has git set up to sign with her SSH key."""
    alice = key(tmp_path, "alice")
    project = tmp_path / "project"
    subprocess.run(["git", "init", "-q", "-b", "main", str(project)], check=True)
    for name, value in [("user.email", "alice@example.com"), ("user.name", "Alice Approver"),
                        ("gpg.format", "ssh"), ("user.signingkey", str(alice))]:
        git(project, "config", name, value)
    (project / "README.md").write_text("# Project\n")
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "first")
    epicure.init(project, remote="missing")
    (project / ".epicure" / "approvers").write_text(f"alice@example.com {alice.with_suffix('.pub').read_text()}")
    (project / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "proposed") + "\n# P-0001\n")
    (project / "work" / "T-0002-task.md").write_text(front_matter("T-0002", "task", "open", parent="P-0001"))
    (project / "docs" / "adr" / "ADR-0001-x.md").write_text(front_matter("ADR-0001", None, "proposed"))
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "P-0001: propose")
    return project


def test_approving_a_plan_writes_the_fields_and_signs(repo):
    sha = epicure.approve(repo, "P-0001", today=DAY)
    text = (repo / "work" / "P-0001-plan.md").read_text()
    assert "status: approved\n" in text and "approved_by: alice@example.com\napproved_on: 2026-11-08\n---\n" in text
    assert text.endswith("\n# P-0001\n")
    assert git(repo, "log", "-1", "--format=%s", sha).stdout.strip() == "P-0001: approve P-0001"
    assert git(repo, "show", "--name-only", "--format=", sha).stdout.split() == ["work/P-0001-plan.md"]
    assert epicure.check_range(repo, "HEAD~1..HEAD", epicure.load_config(repo)) == []


def test_only_the_approved_file_is_committed(repo):
    (repo / "README.md").write_text("# Project\n\nwork in progress\n")
    git(repo, "add", "README.md")
    sha = epicure.approve(repo, "P-0001", today=DAY)
    assert git(repo, "show", "--name-only", "--format=", sha).stdout.split() == ["work/P-0001-plan.md"]
    assert git(repo, "diff", "--cached", "--name-only").stdout.split() == ["README.md"]


def test_accepting_an_adr_cites_the_given_item(repo):
    sha = epicure.approve(repo, "ADR-0001", cite="P-0001", today=DAY)
    assert "status: accepted\n" in (repo / "docs" / "adr" / "ADR-0001-x.md").read_text()
    assert git(repo, "log", "-1", "--format=%s", sha).stdout.strip() == "P-0001: accept ADR-0001"
    assert epicure.check_range(repo, "HEAD~1..HEAD", epicure.load_config(repo)) == []


def test_an_adr_needs_a_cited_item(repo):
    with pytest.raises(epicure.ApprovalError, match="--cite"):
        epicure.approve(repo, "ADR-0001")


@pytest.mark.parametrize(("item_id", "message"), [("T-0002", "only plans are approved"),
                                                  ("P-0009", "has no file"), ("ADR-0009", "found 0")])
def test_other_items_are_refused(repo, item_id, message):
    with pytest.raises(epicure.ApprovalError, match=message):
        epicure.approve(repo, item_id)


def test_a_plan_that_is_not_proposed_is_refused(repo):
    epicure.approve(repo, "P-0001", today=DAY)
    with pytest.raises(epicure.ApprovalError, match="P-0001 is approved; only a proposed plan"):
        epicure.approve(repo, "P-0001")


def test_without_a_signing_key_nothing_changes(repo):
    git(repo, "config", "--unset", "user.signingkey")
    before = (repo / "work" / "P-0001-plan.md").read_text()
    with pytest.raises(epicure.ApprovalError, match="SSH signing key"):
        epicure.approve(repo, "P-0001")
    assert (repo / "work" / "P-0001-plan.md").read_text() == before
    assert git(repo, "log", "-1", "--format=%s").stdout.strip() == "P-0001: propose"


def test_a_failed_commit_leaves_the_file_as_it_was(repo):
    hooks = Path(git(repo, "rev-parse", "--absolute-git-dir").stdout.strip()) / "hooks"
    (hooks / "commit-msg").write_text("#!/bin/sh\nexit 1\n")
    before = (repo / "work" / "P-0001-plan.md").read_text()
    with pytest.raises(epicure.ApprovalError, match="the commit failed, so P-0001 is unchanged"):
        epicure.approve(repo, "P-0001")
    assert (repo / "work" / "P-0001-plan.md").read_text() == before
    assert git(repo, "status", "--porcelain").stdout == ""


def test_the_command_reports_the_commit(repo):
    result = subprocess.run([sys.executable, str(REPO / "kit" / "epicure.py"), "--root", str(repo), "approve",
                             "P-0001"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("P-0001: committed and signed as ")


# --key, and approved_by from the signing key's name in the lists (ADR-0007).

def add_agent(repo: Path) -> Path:
    agent = key(repo.parent, "agent")
    approvers = repo / ".epicure" / "approvers"
    approvers.write_text(approvers.read_text() + f"claude-agent@epicure {agent.with_suffix('.pub').read_text()}")
    git(repo, "commit", "-q", "-a", "-m", "P-0001: list the agent")
    return agent


def test_key_signs_with_that_key_and_names_it(repo):
    agent = add_agent(repo)
    sha = epicure.approve(repo, "P-0001", key=str(agent.with_suffix(".pub")), today=DAY)
    assert "approved_by: claude-agent@epicure\n" in (repo / "work" / "P-0001-plan.md").read_text()
    allowed = repo.parent / "allowed"
    allowed.write_text((repo / ".epicure" / "approvers").read_text())
    signed = git(repo, "-c", f"gpg.ssh.allowedSignersFile={allowed}", "log", "-1", "--format=%G? %GS", sha).stdout
    assert signed.strip() == "G claude-agent@epicure"
    assert git(repo, "config", "user.signingkey").stdout.strip().endswith("alice")  # the user's setting is untouched


def test_a_private_key_path_is_matched_by_its_public_half(repo):
    agent = add_agent(repo)
    epicure.approve(repo, "P-0001", key=str(agent), today=DAY)
    assert "approved_by: claude-agent@epicure\n" in (repo / "work" / "P-0001-plan.md").read_text()


def test_a_key_in_neither_list_is_refused(repo):
    stranger = key(repo.parent, "stranger")
    before = (repo / "work" / "P-0001-plan.md").read_text()
    with pytest.raises(epicure.ApprovalError, match="is not in .epicure/approvers or .epicure/owners"):
        epicure.approve(repo, "P-0001", key=str(stranger))
    assert (repo / "work" / "P-0001-plan.md").read_text() == before


def test_an_owner_key_is_named_from_owners(repo):
    (repo / ".epicure" / "owners").write_text(f"owner@example.com {(repo.parent / 'alice.pub').read_text()}")
    (repo / ".epicure" / "approvers").write_text("")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "P-0001: alice owns")
    epicure.approve(repo, "P-0001", today=DAY)
    assert "approved_by: owner@example.com\n" in (repo / "work" / "P-0001-plan.md").read_text()


def test_without_lists_approved_by_is_the_git_name(repo):
    (repo / ".epicure" / "approvers").unlink()
    git(repo, "commit", "-q", "-a", "-m", "P-0001: no approvers yet")
    epicure.approve(repo, "P-0001", today=DAY)
    assert "approved_by: Alice Approver\n" in (repo / "work" / "P-0001-plan.md").read_text()


def test_the_command_takes_key(repo):
    agent = add_agent(repo)
    result = subprocess.run([sys.executable, str(REPO / "kit" / "epicure.py"), "--root", str(repo), "approve",
                             "P-0001", "--key", str(agent.with_suffix(".pub"))], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
