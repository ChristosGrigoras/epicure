#!/usr/bin/env python3
"""epicure: the command that enforces the epicure standard.

Stdlib only, Python 3.11+. This file is the entry point; the code is in _epicure/ beside it, one small
module per concern (ADR-0004). Projects run their vendored copy:

    python3 .epicure/epicure.py check [--commit-msg FILE | --range BASE..TIP]
"""

import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

VERSION = "0.6.0"  # ADR-0011: kept equal to pyproject.toml; `upgrade` reads it from the copy it replaces


def code_files(folder: Path) -> list[Path]:
    """The files MANIFEST covers: this entry and the package. Templates are not code; projects edit them."""
    return [folder / "epicure.py", *sorted((folder / "_epicure").glob("*.py"))]


def manifest_lines(folder: Path) -> list[str]:
    """`sha256  path` for each code file. Line endings are ignored, so a CRLF checkout still matches."""
    lines = []
    for path in code_files(folder):
        digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        lines.append(f"{digest}  {path.relative_to(folder).as_posix()}")
    return lines


def check_manifest(folder: Path) -> list[str]:
    """The code files that differ from MANIFEST: a partial upgrade, or an edit to the vendored copy."""
    manifest = folder / "MANIFEST"
    if not manifest.exists():
        return ["MANIFEST"]
    expected = {line for line in manifest.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"}
    actual = set(manifest_lines(folder))
    return sorted({line.split("  ", 1)[1] for line in expected ^ actual})


def ignored_by_git(folder: Path, name: str) -> bool:
    """Whether git ignores `name` in `folder`. Duplicates _epicure/init.py's `ignored`, because this
    check runs before the package is imported."""
    return subprocess.run(["git", "-C", str(folder), "check-ignore", "-q", "--", name],
                          capture_output=True).returncode == 0


# Checked before the imports below, so a broken or missing module is reported, not imported. A project
# should not have to gitignore Python's cache to keep .epicure/ clean, so none is written.
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    differ = check_manifest(HERE)
    if differ:
        print(f"epicure: these files do not match {HERE / 'MANIFEST'}: {', '.join(differ)}. This copy is partly "
              "upgraded or was edited; copy epicure.py, _epicure/ and MANIFEST together, from one version "
              "(ADR-0004).", file=sys.stderr)
        if "MANIFEST" in differ and ignored_by_git(HERE, "MANIFEST"):
            # git skips an ignored file on `git add -A`, so CI, which checks out committed files, lacks it.
            prefix = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-prefix"], capture_output=True,
                                    text=True).stdout.strip()
            print(f"epicure: git ignores {prefix}MANIFEST, so it is not committed and CI cannot see it. Add it "
                  f"with: git add -f {prefix}MANIFEST", file=sys.stderr)
        sys.exit(2)


# Re-exported, so `import epicure` gives the same names as when epicure was one file.
from _epicure.frontmatter import *  # noqa: E402,F401,F403
from _epicure.git import *  # noqa: E402,F401,F403
from _epicure.work import *  # noqa: E402,F401,F403
from _epicure.config import *  # noqa: E402,F401,F403
from _epicure.rules import *  # noqa: E402,F401,F403
from _epicure.merges import *  # noqa: E402,F401,F403
from _epicure.ranges import *  # noqa: E402,F401,F403
from _epicure.people import *  # noqa: E402,F401,F403
from _epicure.approvals import *  # noqa: E402,F401,F403
from _epicure.ids import *  # noqa: E402,F401,F403
from _epicure.items import *  # noqa: E402,F401,F403
from _epicure.init import *  # noqa: E402,F401,F403
from _epicure.status import by_status, render, stale  # noqa: E402,F401
from _epicure.upgrade import upgrade  # noqa: E402,F401
from _epicure.approve import ApprovalError, approve  # noqa: E402,F401
from _epicure.cli import *  # noqa: E402,F401,F403
from _epicure.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
