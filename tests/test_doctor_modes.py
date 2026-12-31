"""epicure doctor names the approval mode and the approvers that are not people (ADR-0014)."""

import pytest

from _epicure.doctor import MISSING, OK, WARN, run_checks
from test_doctor import RUNNING, healthy  # noqa: F401
from test_init import repo  # noqa: F401

ALICE, AGENT = "alice ssh-ed25519 AAAA1\n", "agent ssh-ed25519 AAAA2\n"


def look(project, mode=None, **lists):
    """The checks about the mode, with the mode and the lists given."""
    config = project / ".epicure.toml"
    if mode:
        config.write_text(config.read_text() + f'\n[approvals]\nmode = "{mode}"\n')
    for name, text in lists.items():
        (project / ".epicure" / name).write_text(text)
    return [c for c in run_checks(project, RUNNING, offline=True)
            if "approval mode" in c.label or "[approvals] mode" in c.label]


def test_without_a_mode_nothing_is_said(healthy):  # noqa: F811
    assert look(healthy) == []


def test_people_without_a_mode_is_a_warning(healthy):  # noqa: F811
    (check,) = look(healthy, people=ALICE)
    assert check.level == WARN and "sets no [approvals] mode" in check.label


def test_personal_names_the_approvers_that_cannot_approve(healthy):  # noqa: F811
    (check,) = look(healthy, "personal", owners=ALICE, approvers=ALICE + AGENT, people=ALICE)
    assert check.level == WARN and check.label.startswith("the approval mode is personal;")
    assert check.label.endswith("cannot approve: agent")


def test_personal_with_only_people_is_ok(healthy):  # noqa: F811
    (check,) = look(healthy, "epictetus", owners=ALICE, approvers=ALICE, people=ALICE)
    assert check.level == OK and "personal (written epictetus)" in check.label


def test_delegated_names_the_agents(healthy):  # noqa: F811
    (check,) = look(healthy, "delegated", owners=ALICE, approvers=ALICE + AGENT, people=ALICE)
    assert check.level == OK and check.label.endswith("may approve: agent")


@pytest.mark.parametrize("lists, why", [
    ({"owners": ALICE}, "it lists none"),
    ({"owners": ALICE + AGENT, "people": ALICE}, "a key of agent is not"),
    ({"owners": "", "approvers": ALICE, "people": ALICE}, "nobody could change them again"),
])
def test_lists_that_do_not_fit_the_mode_are_missing(healthy, lists, why):  # noqa: F811
    (check,) = look(healthy, "personal", **lists)
    assert check.level == MISSING and why in check.label
