"""The rules for one commit, and for a range as a whole: GOV-001 to GOV-004."""

from __future__ import annotations

import fnmatch
import re

from .config import CONFIG_FILE, is_test, is_watched
from .work import ID_RE, Work, WorkItem

ADR_RE = re.compile(r"\bADR-\d{4}\b")


def commit_subject(message: str) -> str:
    """The first line of a commit message that is not blank or a git comment."""
    for line in message.splitlines():
        if line.strip() and not line.startswith("#"):
            return line.strip()
    return ""


def cited_id(subject: str) -> str | None:
    match = re.match(rf"({ID_RE.pattern}): ", subject)
    return match.group(1) if match else None


# Statuses in which each type may be cited (GOV-001).
CITABLE = {
    "task": ("open",),
    "bug": ("open",),
    "spike": ("open",),
    "plan": ("draft", "proposed", "approved"),
    "epic": ("draft", "proposed", "approved", "open"),
    "feature": ("draft", "proposed", "approved", "open"),
}


def check_message(message: str, work: Work, before: Work | None = None) -> list[str]:
    """Refusals for one commit message.

    `work` is the state being committed; `before` is the state before the commit. An item's status is
    read from `before` when it existed there, so the commit that closes a task may cite it (GOV-001).
    """
    subject = commit_subject(message)
    item_id = cited_id(subject)
    if item_id is None:
        return [
            "GOV-001: the commit message must start with a work item ID and ': ', like "
            f"'T-0042: what changed'; got {subject!r}. Find the item in work/, or create one with epicure new."
        ]
    if item_id in work.duplicates:
        return [f"GOV-001: {item_id} is in more than one file in work/; fix the duplicate before citing it."]
    item = lookup(item_id, work, before)
    if item is None:
        return [
            f"GOV-001: {item_id} has no file in work/. Cite an existing item, or create one with epicure new; "
            "never invent an ID."
        ]
    if item.status not in CITABLE[item.type]:
        allowed = " or ".join(CITABLE[item.type])
        if item.status in ("done", "dropped") and before is not None and item_id not in before.items:
            hint = (f"commit it while open first, then close it in the commit that finishes the work "
                    f"({item_id} is new in this commit, so its status is read as this commit leaves it)")
        elif item.status in ("done", "dropped"):
            hint = "create a new task or bug for the further work"
        else:
            hint = "get it to an allowed status first (a task opens once its plan is approved, GOV-004)"
        return [
            f"GOV-001: {item_id} is a {item.type} with status {item.status}; it can be cited only while "
            f"{allowed}. To go on, {hint}."
        ]
    return check_plan(item, work, before)


def lookup(item_id: str, work: Work, before: Work | None) -> WorkItem | None:
    """An item as it was before the commit, or as the commit creates it."""
    return (before.items.get(item_id) if before else None) or work.items.get(item_id)


def check_plan(item: WorkItem, work: Work, before: Work | None = None) -> list[str]:
    """GOV-004: a task or bug needs an approved plan as its parent, unless it is in the quick lane or, for
    a bug, the bug lane (whose test requirement is checked over the range, in check_bug_lane)."""
    lane = item.fields.get("lane")
    if lane == "bug" and item.type != "bug":
        return [f"GOV-004: {item.id} is a {item.type}; only bugs may use lane: bug."]
    if item.type not in ("task", "bug") or lane in ("quick", "bug"):
        return []
    fix = (
        "Ask a human to approve the plan (never set status: approved yourself), or, for a one-file change "
        "with no new dependency and no behaviour change, mark the item lane: quick with a one-line plan; "
        "for a bug fixed with a reproducing test, lane: bug."
    )
    if item.parent is None:
        return [f"GOV-004: {item.id} has no parent plan. {fix}"]
    parent = lookup(item.parent, work, before)
    if parent is None:
        return [f"GOV-004: {item.id} has parent {item.parent}, which has no file in work/. {fix}"]
    if parent.type != "plan":
        return [f"GOV-004: {item.id} has parent {parent.id}, which is a {parent.type}, not a plan. {fix}"]
    if parent.status != "approved":
        return [f"GOV-004: {item.id} belongs to plan {parent.id}, which is {parent.status}, not approved. {fix}"]
    return []


def check_bug_lane(changed_by_bug: dict[str, list[str]], tests: list[str]) -> list[str]:
    """GOV-004 (ADR-0003, ADR-0010, ADR-0015): commits citing a lane: bug item that is fixed or closed must change at
    least one test file."""
    return [
        f"GOV-004: {bug_id} is in the bug lane, but no commit citing it changes a test (a file matching "
        "[workspace] tests), in this range or before it. Add the test that reproduces the bug, or give the bug "
        "an approved plan."
        for bug_id, changed in changed_by_bug.items()
        if not any(is_test(path, tests) for path in changed)
    ]


