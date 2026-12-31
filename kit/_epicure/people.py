"""Who may sign approvals: `[approvals] mode` and the people listed in .epicure/people (ADR-0014)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from .config import APPROVAL_MODES, CONFIG_FILE
from .git import GitError, git

PEOPLE = ".epicure/people"  # the keys that belong to people; being listed gives no power by itself
QUOTED = re.compile(r'"[^"]*"')
KEY = re.compile(r"\s((?:sk-)?(?:ssh|ecdsa)-\S+)\s+(\S+)")


def key_of(line: str) -> str | None:
    """The public key on a line in git's `allowed_signers` format, or None when there is none. Only the first one
    counts, as it does for ssh: what follows is a comment. A certificate authority is not a key that signs, but one
    that lets others sign, so it is nobody's key here."""
    line = QUOTED.sub('""', line)
    found = None if line.lstrip().startswith("#") else KEY.search(line)
    if found is None or "cert-authority" in line[:found.start()].lower():
        return None
    return found[2]


def of_people(lines: Iterable[str], people: Iterable[str]) -> list[str]:
    """The lines of an approver list whose key is also in `people`. Keys are compared, not names."""
    keys = {key_of(line) for line in people} - {None}
    return [line for line in lines if key_of(line) in keys]


def modes_at(root: Path, rev: str) -> frozenset:
    """The `[approvals] mode` written at `rev`, as a set of one, or empty without the setting. A file that cannot be
    read has none, so breaking it counts as removing the mode, which needs an owner's signature."""
    import tomllib  # Python 3.11+, checked in main()

    try:
        data = tomllib.loads(git(root, "show", f"{rev}:{CONFIG_FILE}"))
    except (GitError, tomllib.TOMLDecodeError):
        return frozenset()
    if "approvals" not in data:
        return frozenset()
    table = data["approvals"]
    return frozenset([str(table.get("mode", "") if isinstance(table, dict) else table)])


def only_people(modes: Iterable[str]) -> bool:
    """Whether only people may approve. An unknown mode counts as the strict one."""
    return any(APPROVAL_MODES.get(mode, "personal") == "personal" for mode in modes)


def unusable(modes: Iterable[str], owners: Iterable[str], approvers: Iterable[str], people: Iterable[str]) -> str:
    """Why a project cannot work with a mode and these lists, or "" when it can or when no mode is set."""
    if not modes:
        return ""
    if not any(key_of(line) for line in people):
        return f"[approvals] mode needs people's keys in {PEOPLE}, and it lists none"
    listed = [line for line in owners if line.strip() and not line.lstrip().startswith("#")]
    strangers = [line for line in listed if line not in of_people(listed, people)]
    if strangers:
        names = ", ".join(sorted({line.split()[0] for line in strangers}))
        return f"every key in .epicure/owners must be in {PEOPLE} too, and a key of {names} is not"
    if not of_people(owners or approvers, people):
        return f"no key that may change the lists is in {PEOPLE}, so nobody could change them again"
    return ""
