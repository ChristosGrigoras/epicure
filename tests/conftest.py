import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kit"))


# ADR-0012: every refusal `check` gives starts with the rule or decision that refuses it, so a script or a person
# can tell which rule it was while the wording changes. A range check puts a short commit hash first, and a split
# one may name the work repo's commit.
RULE_ID = re.compile(r"^(?:[0-9a-f]{7} |work repo [0-9a-f]{7} )?(?:GOV-00[1-4]|ADR-000[67]|ADR-0014): ")
# What `check` says that is not a rule refusing a change, each with why it is allowed.
EXEMPT = (
    (re.compile(r"^\S+: line \d+: "), "an item file that cannot be read: it starts with its file and line"),
    (re.compile(r"^\S+/?: no work/ folder"), "there is no work/ folder to read: it names the folder"),
    (re.compile(r"^[A-Z]+-\d{4} is in more than one file: "), "a duplicate ID names the ID"),
    (re.compile(r"^\.epicure\.toml: "), "the config file cannot be read: it names the file"),
    (re.compile(r"^--range takes BASE\.\.TIP"), "a usage error, not a rule"),
)


def explained(refusal: str) -> bool:
    return bool(RULE_ID.match(refusal)) or any(pattern.match(refusal) for pattern, _ in EXEMPT)


@pytest.fixture(autouse=True)
def refusals_start_with_their_rule(monkeypatch):
    import _epicure.cli as cli

    inside_check = []
    real_check, real_report = cli.cmd_check, cli.report

    def check(args):
        inside_check.append(True)
        try:
            return real_check(args)
        finally:
            inside_check.pop()

    def report(refusals):
        if inside_check:
            unexplained = [r.splitlines()[0] for r in refusals if not explained(r)]
            assert not unexplained, ("a refusal from check does not start with a rule or decision ID (ADR-0012): "
                                     f"{unexplained}. Start it with its rule ID, or, if it is not a rule "
                                     "refusing a change, add it to EXEMPT in tests/conftest.py with the reason.")
        return real_report(refusals)

    monkeypatch.setattr(cli, "cmd_check", check)
    monkeypatch.setattr(cli, "report", report)
