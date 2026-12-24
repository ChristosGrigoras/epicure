---
id: P-0002
type: plan
status: approved
title: "Let a project say who may sign approvals"
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# P-0002 Let a project say who may sign approvals

## Problem

ADR-0007 lets a project delegate approvals to an agent's key. Whether it does is visible only in the names in
`.epicure/approvers` and in a sentence in `AGENTS.md`. epicure cannot refuse an agent's approval in a project that never
meant to delegate, and a reader cannot tell the two kinds of project apart.

## Outcome

A project states its choice in `.epicure.toml`, and `epicure check` enforces it:

```toml
[approvals]
mode = "personal"    # only keys listed as people's may sign
# mode = "delegated" # other listed approvers, such as an agent, may sign too
```

Without the setting, everything works as it does now.

The two modes also have names, after the two philosophers in the README. **Epictetus** is personal: he taught that our own
assent is the thing truly in our control, and a signature is assent. **Epicurus** is delegated: he sought a life without
needless burden. The file accepts `epictetus` and `epicurus` for the same two modes.

## Scope

- The setting, its check in the hook and in CI, and what `doctor` says about it.
- A way to tell people's keys from agents' keys.
- The guide to verified approvals, the standard, and `docs/1.0.md`.
- This repository sets `personal`.

## Non-scope

- Proving that a person used a key. An agent that can use a person's key signs as that person; only protecting the key
  prevents it.
- Limits on what an agent may approve, such as only small plans.
- Making plans optional.

## Approach

**Telling people's keys from agents' keys.** This needs one more list. It can name the agents or the people, and the
difference is what happens when someone forgets a key:

| | A: list agents, in `.epicure/agents` | B: list people, in `.epicure/people` |
|---|---|---|
| May approve in `personal` mode | A key in `approvers` or `owners` that is **not** in `agents` | A key in `approvers` or `owners` that is **also** in `people` |
| An agent's key was left off the list | **Its approval is accepted.** Nobody is told | Its approval is refused |
| A person's key was left off the list | Nothing changes for them | Their approval is refused until an owner adds the key |
| The list is missing or empty | Every approver counts as a person | Nobody can approve |
| What lets an agent approve | Forgetting to list its key | An owner listing its key as a person's, with a signature |
| Work to keep up | Each new agent key | Each new person |

**This plan builds B.** A forgotten key then stops an approval, which someone notices, instead of letting one through, which
nobody does. The cost is that a person who is left off cannot approve until an owner adds them.

How B works:

- `.epicure/people` has the same format as `.epicure/approvers`. Keys are compared, not names, because two keys can share a
  name.
- Being in `people` gives no power on its own. A key also has to be in `approvers` or `owners`.
- In `delegated` mode, `approvers` and `owners` decide, as they do now. An approver that is not in `people` counts as an agent.
- In both modes, every key in `owners` must be in `people`, because ADR-0007 keeps agents out of `owners`.
- A commit that sets a mode without a `people` list, or that leaves no owner in it, is refused, so that a project cannot lock
  itself out by mistake.

A third way, accepting only keys in `owners`, needs no new list and is just as strict. But it shuts out people who may approve
and do not control the lists. A naming rule for agents in `approvers` was ruled out: a typo would let an agent through.

**Changing the mode.** If anyone could edit the setting, an agent could switch to `delegated` and approve its own plan. So a
commit that adds, changes or removes `[approvals]` or `.epicure/people` needs an owner's signature, as changes to the approver lists do. Each
commit is judged by the mode in force before it.

**Compatibility.** Projects without the setting are not affected. An older epicure refuses the unknown `[approvals]` section
with a clear message, so a project upgrades first and sets the mode after.

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Write the ADR | It records the setting, `.epicure/people` and why it lists people, who may change them, and the names, and the maintainer has accepted it. |
| 2 | Enforce the mode | Tests show, in the hook where it applies and in `check --range`: in `personal`, an approval by a key that is not in `people` is refused, whether or not `approvers` lists it; in `delegated`, a listed agent's approval is accepted; a commit that adds, changes or removes the mode or `.epicure/people` without an owner's signature is refused; an owner who is not in `people` is refused; a mode without a usable `people` list is refused; nothing changes without the setting. |
| 3 | `doctor` and documents | `doctor` names the mode, and lists the approvers that are not in `people`. The guides, the standard, `docs/1.0.md` and the changelog describe it. |
| 4 | Use it here | This repository runs the new version, lists the maintainer's keys in `people` and sets `personal`, in a commit the maintainer signs. |

## Decisions needing an ADR

- The setting, the new file and who may change them (task 1). It extends ADR-0006 and ADR-0007.

## Risks and unknowns

- **It could promise too much.** `personal` means that the key is listed as a person's, not that a person was at the keyboard.
  The documents have to say so.
- **A wrong entry still passes.** If an owner lists an agent's key in `people`, that agent can approve. epicure cannot tell.
  The entry is signed, so the history shows who made it.
- **One more file to understand.** If that turns out to be too much for a small project, accepting only keys in `owners` is
  the simpler choice.
