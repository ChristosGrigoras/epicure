"""epicure carries its version, and upgrade reports it (ADR-0011)."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import epicure
from _epicure.upgrade import UNKNOWN, read_version

REPO = Path(__file__).resolve().parent.parent
KIT_ENTRY = REPO / "kit" / "epicure.py"


def test_the_version_equals_pyproject_toml():
    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert epicure.VERSION == pyproject["project"]["version"]


def test_the_version_is_a_semantic_version():
    assert len(epicure.VERSION.split(".")) == 3 and all(part.isdigit() for part in epicure.VERSION.split("."))


def test_version_flag_prints_it():
    result = subprocess.run([sys.executable, str(KIT_ENTRY), "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.strip() == f"epicure {epicure.VERSION}"


@pytest.mark.parametrize("text, expected", [
    ('VERSION = "1.2.3"  # comment\n', "1.2.3"),
    ('import sys\n\nVERSION = "0.9.0"\n', "0.9.0"),
    ("print(1)\n", UNKNOWN),
    ('    VERSION = "9.9.9"\n', UNKNOWN),  # only a module-level constant counts
])
def test_read_version_finds_the_constant_without_importing(tmp_path, text, expected):
    entry = tmp_path / "epicure.py"
    entry.write_text(text, encoding="utf-8")
    assert read_version(entry) == expected


def test_a_missing_copy_is_unknown(tmp_path):
    assert read_version(tmp_path / "epicure.py") == UNKNOWN
