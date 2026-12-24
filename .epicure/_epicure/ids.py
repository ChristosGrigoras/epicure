"""IDs from the epicure/ids counter branch (ADR-0001)."""

from __future__ import annotations

import re
import secrets
from pathlib import Path

from .git import GitError, git, git_input

IDS_BRANCH = "epicure/ids"
IDS_FILE = "ids"  # one "PREFIX: last number" line per type, on the epicure/ids branch
IDS_REF = "refs/epicure/ids"  # where the fetched counter is kept locally
PREFIXES = {"epic": "E", "feature": "F", "plan": "P", "task": "T", "spike": "S", "bug": "B", "adr": "ADR"}
ALLOCATE_ATTEMPTS = 10


class AllocationError(Exception):
    pass


def fetch_counter(root: Path, remote: str) -> tuple[str | None, dict[str, int]]:
    """Fetch epicure/ids; return its commit and counters. Refuse when the remote cannot be reached."""
    try:
        git(root, "fetch", "--quiet", remote, f"+refs/heads/{IDS_BRANCH}:{IDS_REF}")
    except GitError as error:
        if "couldn't find remote ref" in str(error):
            raise AllocationError(f"{remote} has no {IDS_BRANCH} branch; run epicure init first") from None
        raise AllocationError(
            f"cannot reach {remote}, and IDs come only from its {IDS_BRANCH} branch (ADR-0001). "
            f"Try again once it is reachable.\n  {error}"
        ) from None
    commit = git(root, "rev-parse", IDS_REF).strip()
    counters = {}
    for line in git(root, "show", f"{commit}:{IDS_FILE}").splitlines():
        prefix, _, number = line.partition(": ")
        if line.strip():
            counters[prefix] = int(number)
    return commit, counters


def highest_local(root: Path, prefix: str) -> int:
    """The highest number already used for `prefix` in work/ or docs/adr/: a floor for the counter."""
    names = [p.name for folder in ("work", "docs/adr") for p in (root / folder).glob(f"{prefix}-*.md")]
    numbers = [int(m.group(1)) for m in (re.match(rf"{prefix}-(\d{{4}})-", n) for n in names) if m]
    return max(numbers, default=0)


def allocate(root: Path, prefix: str, remote: str = "origin") -> str:
    """Take the next number for `prefix` by pushing epicure/ids. A refused push means someone else got
    there first: fetch and try again. Git never accepts two pushes from the same parent."""
    for _ in range(ALLOCATE_ATTEMPTS):
        parent, counters = fetch_counter(root, remote)
        number = max(counters.get(prefix, 0), highest_local(root, prefix)) + 1
        counters[prefix] = number
        item_id = f"{prefix}-{number:04d}"
        text = "".join(f"{key}: {value}\n" for key, value in sorted(counters.items()))
        blob = git_input(root, text, "hash-object", "-w", "--stdin").strip()
        tree = git_input(root, f"100644 blob {blob}\t{IDS_FILE}\n", "mktree").strip()
        # The nonce keeps two clones with the same identity, in the same second, from building the very same
        # commit: git would accept the second push as a no-op and both would get this number.
        message = f"epicure: allocate {item_id}\n\nnonce {secrets.token_hex(8)}"
        commit = git(root, "commit-tree", tree, "-p", parent, "-m", message).strip()
        try:
            git(root, "push", "--quiet", remote, f"{commit}:refs/heads/{IDS_BRANCH}")
        except GitError:
            continue  # rejected (someone else pushed) or unreachable; the next fetch tells which
        git(root, "update-ref", IDS_REF, commit)
        return item_id
    raise AllocationError(f"could not push {IDS_BRANCH} to {remote} after {ALLOCATE_ATTEMPTS} attempts")
