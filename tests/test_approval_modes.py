"""A project says who may sign approvals: `[approvals] mode`, and people's keys in .epicure/people (ADR-0014)."""

import subprocess

import pytest

import epicure
from test_approvals import (APPROVAL, approve_plan, check, commit, delegated, front_matter, git, keys,  # noqa: F401
                            pytestmark, repo)

REFUSED = "approves or accepts P-0001"
LISTS = "this commit changes"


def set_mode(project, mode):
    """Write `[approvals] mode`, or take the section out when `mode` is None."""
    config = project / ".epicure.toml"
    text = config.read_text().split("[approvals]")[0].rstrip("\n") + "\n"
    config.write_text(text + (f'[approvals]\nmode = "{mode}"\n' if mode is not None else ""))


def set_list(project, name, *lines):
    (project / ".epicure" / name).write_text("".join(lines))


def propose(project):
    (project / "work" / "P-0001-plan.md").write_text(front_matter("P-0001", "plan", "proposed"))
    commit(project, "P-0001: ask again")


@pytest.fixture
def personal(delegated, keys):  # noqa: F811
    """Alice owns, the agent is an approver, and only Alice is listed as a person."""
    project, line = delegated
    set_mode(project, "personal")
    set_list(project, "people", line["alice"])
    commit(project, "P-0001: only people approve", keys["alice"])
    assert check(project) == []
    return project, line


@pytest.fixture
def unowned(repo, keys, tmp_path):  # noqa: F811
    """As `personal`, but without .epicure/owners: the approvers control the lists."""
    from test_approvals import key
    keys["agent"] = key(tmp_path, "agent")
    line = {name: f"{name}@example.com {keys[name].with_suffix('.pub').read_text()}" for name in keys}
    set_list(repo, "approvers", line["alice"], line["agent"])
    set_list(repo, "people", line["alice"])
    set_mode(repo, "personal")
    commit(repo, "P-0001: only people approve", keys["alice"])
    assert check(repo) == []
    return repo, line


# Who may approve.

def test_personal_refuses_a_listed_approver_that_is_not_in_people(personal, keys):  # noqa: F811
    project, _ = personal
    approve_plan(project, keys["agent"])
    refusals = check(project)
    assert len(refusals) == 1 and "ADR-0014" in refusals[0] and REFUSED in refusals[0]
    assert "not in .epicure/people" in refusals[0]


def test_personal_accepts_a_person(personal, keys):  # noqa: F811
    project, _ = personal
    approve_plan(project, keys["alice"])
    assert check(project) == []


@pytest.mark.parametrize("who", [None, "mallory"])
def test_personal_refuses_no_signature_and_an_unlisted_key(personal, keys, who):  # noqa: F811
    project, _ = personal
    approve_plan(project, keys[who] if who else None)
    refusals = check(project)
    assert len(refusals) == 1 and "ADR-0006" in refusals[0] and REFUSED in refusals[0]


def test_being_in_people_gives_no_power(personal, keys):  # noqa: F811
    project, line = personal
    set_list(project, "people", line["alice"], line["mallory"])
    commit(project, "P-0001: mallory is a person", keys["alice"])
    assert check(project) == []
    approve_plan(project, keys["mallory"])
    assert any("ADR-0006" in refusal and REFUSED in refusal for refusal in check(project))


def test_keys_are_compared_not_names(personal, keys):  # noqa: F811
    project, line = personal
    set_list(project, "approvers", line["agent"].replace("agent@example.com", "alice@example.com"))
    commit(project, "P-0001: name the agent alice", keys["alice"])
    assert check(project) == []
    approve_plan(project, keys["agent"])
    assert any("ADR-0014" in refusal for refusal in check(project))


@pytest.mark.parametrize("mode", ["delegated", "epicurus"])
def test_delegated_accepts_a_listed_agent(personal, keys, mode):  # noqa: F811
    project, _ = personal
    set_mode(project, mode)
    commit(project, "P-0001: delegate", keys["alice"])
    approve_plan(project, keys["agent"])
    assert check(project, "HEAD~2") == []


def test_epictetus_is_personal(personal, keys):  # noqa: F811
    project, _ = personal
    set_mode(project, "epictetus")
    commit(project, "P-0001: use the philosopher's name", keys["alice"])
    assert check(project) == []
    approve_plan(project, keys["agent"])
    assert any("ADR-0014" in refusal for refusal in check(project))


def test_without_the_setting_people_changes_nothing(delegated, keys):  # noqa: F811
    project, line = delegated
    set_list(project, "people", line["alice"])
    commit(project, "P-0001: list the people", keys["alice"])
    approve_plan(project, keys["agent"])
    assert check(project, "HEAD~2") == []


# Who may change the mode and the list of people.

