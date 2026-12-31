"""epicure init --work-repo sets up a split project (ADR-0009)."""

import os
import subprocess
from pathlib import Path

import pytest

import epicure

ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@x"}


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    """init commits epicure/ids, so the tests need a git identity even where none is configured."""
    for name, value in ENV.items():
        if name.startswith("GIT_"):
            monkeypatch.setenv(name, value)


def run(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                          env=ENV).stdout.strip()


@pytest.fixture
def repos(tmp_path):
    """A work repo with a remote, and a code repo with one commit."""
    remote = tmp_path / "work-remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, env=ENV)
    work = tmp_path / "work"
    code = tmp_path / "code"
    for repo in (work, code):
        repo.mkdir()
        run(repo, "init", "-q")
    run(work, "remote", "add", "origin", str(remote))
    (code / "app.py").write_text("print(1)\n")
    run(code, "add", "-A")
    run(code, "commit", "-q", "--no-verify", "-m", "setup")
    return {"work": work, "code": code, "remote": remote}


def test_the_work_repo_gets_the_whole_setup_and_its_ids_branch(repos):
    done, problems = epicure.init_split(repos["code"], repos["work"])
    assert problems == []
    work = repos["work"]
    assert (work / ".epicure" / "epicure.py").exists()
    assert (work / ".epicure" / "MANIFEST").exists()
    assert (work / "work").is_dir() and (work / "docs" / "adr").is_dir()
    assert (work / ".epicure.toml").exists()
    assert "epicure/ids" in run(repos["remote"], "branch", "--list") or \
        "epicure/ids" in subprocess.run(["git", "-C", str(repos["remote"]), "show-ref"], capture_output=True,
                                        text=True).stdout


def test_the_code_repo_gets_the_url_and_a_hook_but_no_epicure_folder(repos):
    epicure.init_split(repos["code"], repos["work"])
    code = repos["code"]
    config = (code / ".epicure.toml").read_text(encoding="utf-8")
    assert f'remote = "{repos["remote"]}"' in config
    assert not (code / ".epicure").exists()  # the work repo holds epicure's copy (ADR-0009)
    hook = Path(run(code, "rev-parse", "--git-path", "hooks")) / "commit-msg"
    hook_text = (code / hook).read_text(encoding="utf-8")
    assert f"EPICURE_WORK:-{repos['work'].resolve()}}}" in hook_text


def test_a_commit_in_the_code_repo_goes_through_the_work_repo_hook(repos):
    epicure.init_split(repos["code"], repos["work"])
    work = repos["work"]
    (work / "work").mkdir(exist_ok=True)
    (work / "work" / "P-0001-plan.md").write_text(
        "---\nid: P-0001\ntype: plan\nstatus: approved\ntitle: A plan\n---\n")
    (work / "work" / "T-0001-task.md").write_text(
        "---\nid: T-0001\ntype: task\nstatus: open\ntitle: A task\nparent: P-0001\n---\n")
    run(work, "add", "-A")
    run(work, "commit", "-q", "--no-verify", "-m", "P-0001: the work items")
    code = repos["code"]
    (code / "app.py").write_text("print(2)\n")
    run(code, "add", "-A")
    run(code, "commit", "-q", "-m", "T-0001: change the app")
    message = run(code, "log", "-1", "--format=%B")
    assert f"Epicure-Work: {run(work, 'rev-parse', 'HEAD')}" in message


def test_init_twice_changes_nothing(repos):
    epicure.init_split(repos["code"], repos["work"])
    before = (repos["code"] / ".epicure.toml").read_text(encoding="utf-8")
    done, problems = epicure.init_split(repos["code"], repos["work"])
    assert problems == []
    assert (repos["code"] / ".epicure.toml").read_text(encoding="utf-8") == before
    assert "kept     commit-msg hook" in done


def test_a_work_repo_without_a_remote_is_a_problem(tmp_path):
    work = tmp_path / "work"
    code = tmp_path / "code"
    for repo in (work, code):
        repo.mkdir()
        run(repo, "init", "-q")
    done, problems = epicure.init_split(code, work)
    assert any("has no remote origin" in problem for problem in problems)


SPLIT_WORKFLOW = Path(epicure.__file__).resolve().parent.parent / "templates" / "github-workflow-split.yml"


