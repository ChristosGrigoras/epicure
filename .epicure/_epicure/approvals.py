"""Verifying that a human approved: signed approval commits, checked against .epicure/approvers (ADR-0006)
and, where the project says who may sign, against .epicure/people (ADR-0014)."""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterable
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

from .config import CONFIG_FILE
from .frontmatter import FrontMatterError, parse_front_matter
from .git import GitError, git, is_ancestor
from .people import PEOPLE, modes_at, of_people, only_people, unusable
from .rules import ADR_RE
from .work import Work, read_work_at

APPROVERS = ".epicure/approvers"
OWNERS = ".epicure/owners"  # the keys that may change who may approve (ADR-0007)
LISTS = (APPROVERS, OWNERS, PEOPLE)
MODE = f"[approvals] in {CONFIG_FILE}"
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
    """What a signature protects at a commit: the lines of the lists, the mode, and the grants as (ID, *grant)."""
    approvers: frozenset = frozenset()
    owners: frozenset = frozenset()
    people: frozenset = frozenset()
    modes: frozenset = frozenset()  # one, or none; two while histories that disagree are compared
    grants: frozenset = frozenset()


STATES: dict[str, State] = {}  # by the git objects a state is read from, which most commits share


def state_at(root: Path, rev: str) -> State:
    def lines(path: str) -> frozenset:
        text = approvers_at(root, rev, path)
        return frozenset() if text is None else frozenset(["", *text.splitlines()])  # "" tells empty from missing

    objects = git(root, "ls-tree", "--full-tree", rev, "--", "work", "docs/adr", *LISTS, CONFIG_FILE)
    if objects not in STATES:
        granted = grants(read_work_at(root, rev), adrs_at(root, rev))
        STATES[objects] = State(*(lines(path) for path in LISTS), modes_at(root, rev),
                                frozenset((i, *grant) for i, grant in granted.items()))
    return STATES[objects]


def combined(sides: list[State], bases: list[State]) -> State:
    """What merging `sides` gives when nobody edits the merge: all they have, less what one of them removed."""
    def field(name: str) -> frozenset:
        having = [getattr(side, name) for side in sides]
        started = frozenset().union(*(getattr(base, name) for base in bases))
        return frozenset(x for x in frozenset().union(*having)
                         if x not in started or all(x in side for side in having))

    return State(*(field(name) for name in State._fields))


def problem(state: State) -> str:
    return unusable(state.modes, state.owners, state.approvers, state.people)


def merge_bases(root: Path, one: str, other: str) -> list[str]:
    try:
        return git(root, "merge-base", "--all", one, other).split()
    except GitError:  # no common history
        return []


def list_changes(root: Path, *revs: str) -> list[str]:
    """The commits in `revs` that change an approver list, or the file that holds the mode."""
    return git(root, "rev-list", "--full-history", *revs, "--", *LISTS, CONFIG_FILE).split()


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


def approval_refusal(root: Path, sha: str, view: State) -> str:
    """Why the signature of `sha` cannot approve under `view`, after the words "but it is"; "" when it can."""
    listed = view.approvers | view.owners
    if only_people(view.modes):
        if signer(root, sha, "\n".join(of_people(listed, view.people))):
            return ""
        if signer(root, sha, "\n".join(listed)):
            return (f"signed by a key that is not in {PEOPLE}, and in this project only people approve "
                    f"([approvals] mode in {CONFIG_FILE}). A person must approve it: {HOW_TO_SIGN} and {PEOPLE}.")
    elif signer(root, sha, "\n".join(listed)):
        return ""
    return (f"not signed by a key in {APPROVERS} or {OWNERS} as they were before the commit. Only an approver may "
            f"do this: {HOW_TO_SIGN}.")


def lists_refusal(root: Path, sha: str, view: State, changed: list[str]) -> str:
    """Why the signature of `sha` cannot change who may approve under `view`, or "" when it can. With a mode set,
    the key must be a person's, so that an agent cannot change the mode or call itself a person (ADR-0014)."""
    controlling, keys, who = (OWNERS, view.owners, "an owner") if view.owners else \
        (APPROVERS, view.approvers, "an approver")
    if signer(root, sha, "\n".join(of_people(keys, view.people) if view.modes else keys)):
        return ""
    rule = "ADR-0014" if view.modes or PEOPLE in changed or MODE in changed else "ADR-0007"
    also = f" and in {PEOPLE}" if view.modes else ""
    return (f"{rule}: this commit changes {' and '.join(changed)}, but it is not signed by a key in "
            f"{controlling}{also} as it was before the commit. Only {who} may change who may approve.")


class Change(NamedTuple):
    """What a commit does to what a signature protects. A merge is compared with what its parents add up to."""
    before: State
    after: State
    needs: list[str]  # the items it approves or accepts
    changed: list[str]  # the lists it changes, and the mode
    broken: str  # why the lists and the mode do not go together after it, or ""


def joined(root: Path, parents: list[str], at: Callable[[str], State]) -> State:
    """What `parents` add up to, with the state of a commit read by `at`."""
    bases = {base for one, other in combinations(parents, 2) for base in merge_bases(root, one, other)}
    return combined([at(parent) for parent in parents], [at(base) for base in bases])


def change_at(root: Path, sha: str, parents: list[str]) -> Change:
    before, after = joined(root, parents, lambda rev: state_at(root, rev)), state_at(root, sha)
    needs = sorted({grant[0] for grant in after.grants - before.grants})
    changed = [name for name, old, new in zip((*LISTS, MODE), before, after) if old != new]
    # A merge can join a mode and lists that do not go together, though neither side is wrong and nobody edited it.
    broken = problem(after) if changed or not any(problem(state_at(root, parent)) for parent in parents) else ""
    return Change(before, after, needs, changed, broken)


def judge(root: Path, sha: str, change: Change, lists: State, others: Iterable[str]) -> dict[str, str]:
    """What `change` approves or changes, an ID or "lists", and why that is refused, or "" when a key that may do it
    under `lists` signed it. The lists and the mode at `others` count too when they are on another line of history, so
    that a key removed there cannot sign here. Signatures are not checked until the project has a list."""
    needs, changed = change.needs, change.changed
    if not needs and not changed and not change.broken:
        return {}
    views = [(lists, "")]
    for other in others:
        if not is_ancestor(root, other, sha) and not is_ancestor(root, sha, other):
            bases = [state_at(root, base) for base in merge_bases(root, sha, other)]
            views.append((combined([lists, state_at(root, other)], bases),
                          " The lists changed since this branch began, and the lists now in force count too."))
    found = dict.fromkeys([*needs, *(["lists"] if changed or change.broken else [])], "")
    for view, since in views:
        if not view.approvers and not view.owners:
            continue  # no lists yet: the commit that creates them is reviewed in its pull request
        if needs and (why := approval_refusal(root, sha, view)):
            rule = "ADR-0014" if why.startswith("signed") else "ADR-0006"
            for item_id in needs:
                found[item_id] = found[item_id] or \
                    f"{rule}: this commit approves or accepts {item_id}, but it is {why}{since}"
        if changed and not found["lists"] and (why := lists_refusal(root, sha, view, changed)):
            found["lists"] = why + since
    if change.broken and not found["lists"]:
        found["lists"] = f"ADR-0014: after this commit, {change.broken}."
    return found


def check_approvals(root: Path, sha: str, parents: list[str], others: Iterable[str]) -> dict[str, str]:
    """ADR-0006, ADR-0007 and ADR-0014 for one commit, judged by the lists its parents have. See `judge`."""
    change = change_at(root, sha, parents)
    return judge(root, sha, change, change.before, others)
