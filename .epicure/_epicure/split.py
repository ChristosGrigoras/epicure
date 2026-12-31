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


REMOTE_URL = re.compile(r"(?:https?|ssh|git)://(?:[^@/]*@)?([^/:]+)(?::\d+)?/+(.+)")
REMOTE_SCP = re.compile(r"(?:[^@/:]+@)?([^/:]+):/*([^/].*)")  # git@host:path, which git reads as SSH


def same_remote(a: str, b: str) -> bool:
    """Whether two URLs name one repository: the same host and path, over HTTPS or SSH. The user name and
    port belong to the protocol, so they are ignored. Anything else, such as a local path, is compared as it is."""
    def norm(url: str) -> tuple[str, str]:
        url = url.strip().rstrip("/").removesuffix(".git")
        found = REMOTE_URL.fullmatch(url) or (None if "://" in url else REMOTE_SCP.fullmatch(url))
        return (found[1].lower(), found[2]) if found else ("", url)
    return norm(a) == norm(b)
