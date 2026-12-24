"""CI refuses an approval that is not signed by a key in .epicure/approvers (ADR-0006)."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import epicure

pytestmark = pytest.mark.skipif(shutil.which("ssh-keygen") is None, reason="needs ssh-keygen to sign commits")
REPO = Path(__file__).resolve().parent.parent


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=check, capture_output=True, text=True)


def key(folder: Path, name: str) -> Path:
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(folder / name)], check=True)
    return folder / name


def commit(repo: Path, message: str, signed_by: Path | None = None) -> str:
    git(repo, "add", "-A")
    signing = ["-c", "gpg.format=ssh", "-c", f"user.signingkey={signed_by}"] if signed_by else []
    git(repo, *signing, "commit", "-q", *(["-S"] if signed_by else []), "-m", message)
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def front_matter(item_id: str, type_: str | None, status: str, **extra: str) -> str:
    lines = [f"id: {item_id}", *([f"type: {type_}"] if type_ else []), f"status: {status}", "title: X"]
    return "---\n" + "\n".join([*lines, *(f"{k}: {v}" for k, v in extra.items())]) + "\n---\n"


APPROVAL = {"approved_by": "Alice", "approved_on": "2026-11-08"}


@pytest.fixture
def keys(tmp_path):
    return {"alice": key(tmp_path, "alice"), "mallory": key(tmp_path, "mallory")}


@pytest.fixture
def repo(tmp_path, keys):
    """A project with Alice's key in .epicure/approvers and a proposed plan P-0001 and ADR-0001."""
    project = tmp_path / "project"
    subprocess.run(["git", "init", "-q", "-b", "main", str(project)], check=True)
    git(project, "config", "user.email", "alice@example.com")
    git(project, "config", "user.name", "Alice")
    (project / "README.md").write_text("# Project\n")
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "first")
    epicure.init(project, remote="missing")
    (project / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "proposed"))
    (project / "docs" / "adr" / "ADR-0001-x.md").write_text(front_matter("ADR-0001", None, "proposed"))
    pub = keys["alice"].with_suffix(".pub").read_text()
    (project / ".epicure" / "approvers").write_text(f"alice@example.com {pub}")
    commit(project, "P-0001: adopt epicure, with Alice as approver")
    return project


def check(repo: Path, base: str = "HEAD~1") -> list[str]:
    return epicure.check_range(repo, f"{base}..HEAD", epicure.load_config(repo))


def approve_plan(repo: Path, signed_by: Path | None) -> None:
    (repo / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "approved", **APPROVAL))
    commit(repo, "P-0001: approve", signed_by)


def test_an_unsigned_approval_is_refused(repo):
    approve_plan(repo, None)
    refusals = check(repo)
    assert len(refusals) == 1 and "approves or accepts P-0001" in refusals[0] and "not signed" in refusals[0]


def test_an_approval_signed_by_an_unlisted_key_is_refused(repo, keys):
    approve_plan(repo, keys["mallory"])
    assert any("approves or accepts P-0001" in refusal for refusal in check(repo))


def test_an_approval_signed_by_an_approver_passes(repo, keys):
    approve_plan(repo, keys["alice"])
    assert check(repo) == []


def test_an_unsigned_adr_acceptance_is_refused(repo, keys):
    approve_plan(repo, keys["alice"])
    (repo / "docs" / "adr" / "ADR-0001-x.md").write_text(front_matter("ADR-0001", None, "accepted", **APPROVAL))
    commit(repo, "P-0001: accept ADR-0001")
    assert any("approves or accepts ADR-0001" in refusal for refusal in check(repo))


def test_a_signed_adr_acceptance_passes(repo, keys):
    approve_plan(repo, keys["alice"])
    (repo / "docs" / "adr" / "ADR-0001-x.md").write_text(front_matter("ADR-0001", None, "accepted", **APPROVAL))
    commit(repo, "P-0001: accept ADR-0001", keys["alice"])
    assert check(repo) == []


def test_changing_who_approved_needs_a_signature(repo, keys):
    approve_plan(repo, keys["alice"])
    (repo / "work" / "P-0001-plan.md").write_text(
        front_matter("P-0001", "plan", "approved", approved_by="Someone else", approved_on="2026-11-08"))
    commit(repo, "P-0001: reword the approval")
    assert any("approves or accepts P-0001" in refusal for refusal in check(repo))


def test_marking_a_plan_done_needs_no_signature(repo, keys):
    approve_plan(repo, keys["alice"])
    (repo / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "done", **APPROVAL))
    commit(repo, "P-0001: mark done")
    assert check(repo) == []


def test_an_unsigned_change_to_the_approvers_is_refused(repo, keys):
    approvers = repo / ".epicure" / "approvers"
    approvers.write_text(approvers.read_text() + f"mallory@example.com {keys['mallory'].with_suffix('.pub').read_text()}")
    commit(repo, "P-0001: add an approver")
    assert any(f"changes {epicure.APPROVERS}" in refusal for refusal in check(repo))


