"""epicure doctor checks a split project, whose work repo is found through EPICURE_WORK (ADR-0009)."""

import shutil
import subprocess

import pytest

import epicure
from _epicure.doctor import MISSING, OK, WARN, WORKFLOW, exit_code, run_checks, same_remote
from _epicure.init import HOOK
from test_init_split import identity, repos, run  # noqa: F401  (fixtures)

RUNNING = epicure.VERSION


@pytest.fixture
def split(repos, monkeypatch):
    """A split project that init set up, with EPICURE_WORK pointing at its work repo and the files committed."""
    epicure.init_split(repos["code"], repos["work"])
    for repo in (repos["code"], repos["work"]):
        run(repo, "add", "-A")
        run(repo, "commit", "-q", "--no-verify", "-m", "T-0001: set up")
    monkeypatch.setenv("EPICURE_WORK", str(repos["work"]))
    return repos


def one(checks, text):
    (found,) = [c for c in checks if text in c.label]
    return found


def test_a_set_up_split_project_has_nothing_missing(split):
    checks = run_checks(split["code"], RUNNING, offline=True)
    assert [c.label for c in checks if c.level == MISSING] == []
    assert one(checks, "EPICURE_WORK points").level == OK
    assert exit_code(checks) == 0


def test_the_code_repo_is_not_asked_for_an_epicure_copy_but_the_work_repo_is(split):
    labels = [c.label for c in run_checks(split["code"], RUNNING, offline=True)]
    assert not any(label.startswith(".epicure/epicure.py") for label in labels)
    assert any(label.startswith("work repo: .epicure/epicure.py") for label in labels)


def test_epicure_work_unset_is_missing_and_says_how_to_set_it(split, monkeypatch):
    monkeypatch.delenv("EPICURE_WORK")
    checks = run_checks(split["code"], RUNNING, offline=True)
    check = one(checks, "EPICURE_WORK points")
    assert check.level == MISSING and "export EPICURE_WORK=" in check.fix
    assert exit_code(checks) == 1


def test_epicure_work_pointing_nowhere_is_missing(split, monkeypatch, tmp_path):
    monkeypatch.setenv("EPICURE_WORK", str(tmp_path / "nowhere"))
    check = one(run_checks(split["code"], RUNNING, offline=True), "EPICURE_WORK points")
    assert check.level == MISSING and "not a git checkout" in check.label


def test_a_work_checkout_with_another_origin_is_a_warning_naming_both_urls(split):
    run(split["work"], "remote", "set-url", "origin", "git@example.com:other/work.git")
    check = one(run_checks(split["code"], RUNNING, offline=True), "EPICURE_WORK points")
    assert check.level == WARN
    assert "other/work.git" in check.label and str(split["remote"]) in check.label


def test_a_trailing_dot_git_in_the_origin_is_the_same_remote(split):
    run(split["work"], "remote", "set-url", "origin", str(split["remote"]) + "/")
    assert one(run_checks(split["code"], RUNNING, offline=True), "EPICURE_WORK points").level == OK


def test_the_ids_branch_is_looked_for_on_the_work_repos_remote(split):
    assert one(run_checks(split["code"], RUNNING), "epicure/ids").level == OK
    run(split["remote"], "update-ref", "-d", "refs/heads/epicure/ids")
    assert one(run_checks(split["code"], RUNNING), "epicure/ids").level == MISSING


# --- A split project's fixes are the split ones, and say which repo they are for ---


def test_a_missing_hook_and_workflow_name_the_split_init_and_it_fixes_them(split):
    code, work = split["code"], split["work"]
    (code / ".git" / "hooks" / "commit-msg").unlink()
    (code / WORKFLOW).unlink()
    checks = run_checks(code, RUNNING, offline=True)
    hook, workflow = one(checks, "commit-msg hook"), one(checks, WORKFLOW)
    assert hook.level == workflow.level == MISSING
    assert hook.fix == workflow.fix == f"python3 {work}/.epicure/epicure.py init --work-repo {work}"
    subprocess.run(hook.fix, shell=True, cwd=code, check=True, capture_output=True)
    after = run_checks(code, RUNNING, offline=True)
    assert [c.label for c in after if c.level == MISSING] == []
    assert not (code / ".epicure").exists() and not (code / "AGENTS.md").exists()


def test_without_a_work_checkout_the_split_init_leaves_the_path_to_fill_in(split, monkeypatch):
    monkeypatch.delenv("EPICURE_WORK")
    (split["code"] / ".git" / "hooks" / "commit-msg").unlink()
    check = one(run_checks(split["code"], RUNNING, offline=True), "commit-msg hook")
    assert check.fix == "python3 <work repo>/.epicure/epicure.py init --work-repo <work repo>"


