"""epicure init: setting a repo up, creating only what is missing."""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

from .config import CONFIG_FILE, DEFAULT_TESTS, DEFAULT_WATCH, is_watched
from .git import GitError, git, git_input, has_commit, is_git_repo
from .ids import IDS_BRANCH, IDS_FILE, PREFIXES, highest_local
from .items import shipped_templates
from .ranges import root_entries_at
from .rules import ALWAYS_AT_ROOT

AGENTS_START = "<!-- epicure:start"
AGENTS_END = "<!-- epicure:end -->"
HOOK_MARK = "# epicure commit-msg hook"
WORKFLOW = "github-workflow.yml"  # the CI template of an unsplit project
WORK_WORKFLOW = "github-workflow-work.yml"  # of a split project's work repo, whose check reads the code repo (ADR-0015)
# Worktrees share one hooks folder, so a checkout without .epicure/ lets the commit through.
HOOK = f"""#!/bin/sh
{HOOK_MARK} (written by epicure init)
top="$(git rev-parse --show-toplevel)"
if [ ! -f "$top/.epicure/epicure.py" ]; then
    echo "epicure: $top has no .epicure/epicure.py, so this commit was not checked" >&2
    exit 0
fi
exec python3 "$top/.epicure/epicure.py" --root "$top" check --commit-msg "$1"
"""


def ignored(root: Path, path: Path) -> bool:
    """Whether git would skip this file on `git add -A`."""
    return subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", str(path)]).returncode == 0


