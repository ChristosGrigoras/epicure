"""What a merge commit changes itself, beyond what its parents and their conflicts explain (B-0002)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .git import GitError, git, git_env

# The same everywhere, so that a user's git settings do not make the hook and CI disagree.
SETTINGS = ("-c", "merge.renames=true", "-c", "merge.directoryRenames=conflict",
            "-c", "user.name=epicure", "-c", "user.email=epicure")


def automatic_merge(root: Path, one: str, other: str) -> tuple[str, set[str]]:
    """The tree git makes of two commits when nobody edits the merge, and the paths that conflict in it."""
    result = subprocess.run(
        ["git", "-C", str(root), *SETTINGS, "merge-tree", "--write-tree", "--allow-unrelated-histories",
         "--no-messages", "--name-only", "-z", one, other],
        capture_output=True, text=True, encoding="utf-8", env=git_env())
    if result.returncode not in (0, 1):  # 1: there are conflicts
        reason = (result.stderr.strip() or "no reason given").splitlines()[0]
        raise GitError("GOV-001: cannot tell what a merge commit changes itself. This needs git 2.38 or newer, and "
                       f"the whole history: {reason}")
    tree, *conflicts = result.stdout.split("\0")
    return tree, {path for path in conflicts if path}


def own_changes(root: Path, parents: list[str], merge: str | None = None) -> list[str]:
    """The files that `merge`, or the index when it is None, has different from the automatic merge of `parents`.
    Files in conflict are left out: resolving them is what a merge is for."""
    joined, conflicts = parents[0], set()
    for number, other in enumerate(parents[1:], start=2):
        tree, paths = automatic_merge(root, joined, other)
        conflicts |= paths
        if number < len(parents):  # three parents or more: the next one is merged into a commit of these
            joined = git(root, *SETTINGS, "commit-tree", tree, "-p", joined, "-p", other, "-m", "joined").strip()
    compare = ["diff-index", "--cached", tree] if merge is None else ["diff-tree", tree, merge]
    changed = git(root, compare[0], "-r", "--no-renames", "--name-only", "-z", *compare[1:]).split("\0")
    return [path for path in changed if path and path not in conflicts]


def merge_being_made(root: Path) -> list[str]:
    """The parents of the merge that is being committed, or [] when it is not a merge."""
    try:
        file = Path(git(root, "rev-parse", "--absolute-git-dir").strip()) / "MERGE_HEAD"
        return [git(root, "rev-parse", "HEAD").strip(), *file.read_text(encoding="utf-8").split()]
    except (GitError, FileNotFoundError):
        return []


def own_merge_changes(root: Path) -> list[str] | None:
    """What the merge being committed changes itself, for the hook; None when this is not a merge."""
    parents = merge_being_made(root)
    if not parents:
        return None
    try:
        return own_changes(root, parents)
    except GitError as error:  # an old git: let the merge through, and say so. CI checks it.
        print(f"epicure: NOT CHECKED: {error}. CI checks it.", file=sys.stderr)
        return []


def explained(refusals: list[str], changed: list[str]) -> list[str]:
    """The refusals of a merge commit, saying why it is checked at all."""
    files = ", ".join(changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
    return [f"{refusal} This merge commit is checked because it changes {files} itself: neither its parents nor a "
            "conflict between them explains that. Make the change in a commit of its own, or cite its work item here."
            for refusal in refusals]
