"""The code repo of a split project, as seen from its work repo (ADR-0015).

A bug is closed in the work repo, and the test that backs it is in the code repo. EPICURE_CODE names a checkout of the
code repo. It only adds a place to look for the test: without a usable checkout, nothing passes that did not before.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .config import CONFIG_FILE, ConfigError, load_config_at
from .git import GitError, git, has_commit, is_git_repo
from .split import same_remote

CODE_ENV = "EPICURE_CODE"


@dataclass
class CodeRepo:
    root: Path
    tests: list[str]  # the code repo's own [workspace] tests, at HEAD


def find_code_repo(root: Path, environ: Mapping[str, str]) -> tuple[CodeRepo | None, str]:
    """The checkout at EPICURE_CODE when it is the code repo of the work repo `root`, or None; and what to tell someone
    whose bug has no test. IDs repeat between projects, so a checkout counts only when its committed config names `root`'s
    origin as its work repo."""
    value = environ.get(CODE_ENV, "")
    if not value:
        return None, f"If the code is in another repo, set {CODE_ENV} to a checkout of it (ADR-0015)."
    code = Path(value).expanduser()

    def unusable(why: str) -> tuple[None, str]:
        return None, f"The code repo was not searched: {CODE_ENV}={value} {why} (ADR-0015)."

    if not is_git_repo(code) or not has_commit(code, "HEAD"):
        return unusable("is not a git checkout with commits")
    if git(code, "rev-parse", "--is-shallow-repository").strip() == "true":
        # The oldest commit of a shallow clone looks as if it added every file, tests included.
        return unusable("is a shallow clone; fetch its whole history")
    try:
        config = load_config_at(code, "HEAD")
    except ConfigError as error:
        return unusable(f"has a config that cannot be read: {error}")
    if config.remote is None:
        return unusable(f"has no [work] remote in its committed {CONFIG_FILE}, so it is not a split project's code repo")
    try:
        origin = git(root, "remote", "get-url", "origin").strip()
    except GitError:
        return unusable("cannot be matched to this repo, which has no origin remote")
    if not same_remote(config.remote, origin):
        return unusable(f"has {config.remote} as its [work] remote, which is not this repo's origin")
    return CodeRepo(code, config.tests), (f"The code repo at {value} has none either. If the fix is not merged there "
                                          "yet, merge it, bring the checkout up to date and check again.")
