"""Creating a work item or ADR from its template."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from .ids import PREFIXES, AllocationError, allocate
from .work import read_work


def shipped_templates() -> Path | None:
    """The templates this copy of epicure came with: templates/ beside kit/, or beside a vendored copy."""
    here = Path(__file__).resolve().parent.parent  # kit/ or .epicure/, the folder holding _epicure/
    return next((d for d in (here / "templates", here.parent / "templates") if d.is_dir()), None)


def find_template(root: Path, kind: str) -> Path:
    """A project's own template in .epicure/templates/, else the shipped one."""
    for folder in (root / ".epicure" / "templates", shipped_templates()):
        if folder and (folder / f"{kind}.md").exists():
            return folder / f"{kind}.md"
    raise AllocationError(f"no template for {kind}: expected .epicure/templates/{kind}.md")


def fill_template(template: str, values: dict[str, str]) -> str:
    """Replace {{name}} placeholders. A front-matter line whose placeholder is empty is left out."""
    head, sep, body = template.partition("\n---\n")
    lines = []
    for line in head.splitlines():
        names = re.findall(r"\{\{(\w+)\}\}", line)
        if any(not values.get(name) for name in names):
            continue
        lines.append(line)
    text = "\n".join(lines) + sep + body
    for name, value in values.items():
        text = text.replace(f"{{{{{name}}}}}", value)
    return text


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50].rstrip("-") or "item"


def new_item(root: Path, kind: str, title: str, parent: str | None = None, remote: str = "origin",
             today: str | None = None) -> Path:
    if '"' in title or "\n" in title or not title.strip():
        raise AllocationError('the title must be one line with no " in it (front matter has no escapes)')
    if parent and kind != "adr" and parent not in read_work(root / "work").items:
        raise AllocationError(f"parent {parent} has no file in work/; never invent an ID")
    template = find_template(root, kind).read_text(encoding="utf-8")  # before allocating: no wasted IDs
    item_id = allocate(root, PREFIXES[kind], remote)
    folder = root / ("docs/adr" if kind == "adr" else "work")
    path = folder / f"{item_id}-{slugify(title)}.md"
    values = {"id": item_id, "title": title.strip(), "parent": parent or "", "date": today or date.today().isoformat()}
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(fill_template(template, values), encoding="utf-8")
    return path
