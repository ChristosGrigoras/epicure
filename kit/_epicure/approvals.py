"""Verifying that a human approved: signed approval commits, checked against .epicure/approvers (ADR-0006)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from .frontmatter import FrontMatterError, parse_front_matter
from .git import GitError, git
from .rules import ADR_RE
from .work import Work

APPROVERS = ".epicure/approvers"
OWNERS = ".epicure/owners"  # the keys that may change who may approve (ADR-0007)
GRANTED = {"plan": "approved", "adr": "accepted"}  # the statuses only a human may set (GOV-002, GOV-004)
HOW_TO_SIGN = ("make it with epicure approve, or sign the commit yourself (git commit -S) with a key listed in "
               f"{APPROVERS}")
NOT_VERIFIED = (f"epicure: approvals are not verified: there is no {APPROVERS} or {OWNERS}. Add approvers' SSH "
                "public keys there to have CI check who approved (ADR-0006, ADR-0007).")


def approvers_at(root: Path, rev: str, path: str = APPROVERS) -> str | None:
    """An approver list (`approvers` or `owners`) as it was at `rev`, or None when there was none."""
    try:
        return git(root, "show", f"{rev}:{path}")
    except GitError:
        return None


def verified(root: Path, rev: str) -> bool:
    """Whether approvals are checked at `rev`: there is an approvers or an owners file."""
    return approvers_at(root, rev) is not None or approvers_at(root, rev, OWNERS) is not None


def adrs_at(root: Path, rev: str) -> dict[str, dict[str, str]]:
    """The front matter of each ADR in docs/adr/ at `rev`, by ID. Unreadable ones are left to other checks."""
    try:
        names = git(root, "ls-tree", "--name-only", f"{rev}:docs/adr/").splitlines()
    except GitError:
        return {}
    adrs = {}
    for name in names:
        match = ADR_RE.match(name)
        if match and name.endswith(".md"):
            try:
                adrs[match.group(0)] = parse_front_matter(git(root, "show", f"{rev}:docs/adr/{name}"), Path(name))
            except FrontMatterError:
                continue
    return adrs


def grants(work: Work, adrs: dict[str, dict[str, str]]) -> dict[str, tuple[str, str, str]]:
    """Every plan that is approved and ADR that is accepted: ID -> (status, approved_by, approved_on)."""
    found = {}
    for kind, fields_by_id in (("plan", {i.id: i.fields for i in work.items.values() if i.type == "plan"}),
                               ("adr", adrs)):
        for item_id, fields in fields_by_id.items():
            if fields.get("status") == GRANTED[kind]:
                found[item_id] = (fields["status"], fields.get("approved_by", ""), fields.get("approved_on", ""))
    return found


def new_grants(before: dict[str, tuple], after: dict[str, tuple]) -> list[str]:
    """The IDs a commit approves or accepts, or whose approval it changes: these need a signature."""
    return sorted(item_id for item_id, grant in after.items() if before.get(item_id) != grant)


def signer(root: Path, sha: str, approvers: str) -> str | None:
    """Who signed `sha`, when the key is in `approvers`; None when unsigned or signed by anyone else."""
    with tempfile.NamedTemporaryFile("w", suffix=".allowed_signers", encoding="utf-8", delete=False) as file:
        file.write(approvers)
    try:
        status, _, name = git(root, "-c", f"gpg.ssh.allowedSignersFile={file.name}", "log", "-1",
                              "--format=%G?%n%GS", sha).partition("\n")
    finally:
        Path(file.name).unlink()
    return name.strip() or "an approver" if status.strip() == "G" else None


def check_approvals(root: Path, sha: str, parent: str | None, changed: list[str], work_before: Work,
                    work_after: Work) -> list[str]:
    """ADR-0006 and ADR-0007: refusals for one commit. Nothing is checked until the project has a list."""
    approvers = approvers_at(root, parent) if parent else None
    owners = approvers_at(root, parent, OWNERS) if parent else None
    if approvers is None and owners is None:
        return []  # no lists yet: the commit that creates them is reviewed in its pull request
    refusals = []
    needs = new_grants(grants(work_before, adrs_at(root, parent)), grants(work_after, adrs_at(root, sha)))
    if needs and not signer(root, sha, (approvers or "") + (owners or "")):
        refusals.append(f"ADR-0006: this commit approves or accepts {', '.join(needs)}, but it is not signed by "
                        f"a key in {APPROVERS} or {OWNERS} as they were before the commit. Only an approver may "
                        f"do this: {HOW_TO_SIGN}.")
    lists = [path for path in (APPROVERS, OWNERS) if path in changed]
    controlling = (OWNERS, owners) if owners is not None else (APPROVERS, approvers)
    if lists and not signer(root, sha, controlling[1]):
        refusals.append(f"ADR-0007: this commit changes {' and '.join(lists)}, but it is not signed by a key in "
                        f"{controlling[0]} as it was before the commit. Only "
                        f"{'an owner' if owners is not None else 'an approver'} may change who may approve.")
    return refusals
