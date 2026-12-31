"""The approvals in a split project's work repo, over its whole history (ADR-0016).

That history cannot be rewritten, so a later valid commit may settle an earlier refused one. A refused change of the
lists takes no effect: what follows is judged by the lists in force, those of the last change that was not refused.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .approvals import MODE, Change, State, approval_refusal, change_at, joined, judge, list_changes
from .git import git, is_ancestor
from .people import PEOPLE

NOT_IN_FORCE = " An earlier change of the lists was refused, so the lists from before it count (ADR-0016)."


@dataclass
class Refusal:
    about: str  # an item's ID, or "lists"
    sha: str
    text: str
    changed: list[str]  # for "lists": what a commit that settles this must change too
    was_listed: bool  # for an item: whether the lists in the files, though not in force, had the key that signed it
    settled_by: list[str] = field(default_factory=list)

    def open_at(self, root: Path, rev: str) -> bool:
        return is_ancestor(root, self.sha, rev) and not any(is_ancestor(root, by, rev) for by in self.settled_by)


def unseen(behind: list[Refusal], change: Change) -> str:
    """Why a commit that may change the lists does not settle the refused changes `behind` it, or "" when it does. An
    owner who changes another list may not have seen them, and must not accept them by accident."""
    missed = {name: refusal.sha for refusal in behind for name in refusal.changed if name not in change.changed}
    if not missed:
        return ""
    names = " and ".join(sorted(missed))
    rule = "ADR-0014" if PEOPLE in missed or MODE in missed else "ADR-0007"
    return (f"{rule}: an earlier commit, {', '.join(sorted({sha[:7] for sha in missed.values()}))}, changed {names} "
            f"and was refused. Look at what it did, then change {names} too in the commit that settles it (ADR-0016).")


def arrivals(root: Path, parents: dict[str, list[str]]) -> dict[str, int]:
    """When each commit in `parents` reached the main branch, counted along its first parents. One that has not
    reached it is missing."""
    arrived: dict[str, int] = {}
    for when, sha in enumerate(git(root, "rev-list", "--first-parent", "--reverse", "HEAD").split()):
        todo = [sha]
        while todo:
            if (commit := todo.pop()) not in arrived:
                arrived[commit] = when
                todo += parents[commit]
    return arrived


def history_refusals(root: Path, tips: list[str]) -> list[str]:
    """What is refused in the history of `tips`, the work repo's commits that a range names, and not settled in it."""
    history = {sha: parents for sha, *parents in map(str.split, git(
        root, "rev-list", "--reverse", "--topo-order", "--parents", *tips, "HEAD").splitlines())}
    arrived, never = arrivals(root, history), len(history)
    others = list_changes(root, *tips, "HEAD")
    named = set(git(root, "rev-list", *tips).split())
    in_force: dict[str, State] = {}
    refused: list[Refusal] = []
    for sha, parents in history.items():
        if sha not in named:
            continue
        change = change_at(root, sha, parents)
        lists = joined(root, parents, in_force.__getitem__)
        in_force[sha] = lists
        # Only what reached the main branch before it counts too. Were a later change to count, two lines that each
        # begin or change the lists would refuse each other, and the project's own lists would not be in force.
        since = [other for other in others if arrived.get(other, never) <= arrived.get(sha, never)]
        found = judge(root, sha, change, lists, since)
        if not found:
            continue
        behind = [r for r in refused if r.open_at(root, sha)]
        behind_lists = [r for r in behind if r.about == "lists"]
        if "lists" in found and not found["lists"]:
            found["lists"] = unseen(behind_lists, change)
        note = NOT_IN_FORCE if lists[:4] != change.before[:4] else ""
        for about, why in found.items():
            if why:
                broken_only = about == "lists" and why.startswith("ADR-0014: after this commit")
                listed = bool(change.before.approvers or change.before.owners) and about != "lists" and \
                    not approval_refusal(root, sha, change.before)
                refused.append(Refusal(about, sha, f"work repo {sha[:7]} {why}{note}",
                                       [] if broken_only else change.changed, listed))
            elif about != "lists":
                for refusal in behind:
                    if refusal.about == about:
                        refusal.settled_by.append(sha)
        if "lists" in found and not found["lists"]:
            in_force[sha] = change.after
            for refusal in behind_lists:
                refusal.settled_by.append(sha)
            for refusal in behind:  # approved while the lists were in doubt, by a key that is still listed
                if refusal.about != "lists" and refusal.was_listed and \
                        any(is_ancestor(root, r.sha, refusal.sha) for r in behind_lists) and \
                        not approval_refusal(root, refusal.sha, change.after):
                    refusal.settled_by.append(sha)
    return [refusal.text for tip in tips for refusal in refused if refusal.open_at(root, tip)]
