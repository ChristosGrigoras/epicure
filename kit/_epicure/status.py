"""epicure status: the unfinished work items by status, and statuses that look stale. Reads only."""

from __future__ import annotations

from .work import Work, WorkItem

UNFINISHED = ("draft", "proposed", "approved", "open")
FINISHED = ("done", "dropped")


def by_status(work: Work, include_finished: bool = False) -> list[tuple[str, list[WorkItem]]]:
    """The items grouped by status, in the order a piece of work moves through them, each group by ID."""
    statuses = UNFINISHED + FINISHED if include_finished else UNFINISHED
    return [(status, items) for status in statuses
            if (items := sorted((i for i in work.items.values() if i.status == status), key=lambda i: i.id))]


def children_of(work: Work) -> dict[str, list[WorkItem]]:
    children: dict[str, list[WorkItem]] = {}
    for item in work.items.values():
        if item.parent:
            children.setdefault(item.parent, []).append(item)
    return children


def stale(work: Work) -> list[str]:
    """Statuses that look out of date, each with the reason. A hint to look, never a refusal."""
    children = children_of(work)
    flags = []
    for item in sorted(work.items.values(), key=lambda i: i.id):
        kids = children.get(item.id, [])
        if item.type == "plan" and item.status == "approved":
            builds = [kid for kid in kids if kid.type in ("task", "bug")]
            if builds and all(kid.status in FINISHED for kid in builds):
                flags.append(f"{item.id} is approved, but all its {len(builds)} tasks and bugs are done or dropped: "
                             "is the plan done?")
        elif item.type in ("epic", "feature") and item.status in UNFINISHED:
            if kids and all(kid.status in FINISHED for kid in kids):
                flags.append(f"{item.id} is {item.status}, but all its {len(kids)} children are done or dropped: "
                             f"is the {item.type} done?")
        if item.type in ("task", "bug") and item.status == "open":
            parent = work.items.get(item.parent or "")
            if parent and parent.status in FINISHED:
                flags.append(f"{item.id} is open, but its plan {parent.id} is {parent.status}.")
    return flags


def line(item: WorkItem) -> str:
    parent = f"  [{item.parent}]" if item.parent else ""
    return f"  {item.id}  {item.type:<8} {item.title}{parent}"


def render(work: Work, include_finished: bool = False) -> list[str]:
    lines: list[str] = []
    for status, items in by_status(work, include_finished):
        lines += [f"{status} ({len(items)})", *map(line, items), ""]
    lines = lines or ["Nothing is unfinished.", ""]
    if flags := stale(work):
        lines += ["Possibly stale", *(f"  {flag}" for flag in flags), ""]
    return lines
