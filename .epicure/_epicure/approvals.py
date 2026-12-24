"""Verifying that a human approved: signed approval commits, checked against .epicure/approvers (ADR-0006)."""

from __future__ import annotations

import tempfile
from collections.abc import Iterable
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

from .frontmatter import FrontMatterError, parse_front_matter
from .git import GitError, git, is_ancestor
from .rules import ADR_RE
from .work import Work, read_work_at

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


class State(NamedTuple):
    """What a signature protects at a commit: the lines of both lists, and the grants as (ID, *grant)."""
    approvers: frozenset = frozenset()
    owners: frozenset = frozenset()
    grants: frozenset = frozenset()


STATES: dict[str, State] = {}  # by the git objects a state is read from, which most commits share


def state_at(root: Path, rev: str) -> State:
    def lines(path: str) -> frozenset:
        text = approvers_at(root, rev, path)
        return frozenset() if text is None else frozenset(["", *text.splitlines()])  # "" tells empty from missing

    objects = git(root, "ls-tree", "--full-tree", rev, "--", "work", "docs/adr", APPROVERS, OWNERS)
    if objects not in STATES:
        granted = grants(read_work_at(root, rev), adrs_at(root, rev))
        STATES[objects] = State(lines(APPROVERS), lines(OWNERS), frozenset((i, *grant) for i, grant in granted.items()))
    return STATES[objects]


def combined(sides: list[State], bases: list[State]) -> State:
    """What merging `sides` gives when nobody edits the merge: all they have, less what one of them removed."""
    def field(name: str) -> frozenset:
        having = [getattr(side, name) for side in sides]
        started = frozenset().union(*(getattr(base, name) for base in bases))
        return frozenset(x for x in frozenset().union(*having)
                         if x not in started or all(x in side for side in having))

    return State(*(field(name) for name in State._fields))


def merge_bases(root: Path, one: str, other: str) -> list[str]:
    try:
        return git(root, "merge-base", "--all", one, other).split()
    except GitError:  # no common history
        return []


def list_changes(root: Path, *revs: str) -> list[str]:
    """The commits in `revs` that change an approver list."""
    return git(root, "rev-list", "--full-history", *revs, "--", APPROVERS, OWNERS).split()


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


def check_approvals(root: Path, sha: str, parents: list[str], others: Iterable[str]) -> dict[str, str]:
    """ADR-0006 and ADR-0007 for one commit: what it approves or changes, an ID or "lists", and why that is refused,
    or "" when a listed key signed it. A merge is compared with what its parents add up to. The lists at `others`
    count too when they are on another line of history, so that a key removed there cannot sign here. Nothing is
    checked until the project has a list."""
    def at(*revs: str) -> list[State]:
        return [state_at(root, rev) for rev in revs]

    bases = {base for one, other in combinations(parents, 2) for base in merge_bases(root, one, other)}
    before, after = combined(at(*parents), at(*bases)), state_at(root, sha)
    needs = sorted({grant[0] for grant in after.grants - before.grants})
    lists = [path for path, old, new in ((APPROVERS, before.approvers, after.approvers),
                                         (OWNERS, before.owners, after.owners)) if old != new]
    if not needs and not lists:
        return {}
    views = [(before, "")]
    for other in others:
        if not is_ancestor(root, other, sha) and not is_ancestor(root, sha, other):
            views.append((combined([before, *at(other)], at(*merge_bases(root, sha, other))),
                          " The lists changed since this branch began, and the lists now in force count too."))
    found = dict.fromkeys([*needs, *(["lists"] if lists else [])], "")
    for view, since in views:
        if not view.approvers and not view.owners:
            continue  # no lists yet: the commit that creates them is reviewed in its pull request
        if needs and not signer(root, sha, "\n".join(view.approvers | view.owners)):
            for item_id in needs:
                found[item_id] = found[item_id] or (
                    f"ADR-0006: this commit approves or accepts {item_id}, but it is not signed by a key in "
                    f"{APPROVERS} or {OWNERS} as they were before the commit. Only an approver may do this: "
                    f"{HOW_TO_SIGN}.{since}")
        controlling, keys, who = (OWNERS, view.owners, "an owner") if view.owners else \
            (APPROVERS, view.approvers, "an approver")
        if lists and not signer(root, sha, "\n".join(keys)):
            found["lists"] = found["lists"] or (
                f"ADR-0007: this commit changes {' and '.join(lists)}, but it is not signed by a key in "
                f"{controlling} as it was before the commit. Only {who} may change who may approve.{since}")
    return found
