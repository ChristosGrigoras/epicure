"""epicure init and the commit-msg hook."""

import os
import subprocess
from pathlib import Path

import pytest

import epicure


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], check=check, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    """A fresh project with one commit and a bare remote: what someone adopting epicure starts from."""
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    project = tmp_path / "project"
    subprocess.run(["git", "clone", "-q", str(bare), str(project)], check=True, capture_output=True)
    git(project, "config", "user.email", "test@example.com")
    git(project, "config", "user.name", "Test")
    (project / "src").mkdir()
    (project / "src" / "app.py").write_text("print('hi')\n")
    (project / "package.json").write_text("{}\n")
    (project / "README.md").write_text("# Project\n")
    git(project, "add", ".")
    git(project, "commit", "-q", "-m", "first")
    git(project, "push", "-q", "origin", "main")
    return project


def snapshot(repo: Path) -> dict[str, str]:
    """Every file in the working tree and .git/hooks, plus the remote's epicure/ids."""
    files = {}
    for path in sorted(repo.rglob("*")):
        rel = path.relative_to(repo).as_posix()
        if path.is_file() and (not rel.startswith(".git/") or rel.startswith(".git/hooks/commit-msg")):
            files[rel] = path.read_text(encoding="utf-8", errors="replace")
    files["<remote ids>"] = git(repo, "ls-remote", "origin", "refs/heads/epicure/ids").stdout
    return files


def test_init_creates_everything_in_a_fresh_repo(repo):
    done, problems = epicure.init(repo)
    assert problems == []
    assert (repo / ".epicure" / "epicure.py").read_text() == Path(epicure.__file__).read_text()
    assert os.access(repo / ".epicure" / "epicure.py", os.X_OK)
    templates = {p.name for p in (repo / ".epicure" / "templates").iterdir()}
    assert templates == {"epic.md", "feature.md", "plan.md", "task.md", "spike.md", "bug.md", "adr.md",
                         "agents-section.md", "github-workflow.yml", "github-workflow-split.yml",
                         "github-workflow-work.yml"}
    assert (repo / ".github" / "workflows" / "epicure.yml").exists()
    assert (repo / "work").is_dir() and (repo / "docs" / "adr").is_dir()
    assert "<!-- epicure:start" in (repo / "AGENTS.md").read_text()
    assert os.access(repo / ".git" / "hooks" / "commit-msg", os.X_OK)
    assert git(repo, "ls-remote", "origin", "refs/heads/epicure/ids").stdout.strip()

    config = epicure.load_config(repo)
    assert config.root == [".github/", "README.md", "package.json", "src/"]
    assert config.watch == ["package.json"]


def test_running_init_twice_changes_nothing(repo):
    epicure.init(repo)
    before = snapshot(repo)
    done, problems = epicure.init(repo)
    assert problems == []
    assert all(line.startswith("kept") for line in done)
    assert snapshot(repo) == before


def test_the_hook_refuses_a_bad_commit_and_accepts_a_good_one(repo):
    epicure.init(repo)
    plan = epicure.new_item(repo, "plan", "Adopt epicure")
    git(repo, "add", ".")
    refused = git(repo, "commit", "-q", "-m", "adopt epicure", check=False)
    assert refused.returncode != 0 and "GOV-001: the commit message must start" in refused.stderr
    accepted = git(repo, "commit", "-q", "-m", f"{plan.name[:6]}: adopt epicure", check=False)
    assert accepted.returncode == 0, accepted.stderr


def test_the_committed_setup_passes_the_range_check(repo, capsys):
    epicure.init(repo)
    epicure.new_item(repo, "plan", "Adopt epicure")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "P-0001: adopt epicure")
    assert epicure.main(["--root", str(repo), "check", "--range", "origin/main..HEAD"]) == 0, capsys.readouterr().err


def test_existing_agents_md_is_kept_and_the_section_replaced_in_place(repo):
    (repo / "AGENTS.md").write_text(
        "# Our agents\n\nKeep this.\n\n<!-- epicure:start old -->\nold rules\n<!-- epicure:end -->\n\nAnd this.\n"
    )
    epicure.init(repo)
    text = (repo / "AGENTS.md").read_text()
    assert text.startswith("# Our agents\n\nKeep this.\n\n<!-- epicure:start")
    assert text.endswith("<!-- epicure:end -->\n\nAnd this.\n")
    assert "old rules" not in text and "GOV-004 Plan before build" in text


def test_counters_start_after_numbers_already_used(repo):
    (repo / "work").mkdir()
    (repo / "work" / "T-0007-old.md").write_text("x")
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "ADR-0002-old.md").write_text("x")
    done, _ = epicure.init(repo)
    assert any("ADR-0002, T-0007" in line for line in done)
    assert epicure.allocate(repo, "T") == "T-0008"


