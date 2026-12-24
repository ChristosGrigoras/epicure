"""GOV-003, the workspace stays tidy."""

import subprocess
from pathlib import Path

import pytest

import epicure

ALLOWED = ["src/", "tests/", "README.md", ".gitignore", "requirements*.txt"]


@pytest.mark.parametrize(
    "entries",
    [
        ["src/", "tests/", "README.md", ".gitignore"],
        ["requirements.txt", "requirements-dev.txt"],
        [".epicure/", ".epicure.toml", "AGENTS.md", "work/", "docs/"],  # always allowed
        [],
    ],
)
def test_allowlisted_entries_pass(entries):
    assert epicure.check_workspace(entries, ALLOWED) == []


@pytest.mark.parametrize("stray", ["notes.md", "test_output.txt", "fix_script.py", "scratch/"])
def test_stray_root_entry_is_refused_naming_gov003(stray):
    refusals = epicure.check_workspace(["src/", stray], ALLOWED)
    assert len(refusals) == 1
    assert refusals[0].startswith(f"GOV-003: {stray} is not allowed at the root")


def test_each_stray_is_named():
    refusals = epicure.check_workspace(["a.txt", "b.txt", "README.md"], ALLOWED)
    assert [r.split()[1] for r in refusals] == ["a.txt", "b.txt"]


def test_folder_listed_without_slash_still_matches():
    assert epicure.check_workspace(["src/"], ["src"]) == []


def test_names_are_compared_without_the_slash():
    """A file named like an allowed folder passes; the allowlist is about names, not kinds."""
    assert epicure.check_workspace(["src"], ALLOWED) == []


def test_no_allowlist_is_refused():
    refusals = epicure.check_workspace(["README.md"], None)
    assert len(refusals) == 1 and "has no [workspace] root list" in refusals[0]


# --- in a real git repo: only what git tracks counts ---


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def test_range_refuses_tracked_strays_and_ignores_untracked(tmp_path, capsys):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    files = {
        "work/T-0001-a.md": "---\nid: T-0001\ntype: task\nstatus: open\ntitle: A\nlane: quick\n---\n",
        ".epicure.toml": '[workspace]\nroot = ["src/", ".gitignore"]\n',
        ".gitignore": ".scratch/\n",
        "src/app.py": "x\n",
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "T-0001: start")
    git(tmp_path, "checkout", "-q", "-b", "pr")
    (tmp_path / ".scratch").mkdir()
    (tmp_path / ".scratch" / "out.log").write_text("ignored\n")
    (tmp_path / "untracked.txt").write_text("not committed\n")
    (tmp_path / "notes.md").write_text("committed by mistake\n")
    git(tmp_path, "add", "notes.md")
    git(tmp_path, "commit", "-q", "-m", "T-0001: notes")

    assert epicure.main(["--root", str(tmp_path), "check", "--range", "main..pr"]) == 1
    err = capsys.readouterr().err
    assert "GOV-003: notes.md is not allowed" in err
    assert "untracked.txt" not in err and ".scratch" not in err.split("such as")[0]


# --- A range is judged by the .epicure.toml at its tip, wherever it is run ---


def range_repo(tmp_path: Path, main_root: str, branch_root: str, new_entry: str) -> None:
    """`main` has `main_root` in its config; `pr` changes the config to `branch_root` in one commit and adds
    `new_entry` in the next, each commit one file. `main` is left checked out."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "T-0001-a.md").write_text(
        "---\nid: T-0001\ntype: task\nstatus: open\ntitle: A\nlane: quick\n---\n", encoding="utf-8")
    (tmp_path / ".epicure.toml").write_text(f"[workspace]\nroot = [{main_root}]\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "T-0001: start")
    git(tmp_path, "checkout", "-q", "-b", "pr")
    (tmp_path / ".epicure.toml").write_text(f"[workspace]\nroot = [{branch_root}]\n", encoding="utf-8")
    git(tmp_path, "commit", "-q", "-am", "T-0001: config")
    path = tmp_path / new_entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x\n", encoding="utf-8")
    git(tmp_path, "add", new_entry)
    git(tmp_path, "commit", "-q", "-m", "T-0001: add entry")
    git(tmp_path, "checkout", "-q", "main")


def test_range_accepts_a_root_entry_the_branch_lists_when_main_is_checked_out(tmp_path, capsys):
    range_repo(tmp_path, '".gitignore"', '".gitignore", "src/"', "src/app.py")
    assert epicure.main(["--root", str(tmp_path), "check", "--range", "main..pr"]) == 0, capsys.readouterr().err


def test_range_refuses_an_entry_the_tip_config_does_not_list_even_if_the_working_tree_does(tmp_path, capsys):
    range_repo(tmp_path, '"notes.md"', '".gitignore"', "notes.md")
    assert epicure.main(["--root", str(tmp_path), "check", "--range", "main..pr"]) == 1
    assert "GOV-003: notes.md is not allowed" in capsys.readouterr().err
