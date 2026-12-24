"""A copy of epicure whose code differs from its MANIFEST refuses to run (ADR-0004)."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import epicure

KIT = Path(epicure.__file__).resolve().parent


@pytest.fixture
def copy(tmp_path):
    """A vendored copy as init makes it: the entry, the package and MANIFEST."""
    folder = tmp_path / ".epicure"
    folder.mkdir()
    shutil.copy2(KIT / "epicure.py", folder / "epicure.py")
    shutil.copytree(KIT / "_epicure", folder / "_epicure", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(KIT / "MANIFEST", folder / "MANIFEST")
    return folder


def run(folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(folder / "epicure.py"), "--help"], capture_output=True, text=True)


def test_a_whole_copy_runs(copy):
    result = run(copy)
    assert result.returncode == 0, result.stderr


def test_an_edited_module_is_refused_by_name(copy):
    (copy / "_epicure" / "rules.py").write_text("# edited\n", encoding="utf-8")
    result = run(copy)
    assert result.returncode == 2
    assert "_epicure/rules.py" in result.stderr and "ADR-0004" in result.stderr
    assert "_epicure/cli.py" not in result.stderr


def test_an_edited_entry_is_refused(copy):
    (copy / "epicure.py").write_text((copy / "epicure.py").read_text() + "# edited\n", encoding="utf-8")
    result = run(copy)
    assert result.returncode == 2 and "epicure.py" in result.stderr


def test_a_missing_module_is_refused(copy):
    (copy / "_epicure" / "ids.py").unlink()
    result = run(copy)
    assert result.returncode == 2 and "_epicure/ids.py" in result.stderr


def test_an_extra_module_is_refused(copy):
    """A module left behind by an older version, or added by hand."""
    (copy / "_epicure" / "old.py").write_text("x = 1\n", encoding="utf-8")
    result = run(copy)
    assert result.returncode == 2 and "_epicure/old.py" in result.stderr


def test_a_missing_manifest_is_refused(copy):
    (copy / "MANIFEST").unlink()
    result = run(copy)
    assert result.returncode == 2 and "MANIFEST" in result.stderr


def test_crlf_line_endings_still_match(copy):
    """A Windows checkout with core.autocrlf turns every LF into CRLF; that is not an edit."""
    for path in epicure.code_files(copy):
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert epicure.check_manifest(copy) == []


def test_templates_are_not_in_the_manifest():
    """Projects may edit their templates (ADR-0004), so editing one must not stop epicure."""
    assert all("templates/" not in line for line in epicure.manifest_lines(KIT))


def test_init_copies_the_manifest_and_the_copy_runs(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    epicure.init(tmp_path)
    folder = tmp_path / ".epicure"
    assert (folder / "MANIFEST").read_text() == (KIT / "MANIFEST").read_text()
    assert {p.name for p in (folder / "_epicure").glob("*.py")} == {p.name for p in (KIT / "_epicure").glob("*.py")}
    assert epicure.check_manifest(folder) == []
    assert run(folder).returncode == 0


def test_a_gitignored_manifest_says_so_and_how_to_add_it(copy):
    """CI checks out committed files only, so a MANIFEST that .gitignore hides is missing there. The
    refusal should say git ignores it and give the command that adds it, not only name the file."""
    subprocess.run(["git", "init", "-q", str(copy.parent)], check=True)
    (copy.parent / ".gitignore").write_text("MANIFEST\n", encoding="utf-8")
    (copy / "MANIFEST").unlink()
    result = run(copy)
    assert result.returncode == 2
    assert "git add -f .epicure/MANIFEST" in result.stderr
