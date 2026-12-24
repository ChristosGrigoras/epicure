"""GOV-002, decisions are recorded; and `check --range`, which CI runs."""

import subprocess
from pathlib import Path

import pytest

import epicure

WATCH = epicure.DEFAULT_WATCH


# --- the rule, on its own ---


@pytest.mark.parametrize(
    ("path", "watched"),
    [
        ("pyproject.toml", True),
        ("services/api/package.json", True),
        ("requirements-dev.txt", True),
        ("src/App.csproj", True),
        ("package-lock.json", False),
        ("src/pyproject.py", False),
        ("README.md", False),
    ],
)
def test_watched_files_match_by_name_in_any_folder(path, watched):
    assert epicure.is_watched(path, WATCH) is watched


def test_patterns_with_a_slash_match_the_whole_path():
    assert epicure.is_watched("tools/deps.txt", ["tools/*.txt"])
    assert not epicure.is_watched("other/tools/deps.txt", ["tools/*.txt"])


def test_dependency_change_with_no_adr_is_refused_naming_gov002():
    refusals = epicure.check_decisions(["pyproject.toml", "src/a.py"], ["T-0001: add requests"], {}, WATCH)
    assert len(refusals) == 1
    assert refusals[0].startswith("GOV-002:") and "pyproject.toml" in refusals[0]


@pytest.mark.parametrize(
    ("changed", "messages"),
    [
        (["pyproject.toml", "docs/adr/ADR-0003-use-requests.md"], ["T-0001: add requests"]),
        (["pyproject.toml"], ["T-0001: bump requests within range\n\nCovered by ADR-0002."]),
        (["src/a.py"], ["T-0001: no dependency change"]),
    ],
)
def test_adr_in_the_range_or_cited_passes(changed, messages):
    accepted = {"ADR-0001": "accepted", "ADR-0002": "accepted", "ADR-0003": "accepted"}
    assert epicure.check_decisions(changed, messages, accepted, WATCH) == []


def test_citing_an_adr_that_does_not_exist_is_refused():
    assert epicure.check_decisions(["go.mod"], ["T-0001: per ADR-0009"], {"ADR-0001": "accepted"}, WATCH) != []


def test_a_file_in_docs_adr_that_is_not_an_adr_does_not_count():
    assert epicure.check_decisions(["go.mod", "docs/adr/README.md"], ["T-0001: x"], {}, WATCH) != []


@pytest.mark.parametrize("status", ["proposed", "rejected", "superseded", "unknown"])
def test_a_cited_adr_that_is_not_accepted_is_refused_and_named_with_its_status(status):
    refusals = epicure.check_decisions(["go.mod"], ["T-0001: per ADR-0001"], {"ADR-0001": status}, WATCH)
    assert len(refusals) == 1 and refusals[0].startswith("GOV-002: this range changes go.mod")
    assert f"ADR-0001 ({status})" in refusals[0] and "epicure approve" in refusals[0]


def test_a_changed_adr_counts_only_when_it_is_accepted_at_the_tip():
    changed = ["go.mod", "docs/adr/ADR-0004-x.md"]
    assert epicure.check_decisions(changed, ["T-0001: x"], {"ADR-0004": "accepted"}, WATCH) == []
    refused = epicure.check_decisions(changed, ["T-0001: x"], {"ADR-0004": "proposed"}, WATCH)
    assert refused and "ADR-0004 (proposed)" in refused[0]


def test_one_accepted_adr_is_enough_when_others_are_not():
    adrs = {"ADR-0001": "proposed", "ADR-0002": "accepted"}
    assert epicure.check_decisions(["go.mod"], ["T-0001: ADR-0001 and ADR-0002"], adrs, WATCH) == []


def test_an_adr_deleted_in_the_range_or_unreadable_does_not_count():
    refused = epicure.check_decisions(["go.mod", "docs/adr/ADR-0005-x.md"], ["T-0001: x"], {}, WATCH)
    assert refused and "ADR-0005 (missing or unreadable)" in refused[0]


# --- configuration ---


def test_config_defaults_without_a_file(tmp_path):
    config = epicure.load_config(tmp_path)
    assert config.watch == WATCH and config.root is None


def test_config_is_read(tmp_path):
    (tmp_path / ".epicure.toml").write_text(
        '[workspace]\nroot = ["src/", "README.md"]\n\n[decisions]\nwatch = ["deps.txt"]\n', encoding="utf-8"
    )
    config = epicure.load_config(tmp_path)
    assert config.root == ["src/", "README.md"] and config.watch == ["deps.txt"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[decisions]\nwach = []\n", "unknown key 'wach'"),
        ("[decision]\nwatch = []\n", "unknown section [decision]"),
        ('[decisions]\nwatch = "pyproject.toml"\n', "must be a list of strings"),
        ("[decisions\n", ".epicure.toml:"),
    ],
)
def test_bad_config_is_refused(tmp_path, text, message):
    (tmp_path / ".epicure.toml").write_text(text, encoding="utf-8")
    with pytest.raises(epicure.ConfigError, match=message.replace("[", r"\[")):
        epicure.load_config(tmp_path)


# --- check --range, in a real git repo ---