def fixes_or_closes(bug: WorkItem, work: Work, changed: list[str]) -> bool:
    """ADR-0015: whether a commit citing `bug` needs a test behind it: it changes a file outside work/, or leaves the bug
    no longer open. Filing a bug or editing its report does neither. `work` is the state the commit leaves."""
    after = work.items.get(bug.id)
    return after is None or after.status != "open" or any(not path.startswith("work/") for path in changed)


def closed_bugs(work: Work, parents: list[Work]) -> list[str]:
    """The `lane: bug` bugs a commit sets to `done`, whichever item it cites (B-0003): done in the state it leaves, `work`,
    and in none of its parents. A commit that closes a bug and takes its lane away at once still closes it."""
    closed = []
    for item in work.items.values():
        earlier = [parent.items[item.id] for parent in parents if item.id in parent.items]
        if item.status == "done" and all(e.status != "done" for e in earlier):
            if any(i.type == "bug" and i.fields.get("lane") == "bug" for i in (item, *earlier)):
                closed.append(item.id)
    return closed


def check_quick_lane(item: WorkItem, changed: list[str]) -> list[str]:
    """GOV-004: a quick-lane change is one file. The work items a commit touches do not count."""
    if item.fields.get("lane") != "quick":
        return []
    code = sorted({path for path in changed if not path.startswith("work/")})
    if len(code) <= 1:
        return []
    return [f"GOV-004: {item.id} is in the quick lane, but this commit changes {len(code)} files "
            f"({', '.join(code)}). A quick-lane change is one file; move this change to a task with an "
            "approved plan."]


def check_spike_to_main(item: WorkItem, changed: list[str]) -> list[str]:
    """GOV-004: on its way to main, a spike commit may change only the spike's own work item file."""
    if item.type != "spike":
        return []
    others = sorted(path for path in changed if path != item.path.as_posix())
    if not others:
        return []
    return [
        f"GOV-004: {item.id} is a spike; its code never reaches main, but this commit changes "
        f"{', '.join(others)}. Keep the code on the spike branch and bring only the written answer in "
        f"{item.path.as_posix()}."
    ]


ADR_PATH = re.compile(r"docs/adr/(ADR-\d{4})-[^/]+\.md")


def check_decisions(changed: list[str], messages: list[str], adrs: dict[str, str], watch: list[str]) -> list[str]:
    """GOV-002: a range that changes a watched dependency file also adds, changes or cites an ADR that is accepted
    at the tip. `adrs` maps each readable ADR's ID to its status there."""
    dependencies = sorted({path for path in changed if is_watched(path, watch)})
    if not dependencies:
        return []
    named = {m.group(1) for path in changed if (m := ADR_PATH.fullmatch(path))}
    named |= {adr for message in messages for adr in ADR_RE.findall(message) if adr in adrs}
    if any(adrs.get(adr) == "accepted" for adr in named):
        return []
    files = ", ".join(dependencies)
    if not named:
        return [
            f"GOV-002: this range changes {files} but adds or changes no ADR in docs/adr/ and "
            "cites none. Write one (epicure new adr \"<title>\") and add it to the pull request, or cite the ADR "
            "that already covers this dependency in a commit message."
        ]
    found = ", ".join(f"{adr} ({adrs.get(adr, 'missing or unreadable')})" for adr in sorted(named))
    return [
        f"GOV-002: this range changes {files}, and the ADRs it adds, changes or cites are not accepted: {found}. "
        "A human accepts one with epicure approve ADR-NNNN --cite <ID>, or a commit message cites an accepted ADR "
        "that already covers this dependency."
    ]


# epicure's own root entries, always allowed (GOV-003). `.git/` is never tracked, so it is not listed.
ALWAYS_AT_ROOT = [".epicure/", CONFIG_FILE, "AGENTS.md", "work/", "docs/"]


def check_workspace(entries: list[str], allowed: list[str] | None) -> list[str]:
    """GOV-003: every tracked root entry is on the allowlist. Folders end in '/'; patterns may use '*'."""
    if allowed is None:
        return [
            f"GOV-003: {CONFIG_FILE} has no [workspace] root list, so the root cannot be checked. "
            "Add one listing what belongs at the root, for example root = [\"src/\", \"README.md\"]."
        ]
    patterns = [p.rstrip("/") for p in ALWAYS_AT_ROOT + allowed]
    strays = [e for e in entries if not any(fnmatch.fnmatchcase(e.rstrip("/"), p) for p in patterns)]
    return [
        f"GOV-003: {entry} is not allowed at the root. Move it into the folder it belongs in, put throwaway "
        f"output in a gitignored folder such as .scratch/, or add it to [workspace] root in {CONFIG_FILE}."
        for entry in strays
    ]