@pytest.mark.parametrize("signed_by", [None, "agent"])
@pytest.mark.parametrize("edit", [
    lambda project, line: set_mode(project, "delegated"),
    lambda project, line: set_mode(project, "epictetus"),
    lambda project, line: set_mode(project, None),
    lambda project, line: (project / ".epicure.toml").unlink(),
    lambda project, line: set_list(project, "people", line["alice"], line["agent"]),
    lambda project, line: (project / ".epicure" / "people").unlink(),
], ids=["delegate", "rename", "drop the mode", "drop the config", "add to people", "drop people"])
@pytest.mark.parametrize("fixture", ["personal", "unowned"])
def test_only_a_person_in_control_changes_the_mode_or_people(request, keys, fixture, edit, signed_by):  # noqa: F811
    project, line = request.getfixturevalue(fixture)
    edit(project, line)
    commit(project, "P-0001: change who approves", keys[signed_by] if signed_by else None)
    assert any("ADR-0014" in refusal and LISTS in refusal for refusal in check(project))


def test_an_agent_may_not_add_the_mode(delegated, keys):  # noqa: F811
    project, line = delegated
    set_mode(project, "delegated")
    set_list(project, "people", line["alice"])
    commit(project, "P-0001: set the mode", keys["agent"])
    assert any("[approvals] in .epicure.toml and" in r or "[approvals] in .epicure.toml," in r for r in check(project))


def test_breaking_the_config_does_not_lift_the_mode(personal, keys):  # noqa: F811
    project, _ = personal
    config = project / ".epicure.toml"
    good = config.read_text()
    config.write_text(good + "= broken\n")
    git(project, "config", "core.hooksPath", "/dev/null")  # the hook refuses this commit; --no-verify skips it
    commit(project, "P-0001: break it")
    approve_plan(project, keys["agent"])
    config.write_text(good)
    commit(project, "P-0001: mend it", keys["alice"])
    assert any(LISTS in refusal for refusal in check(project, "HEAD~3"))


def test_another_change_to_the_config_needs_no_signature(personal):
    project, _ = personal
    config = project / ".epicure.toml"
    config.write_text("# a comment\n" + config.read_text())
    commit(project, "P-0001: explain the config")
    assert check(project) == []


def test_an_owner_may_drop_the_mode_and_the_list(personal, keys):  # noqa: F811
    project, _ = personal
    set_mode(project, None)
    (project / ".epicure" / "people").unlink()
    commit(project, "P-0001: stop saying who approves", keys["alice"])
    assert check(project) == []


# A mode and lists that go together.

@pytest.mark.parametrize("mode", ["personal", "delegated"])
@pytest.mark.parametrize("people, why", [
    (None, "it lists none"), ([], "it lists none"), (["agent"], "every key in .epicure/owners must be in"),
])
def test_a_mode_without_usable_people_is_refused(delegated, keys, mode, people, why):  # noqa: F811
    project, line = delegated
    set_mode(project, mode)
    if people is not None:
        set_list(project, "people", *(line[name] for name in people))
    commit(project, "P-0001: set the mode", keys["alice"])
    refusals = check(project)
    assert len(refusals) == 1 and "ADR-0014" in refusals[0] and why in refusals[0]


def test_an_owner_who_is_not_in_people_is_refused(personal, keys):  # noqa: F811
    project, line = personal
    set_list(project, "owners", line["alice"], line["mallory"])
    commit(project, "P-0001: add an owner", keys["alice"])
    assert any("a key of mallory@example.com is not" in refusal for refusal in check(project))


def test_a_project_may_not_lock_itself_out(unowned, keys):  # noqa: F811
    project, line = unowned
    set_list(project, "people", line["mallory"])
    commit(project, "P-0001: replace alice", keys["alice"])
    assert any("nobody could change them again" in refusal for refusal in check(project))


def test_a_merge_that_joins_a_mode_and_lists_that_do_not_fit_is_refused(delegated, keys):  # noqa: F811
    project, line = delegated
    git(project, "switch", "-q", "-c", "pr")
    set_list(project, "owners", line["alice"], line["mallory"])
    commit(project, "P-0001: add an owner", keys["alice"])
    git(project, "switch", "-q", "main")
    set_mode(project, "personal")
    set_list(project, "people", line["alice"])
    commit(project, "P-0001: only people approve", keys["alice"])
    git(project, "switch", "-q", "pr")
    git(project, "merge", "-q", "--no-ff", "-m", "Merge", "main")
    refusals = check(project, "main")
    assert len(refusals) == 1 and "after this commit, every key in .epicure/owners" in refusals[0]


# Everywhere in the history.

@pytest.fixture
def older_branch(delegated, keys):  # noqa: F811
    """`pr` began before `main` set `personal`."""
    project, line = delegated
    git(project, "switch", "-q", "-c", "pr")
    git(project, "switch", "-q", "main")
    set_mode(project, "personal")
    set_list(project, "people", line["alice"])
    commit(project, "P-0001: only people approve", keys["alice"])
    git(project, "switch", "-q", "pr")
    return project, line


