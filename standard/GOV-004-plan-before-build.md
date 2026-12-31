---
id: GOV-004
title: Plan before build
---

# GOV-004 Plan before build

## Requirement

Building starts only from a plan a human has approved.

- A plan is a work item of type `plan`. It states the problem, the outcome, what is in and out of scope,
  the approach, and the tasks.
- A human approves it by setting `status: approved`, `approved_by` and `approved_on`, best with
  `epicure approve <ID>`, which makes the signed commit. An agent never sets these, and never runs
  `epicure approve`.
- Every task and bug has a `parent` that is a plan with `status: approved`.
- If building shows the plan is wrong, building stops. The plan is amended and set back to `proposed`,
  which blocks its tasks until a human approves it again. Nobody quietly does something else.

## Why

An agent will build whatever it is pointed at, fast, and will improvise when the instructions run out.
Reviewing a plan takes minutes; reviewing, and undoing, a large change built on a misunderstanding takes
much longer. Approval is the moment a human agrees on *what* is being built before the cost of building
it is paid. Requiring re-approval when the plan changes keeps that agreement true.

## Exceptions

- **Quick lane.** A change to one file, with no new dependency and no behaviour change (a typo, a comment,
  a version bump within range), needs no plan document. Its task is marked `lane: quick` and states the
  one-line plan in its body. CI refuses a quick-lane commit that changes more than one code file;
  whether the one change is behaviour-free stays a review question.
- **Bug lane** (ADR-0003). A bug fixed together with a test that reproduces it needs no plan document.
  The bug is marked `lane: bug` and its file says what happened, what was expected and how to reproduce
  it. The commits citing it must change at least one test file by the time it is fixed or closed. Dependencies (GOV-002) and the root
  (GOV-003) are checked as usual; a fix that needs either, or new behaviour, still needs a plan.
- **Spike.** A time-boxed exploration that answers a question a plan needs. A spike needs no plan; its
  output is a written answer in its own work item file. Its code is never merged to `main`.

## How it is checked

`epicure check` follows the cited item's `parent`:

- A **task or bug** is refused unless its parent is an item of type `plan` with `status: approved`, or it
  is marked `lane: quick`, or it is a bug marked `lane: bug`. A lane added to an existing item counts
  only from the next commit; an item created with its lane has it at once. Only bugs may use `lane: bug`.
- Over a range (CI), a **`lane: bug` bug** is refused unless at least one commit citing it changes a test
  file: one matching `[workspace] tests` in `.epicure.toml` (by default `tests/`, `test/`, `*_test.*`,
  `test_*.*` and `*.test.*`; a pattern ending in `/` is a folder at any depth). That commit may be in the
  range or already in the history the range builds on (ADR-0010), so a bug can be closed in a pull request
  of its own after its fix and test merged. Nothing is asked for while the commits citing the bug change only
  files in `work/` and leave it `open`, as when it is filed or its report is edited (ADR-0015). Setting the bug to
  `done` needs that test whichever item the commit cites. In a split
  project's code repo, every commit citing the bug counts. In its work repo, where the bug is closed, the test is
  also looked for in the code repo's history, from the checkout that `EPICURE_CODE` names. That checkout counts only
  if its committed `[work] remote` is the work repo's `origin`; without it, the close is refused.
- A commit citing a **spike** is refused on its way to `main` unless it changes only that spike's own
  work item file. On other branches, spike commits are allowed.

The parent is checked by its `type` field, not its ID prefix, so older plans with other prefixes count.
It runs in the `commit-msg` hook on each commit, and in CI on every commit of a pull request.

**Who approved** (ADR-0006). When the project has `.epicure/approvers`, CI refuses a commit that sets a
plan to `approved`, or changes the `approved_by` or `approved_on` of an approved one, unless the commit is
signed by an SSH key listed in that file as it was before the commit. A commit that changes
`.epicure/approvers` itself needs the same signature, so a key cannot be added without an approver.
Without the file, nothing is verified, and CI says so on every run.

This holds for every commit in the range. A merge commit may hold what its parents add up to; anything more in it needs the
signature. When the lists on the target branch have changed since a branch began, a commit on that branch needs a key that both
allow. So a key that was removed cannot approve from an older branch.

**Owners and delegation** (ADR-0007). With `.epicure/owners`, only a key listed there may change
`.epicure/approvers` or `.epicure/owners`; approvals accept a key in either. A project may delegate
approval to an agent by listing the agent's own key in `approvers`, never in `owners`, and saying so in
its `AGENTS.md`. The signature, and `approved_by` written by `epicure approve`, then show the approval was
the agent's.

**In a split project,** the code repo's CI checks the approvals in the work repo's whole history, which cannot be rewritten. So a
later valid commit may settle an earlier refused one (ADR-0016). A refused change of the lists or the mode takes no effect: later
signatures are checked against the lists from before it. It is settled only by a commit that changes the same lists, signed by a key
that could change them before.

**People and agents** (ADR-0014). A project may set `[approvals] mode` in `.epicure.toml` and list people's keys in
`.epicure/people`. With `personal`, CI accepts an approval only from a key that is in `people` as well as in `approvers` or
`owners`. With `delegated`, a key in `approvers` or `owners` is enough, and an approver that is not in `people` counts as an
agent. In both, every owner must be in `people`, and a change to the mode or to a list must be signed by a key that controls the
lists and is in `people`. Without the setting, any listed key may approve; adding or changing the mode or `people` still needs
the signature that a change to `approvers` needs.

The signature proves that a listed key signed; it is as strong as that key's protection. A key loaded in
an agent with no confirmation can be used by an agent working in the same shell. Use a hardware key that
needs a touch, or load the key with `ssh-add -c` so each use asks you first. The hook cannot check
signatures (git signs after the hook runs); CI does.

Not checked, and left to review:

- **who** set `status: approved`, in a project without `.epicure/approvers`;
- whether a key in `.epicure/people` really belongs to a person, and whether a person used it;
- whether a `lane: quick` change has no behaviour change (CI checks that it is one file, not this);
- whether a `lane: bug` fix is small, and whether its test really reproduces the bug;
- whether the work stays inside the plan's scope.

## When a commit is refused

- **Plan not approved:** ask the human to review and approve the plan; do not set the status yourself.
- **Approval not signed:** the approver runs `epicure approve <ID>`, or signs the commit with
  `git commit -S`. An agent does not try to sign; it hands the approval back to the human.
- **A refused change of the lists in a work repo's history:** an owner from before it settles it, as `docs/split-projects.md` says.
  An agent does not try to; it hands it to the human.
- **Signed by a key that is not in `.epicure/people`:** the project is `personal`, so a person approves it.
- **No plan:** write one (`epicure new plan "<title>"`), or, if the change truly fits the quick lane, mark
  the task `lane: quick` with its one-line plan.
- **Bug lane without a test:** add the test that reproduces the bug, failing before the fix and passing
  after it, in a commit citing the bug; or give the bug an approved plan. A test already merged in a
  commit citing the bug counts. In a work repo, set `EPICURE_CODE` to an up-to-date checkout of the code repo.
- **Spike code on its way to `main`:** keep the code on the spike branch; bring only the written answer,
  then plan the real work.
