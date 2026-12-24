"""epicure doctor checks the setup of an unsplit checkout and changes nothing."""

import subprocess
from pathlib import Path

import pytest

import epicure
from _epicure.doctor import MISSING, OK, SKIPPED, WARN, exit_code, run_checks
from test_init import git, repo, snapshot  # noqa: F401  (the repo fixture)

RUNNING = epicure.VERSION


@pytest.fixture
def healthy(repo):
    """A project that init has set up and committed, with approvers listed."""
    epicure.init(repo)
    (repo / ".epicure" / "approvers").write_text("someone ssh-ed25519 AAAA\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "T-0001: set up")
    return repo


def one(checks, text):
    (found,) = [c for c in checks if text in c.label]
    return found


def test_a_healthy_checkout_has_nothing_missing_or_warned(healthy):
    checks = run_checks(healthy, RUNNING)
    assert [c.label for c in checks if c.level != OK] == []
    assert exit_code(checks) == 0


def test_no_hook_is_missing_and_names_init(repo):
    epicure.init(repo)
    (repo / ".git" / "hooks" / "commit-msg").unlink()
    check = one(run_checks(repo, RUNNING, offline=True), "commit-msg hook")
    assert (check.level, check.fix) == (MISSING, "python3 .epicure/epicure.py init")


def test_a_foreign_hook_that_calls_epicure_is_ok_and_one_that_does_not_is_a_warning(healthy):
    hook = healthy / ".git" / "hooks" / "commit-msg"
    hook.write_text('#!/bin/sh\npython3 .epicure/epicure.py check --commit-msg "$1" || exit 1\n')
    assert one(run_checks(healthy, RUNNING), "commit-msg hook").level == OK
    hook.write_text("#!/bin/sh\nexit 0\n")
    check = one(run_checks(healthy, RUNNING), "commit-msg hook")
    assert check.level == WARN and "check --commit-msg" in check.fix


def test_a_broken_config_is_missing_and_a_typo_is_named(healthy):
    (healthy / ".epicure.toml").write_text("[workspce]\nroot = []\n")
    check = one(run_checks(healthy, RUNNING), ".epicure.toml loads")
    assert check.level == MISSING and "workspce" in check.label


def test_a_file_ci_needs_that_git_ignores_is_missing_with_the_add_command(healthy):
    git(healthy, "rm", "-q", "--cached", ".epicure/MANIFEST")
    (healthy / ".gitignore").write_text(".epicure/MANIFEST\n")
    check = one(run_checks(healthy, RUNNING), ".epicure/MANIFEST")
    assert (check.level, check.fix) == (MISSING, "git add -f .epicure/MANIFEST")


def test_a_file_not_committed_yet_is_a_warning(healthy):
    git(healthy, "rm", "-q", "--cached", ".github/workflows/epicure.yml")
    check = one(run_checks(healthy, RUNNING), "epicure.yml")
    assert (check.level, check.fix) == (WARN, "git add .github/workflows/epicure.yml")


def test_a_missing_workflow_is_missing(healthy):
    (healthy / ".github" / "workflows" / "epicure.yml").unlink()
    check = one(run_checks(healthy, RUNNING), "epicure.yml")
    assert check.level == MISSING and "init" in check.fix


def test_no_ids_branch_is_missing_and_offline_skips_it_and_says_so(healthy):
    git(healthy, "push", "-q", "origin", "--delete", "epicure/ids")
    assert one(run_checks(healthy, RUNNING), "epicure/ids").level == MISSING
    skipped = one(run_checks(healthy, RUNNING, offline=True), "epicure/ids")
    assert skipped.level == SKIPPED and "--offline" in skipped.label


def test_an_unreachable_remote_is_a_warning_not_a_failure(healthy):
    git(healthy, "remote", "set-url", "origin", str(healthy / "nowhere.git"))
    checks = run_checks(healthy, RUNNING)
    assert one(checks, "epicure/ids").level == WARN
    assert exit_code(checks) == 0


def test_no_approvers_file_is_a_warning(healthy):
    (healthy / ".epicure" / "approvers").unlink()
    check = one(run_checks(healthy, RUNNING), "approvals are verified")
    assert check.level == WARN and ".epicure/approvers" in check.label


def test_an_older_vendored_copy_is_a_warning_naming_upgrade(healthy):
    check = one(run_checks(healthy, "9.9.9"), "vendored copy")
    assert check.level == WARN and "upgrade" in check.fix


def test_the_command_exits_1_when_something_is_missing_and_prints_each_fix(healthy, capsys):
    (healthy / ".git" / "hooks" / "commit-msg").unlink()
    assert epicure.main(["--root", str(healthy), "doctor", "--offline"]) == 1
    out = capsys.readouterr().out
    assert "missing  the commit-msg hook runs epicure" in out and "fix: python3 .epicure/epicure.py init" in out


def test_doctor_changes_nothing(healthy):
    (healthy / ".git" / "hooks" / "commit-msg").unlink()
    before = snapshot(healthy)
    epicure.main(["--root", str(healthy), "doctor"])
    assert snapshot(healthy) == before and git(healthy, "status", "--porcelain").stdout == ""
