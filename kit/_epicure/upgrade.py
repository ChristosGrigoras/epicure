"""epicure upgrade: replace a project's copy with this one, as a whole (ADR-0005)."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from .code_repo import CODE_ENV
from .git import git, is_git_repo
from .init import WORK_WORKFLOW, WORKFLOW, install_hook, warn_if_ignored, write_agents_section
from .items import shipped_templates

UNKNOWN = "unknown"
VERSION_RE = re.compile(r'^VERSION = "([^"]+)"', re.MULTILINE)
RUN_FROM_NEWER = "run upgrade from the newer epicure, for example: python3 ~/epicure/kit/epicure.py upgrade"


def read_version(entry: Path) -> str:
    """The VERSION in an epicure.py (ADR-0011), found with a regex, so a copy that has not been checked is never
    imported. A copy from before versions, or no copy, is `unknown`."""
    try:
        match = VERSION_RE.search(entry.read_text(encoding="utf-8"))
    except OSError:
        return UNKNOWN
    return match.group(1) if match else UNKNOWN


def owned_files(folder: Path) -> dict[str, Path]:
    """The files upgrade replaces, by path inside the folder: the entry, the package, MANIFEST and LICENSE."""
    files = {name: folder / name for name in ("epicure.py", "MANIFEST", "LICENSE")}
    files |= {f"_epicure/{p.name}": p for p in sorted((folder / "_epicure").glob("*.py"))}
    return files


def replace(path: Path, text: str, done: list[str], root: Path, mode: int | None = None) -> None:
    """Write epicure's own file, saying whether it was added, updated or already the same."""
    name = path.relative_to(root).as_posix()
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return
    verb = "updated  " if path.exists() else "created  "
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)
    done.append(f"{verb}{name}")


def offer(path: Path, shipped: Path, done: list[str], root: Path) -> None:
    """A file the project may edit: add it when missing; when it differs, keep it and say so."""
    name = path.relative_to(root).as_posix()
    text = shipped.read_text(encoding="utf-8")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        done.append(f"created  {name}")
    elif path.read_text(encoding="utf-8") != text:
        done.append(f"differs  {name}: yours is kept; compare it with {shipped}")


def refusal(root: Path, target: Path, source: Path) -> str | None:
    if not is_git_repo(root):
        return f"{root} is not a git repository"
    if not (target / "epicure.py").exists():
        return f"{root} has no .epicure/ to upgrade; set epicure up with epicure init first"
    if source == target:
        return f"this is the project's own copy of epicure, so there is nothing newer to copy; {RUN_FROM_NEWER}"
    changed = [line for line in git(root, "status", "--porcelain", "--", ".epicure").splitlines()
               if "__pycache__/" not in line]  # Python's cache, written by older copies
    if changed:
        return ".epicure/ has uncommitted changes; commit or discard them first, so the upgrade is a diff of its own"
    return None


def upgrade(root: Path) -> tuple[list[str], list[str]]:
    """Replace the project's .epicure/ code with this copy's, refresh epicure's marked parts, and add or
    report the files a project may edit (ADR-0005). Commits nothing. Returns what was done and the problems."""
    root = root.resolve()
    target = root / ".epicure"
    source = Path(__file__).resolve().parent.parent  # kit/, or the folder of the copy being run
    problem = refusal(root, target, source)
    templates = shipped_templates()
    if problem is None and templates is None:
        problem = "cannot find the templates this copy of epicure came with"
    if problem:
        return [], [problem]
    done: list[str] = []
    new, old = owned_files(source), owned_files(target)
    versions = f"{read_version(target / 'epicure.py')} -> {read_version(source / 'epicure.py')}"
    for name, path in new.items():
        replace(target / name, path.read_text(encoding="utf-8"), done, root, 0o755 if name == "epicure.py" else None)
    for name in sorted(old.keys() - new.keys()):
        old[name].unlink()
        done.append(f"removed  .epicure/{name}")
    for cache in sorted(target.rglob("__pycache__")):
        shutil.rmtree(cache)
    if not done:
        done.append("kept     .epicure/ code: it is already this version")
    done.append(f"version  {versions}")
    for template in sorted([*templates.glob("*.md"), *templates.glob("*.yml")]):
        if template.name != "README.md":
            offer(target / "templates" / template.name, template, done, root)
    installed = root / ".github" / "workflows" / "epicure.yml"
    in_work_repo = installed.exists() and CODE_ENV in installed.read_text(encoding="utf-8")
    offer(installed, templates / (WORK_WORKFLOW if in_work_repo else WORKFLOW), done, root)
    write_agents_section(root, (templates / "agents-section.md").read_text(encoding="utf-8"), done)
    install_hook(root, done)
    warn_if_ignored(root, done)
    return done, []
