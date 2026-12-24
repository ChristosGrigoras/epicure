"""The split setup: work items live in a work repo, apart from the code (ADR-0008).

A code commit names the work-repo commit it was checked against with an `Epicure-Work: <sha>` trailer. The
hook writes it; `check --range` reads the items at that commit.
"""

from __future__ import annotations

import re

TRAILER = "Epicure-Work"
# A commit ID is 40 hex characters in a SHA-1 repo and 64 in a SHA-256 one.
TRAILER_RE = re.compile(rf"^{TRAILER}: ([0-9a-f]{{40}}|[0-9a-f]{{64}})$", re.MULTILINE)
ANY_TRAILER_RE = re.compile(rf"^{TRAILER}:.*\n?", re.MULTILINE)


def trailer_shas(message: str) -> list[str]:
    """The work-repo commits a commit message names, in order. A well-formed commit names exactly one."""
    return TRAILER_RE.findall(message)


def with_trailer(message: str, sha: str) -> str:
    """The message with its trailer set to `sha`: an earlier trailer, such as after an amend, is replaced."""
    body = ANY_TRAILER_RE.sub("", message).rstrip("\n")
    return f"{body}\n\n{TRAILER}: {sha}\n"
