---
id: ADR-0014
status: accepted
title: "Say who may sign approvals, and list people's keys"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-26
---

# ADR-0014 Say who may sign approvals, and list people's keys

## Context

ADR-0007 lets a project list an agent's key in `.epicure/approvers`. Nothing in the repository says whether a project meant to
do that, so epicure cannot refuse an agent's approval where only people should approve (P-0002).

Requirements:

1. **A stated choice:** the project says who may sign, in a file that is reviewed like any other.
2. **Fails closed:** a key that someone forgot to classify cannot approve where only people may.
3. **Not for the agent to change:** changing the choice needs an owner.
4. **Compatible:** a project that states nothing works as before.

## Options

### Option A — list agents' keys, in `.epicure/agents`

- ✅ Short: most projects have one or two agent keys.
- ❌ Fails requirement 2: an agent's key that was left off the list approves, and nobody is told.

### Option B — list people's keys, in `.epicure/people`

- ✅ A key that was left off the list is refused, and the refusal is noticed.
- ❌ A person who was left off cannot approve until an owner adds them.

### Option C — in the strict mode, accept only keys in `.epicure/owners`

- ✅ No new file, and as strict as B.
- ❌ Shuts out people who may approve and do not control the lists.

### Option D — a naming rule for agents in `.epicure/approvers`

- ❌ Fails requirement 2: a typo in a name turns an agent into a person.

## Decision

**Option B.**

1. **The setting.** `.epicure.toml` may have `[approvals] mode`, which is `personal` or `delegated`. `epictetus` means `personal`
   and `epicurus` means `delegated`. Any other value is refused.
2. **`personal`:** an approval must be signed by a key that is in `.epicure/people` and also in `approvers` or `owners`.
3. **`delegated`:** an approval must be signed by a key in `approvers` or `owners`, as in ADR-0007. An approver that is not in
   `people` counts as an agent.
4. **`.epicure/people`** has the same format as `approvers`. Keys are compared, not names. Being listed gives no power by itself.
5. **Owners are people.** With a mode set, every key in `owners` must be in `people`. At least one key that may change the lists
   must be in `people`: an owner's, or an approver's in a project without `owners`.
6. **Who may change it.** Adding, changing or removing `[approvals]` or `.epicure/people` needs the signature that a change of
   `approvers` needs: an owner's, or an approver's in a project without `owners`.
7. **Everywhere in the history.** `[approvals]` and `people` are read as the approver lists are since 0.4.0: in every commit of
   the range, merge commits included, as they were before that commit. A merge that only joins its parents needs no signature.
   When they changed on the target branch after a branch began, an approval on that branch must pass under both states, so an
   older branch does not escape `personal` or use a key that was taken off `people`.
8. **Split projects.** The approvals are in the work repo, so its `.epicure.toml` and `.epicure/people` decide.
9. **Without the setting,** nothing changes.

The check runs in CI only, because a `commit-msg` hook runs before git signs the commit (ADR-0006).

## Consequences

- A reader sees in one line who approves in a project.
- `personal` means that the key is listed as a person's. It does not prove that a person was at the keyboard, and an owner who
  lists an agent's key as a person's lets it approve. The guides have to say so.
- A project upgrades epicure first and sets the mode after, because an older version refuses the unknown section.
- After changing the mode, bring open pull requests up to date, as after removing a key (`docs/approvals.md`).
- ADR-0006 and ADR-0007 stand; this decision narrows who may sign where a project asks for it.
