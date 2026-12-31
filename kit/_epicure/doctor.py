"""epicure doctor: look at the setup of a checkout and say what is wrong, changing nothing."""

from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from .approvals import APPROVERS, OWNERS
from .config import APPROVAL_MODES, CONFIG_FILE, WORK_ENV, ConfigError, load_config, local_work
from .git import GitError, git, is_git_repo
from .ids import IDS_BRANCH
from .init import HOOK_MARK, ignored
from .people import PEOPLE, of_people, unusable

OK, WARN, MISSING, SKIPPED = "ok", "warn", "missing", "skipped"
WORKFLOW = ".github/workflows/epicure.yml"
NEEDED_BY_CI = (".epicure/epicure.py", ".epicure/MANIFEST", CONFIG_FILE, WORKFLOW)
SPLIT_CODE_FILES = (CONFIG_FILE, WORKFLOW)  # a split project's epicure copy is in the work repo (ADR-0009)
SPLIT_WORK_FILES = (".epicure/epicure.py", ".epicure/MANIFEST")


@dataclass
class Check:
    level: str
    label: str
    fix: str = ""


INIT = "python3 .epicure/epicure.py init"
CHAIN = 'add to it: python3 .epicure/epicure.py check --commit-msg "$1" || exit 1'


def work_copy(work: Path) -> str:
    """The epicure to run on the work repo: its own copy, or another one when that is incomplete and cannot run."""
    if all((work / name).exists() for name in SPLIT_WORK_FILES):
        return shlex.quote(str(work / SPLIT_WORK_FILES[0]))
    return "<epicure>/kit/epicure.py"


def split_init(work: Path | None) -> str:
    """The command, run in the code repo, that sets up a split project; plain `init` would make it unsplit."""
    if work is None:
        return "python3 <work repo>/.epicure/epicure.py init --work-repo <work repo>"
    return f"python3 {work_copy(work)} init --work-repo {shlex.quote(str(work))}"


def hook_path(root: Path) -> Path:
    hooks = Path(git(root, "rev-parse", "--git-path", "hooks").strip())
    return (hooks if hooks.is_absolute() else root / hooks) / "commit-msg"


def lacks_its_copy(root: Path, hook: str) -> bool:
    """Whether a hook runs the code repo's own `.epicure/`, as the unsplit setup's does, and there is none."""
    if (root / ".epicure" / "epicure.py").exists():
        return False
    if HOOK_MARK in hook:
        return WORK_ENV not in hook  # the split hook finds the work repo through it
    return "python3 .epicure/epicure.py" in hook


def check_hook(root: Path, init: str = INIT, chain: str = CHAIN, split: bool = False) -> Check:
    path = hook_path(root)
    label = "the commit-msg hook runs epicure"
    if not path.exists():
        return Check(MISSING, f"{label}: there is no hook, so commits are not checked locally", init)
    text = path.read_text(encoding="utf-8", errors="replace")
    if split and lacks_its_copy(root, text):
        return Check(MISSING, f"{label}: the hook at {path} is the one for an unsplit project; it runs "
                     ".epicure/epicure.py, which is not in this repo, so it checks nothing",
                     init if HOOK_MARK in text else f"remove that line from it; {chain}")
    if HOOK_MARK in text or ("epicure.py" in text and "check --commit-msg" in text):
        return Check(OK, label)
    return Check(WARN, f"{label}: the hook at {path} does not mention it", chain)


def check_config(root: Path) -> Check:
    label = f"{CONFIG_FILE} loads"
    if not (root / CONFIG_FILE).exists():
        return Check(MISSING, f"{label}: there is no {CONFIG_FILE}", INIT)
    try:
        load_config(root)
    except ConfigError as error:
        return Check(MISSING, f"{label}: {error}", f"edit {CONFIG_FILE}")
    return Check(OK, label)


def tracked(root: Path, name: str) -> bool:
    try:
        git(root, "ls-files", "--error-unmatch", "--", name)
    except GitError:
        return False
    return True


def check_files(root: Path, names: tuple[str, ...] = NEEDED_BY_CI, where: str = "", init: str = INIT,
                git_cmd: str = "git") -> list[Check]:
    """CI checks out committed files only, so each file it needs must exist and be git's to keep."""
    checks = []
    for name in names:
        label = f"{where}{name} is there for CI"
        if not (root / name).exists():
            checks.append(Check(MISSING, f"{label}: the file does not exist", init))
        elif ignored(root, root / name):
            checks.append(Check(MISSING, f"{label}: git ignores it", f"{git_cmd} add -f {name}"))
        elif not tracked(root, name):
            checks.append(Check(WARN, f"{label}: it is not committed yet", f"{git_cmd} add {name}"))
        else:
            checks.append(Check(OK, label))
    return checks


def check_ids(root: Path, offline: bool, remote: str = "origin", init: str = INIT, git_cmd: str = "git") -> Check:
    label = f"{IDS_BRANCH} is on {remote}"
    if offline:
        return Check(SKIPPED, f"{label}: not checked, because of --offline")
    try:
        found = git(root, "ls-remote", "--heads", remote, IDS_BRANCH).strip()
    except GitError:
        return Check(WARN, f"{label}: {remote} could not be reached or does not exist",
                     f"{git_cmd} remote add {remote} <url>, or run with --offline")
    if not found:
        return Check(MISSING, f"{label}: it is not there, so epicure new cannot give IDs", init)
    return Check(OK, label)


