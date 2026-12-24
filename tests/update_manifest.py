"""Rewrite kit/MANIFEST after changing kit/ (ADR-0004): python3 tests/update_manifest.py

Not a test. tests/test_size_and_manifest.py fails while kit/MANIFEST is stale.
"""

import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "kit"
sys.path.insert(0, str(KIT))

import epicure  # noqa: E402

HEADER = (
    "# epicure MANIFEST (ADR-0004): sha256 of each code file. epicure refuses to run when these differ,\n"
    "# so copy epicure.py, _epicure/ and this file together. Regenerate with tests/update_manifest.py.\n"
)

if __name__ == "__main__":
    (KIT / "MANIFEST").write_text(HEADER + "\n".join(epicure.manifest_lines(KIT)) + "\n", encoding="utf-8")
    print(f"wrote {KIT / 'MANIFEST'}")
