"""epicure close: close a work item the way the rules expect."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .code_repo import find_code_repo
from .config import is_test, load_config
from .git import git, has_commit, is_git_repo
from .ranges import tested_before
from .work import WorkItem, read_work

CRITERIA_HEADINGS = ("done when", "acceptance criteria")
UNTICKED = re.compile(r"^(\s*[-*] )\[ \](.*)$")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$")


PARENTS = ("plan", "epic", "feature")


class CloseError(Exception):
    pass


@dataclass
class Closed:
    item: WorkItem
    ticked: list[str]
    warnings: list[str] = field(default_factory=list)


def close_text(text: str, status: str) -> tuple[str, list[str]]:
    """The item's text with its front-matter `status:` set, and, for `done`, every unticked box under the
    criteria heading ticked. Everything else stays byte for byte. Returns the new text and the boxes ticked."""
    lines = text.splitlines(keepends=True)
    ticked: list[str] = []
    in_front, in_criteria = False, False
    for number, line in enumerate(lines):
        bare = line.rstrip("\r\n")
        ending = line[len(bare):]
        if number == 0:
            in_front = True
        elif in_front and bare.rstrip() == "---":
            in_front = False
        elif in_front and bare.startswith("status:"):
            lines[number] = f"status: {status}{ending}"
        elif not in_front:
            heading = HEADING.match(bare)
            if heading:
                in_criteria = heading.group(1).lower() in CRITERIA_HEADINGS
            elif in_criteria and status == "done" and (box := UNTICKED.match(bare)):
                lines[number] = f"{box.group(1)}[x]{box.group(2)}{ending}"
                ticked.append(box.group(2).strip())
    return "".join(lines), ticked


def untested_bug(root: Path, item: WorkItem) -> str | None:
    """For a `lane: bug` bug that no commit citing it, here or in the code repo, and no change still in the working tree,
    backs with a test: what to say about the code repo. None when there is a test, or none is needed. CI refuses the
    close until there is one (GOV-004, ADR-0010, ADR-0015)."""
    if item.type != "bug" or item.fields.get("lane") != "bug" or not is_git_repo(root):
        return None
    tests = load_config(root).tests
    pending = git(root, "status", "--porcelain", "--untracked-files=all").splitlines()
    if any(is_test(line[3:].split(" -> ")[-1].strip('"'), tests) for line in pending):
        return None
    if has_commit(root, "HEAD") and tested_before(root, "HEAD", item.id, tests):
        return None
    code, hint = find_code_repo(root, os.environ)
    return None if code and tested_before(code.root, "HEAD", item.id, code.tests) else hint


def close_item(root: Path, item_id: str, dropped: bool = False) -> Closed:
    """Edit the item's file in `work/` so it is closed, after refusing what would be refused later. A refusal
    changes nothing."""
    work = read_work(root / "work")
    item = work.items.get(item_id)
    if item is None:
        raise CloseError(f"{item_id} has no file in work/")
    if item.status in ("done", "dropped"):
        raise CloseError(f"{item_id} is already {item.status}, and a closed item is not reopened (GOV-001). "
                         "For further work, create a new item.")
    if item.type in PARENTS:
        open_children = sorted(c.id for c in work.items.values()
                               if c.parent == item_id and c.status not in ("done", "dropped"))
        if open_children:
            raise CloseError(f"{item_id} still has unfinished items under it: {', '.join(open_children)}. Close or "
                             "drop them first.")
    status = "dropped" if dropped else "done"
    updated, ticked = close_text(item.path.read_text(encoding="utf-8"), status)
    warnings = []
    if not dropped and (hint := untested_bug(root, item)) is not None:
        warnings.append(f"{item_id} is a lane: bug bug, and no commit citing it changes a test file, so CI will "
                        "refuse its close until one does. Commit the test that reproduces the bug, citing "
                        f"{item_id}, first. {hint}")
    item.path.write_text(updated, encoding="utf-8")
    return Closed(item, ticked, warnings)


def next_steps(root: Path, item: WorkItem, dropped: bool) -> list[str]:
    """What the closing commit looks like. It is the last commit that can cite the item (GOV-001)."""
    name = item.path.relative_to(root).as_posix() if item.path.is_relative_to(root) else str(item.path)
    subject = f"{item.id}: mark the {item.type} {'dropped' if dropped else 'done'}"
    return [f"Next: git add {name}, with the work that finishes it if there is some, then commit with a subject "
            f"like:\n  {subject}",
            f"This is the last commit that can cite {item.id}: a done item cannot be cited again. Anything else "
            "that mentions the close, such as a line in AGENTS.md, belongs in the same commit."]