def warn_if_ignored(root: Path, done: list[str]) -> None:
    """CI checks out committed files only, so a file epicure needs that git ignores breaks CI while
    the local checks still pass. Say so, once per file, with the command that adds it."""
    files = [p for p in (root / ".epicure").rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    files += [root / ".github" / "workflows" / "epicure.yml", root / CONFIG_FILE]
    for path in sorted(f for f in files if f.exists() and ignored(root, f)):
        name = path.relative_to(root).as_posix()
        done.append(f"warning  {name} is ignored by git, so git add -A skips it and CI cannot see it; "
                    f"add it with: git add -f {name}")


def write_new(path: Path, text: str, done: list[str], root: Path, mode: int | None = None) -> None:
    """Create a file that does not exist yet; never overwrite one (a project may have changed it)."""
    name = path.relative_to(root).as_posix()
    if path.exists():
        done.append(f"kept     {name}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)
    done.append(f"created  {name}")


def default_config(root: Path) -> str:
    """A first .epicure.toml: today's root entries, and the dependency files the project has."""
    existing = root_entries_at(root, "HEAD") if has_commit(root, "HEAD") else []
    always = [a.rstrip("/") for a in ALWAYS_AT_ROOT]
    entries = sorted({e for e in existing if e.rstrip("/") not in always} | {".github/"})  # for the workflow
    tracked = git(root, "ls-files").splitlines()
    watch = sorted({p for p in DEFAULT_WATCH if any(is_watched(f, [p]) for f in tracked)}) or DEFAULT_WATCH

    def toml_list(values: list[str]) -> str:
        return "[" + ", ".join(f'"{v}"' for v in values) + "]"

    return (
        "# epicure settings. Review the root list: it was filled from what was at the root when\n"
        "# epicure init ran. epicure's own entries (.epicure/, .epicure.toml, AGENTS.md, work/, docs/)\n"
        "# are always allowed and need not be listed.\n\n"
        f"[workspace]  # GOV-003, and the bug lane's test files (GOV-004)\nroot = {toml_list(entries)}\n"
        f"tests = {toml_list(DEFAULT_TESTS)}\n\n"
        f"[decisions]  # GOV-002\nwatch = {toml_list(watch)}\n"
    )


def write_agents_section(root: Path, section: str, done: list[str]) -> None:
    path = root / "AGENTS.md"
    text = path.read_text(encoding="utf-8") if path.exists() else "# Agent instructions\n"
    start, end = text.find(AGENTS_START), text.find(AGENTS_END)
    if start != -1 and end > start:
        updated = text[:start] + section.strip() + text[end + len(AGENTS_END):]
    else:
        updated = text.rstrip("\n") + "\n\n" + section.strip() + "\n"
    if updated == text:
        done.append("kept     AGENTS.md section")
        return
    path.write_text(updated, encoding="utf-8")
    done.append(f"{'updated ' if start != -1 else 'added   '} AGENTS.md section")


def split_hook(work: Path) -> str:
    """The commit-msg hook of a split project's code repo (ADR-0009): it runs the work repo's copy of epicure,
    with EPICURE_WORK set to the work repo's checkout, which the environment may override."""
    where = shlex.quote(str(work))
    return f"""#!/bin/sh
{HOOK_MARK} (written by epicure init --work-repo)
export EPICURE_WORK="${{EPICURE_WORK:-{where}}}"
if [ ! -f "$EPICURE_WORK/.epicure/epicure.py" ]; then
    echo "epicure: NOT CHECKED: there is no work repo at $EPICURE_WORK, so this commit was not checked. CI checks it." >&2
    exit 0
fi
exec python3 "$EPICURE_WORK/.epicure/epicure.py" --root "$(git rev-parse --show-toplevel)" check --commit-msg "$1"
"""


def install_hook(root: Path, done: list[str], text: str = HOOK) -> None:
    hooks = Path(git(root, "rev-parse", "--git-path", "hooks").strip())
    path = hooks if hooks.is_absolute() else root / hooks
    path = path / "commit-msg"
    if path.exists() and HOOK_MARK not in path.read_text(encoding="utf-8", errors="replace"):
        # The setup is complete without it, so it is a note, not a problem: init still exits 0.
        chain = ('python3 .epicure/epicure.py check --commit-msg "$1" || exit 1' if text == HOOK
                 else "\n".join(f"  {line}" for line in text.splitlines()[1:]).strip())
        done.append(f"note     a commit-msg hook already exists at {path}; it was left alone. To run epicure from "
                    f"it, add this to it:\n  {chain}")
        return
    if path.exists() and path.read_text(encoding="utf-8") == text:
        done.append("kept     commit-msg hook")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)
    done.append("created  commit-msg hook")


def start_counters(root: Path, remote: str, done: list[str], problems: list[str]) -> None:
    """Create epicure/ids on the remote, starting each type after the highest number already used."""
    try:
        if git(root, "ls-remote", "--heads", remote, IDS_BRANCH).strip():
            done.append(f"kept     {IDS_BRANCH} on {remote}")
            return
        counters = {p: n for p in sorted(PREFIXES.values()) if (n := highest_local(root, p))}
        text = "".join(f"{p}: {n}\n" for p, n in counters.items())
        blob = git_input(root, text, "hash-object", "-w", "--stdin").strip()
        tree = git_input(root, f"100644 blob {blob}\t{IDS_FILE}\n", "mktree").strip()
        commit = git(root, "commit-tree", tree, "-m", "epicure: start the counters").strip()
        git(root, "push", "--quiet", remote, f"{commit}:refs/heads/{IDS_BRANCH}")
    except GitError as error:
        problems.append(f"could not create {IDS_BRANCH} on {remote}; epicure new needs it. Run init again once "
                        f"{remote} is set up and reachable.\n  {error}")
        return
    done.append(f"created  {IDS_BRANCH} on {remote} ({', '.join(f'{p}-{n:04d}' for p, n in counters.items()) or 'empty'})")


def init(root: Path, remote: str = "origin", workflow: str = WORKFLOW) -> tuple[list[str], list[str]]:
    """Set epicure up in a repo, with `workflow` as the template for its CI. Creates what is missing and keeps what is
    there, so running it twice changes nothing. Returns what was done and the problems that need a human."""
    root = root.resolve()
    if not is_git_repo(root):
        return [], [f"{root} is not a git repository"]
    templates = shipped_templates()
    if templates is None:
        return [], ["cannot find the templates this copy of epicure came with"]
    done: list[str] = []
    problems: list[str] = []
    package = Path(__file__).resolve().parent
    if package != root / ".epicure" / "_epicure":  # not when run from the project's own copy
        entry = package.parent / "epicure.py"
        write_new(root / ".epicure" / "epicure.py", entry.read_text(encoding="utf-8"), done, root, 0o755)
        for module in sorted(package.glob("*.py")):
            write_new(root / ".epicure" / "_epicure" / module.name, module.read_text(encoding="utf-8"), done, root)
        write_new(root / ".epicure" / "MANIFEST", (package.parent / "MANIFEST").read_text(encoding="utf-8"),
                  done, root)  # ADR-0004: the copy refuses to run if its code stops matching this
        write_new(root / ".epicure" / "LICENSE", (package.parent / "LICENSE").read_text(encoding="utf-8"),
                  done, root)  # ADR-0013: it covers epicure's own files, not the project's
    for template in sorted([*templates.glob("*.md"), *templates.glob("*.yml")]):
        if template.name != "README.md":
            write_new(root / ".epicure" / "templates" / template.name, template.read_text(encoding="utf-8"),
                      done, root)
    write_new(root / ".github" / "workflows" / "epicure.yml",
              (templates / workflow).read_text(encoding="utf-8"), done, root)
    write_new(root / CONFIG_FILE, default_config(root), done, root)
    for folder in ("work", "docs/adr"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    write_agents_section(root, (templates / "agents-section.md").read_text(encoding="utf-8"), done)
    install_hook(root, done)
    start_counters(root, remote, done, problems)
    warn_if_ignored(root, done)
    return done, problems


def write_work_remote(root: Path, url: str, done: list[str]) -> None:
    """Record the work repo's URL in the committed .epicure.toml, for CI (ADR-0009). Only the URL is committed."""
    path = root / CONFIG_FILE
    section = f'\n[work]  # ADR-0009: the work repo, which holds the work items\nremote = "{url}"\n'
    if not path.exists():
        path.write_text(default_config(root) + section, encoding="utf-8")
        done.append(f"created  {CONFIG_FILE}")
    elif "[work]" in path.read_text(encoding="utf-8"):
        done.append(f"kept     {CONFIG_FILE} [work]")
    else:
        path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + section, encoding="utf-8")
        done.append(f"updated  {CONFIG_FILE} [work]")


def init_split(root: Path, work: Path, remote: str = "origin") -> tuple[list[str], list[str]]:
    """Set up a split project: the work repo gets epicure's whole setup, and the code repo gets
    the committed work-repo URL and a hook that runs the work repo's copy of epicure."""
    root = root.resolve()
    work = work.expanduser().resolve()
    if not is_git_repo(root):
        return [], [f"{root} is not a git repository"]
    if not is_git_repo(work):
        return [], [f"{work} is not a git repository; create it with git init, and give it a remote first"]
    work_done, problems = init(work, remote, WORK_WORKFLOW)
    done = [f"work repo: {line}" for line in work_done]
    try:
        url = git(work, "remote", "get-url", remote).strip()
    except GitError:
        problems.append(f"the work repo has no remote {remote}; CI checks it out from there. Add one with "
                        f"git -C {work} remote add {remote} <url>, then run init again.")
        return done, problems
    write_work_remote(root, url, done)
    install_hook(root, done, split_hook(work))
    templates = shipped_templates()
    write_new(root / ".github" / "workflows" / "epicure.yml",
              (templates / "github-workflow-split.yml").read_text(encoding="utf-8"), done, root)
    return done, problems
