"""Running git."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

# git sets these when it runs a hook, and they pin every command to the repo running the hook. Each call
# here names its repo with -C, so they are dropped. GIT_INDEX_FILE stays: the unsplit hook reads the staged index.
LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")


class GitError(Exception):
    pass


def git_env() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if name not in LOCATION_VARS}


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                            env=git_env())
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def has_commit(root: Path, rev: str) -> bool:
    try:
        git(root, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    except GitError:
        return False
    return True


def is_git_repo(root: Path) -> bool:
    try:
        return git(root, "rev-parse", "--is-inside-work-tree").strip() == "true"
    except (GitError, FileNotFoundError):
        return False


def git_input(root: Path, text: str, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], input=text, capture_output=True, text=True,
                            encoding="utf-8", env=git_env())
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def is_merge_in_progress(root: Path) -> bool:
    try:
        git_dir = Path(git(root, "rev-parse", "--absolute-git-dir").strip())
    except GitError:
        return False
    return (git_dir / "MERGE_HEAD").exists()


def is_ancestor(root: Path, earlier: str, later: str) -> bool:
    """Whether commit `earlier` is in the history of `later`."""
    try:
        git(root, "merge-base", "--is-ancestor", earlier, later)
    except GitError:
        return False
    return True