PLAN = "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: Plan\n---\n"
TASK = "---\nid: T-0001\ntype: task\nstatus: open\ntitle: Task\nparent: P-0001\n---\n"
CONFIG = '[workspace]\nroot = ["src/", "pyproject.toml", "deps.txt"]\n'
ADR = "---\nid: ADR-0001\nstatus: accepted\ntitle: Use a library\ndate: 2026-11-08\n---\n"
PROPOSED = ADR.replace("accepted", "proposed")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def commit(repo: Path, message: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    commit(tmp_path, "P-0001: plan", {"work/P-0001-plan.md": PLAN, "work/T-0001-task.md": TASK, ".epicure.toml": CONFIG})
    git(tmp_path, "checkout", "-q", "-b", "pr")
    return tmp_path


def check_range(repo: Path, capsys) -> tuple[int, str]:
    code = epicure.main(["--root", str(repo), "check", "--range", "main..pr"])
    return code, capsys.readouterr().err


def test_range_with_dependency_change_and_no_adr_is_refused(repo, capsys):
    commit(repo, "T-0001: add a dependency", {"pyproject.toml": "[project]\ndependencies = ['x']\n"})
    commit(repo, "T-0001: use it", {"src/a.py": "import x\n"})
    code, err = check_range(repo, capsys)
    assert code == 1 and "GOV-002: this range changes pyproject.toml" in err


def test_range_with_an_adr_passes(repo, capsys):
    commit(repo, "T-0001: decide", {"docs/adr/ADR-0001-library.md": ADR})
    commit(repo, "T-0001: add a dependency", {"pyproject.toml": "[project]\ndependencies = ['x']\n"})
    assert check_range(repo, capsys) == (0, "")


def test_a_range_that_adds_only_a_proposed_adr_is_refused_and_names_it(repo, capsys):
    commit(repo, "T-0001: decide", {"docs/adr/ADR-0001-library.md": PROPOSED})
    commit(repo, "T-0001: add a dependency", {"pyproject.toml": "[project]\ndependencies = ['x']\n"})
    code, err = check_range(repo, capsys)
    assert code == 1 and "GOV-002:" in err and "ADR-0001 (proposed)" in err


def test_an_adr_proposed_and_accepted_in_the_same_range_passes(repo, capsys):
    commit(repo, "T-0001: decide", {"docs/adr/ADR-0001-library.md": PROPOSED})
    commit(repo, "T-0001: add a dependency", {"pyproject.toml": "[project]\ndependencies = ['x']\n"})
    commit(repo, "T-0001: accept the decision", {"docs/adr/ADR-0001-library.md": ADR})
    assert check_range(repo, capsys) == (0, "")


def test_adr_from_before_the_range_counts_only_when_cited(repo, capsys):
    git(repo, "checkout", "-q", "main")
    commit(repo, "P-0001: decide", {"docs/adr/ADR-0001-library.md": ADR})
    git(repo, "checkout", "-q", "pr")
    git(repo, "merge", "-q", "--no-edit", "main")  # the merge itself is not checked
    commit(repo, "T-0001: add a dependency", {"pyproject.toml": "x\n"})
    assert check_range(repo, capsys)[0] == 1
    commit(repo, "T-0001: note the decision\n\nPer ADR-0001.", {"src/a.py": "x\n"})
    assert check_range(repo, capsys) == (0, "")


def test_range_checks_every_commit_against_gov001_and_gov004(repo, capsys):
    commit(repo, "T-0001: fine", {"src/a.py": "a\n"})
    commit(repo, "no id here", {"src/b.py": "b\n"})
    sha = git(repo, "rev-parse", "--short=7", "HEAD").strip()
    code, err = check_range(repo, capsys)
    assert code == 1
    assert f"epicure: {sha} GOV-001: the commit message must start" in err
    assert err.count("GOV-001") == 1


def test_config_watch_list_is_used(repo, capsys):
    commit(repo, "T-0001: configure", {".epicure.toml": CONFIG + '[decisions]\nwatch = ["deps.txt"]\n'})
    commit(repo, "T-0001: add a dependency", {"deps.txt": "x\n"})
    code, err = check_range(repo, capsys)
    assert code == 1 and "GOV-002: this range changes deps.txt" in err and "GOV-003" not in err


def test_bad_range_and_bad_config_are_refused(repo, capsys):
    assert epicure.main(["--root", str(repo), "check", "--range", "main...pr"]) == 1
    assert "takes BASE..TIP" in capsys.readouterr().err
    commit(repo, "T-0001: break the config", {".epicure.toml": "[nope]\n"})
    assert check_range(repo, capsys) == (1, "epicure: .epicure.toml: unknown section [nope]\n")


def test_a_broken_config_in_the_working_tree_does_not_change_a_range_check(repo, capsys):
    """Only the config at the range's tip counts."""
    commit(repo, "T-0001: change the app", {"src/a.py": "x\n"})
    before = check_range(repo, capsys)
    (repo / ".epicure.toml").write_text("[nope]\n", encoding="utf-8")
    assert check_range(repo, capsys) == before


@pytest.mark.parametrize("bad", ["HEAD", "main...pr"])
def test_a_malformed_range_is_refused_with_its_syntax_in_a_repo_with_no_commits(tmp_path, capsys, bad):
    """The config at the range's tip was read before the range was refused, so git's error won."""
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    (tmp_path / "work").mkdir()
    assert epicure.main(["--root", str(tmp_path), "check", "--range", bad]) == 1
    assert capsys.readouterr().err == f"epicure: --range takes BASE..TIP, got {bad!r}\n"


def test_commit_msg_and_range_cannot_be_combined(repo):
    with pytest.raises(SystemExit):
        epicure.main(["--root", str(repo), "check", "--range", "main..pr", "--commit-msg", "x"])
