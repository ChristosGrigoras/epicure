"""epicure approve: a human approves a plan or accepts an ADR, in a signed commit (ADR-0006)."""

from __future__ import annotations

import datetime
import re
from pathlib import Path

from .approvals import APPROVERS, GRANTED, OWNERS
from .config import CONFIG_FILE, ConfigError, load_config
from .frontmatter import parse_front_matter
from .git import GitError, git, is_git_repo
from .people import PEOPLE, key_of, only_people
from .rules import ADR_RE
from .work import read_work

SETUP = ("set up an SSH signing key first: git config gpg.format ssh, then git config user.signingkey "
         "<path to your public key> (ADR-0006)")


VERB = {"plan": "approve", "adr": "accept"}


class ApprovalError(Exception):
    pass


def setting(root: Path, name: str) -> str:
    try:
        return git(root, "config", name).strip()
    except GitError:
        return ""


def find(root: Path, item_id: str) -> tuple[Path, str]:
    """The file of a plan or ADR, and its kind ('plan' or 'adr')."""
    if ADR_RE.fullmatch(item_id):
        matches = sorted((root / "docs" / "adr").glob(f"{item_id}-*.md"))
        if len(matches) != 1:
            raise ApprovalError(f"{item_id}: expected one file docs/adr/{item_id}-*.md, found {len(matches)}")
        return matches[0], "adr"
    item = read_work(root / "work").items.get(item_id)
    if item is None:
        raise ApprovalError(f"{item_id} has no file in work/ or docs/adr/")
    if item.type != "plan":
        raise ApprovalError(f"{item_id} is a {item.type}; only plans are approved and ADRs accepted")
    return root / "work" / item.path.name, "plan"


def public_key(signing_key: str) -> tuple[str, str] | None:
    """The (type, base64) of a signing key given as git takes it: a path to a key, or `key::<public key>`."""
    if signing_key.startswith("key::"):
        text = signing_key[5:]
    else:
        path = Path(signing_key).expanduser()
        path = path if path.suffix == ".pub" or not path.with_name(path.name + ".pub").exists() else \
            path.with_name(path.name + ".pub")
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
    fields = text.split()
    return (fields[0], fields[1]) if len(fields) >= 2 else None


def principal(root: Path, key: tuple[str, str]) -> str | None:
    """The name `.epicure/approvers` or `.epicure/owners` gives this key (ADR-0007), or None if neither lists it."""
    for listed in (root / APPROVERS, root / OWNERS):
        lines = listed.read_text(encoding="utf-8").splitlines() if listed.exists() else []
        for line in lines:
            fields = line.split()
            for i in range(1, len(fields) - 1):
                if (fields[i], fields[i + 1]) == key:
                    return fields[0].split(",")[0]
    return None


def may_approve(root: Path, key: tuple[str, str]) -> bool:
    """Whether the project's mode lets this listed key approve: with `personal`, only a key in `.epicure/people`."""
    try:
        mode = load_config(root).mode
    except ConfigError as error:
        raise ApprovalError(str(error)) from None
    if mode is None or not only_people([mode]):
        return True
    people = root / PEOPLE
    lines = people.read_text(encoding="utf-8").splitlines() if people.exists() else []
    return key[1] in {key_of(line) for line in lines}


def granted_text(text: str, status: str, name: str, day: str) -> str:
    """The file with its status set and approved_by and approved_on written at the end of the front matter."""
    head, sep, body = text.partition("\n---\n")
    lines = [line for line in head.splitlines() if not re.match(r"(approved_by|approved_on):", line)]
    lines = [f"status: {status}" if line.startswith("status:") else line for line in lines]
    return "\n".join([*lines, f"approved_by: {name}", f"approved_on: {day}"]) + sep + body


def approve(root: Path, item_id: str, cite: str | None = None, today: datetime.date | None = None,
            key: str | None = None) -> str:
    """Approve plan `item_id` or accept ADR `item_id`, and commit only that file, signed with the user's SSH key
    or with `key` (ADR-0007). `approved_by` is the name the approver lists give the key. Returns the commit."""
    root = root.resolve()
    if not is_git_repo(root):
        raise ApprovalError(f"{root} is not a git repository")
    path, kind = find(root, item_id)
    text = path.read_text(encoding="utf-8")
    status = parse_front_matter(text, path).get("status")
    if status != "proposed":
        raise ApprovalError(f"{item_id} is {status}; only a proposed {kind} can be {GRANTED[kind]}")
    if kind == "adr" and not cite:
        raise ApprovalError(f"say which work item this acceptance belongs to: epicure approve {item_id} --cite <ID>")
    signing = key or setting(root, "user.signingkey")
    if not signing or not (key or setting(root, "gpg.format") == "ssh"):
        raise ApprovalError(f"cannot sign the approval with an SSH key: {SETUP}")
    listed = (root / APPROVERS).exists() or (root / OWNERS).exists()
    found = public_key(signing)
    name = principal(root, found) if found else None
    if listed and name is None:
        raise ApprovalError(f"the signing key {signing} is not in {APPROVERS} or {OWNERS}, so CI would refuse "
                            "this approval; sign with a listed key")
    if listed and not may_approve(root, found):
        raise ApprovalError(f"the signing key {signing} is not in {PEOPLE}, and {CONFIG_FILE} says that only people "
                            "approve here, so CI would refuse this approval; a person must approve it (ADR-0014)")
    name = name or setting(root, "user.name")
    path.write_text(granted_text(text, GRANTED[kind], name, (today or datetime.date.today()).isoformat()),
                    encoding="utf-8")
    relative = path.relative_to(root).as_posix()
    try:
        git(root, "add", "--", relative)
        git(root, "-c", "gpg.format=ssh", "-c", f"user.signingkey={signing}", "commit", "-q", "-S",
            "-m", f"{cite or item_id}: {VERB[kind]} {item_id}", "--", relative)
    except GitError as error:
        path.write_text(text, encoding="utf-8")
        git(root, "reset", "-q", "--", relative)
        raise ApprovalError(f"the commit failed, so {item_id} is unchanged: {error}") from None
    return git(root, "rev-parse", "--short", "HEAD").strip()
