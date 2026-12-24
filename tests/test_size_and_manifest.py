"""No file in kit/ is over 300 lines, and kit/MANIFEST is current (ADR-0004)."""

from pathlib import Path

import pytest

import epicure

KIT = Path(__file__).resolve().parent.parent / "kit"
LIMIT = 300
FILES = sorted(p for p in KIT.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(KIT).as_posix())
def test_no_kit_file_is_over_the_limit(path):
    lines = len(path.read_text(encoding="utf-8").splitlines())
    assert lines <= LIMIT, (f"{path.relative_to(KIT)} has {lines} lines; split it along a seam. Raising the "
                            f"limit of {LIMIT} needs an ADR (ADR-0004).")


def test_manifest_is_current():
    listed = [line for line in (KIT / "MANIFEST").read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    assert listed == epicure.manifest_lines(KIT), "kit/MANIFEST is stale: run python3 tests/update_manifest.py"