def test_a_foreign_hook_in_a_split_project_is_not_told_the_unsplit_line(split):
    (split["code"] / ".git" / "hooks" / "commit-msg").write_text("#!/bin/sh\nexit 0\n")
    check = one(run_checks(split["code"], RUNNING, offline=True), "commit-msg hook")
    assert check.level == WARN
    assert "init --work-repo" in check.fix and "python3 .epicure/epicure.py" not in check.fix


def test_fixes_for_the_work_repo_say_they_run_there(split):
    code, work = split["code"], split["work"]
    run(split["remote"], "update-ref", "-d", "refs/heads/epicure/ids")
    ids = one(run_checks(code, RUNNING), "epicure/ids")
    assert ids.fix == f"python3 {work}/.epicure/epicure.py --root {work} init"
    subprocess.run(ids.fix, shell=True, cwd=code, check=True, capture_output=True)
    assert one(run_checks(code, RUNNING), "epicure/ids").level == OK

    assert f"--root {work} upgrade" in one(run_checks(code, "9.9.9", offline=True), "vendored copy").fix
    run(work, "rm", "-q", "--cached", ".epicure/MANIFEST")
    assert one(run_checks(code, RUNNING, offline=True), "work repo: .epicure/MANIFEST").fix == (
        f"git -C {work} add .epicure/MANIFEST")
    (work / ".epicure" / "MANIFEST").unlink()  # the work repo's own copy now refuses to run
    assert one(run_checks(code, RUNNING, offline=True), "work repo: .epicure/MANIFEST").fix == (
        f"python3 <epicure>/kit/epicure.py --root {work} init")


# --- One repository reached over HTTPS or SSH is the same remote ---

SSH = "git@github.com:org/work.git"


@pytest.mark.parametrize("other", [
    "https://github.com/org/work.git", "https://github.com/org/work", "https://user@github.com/org/work/",
    "ssh://git@github.com/org/work.git", "ssh://git@github.com:22/org/work.git", "github.com:org/work",
    "https://GitHub.com/org/work.git",
])
def test_the_same_repository_over_another_protocol_is_the_same_remote(other):
    assert same_remote(SSH, other) and same_remote(other, SSH)


@pytest.mark.parametrize("other", [
    "https://gitlab.com/org/work.git", "https://github.com/other/work.git", "https://github.com/org/works.git",
    "/srv/git/org/work.git", "org/work",
])
def test_another_host_owner_or_name_is_another_remote(other):
    assert not same_remote(SSH, other) and not same_remote(other, SSH)


def test_local_paths_are_compared_as_they_are():
    assert same_remote("/srv/work.git", "/srv/work/") and not same_remote("/srv/work", "/srv/other")


# --- The unsplit hook checks nothing in a split project ---


def write_hook(code, text):
    path = code / ".git" / "hooks" / "commit-msg"
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


def test_the_unsplit_hook_in_a_split_project_is_missing_and_the_fix_replaces_it(split):
    code = split["code"]
    write_hook(code, HOOK)
    run(code, "commit", "-q", "--allow-empty", "-m", "T-9999: no such item")  # the hook lets it through
    check = one(run_checks(code, RUNNING, offline=True), "commit-msg hook")
    assert check.level == MISSING and "unsplit" in check.label
    subprocess.run(check.fix, shell=True, cwd=code, check=True, capture_output=True)
    assert one(run_checks(code, RUNNING, offline=True), "commit-msg hook").level == OK
    with pytest.raises(subprocess.CalledProcessError):
        run(code, "commit", "-q", "--allow-empty", "-m", "T-9999: no such item")


def test_a_projects_own_hook_with_the_unsplit_line_is_missing_in_a_split_project(split):
    write_hook(split["code"], '#!/bin/sh\npython3 .epicure/epicure.py check --commit-msg "$1" || exit 1\n')
    check = one(run_checks(split["code"], RUNNING, offline=True), "commit-msg hook")
    assert check.level == MISSING and "remove that line" in check.fix and "init --work-repo" in check.fix


def test_a_projects_own_hook_that_runs_the_work_repos_copy_is_ok(split):
    write_hook(split["code"], '#!/bin/sh\npython3 ../work/.epicure/epicure.py check --commit-msg "$1" || exit 1\n')
    assert one(run_checks(split["code"], RUNNING, offline=True), "commit-msg hook").level == OK


def test_the_unsplit_hook_is_ok_where_the_code_repo_still_has_its_own_copy(split):
    """A project that became split and kept `.epicure/`: the hook runs that copy, which reads EPICURE_WORK."""
    code = split["code"]
    shutil.copytree(split["work"] / ".epicure", code / ".epicure")
    write_hook(code, HOOK)
    assert one(run_checks(code, RUNNING, offline=True), "commit-msg hook").level == OK
    commit = subprocess.run(["git", "-C", str(code), "commit", "--allow-empty", "-m", "T-9999: no such item"],
                            capture_output=True, text=True)  # not run(): its environment lacks EPICURE_WORK
    assert commit.returncode == 1 and "GOV-001: T-9999" in commit.stderr