def check_approvers(root: Path) -> Check:
    label = "approvals are verified"
    if (root / APPROVERS).exists():
        return Check(OK, label)
    return Check(WARN, f"{label}: there is no {APPROVERS}, so CI cannot tell who approved a plan",
                 f"list approvers' SSH keys in {APPROVERS} (epicure's docs/approvals.md)")


def check_mode(root: Path) -> list[Check]:
    """ADR-0014: the approval mode, whether the lists fit it, and the approvers that are not people. Nothing for a
    project that sets no mode, unless it lists people, which has no effect then."""
    def lines(name: str) -> list[str]:  # "" tells an empty list from a missing one, as in approvals.State
        path = root / name
        return ["", *path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    try:
        written = load_config(root).mode
    except ConfigError:
        return []  # check_config reports it
    if written is None:
        return [Check(WARN, f"{PEOPLE} is there, but {CONFIG_FILE} sets no [approvals] mode, so it does not limit who "
                      "approves", 'an owner sets [approvals] mode = "personal" or "delegated" (docs/approvals.md)')
                ] if (root / PEOPLE).exists() else []
    mode = APPROVAL_MODES[written]
    label = f"the approval mode is {mode}" + (f" (written {written})" if written != mode else "")
    approvers, owners, people = lines(APPROVERS), lines(OWNERS), lines(PEOPLE)
    if why := unusable([written], owners, approvers, people):
        return [Check(MISSING, f"{label}, but {why}", f"an owner corrects {PEOPLE} in a commit they sign")]
    listed = [line for line in approvers if line.strip() and not line.lstrip().startswith("#")]
    persons = of_people(listed, people)
    others = ", ".join(sorted({line.split()[0] for line in listed if line not in persons}))
    if not others:
        return [Check(OK, f"{label}; every approver is in {PEOPLE}")]
    if mode == "delegated":
        return [Check(OK, f"{label}; approvers that are not in {PEOPLE} count as agents and may approve: {others}")]
    return [Check(WARN, f"{label}; these approvers are not in {PEOPLE}, so they cannot approve: {others}",
                  f"an owner takes them out of {APPROVERS}, or adds those that are people to {PEOPLE}")]


def check_version(root: Path, running: str, where: str = "") -> Check:
    from .upgrade import UNKNOWN, read_version

    have = read_version(root / ".epicure" / "epicure.py")
    upgrade = f"python3 <newer epicure>/kit/epicure.py {where}upgrade"
    if have == UNKNOWN:
        return Check(WARN, "the vendored copy has no version: it predates versions, or is missing", upgrade)
    if have != running:
        return Check(WARN, f"the vendored copy is epicure {have}, but this is epicure {running}", upgrade)
    return Check(OK, f"the vendored copy is epicure {have}")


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


def check_work_checkout(url: str) -> tuple[Check, Path | None]:
    """ADR-0009: EPICURE_WORK is a git checkout whose origin is the `[work] remote` CI reads."""
    label = f"{WORK_ENV} points to the work repo"
    work = local_work(os.environ)
    if work is None:
        return Check(MISSING, f"{label}: {WORK_ENV} is not set, so commits here are not checked",
                     f"export {WORK_ENV}=<path of your work repo checkout>"), None
    if not is_git_repo(work):
        return Check(MISSING, f"{label}: {WORK_ENV}={work} is not a git checkout",
                     f"export {WORK_ENV}=<path of your work repo checkout>"), None
    try:
        origin = git(work, "remote", "get-url", "origin").strip()
    except GitError:
        return Check(MISSING, f"{label}: the checkout has no origin remote", f"git -C {work} remote add origin {url}"), work
    if not same_remote(origin, url):
        return Check(WARN, f"{label}: its origin is {origin}, but {CONFIG_FILE} says [work] remote = {url}",
                     f"git -C {work} remote set-url origin {url}, or correct [work] remote"), work
    return Check(OK, label), work


def run_split(root: Path, running: str, offline: bool, url: str) -> list[Check]:
    found, work = check_work_checkout(url)
    if work is not None:
        work = work.resolve()
    init = split_init(work)
    checks = [check_hook(root, init, f"{init} leaves that hook alone and prints what to add to it", split=True),
              check_config(root), *check_files(root, SPLIT_CODE_FILES, init=init), found]
    if work is not None:  # these fixes run on the work repo, whatever folder they are typed in
        there = shlex.quote(str(work))
        init, git_cmd = f"python3 {work_copy(work)} --root {there} init", f"git -C {there}"
        checks += [*check_files(work, SPLIT_WORK_FILES, "work repo: ", init, git_cmd),
                   check_ids(work, offline, init=init, git_cmd=git_cmd),
                   check_approvers(work), *check_mode(work), check_version(work, running, f"--root {there} ")]
    return checks


def run_checks(root: Path, running: str, offline: bool = False) -> list[Check]:
    try:
        url = load_config(root).remote
    except ConfigError:
        url = None  # check_config reports it
    if url is not None:
        return run_split(root, running, offline, url)
    return [check_hook(root), check_config(root), *check_files(root), check_ids(root, offline),
            check_approvers(root), *check_mode(root), check_version(root, running)]


def render(checks: list[Check]) -> list[str]:
    lines = []
    for check in checks:
        lines.append(f"{check.level:<8} {check.label}")
        if check.fix:
            lines.append(f"{'':<8}   fix: {check.fix}")
    return lines


def exit_code(checks: list[Check]) -> int:
    return 1 if any(check.level == MISSING for check in checks) else 0
