"""Every refusal `check` gives starts with the rule or decision that refuses it (ADR-0012).

The check itself is the autouse fixture in conftest.py, which watches every refusal the whole suite provokes. These
tests show that it can fail."""

import pytest

import epicure
from conftest import explained
from test_init import git, repo  # noqa: F401  (the repo fixture)


@pytest.mark.parametrize("text", [
    "GOV-001: T-0001 is a task with status done; it can be cited only while open.",
    "abc1234 GOV-004: T-0002 has no parent plan.",
    "work repo abc1234 ADR-0006: this commit approves or accepts something.",
    "ADR-0007: this commit changes the approvers.",
    "work/T-0001-x.md: line 3: key 'status' appears twice",
    "work/: no work/ folder",
    "T-0001 is in more than one file: work/a.md, work/b.md",
    ".epicure.toml: unknown section [workspce]",
])
def test_these_are_explained(text):
    assert explained(text)


@pytest.mark.parametrize("text", [
    "something is wrong",
    "T-0001 is not open",
    "abc1234 something is wrong",
    "GOV-005: no such rule",
    "gov-001: lower case",
])
def test_these_are_not(text):
    assert not explained(text)


def test_the_fixture_fails_a_refusal_with_no_rule_id(repo, monkeypatch):
    import _epicure.cli as cli

    monkeypatch.setattr(cli, "check_range", lambda *args, **kwargs: ["something is wrong"])
    with pytest.raises(AssertionError, match="does not start with a rule or decision ID"):
        epicure.main(["--root", str(repo), "check", "--range", "HEAD..HEAD"])


def test_a_real_refusal_passes_the_fixture(repo):
    (repo / "work").mkdir()
    message = repo / "msg.txt"
    message.write_text("no id here\n")
    assert epicure.main(["--root", str(repo), "check", "--commit-msg", str(message)]) == 1
