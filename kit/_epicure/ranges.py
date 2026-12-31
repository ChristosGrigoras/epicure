"""Checking a range of commits, as CI does for a pull request."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .approvals import adrs_at, check_approvals, list_changes
from .code_repo import find_code_repo
from .config import Config, is_test
from .git import git, has_commit, is_ancestor
from .merges import explained, own_changes
from .rules import (check_bug_lane, check_decisions, check_message, check_quick_lane,
                    check_spike_to_main, check_workspace, cited_id, closed_bugs, commit_subject, fixes_or_closes,
                    lookup)
from .split import TRAILER, trailer_shas
from .work import Work, read_work_at


def root_entries_at(root: Path, rev: str) -> list[str]:
    """The entries git tracks at the root at `rev`, folders with a trailing '/'."""
    entries = []
    for line in git(root, "ls-tree", rev).splitlines():
        info, name = line.split("\t", 1)
        entries.append(f"{name}/" if info.split()[1] == "tree" else name)
    return entries


@dataclass
class Commit:
    sha: str
    parents: list[str]
    message: str
    changed: list[str]  # for a merge, only what it changes itself (B-0002)

    @property
    def is_merge(self) -> bool:
        return len(self.parents) > 1

    @property
    def only_joins(self) -> bool:
        """Whether this is a merge with no change of its own, which needs no work item (GOV-001)."""
        return self.is_merge and not self.changed


def range_commits(root: Path, revision_range: str) -> list[Commit]:
    """The commits in `BASE..TIP`, oldest first."""
    commits = []
    for line in git(root, "rev-list", "--reverse", "--parents", revision_range).splitlines():
        sha, *parents = line.split()
        message = git(root, "log", "-1", "--format=%B", sha)
        changed = own_changes(root, parents, sha) if len(parents) > 1 else git(
            root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha
        ).splitlines()
        commits.append(Commit(sha, parents, message, changed))
    return commits


def adr_statuses_at(root: Path, rev: str) -> dict[str, str]:
    """Each readable ADR in docs/adr/ at `rev` and its status; an ADR with no status is `unknown`."""
    return {adr: front.get("status", "unknown") for adr, front in adrs_at(root, rev).items()}


def tested_before(root: Path, tip: str, bug_id: str, tests: list[str]) -> bool:
    """ADR-0010: whether a commit in `tip`'s history citing `bug_id` changes a test, as when the fix and its test
    merged before the bug is closed."""
    log = git(root, "log", "--no-merges", "--format=%H%x00%s", f"--grep=^{bug_id}:", tip)
    for line in log.splitlines():
        sha, subject = line.split("\0", 1)
        if cited_id(subject) != bug_id:
            continue
        changed = git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha).splitlines()
        if any(is_test(path, tests) for path in changed):
            return True
    return False


def work_approval_refusals(work_root: Path, tip: str, checked: dict[str, dict[str, str]]) -> list[str]:
    """ADR-0006 and ADR-0007 over every commit in the work repo's history up to `tip`, so the code repo checks
    the approvals of the state it reads. That history cannot be rewritten, so a later valid approval of the same
    item, or a later valid change of the lists, settles an earlier refusal. `checked` keeps each commit's
    refusals and what it did validly, shared across tips."""
    others = list_changes(work_root, tip, "HEAD")
    open_: dict[tuple[str, str], str] = {}
    for line in git(work_root, "rev-list", "--reverse", "--topo-order", "--parents", tip).splitlines():
        sha, *parents = line.split()
        if sha not in checked:
            checked[sha] = check_approvals(work_root, sha, parents, others)
        for about, refusal in checked[sha].items():
            if refusal:
                open_[about, sha] = f"work repo {sha[:7]} {refusal}"
            else:
                for key in [k for k in open_ if k[0] == about and is_ancestor(work_root, k[1], sha)]:
                    del open_[key]
    return list(open_.values())


def range_problem(revision_range: str) -> str | None:
    """Why `revision_range` is not BASE..TIP, or None when it is. It reads nothing from git, so a
    malformed range is refused the same way in any repo."""
    if ".." not in revision_range or "..." in revision_range:
        return f"--range takes BASE..TIP, got {revision_range!r}"
    return None


def range_tip(revision_range: str) -> str:
    """The TIP of a well-formed BASE..TIP."""
    return revision_range.split("..")[1] or "HEAD"


def check_range(root: Path, revision_range: str, config: Config, into_main: bool = False,
                work_root: Path | None = None) -> list[str]:
    """Every rule over a range of commits, as CI runs it on a pull request. `into_main` is set when the
    pull request targets the main branch, where spike code must not go (GOV-004). With `work_root`, the
    project is split: each commit's items are read from the work repo at its trailer (ADR-0008)."""
    if problem := range_problem(revision_range):
        return [problem]
    tip = range_tip(revision_range)
    commits = range_commits(root, revision_range)
    cache: dict[str, Work] = {}

    def work_at(rev: str) -> Work:
        if rev not in cache:
            cache[rev] = read_work_at(root, rev)
        return cache[rev]

    builds = [commit for commit in commits if not commit.only_joins]
    bug_lane: dict[str, list[str]] = {}
    if work_root is None:
        refusals = list(work_at(tip).problems)
    else:
        refusals = list(read_work_at(work_root, "HEAD").problems)
    others = [revision_range.split("..")[0], *list_changes(root, revision_range)] if work_root is None else []
    for commit in commits:
        if work_root is None:  # merges too: a merge commit can hold changes of its own
            approvals = check_approvals(root, commit.sha, commit.parents, others)
            refusals += [f"{commit.sha[:7]} {refusal}" for refusal in approvals.values() if refusal]
        if commit.only_joins:
            continue
        if work_root is None:
            before = work_at(commit.parents[0]) if commit.parents else Work()
            work = work_at(commit.sha)
            for bug_id in closed_bugs(work, [work_at(parent) for parent in commit.parents]):
                bug_lane.setdefault(bug_id, [])  # what this commit changes counts only if it cites the bug (B-0003)
        else:
            shas = trailer_shas(commit.message)
            if not shas:
                refusal = (f"GOV-001: in a split project a commit carries an {TRAILER} trailer naming the work-repo "
                           "commit it was checked against; this one has none. Commit through the hook, which "
                           "writes it.")
                found = explained([refusal], commit.changed) if commit.is_merge else [refusal]
                refusals += [f"{commit.sha[:7]} {refusal}" for refusal in found]
                continue
            missing = [sha for sha in shas if not has_commit(work_root, sha)]
            if missing:
                refusals.append(f"{commit.sha[:7]} GOV-001: the work repo has no commit {missing[0][:7]}. Push the "
                                "work repo, then re-run the check.")
                continue
            # A squash merge repeats each squashed commit's trailer; the last one is the state to check.
            if not all(is_ancestor(work_root, earlier, shas[-1]) for earlier in shas[:-1]):
                refusals.append(f"{commit.sha[:7]} GOV-001: the {TRAILER} trailers of this commit are not in the "
                                "order of the work repo's history, so its state cannot be told. Commit it again "
                                "through the hook.")
                continue
            work = read_work_at(work_root, shas[-1])
            before = None  # an item closes in the work repo, after the code commit (ADR-0008)
        found = check_message(commit.message, work, before)
        item_id = cited_id(commit_subject(commit.message))
        item = lookup(item_id, work, before) if item_id else None
        if into_main and item and not found:
            found = check_spike_to_main(item, commit.changed)
        if item and not found:
            found = check_quick_lane(item, commit.changed)
        if item and not found and item.type == "bug" and item.fields.get("lane") == "bug":
            # A split project's code commit always needs the test: a work/ folder there may hold code (ADR-0015).
            if work_root is not None or fixes_or_closes(item, work, commit.changed):
                bug_lane.setdefault(item.id, []).extend(commit.changed)
        if commit.is_merge:
            found = explained(found, commit.changed)
        refusals += [f"{commit.sha[:7]} {refusal}" for refusal in found]
    if work_root is not None:
        checked: dict[str, dict[str, str]] = {}
        for commit in builds:
            for sha in trailer_shas(commit.message):
                if has_commit(work_root, sha):
                    refusals += work_approval_refusals(work_root, sha, checked)
    # The history lookup runs only for a bug the range alone would refuse.
    untested = {bug_id: changed for bug_id, changed in bug_lane.items()
                if not any(is_test(path, config.tests) for path in changed)
                and not tested_before(root, tip, bug_id, config.tests)}
    hint = ""
    if untested and work_root is None:  # ADR-0015: in a work repo, the test is in the code repo
        code, hint = find_code_repo(root, os.environ)
        untested = {bug_id: changed for bug_id, changed in untested.items()
                    if not (code and tested_before(code.root, "HEAD", bug_id, code.tests))}
    refusals += [f"{refusal} {hint}".rstrip() for refusal in check_bug_lane(untested, config.tests)]
    if work_root is None:
        adrs = adr_statuses_at(root, tip)
    else:  # ADR-0009: a split project keeps its ADRs in the work repo, at the newest state the range names
        states = [sha for commit in builds for sha in trailer_shas(commit.message) if has_commit(work_root, sha)]
        adrs = adr_statuses_at(work_root, states[-1]) if states else {}
    refusals += check_decisions(
        [path for commit in builds for path in commit.changed],
        [commit.message for commit in builds],
        adrs,
        config.watch,
    )
    refusals += check_workspace(root_entries_at(root, tip), config.root)
    return refusals
