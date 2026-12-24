"""The CI workflow runs epicure check on a pull request's range and fails naming the rule."""

import os
import subprocess
from pathlib import Path

import pytest

import epicure

WORKFLOW = Path(epicure.__file__).resolve().parent.parent / "templates" / "github-workflow.yml"


def run_script() -> str:
    """The shell script of the workflow's `epicure check` step, as GitHub Actions would run it."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == "run: |") + 1
    indent = len(lines[start]) - len(lines[start].lstrip())
    script = []
    for line in lines[start:]:
        if line.strip() and len(line) - len(line.lstrip()) < indent:
            break
        script.append(line[indent:])
    return "\n".join(script) + "\n"


def test_workflow_shape():
    yaml = pytest.importorskip("yaml")  # not a dependency; only used here when it happens to be installed
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert list(workflow[True]) == ["pull_request"]  # YAML 1.1 reads the key `on` as True
    assert workflow["permissions"] == {"contents": "read"}
    steps = workflow["jobs"]["check"]["steps"]
    assert steps[0]["with"]["fetch-depth"] == 0
    assert "check --range" in steps[-1]["run"]


# --- the step's script, run against a real pull request range ---


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def commit(repo: Path, message: str, files: dict[str, str]) -> str:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
        git(repo, "add", name)
    git(repo, "commit", "-q", "--no-verify", "-m", message)  # as if the local hook were skipped: CI must catch it
    return git(repo, "rev-parse", "HEAD").strip()


@pytest.fixture
def repo(tmp_path):
    """A project set up with epicure init, with an approved plan on main."""
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    project = tmp_path / "project"
    subprocess.run(["git", "clone", "-q", str(bare), str(project)], check=True, capture_output=True)
    git(project, "config", "user.email", "test@example.com")
    git(project, "config", "user.name", "Test")
    commit(project, "first", {"src/app.py": "x\n"})
    epicure.init(project)
    plan = epicure.new_item(project, "plan", "Build it")
    plan.write_text(plan.read_text().replace("status: draft", "status: approved"))
    epicure.new_item(project, "task", "A task", "P-0001")
    epicure.new_item(project, "spike", "Try something")
    git(project, "add", ".")
    git(project, "commit", "-q", "--no-verify", "-m", "P-0001: adopt epicure")
    git(project, "checkout", "-q", "-b", "pr")
    return project


def pull_request(repo: Path, base_ref: str = "main") -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "GITHUB_ACTIONS": "true",
        "BASE_SHA": git(repo, "rev-parse", "main").strip(),
        "HEAD_SHA": git(repo, "rev-parse", "pr").strip(),
        "BASE_REF": base_ref,
        "MAIN_BRANCH": "main",
    }
    return subprocess.run(["bash", "-e", "-c", run_script()], cwd=repo, env=env, capture_output=True, text=True)


def test_a_good_pull_request_passes(repo):
    commit(repo, "T-0001: build", {"src/app.py": "y\n"})
    result = pull_request(repo)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("message", "files", "rule"),
    [
        ("no id", {"src/app.py": "y\n"}, "GOV-001"),
        ("T-0001: add a dependency", {"package.json": "{}\n"}, "GOV-002"),
        ("T-0001: stray file", {"notes.txt": "x\n"}, "GOV-003"),
        ("S-0001: spike code", {"src/prototype.py": "x\n"}, "GOV-004"),
    ],
)
def test_a_bad_pull_request_fails_naming_the_rule(repo, message, files, rule):
    commit(repo, message, files)
    result = pull_request(repo)
    assert result.returncode == 1
    assert f"{rule}:" in result.stderr
    assert "::error title=epicure::" in result.stdout and rule in result.stdout


def test_spike_code_may_go_to_other_branches(repo):
    commit(repo, "S-0001: spike code", {"src/prototype.py": "x\n"})
    assert pull_request(repo, base_ref="spike-base").returncode == 0


def test_spike_answer_alone_may_go_to_main(repo):
    spike = next((repo / "work").glob("S-0001-*.md"))
    commit(repo, "S-0001: the answer", {spike.relative_to(repo).as_posix(): spike.read_text() + "\nIt works.\n"})
    result = pull_request(repo)
    assert result.returncode == 0, result.stderr
