---
id: ADR-0016
status: accepted
title: "Say who may settle a refused change of the approver lists"
date: 2026-12-31
approved_by: christos-grigoras
approved_on: 2026-12-31
---

# ADR-0016 Say who may settle a refused change of the approver lists

## Context

A work repo's history cannot be rewritten, so a refused change stays in it. Since 0.4.0 a later valid change settles an earlier
refused one, so that a mistake does not block a project for good. No ADR says who may do that, or which lists the later change is
judged by. P-0007 has the problem that this caused.

Requirements:

1. **No power from a refused change:** it gives no key the right to settle it, or to approve.
2. **An owner can always put it right,** also when the change took that owner's key out.
3. **Not by accident:** an owner who has not seen the refused change does not settle it.
4. **Honest recoveries keep working:** an owner can accept what was approved while the lists were in doubt.

## Options

### Option A: nothing settles a refused list change

- ✅ Simplest, and as strict as 0.3.0 was.
- ❌ Fails requirement 2. One unsigned commit, even by mistake, blocks a project for good.

### Option B: judge by the lists in force, those of the last change that was not refused

- ✅ Meets all four, with the parts below.
- ❌ More to explain: the lists in force can differ from the files.

### Option C: list the accepted commits in a file of the work repo

- ❌ Whoever can push the refused change can push that file too, unless it needs the same signature, which is Option B with one more file.

## Decision

**Option B.**

1. **In force.** A refused change of the lists or of `[approvals]` does not take effect. Every signature after it is judged by the
   lists before it. Deleting the lists is such a change, so making new ones afterwards needs the old owner's signature.
2. **Settling.** A later change settles the refused ones before it when a key that may change the lists in force signed it, and it
   changes every list that the refused ones changed. The lists it leaves are then in force.
3. **Approvals made in between** stand if the key that signed them was listed at the time and is still in the lists that the settling
   change leaves. Others stay refused until the plan is approved again.
4. **Lines beside each other.** A commit is judged against another line's list changes only when those reached the main branch
   before it or together with it, counted along the first parents of `main`. Otherwise two lines that each begin the lists would
   refuse each other, and no list would be in force.
5. **When every owner key is lost,** nobody can settle, by design. The project starts a new work repo (R1).

### When every owner key is lost

- **R1, chosen: start a new work repo** with new keys and the same items, and point the code repo at it in a reviewed pull request.
  ✅ Works today, and needs no new feature. ❌ The history is split over two repos; the old one stays as the archive.
- **R2: name the accepted commit in the code repo,** for example `[work] accept = "<sha>"` in its `.epicure.toml`.
  ✅ Keeps one history. ❌ A new setting that switches a signature check off; an agent that writes code pull requests could propose it,
  and only the reviewer would stop it.
- **R3: allow no recovery.** ❌ The code repo is stuck, or someone switches epicure off.

The guides advise two owner keys, one kept offline, so that this stays rare.

## Consequences

- A project that settled a change with a key that change brought in is refused after upgrading, until an owner from before it settles
  it.
- An owner who takes an attacker's key out also ends the approvals that key signed.
- Protecting the work repo's `main` is still needed. Whoever can push to it directly can change the epicure that CI runs.
- ADR-0006 and ADR-0007 stand; this decides what counts as "as it was before the commit" after a refused change.