def test_the_hook_lets_a_worktree_without_epicure_commit(repo, tmp_path):
    """Worktrees share one hooks folder; a branch cut before init has no .epicure/epicure.py."""
    epicure.init(repo)
    plan = epicure.new_item(repo, "plan", "Adopt epicure")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", f"{plan.name[:6]}: adopt epicure")
    old = tmp_path / "old"
    git(repo, "worktree", "add", "-q", "-b", "before-epicure", str(old), "HEAD~1")
    (old / "notes.txt").write_text("notes\n")
    git(old, "add", "notes.txt")
    committed = git(old, "commit", "-q", "-m", "add notes", check=False)
    assert committed.returncode == 0, committed.stderr
    assert "not checked" in committed.stderr


def test_a_foreign_hook_is_left_alone_and_noted_not_a_problem(repo):
    """The setup is complete without our hook, so init says how to chain it and exits 0."""
    hook = repo / ".git" / "hooks" / "commit-msg"
    hook.write_text("#!/bin/sh\necho ours\n")
    done, problems = epicure.init(repo)
    assert hook.read_text() == "#!/bin/sh\necho ours\n"
    assert problems == []
    note = next(line for line in done if line.startswith("note     "))
    assert "already exists" in note and 'check --commit-msg "$1" || exit 1' in note


def test_init_exits_0_with_a_foreign_hook_and_still_prints_the_next_step(repo, capsys):
    (repo / ".git" / "hooks" / "commit-msg").write_text("#!/bin/sh\necho ours\n")
    assert epicure.main(["--root", str(repo), "init"]) == 0
    out = capsys.readouterr().out
    assert "note     a commit-msg hook already exists" in out and "Next: review .epicure.toml" in out


def test_init_still_exits_1_for_a_real_problem_beside_a_foreign_hook(repo, capsys):
    (repo / ".git" / "hooks" / "commit-msg").write_text("#!/bin/sh\necho ours\n")
    git(repo, "remote", "remove", "origin")
    assert epicure.main(["--root", str(repo), "init"]) == 1
    assert "could not create epicure/ids" in capsys.readouterr().err


def test_project_files_are_never_overwritten(repo):
    (repo / ".epicure.toml").write_text('[workspace]\nroot = ["src/"]\n')
    (repo / ".epicure" / "templates").mkdir(parents=True)
    (repo / ".epicure" / "templates" / "task.md").write_text("our task template")
    done, _ = epicure.init(repo)
    assert (repo / ".epicure.toml").read_text() == '[workspace]\nroot = ["src/"]\n'
    assert (repo / ".epicure" / "templates" / "task.md").read_text() == "our task template"
    assert "kept     .epicure.toml" in done


def test_no_remote_sets_up_the_files_and_reports_the_counter(repo):
    git(repo, "remote", "remove", "origin")
    done, problems = epicure.init(repo)
    assert (repo / ".epicure.toml").exists()
    assert len(problems) == 1 and "could not create epicure/ids" in problems[0]


def test_not_a_git_repo_is_refused(tmp_path):
    assert epicure.init(tmp_path) == ([], [f"{tmp_path.resolve()} is not a git repository"])


# --- The "Next" hint is for the first setup only ---


def test_first_setup_prints_the_next_hint(repo, capsys):
    assert epicure.main(["--root", str(repo), "init"]) == 0
    assert "Next: review .epicure.toml" in capsys.readouterr().out


def test_rerun_that_only_creates_the_counter_branch_prints_no_hint(repo, capsys):
    """Set up without a reachable remote, then run again to create epicure/ids."""
    assert epicure.main(["--root", str(repo), "init", "--remote", "missing"]) == 1
    capsys.readouterr()
    assert epicure.main(["--root", str(repo), "init"]) == 0
    out = capsys.readouterr().out
    assert "created  epicure/ids on origin" in out
    assert "Next:" not in out


def test_init_warns_when_a_file_epicure_needs_is_gitignored(repo):
    """git add -A skips an ignored file, and CI then cannot see it; init says so when it writes one."""
    (repo / ".gitignore").write_text("MANIFEST\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-q", "-m", "first ignore")
    done, problems = epicure.init(repo)
    assert problems == []
    warning = [line for line in done if line.startswith("warning")]
    assert len(warning) == 1
    assert ".epicure/MANIFEST is ignored by git" in warning[0] and "git add -f .epicure/MANIFEST" in warning[0]


def test_init_says_nothing_when_nothing_is_ignored(repo):
    done, _ = epicure.init(repo)
    assert not [line for line in done if line.startswith("warning")]