def test_the_new_key_cannot_sign_its_own_addition(repo, keys):
    approvers = repo / ".epicure" / "approvers"
    approvers.write_text(approvers.read_text() + f"mallory@example.com {keys['mallory'].with_suffix('.pub').read_text()}")
    commit(repo, "P-0001: add an approver", keys["mallory"])
    assert any(f"changes {epicure.APPROVERS}" in refusal for refusal in check(repo))


def test_removing_the_approvers_needs_a_signature(repo):
    (repo / ".epicure" / "approvers").unlink()
    commit(repo, "P-0001: drop the approvers")
    assert any(f"changes {epicure.APPROVERS}" in refusal for refusal in check(repo))


def test_a_signed_change_to_the_approvers_passes(repo, keys):
    approvers = repo / ".epicure" / "approvers"
    approvers.write_text(approvers.read_text() + f"mallory@example.com {keys['mallory'].with_suffix('.pub').read_text()}")
    commit(repo, "P-0001: add an approver", keys["alice"])
    assert check(repo) == []


def test_without_approvers_nothing_is_checked_and_ci_says_so(repo):
    (repo / ".epicure" / "approvers").unlink()
    commit(repo, "P-0001: drop the approvers", None)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    approve_plan(repo, None)
    assert check(repo, base) == []
    result = subprocess.run([sys.executable, str(REPO / "kit" / "epicure.py"), "--root", str(repo), "check",
                             "--range", f"{base}..HEAD"], capture_output=True, text=True)
    assert result.returncode == 0 and "approvals are not verified" in result.stdout


def test_with_approvers_ci_prints_no_notice(repo, keys):
    approve_plan(repo, keys["alice"])
    result = subprocess.run([sys.executable, str(REPO / "kit" / "epicure.py"), "--root", str(repo), "check",
                             "--range", "HEAD~1..HEAD"], capture_output=True, text=True)
    assert result.returncode == 0 and "not verified" not in result.stdout


# With .epicure/owners, only owners' keys change who may approve (ADR-0007).

@pytest.fixture
def delegated(repo, keys, tmp_path):
    """Alice owns; the agent's own key may approve. Alice set this up in a commit she signed."""
    keys["agent"] = key(tmp_path, "agent")
    line = {name: f"{name}@example.com {keys[name].with_suffix('.pub').read_text()}" for name in keys}
    (repo / ".epicure" / "owners").write_text(line["alice"])
    (repo / ".epicure" / "approvers").write_text(line["alice"] + line["agent"])
    commit(repo, "P-0001: delegate approval to the agent", keys["alice"])
    assert check(repo) == []
    return repo, line


def test_the_agent_key_may_approve(delegated, keys):
    repo, _ = delegated
    approve_plan(repo, keys["agent"])
    assert check(repo) == []


def test_an_unlisted_key_still_may_not_approve(delegated, keys):
    repo, _ = delegated
    approve_plan(repo, keys["mallory"])
    assert any("approves or accepts P-0001" in refusal for refusal in check(repo))


def test_the_agent_key_may_not_add_an_approver(delegated, keys):
    repo, line = delegated
    approvers = repo / ".epicure" / "approvers"
    approvers.write_text(approvers.read_text() + line["mallory"])
    commit(repo, "P-0001: add an approver", keys["agent"])
    refusals = check(repo)
    assert len(refusals) == 1 and "ADR-0007" in refusals[0] and "Only an owner may" in refusals[0]


def test_the_agent_key_may_not_make_itself_an_owner(delegated, keys):
    repo, line = delegated
    (repo / ".epicure" / "owners").write_text(line["alice"] + line["agent"])
    commit(repo, "P-0001: make the agent an owner", keys["agent"])
    assert any(f"changes {epicure.OWNERS}" in refusal for refusal in check(repo))


def test_the_agent_key_may_not_remove_the_owner(delegated, keys):
    repo, line = delegated
    (repo / ".epicure" / "owners").write_text(line["agent"])
    commit(repo, "P-0001: replace the owner", keys["agent"])
    assert any(f"changes {epicure.OWNERS}" in refusal for refusal in check(repo))


def test_the_owner_may_end_the_delegation(delegated, keys):
    repo, line = delegated
    (repo / ".epicure" / "approvers").write_text(line["alice"])
    commit(repo, "P-0001: end the delegation", keys["alice"])
    assert check(repo) == []
    approve_plan(repo, keys["agent"])
    assert any("approves or accepts P-0001" in refusal for refusal in check(repo))


def test_an_owner_may_approve_without_being_an_approver(delegated, keys):
    repo, line = delegated
    (repo / ".epicure" / "approvers").write_text(line["agent"])
    commit(repo, "P-0001: only the agent approves", keys["alice"])
    approve_plan(repo, keys["alice"])
    assert check(repo) == []


def test_an_unsigned_approval_and_list_change_are_both_refused(delegated, keys):
    repo, line = delegated
    (repo / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "approved", **APPROVAL))
    (repo / ".epicure" / "approvers").write_text(line["alice"] + line["agent"] + line["mallory"])
    commit(repo, "P-0001: approve and add mallory")
    refusals = check(repo)
    assert len(refusals) == 2 and "ADR-0006" in refusals[0] and "ADR-0007" in refusals[1]
