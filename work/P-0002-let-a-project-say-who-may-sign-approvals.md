---
id: P-0002
type: plan
status: proposed
title: "Let a project say who may sign approvals"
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
mode = "personal"    # only people sign
# mode = "delegated" # a listed agent key may sign too, and the record shows that it did
```

Without the setting, everything works as it does now.

The two modes also have names, after the two philosophers in the README. **Epictetus** is personal: he taught that our own
assent is the thing truly in our control, and a signature is assent. **Epicurus** is delegated: he sought a life without
needless burden. The file accepts `epictetus` and `epicurus` for the same two modes.

## Scope

- The setting, its check in the hook and in CI, and what `doctor` says about it.
- A way to mark a key as an agent's.
- The guide to verified approvals, the standard, and `docs/1.0.md`.
- This repository sets `personal`.

## Non-scope

- Proving that a person used a key. An agent that can use a person's key signs as that person; only protecting the key
  prevents it.
- Limits on what an agent may approve, such as only small plans.
- Making plans optional.

## Approach

**Marking agent keys.** A new file `.epicure/agents`, in the same format as `.epicure/approvers`, lists the keys that
belong to agents. In `personal` mode, an approval signed by one of those keys is refused, even if `approvers` lists the key.
In `delegated` mode it is accepted if `approvers` lists it. An agent's key in `.epicure/owners` is refused in both modes, as
ADR-0007 intends.

Two other ways were considered. A naming rule for agents in `approvers` breaks silently on a typo. Accepting only keys in
`owners` needs no new file, but shuts out people who may approve and do not control the lists.

**Changing the mode.** If anyone could edit the setting, an agent could switch to `delegated` and approve its own plan. So a
commit that changes `[approvals]` or `.epicure/agents` needs an owner's signature, as changes to the approver lists do. Each
commit is judged by the mode in force before it.

**Compatibility.** Projects without the setting are not affected. An older epicure refuses the unknown `[approvals]` section
with a clear message, so a project upgrades first and sets the mode after.

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Write the ADR | It records the setting, `.epicure/agents`, who may change them and the names, and the maintainer has accepted it. |
| 2 | Enforce the mode | Tests show, in the hook where it applies and in `check --range`: an agent's approval refused in `personal` and accepted in `delegated`; an unsigned or agent-signed change of the mode or of `.epicure/agents` refused; an agent's key in `owners` refused; no change without the setting. |
| 3 | `doctor` and documents | `doctor` names the mode and warns when it is not set but an agent's key is listed. The guides, the standard, `docs/1.0.md` and the changelog describe it. |
| 4 | Use it here | This repository runs the new version and sets `personal`, in a commit the maintainer signs. |

## Decisions needing an ADR

- The setting, the new file and who may change them (task 1). It extends ADR-0006 and ADR-0007.

## Risks and unknowns

- **It could promise too much.** `personal` means that no key marked as an agent's was used, not that a person was at the
  keyboard. The documents have to say so.
- **An unmarked agent key passes.** epicure knows an agent's key only if someone lists it.
- **One more file to understand.** If that turns out to be too much for a small project, accepting only keys in `owners` is the
  simpler choice.
