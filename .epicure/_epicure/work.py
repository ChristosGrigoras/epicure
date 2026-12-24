"""Work items: read them from work/, on disk or as git has them at a commit."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .frontmatter import FrontMatterError, parse_front_matter
from .git import GitError, git

TYPES = ("epic", "feature", "plan", "task", "spike", "bug")
STATUSES = ("draft", "proposed", "approved", "open", "done", "dropped")
REQUIRED_KEYS = ("id", "type", "status", "title")

ID_RE = re.compile(r"[A-Z]+-\d{4}")


@dataclass
class WorkItem:
    id: str
    type: str
    status: str
    title: str
    path: Path
    parent: str | None = None
    fields: dict[str, str] = field(default_factory=dict)


@dataclass
class Work:
    """Every work item in `work/`, and every problem found reading them."""

    items: dict[str, WorkItem] = field(default_factory=dict)
    duplicates: dict[str, list[Path]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def read_item(path: Path, text: str | None = None) -> WorkItem:
    """Read one work item file, checking its front matter and file name."""
    if text is None:
        text = path.read_text(encoding="utf-8")
    fields = parse_front_matter(text, path)
    missing = [key for key in REQUIRED_KEYS if key not in fields]
    if missing:
        raise FrontMatterError(path, 1, f"missing {', '.join(missing)}")
    item_id = fields["id"]
    if not ID_RE.fullmatch(item_id):
        raise FrontMatterError(path, 1, f"id {item_id!r} is not a prefix and four digits, like T-0042")
    if fields["type"] not in TYPES:
        raise FrontMatterError(path, 1, f"type {fields['type']!r} is not one of {', '.join(TYPES)}")
    if fields["status"] not in STATUSES:
        raise FrontMatterError(path, 1, f"status {fields['status']!r} is not one of {', '.join(STATUSES)}")
    if not path.name.startswith(f"{item_id}-"):
        raise FrontMatterError(path, 1, f"file name must start with '{item_id}-' to match its id")
    return WorkItem(
        id=item_id,
        type=fields["type"],
        status=fields["status"],
        title=fields["title"],
        path=path,
        parent=fields.get("parent"),
        fields=fields,
    )


def read_work(work_dir: Path) -> Work:
    """Read every `*.md` file in `work_dir`. Malformed files and duplicate IDs become problems."""
    if not work_dir.is_dir():
        return Work(problems=[f"{work_dir}: no work/ folder"])
    return parse_work((path, None) for path in sorted(work_dir.glob("*.md")))


def read_work_at(root: Path, rev: str) -> Work:
    """Read `work/` as git has it at `rev`, or in the index when `rev` is ':' (what is being committed)."""
    if rev == ":":
        listing = git(root, "ls-files", "--", "work/")
    else:
        try:
            listing = git(root, "ls-tree", "--name-only", f"{rev}:work/")
        except GitError:  # no work/ folder at that commit
            return Work()
        listing = "\n".join(f"work/{name}" for name in listing.splitlines())
    names = sorted(n for n in listing.splitlines() if n.count("/") == 1 and n.endswith(".md"))
    prefix = ":" if rev == ":" else f"{rev}:"
    return parse_work((Path(name), git(root, "show", f"{prefix}{name}")) for name in names)


def parse_work(files) -> Work:
    """Build a Work from (path, text) pairs; text None means read the file from disk."""
    work = Work()
    seen: dict[str, list[Path]] = {}
    for path, text in files:
        try:
            item = read_item(path, text)
        except FrontMatterError as error:
            work.problems.append(str(error))
            continue
        seen.setdefault(item.id, []).append(path)
        work.items.setdefault(item.id, item)
    for item_id, paths in seen.items():
        if len(paths) > 1:
            work.duplicates[item_id] = paths
            work.items.pop(item_id)
            work.problems.append(f"{item_id} is in more than one file: {', '.join(str(p) for p in paths)}")
    return work