def test_the_split_workflow_checks_out_the_work_repo_and_says_not_checked_for_forks(repos):
    epicure.init_split(repos["code"], repos["work"])
    installed = (repos["code"] / ".github" / "workflows" / "epicure.yml").read_text(encoding="utf-8")
    assert installed == SPLIT_WORKFLOW.read_text(encoding="utf-8")
    assert "repository: ${{ secrets.EPICURE_WORK_REPO }}" in installed
    assert "ssh-key: ${{ secrets.EPICURE_WORK_DEPLOY_KEY }}" in installed
    assert "NOT CHECKED" in installed
    assert "python3 work-repo/.epicure/epicure.py --root . check --range" in installed
    assert "EPICURE_WORK: ${{ github.workspace }}/work-repo" in installed


WORK_WORKFLOW = SPLIT_WORKFLOW.with_name("github-workflow-work.yml")


def test_the_work_repos_workflow_checks_out_the_code_repo(repos):
    """ADR-0015: a bug is closed in the work repo, and its test is in the code repo."""
    epicure.init_split(repos["code"], repos["work"])
    installed = (repos["work"] / ".github" / "workflows" / "epicure.yml").read_text(encoding="utf-8")
    assert installed == WORK_WORKFLOW.read_text(encoding="utf-8")
    assert "repository: ${{ vars.EPICURE_CODE_REPO }}" in installed
    assert "ssh-key: ${{ secrets.EPICURE_CODE_DEPLOY_KEY }}" in installed
    assert "EPICURE_CODE: ${{ github.workspace }}/code-repo" in installed and "path: code-repo" in installed
    assert installed.count("fetch-depth: 0") == 2  # a shallow code repo is refused


def test_the_work_workflow_is_valid_yaml():
    yaml = pytest.importorskip("yaml")  # not a dependency; only used here when it happens to be installed
    steps = yaml.safe_load(WORK_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["check"]["steps"]
    assert [step["with"].get("path") for step in steps if "checkout" in step.get("uses", "")] == [None, "code-repo"]


def test_upgrade_compares_a_work_repos_workflow_with_the_one_for_work_repos(repos, tmp_path):
    epicure.init_split(repos["code"], repos["work"])
    run(repos["work"], "add", "-A")
    run(repos["work"], "commit", "-q", "--no-verify", "-m", "setup")
    installed = repos["work"] / ".github" / "workflows" / "epicure.yml"
    done, problems = epicure.upgrade(repos["work"])
    assert problems == [] and not any("epicure.yml" in line for line in done)
    installed.write_text(installed.read_text(encoding="utf-8") + "# ours\n", encoding="utf-8")
    done, _ = epicure.upgrade(repos["work"])
    assert any("differs" in line and "github-workflow-work.yml" in line for line in done)


def test_the_split_workflow_is_valid_yaml():
    yaml = pytest.importorskip("yaml")  # not a dependency; only used here when it happens to be installed
    workflow = yaml.safe_load(SPLIT_WORKFLOW.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["check"]["steps"]
    assert any("NOT CHECKED" in step.get("run", "") for step in steps)


def test_a_commit_with_no_work_repo_on_this_machine_goes_through_as_not_checked(repos):
    """The hook is installed, but the work repo is not on this machine: the commit passes, saying so."""
    epicure.init_split(repos["code"], repos["work"])
    moved = repos["work"].rename(repos["work"].with_name("work-moved"))
    try:
        (repos["code"] / "app.py").write_text("print(3)\n")
        run(repos["code"], "add", "-A")
        result = subprocess.run(["git", "-C", str(repos["code"]), "commit", "-q", "-m", "T-0001: change"],
                                capture_output=True, text=True, env=ENV)
        assert result.returncode == 0, result.stderr
        assert "NOT CHECKED" in result.stderr
    finally:
        moved.rename(repos["work"])


def test_a_foreign_hook_in_the_code_repo_is_a_note_and_init_exits_0(repos, capsys):
    """init --work-repo leaves a hook that is not epicure's alone, and says what to add to it."""
    hooks = Path(run(repos["code"], "rev-parse", "--git-path", "hooks"))
    hook = repos["code"] / hooks / "commit-msg"
    hook.write_text("#!/bin/sh\necho ours\n")
    assert epicure.main(["--root", str(repos["code"]), "init", "--work-repo", str(repos["work"])]) == 0
    out = capsys.readouterr().out
    assert hook.read_text() == "#!/bin/sh\necho ours\n"
    assert "note     a commit-msg hook already exists" in out and "EPICURE_WORK" in out
