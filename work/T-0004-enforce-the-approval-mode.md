---
id: T-0004
type: task
status: open
title: "Enforce the approval mode"
parent: P-0002
---

# T-0004 Enforce the approval mode

Task 2 of P-0002, as ADR-0014 decides it.

With a mode set, a change of the mode or of a list needs the key of a person who controls the lists, not only any key
that does. ADR-0014 says that an owner must be a person and that an agent may not change the choice; in a project without
`owners`, an agent listed in `approvers` could otherwise switch the mode or list itself as a person.

`doctor` and the documents are task 3 of the plan.

## Done when

Tests show, in `check --range`:

- [ ] In `personal`, an approval by a key that is not in `people` is refused, whether or not `approvers` lists it.
- [ ] In `delegated`, a listed agent's approval is accepted.
- [ ] A commit that adds, changes or removes the mode or `.epicure/people` without an owner's signature is refused.
- [ ] An owner who is not in `people`, and a mode without a usable `people` list, are refused.
- [ ] A branch older than the mode does not escape it, and a merge commit is checked too.
- [ ] Nothing changes without the setting.