def test_an_older_branch_does_not_escape_personal(older_branch, keys):  # noqa: F811
    project, _ = older_branch
    approve_plan(project, keys["agent"])
    refusals = check(project, "main")
    assert len(refusals) == 1 and "ADR-0014" in refusals[0] and "changed since" in refusals[0]
    git(project, "merge", "-q", "--no-ff", "-m", "Merge", "main")
    assert any("ADR-0014" in refusal for refusal in check(project, "main"))


def test_a_person_may_approve_on_an_older_branch(older_branch, keys):  # noqa: F811
    project, _ = older_branch
    approve_plan(project, keys["alice"])
    git(project, "merge", "-q", "--no-ff", "-m", "Merge", "main")
    assert check(project, "main") == []


def test_a_key_taken_off_people_cannot_approve_from_an_older_branch(personal, keys):  # noqa: F811
    project, line = personal
    set_list(project, "people", line["alice"], line["agent"])
    commit(project, "P-0001: list the agent by mistake", keys["alice"])
    git(project, "switch", "-q", "-c", "pr")
    git(project, "switch", "-q", "main")
    set_list(project, "people", line["alice"])
    commit(project, "P-0001: take it off", keys["alice"])
    git(project, "switch", "-q", "pr")
    approve_plan(project, keys["agent"])
    assert any("ADR-0014" in refusal and "changed since" in refusal for refusal in check(project, "main"))


def test_a_branch_from_before_delegation_is_still_personal(personal, keys):  # noqa: F811
    project, _ = personal
    git(project, "switch", "-q", "-c", "pr")
    git(project, "switch", "-q", "main")
    set_mode(project, "delegated")
    commit(project, "P-0001: delegate", keys["alice"])
    git(project, "switch", "-q", "pr")
    approve_plan(project, keys["agent"])
    assert any("ADR-0014" in refusal for refusal in check(project, "main"))


def test_an_unsigned_mode_change_inside_a_merge_is_refused(older_branch):
    project, _ = older_branch
    git(project, "config", "core.hooksPath", "/dev/null")
    git(project, "merge", "-q", "--no-ff", "--no-commit", "main")
    set_mode(project, "delegated")
    commit(project, "P-0001: merge")
    assert any("ADR-0014" in refusal and LISTS in refusal for refusal in check(project, "main"))


def test_split_the_work_repo_decides(personal, keys, tmp_path):  # noqa: F811
    project, _ = personal
    code = tmp_path / "code"
    subprocess.run(["git", "init", "-q", "-b", "main", str(code)], check=True)
    for name in ("user.email", "user.name"):
        git(code, "config", name, "a@example.com")
    (code / ".epicure.toml").write_text('[work]\nremote = "x"\n[workspace]\nroot = ["app.py"]\n')
    commit(code, "setup")

    def refusals():
        sha = git(project, "rev-parse", "HEAD").stdout.strip()
        (code / "app.py").write_text(sha)
        commit(code, f"P-0001: use it\n\nEpicure-Work: {sha}")
        return [r for r in epicure.check_range(code, "HEAD~1..HEAD", epicure.load_config(code), work_root=project)
                if "work repo " in r]

    approve_plan(project, keys["agent"])
    assert any("ADR-0014" in refusal for refusal in refusals())
    propose(project)
    approve_plan(project, keys["alice"])
    assert refusals() == []


# The setting itself, and `approve`.

@pytest.mark.parametrize("text, why", [
    ('[approvals]\nmode = "Personal"\n', "must be one of"),
    ('[approvals]\nmode = ""\n', "must be one of"),
    ("[approvals]\n", "must be one of"),
    ("[approvals]\nmode = true\n", "must be a string"),
    ('[approvals]\nmodes = "personal"\n', "unknown key"),
    ('[work]\nremote = "x"\n[approvals]\nmode = "personal"\n', "belongs in the work repo"),
])
def test_a_wrong_setting_is_refused(text, why):
    with pytest.raises(epicure.ConfigError, match=why):
        epicure.parse_config(text)


def test_approve_says_that_a_person_must_do_it(personal, keys):  # noqa: F811
    project, _ = personal
    with pytest.raises(epicure.ApprovalError, match="only people approve"):
        epicure.approve(project, "P-0001", key=str(keys["agent"]))
    epicure.approve(project, "P-0001", key=str(keys["alice"]))
    assert check(project) == []


@pytest.mark.parametrize("line, key", [
    ("alice ssh-ed25519 AAAA1 a comment", "AAAA1"),
    ('alice namespaces="git ssh-ed25519 AAAA2" ssh-ed25519 AAAA1', "AAAA1"),
    ("agent ssh-ed25519 AAAA1 ssh-ed25519 AAAA2", "AAAA1"),
    ("alice sk-ssh-ed25519 AAAA1", "AAAA1"),
    ("alice cert-authority ssh-ed25519 AAAA1", None),
    ("# alice ssh-ed25519 AAAA1", None),
    ("", None),
])
def test_the_key_on_a_line(line, key):
    assert epicure.key_of(line) == key
