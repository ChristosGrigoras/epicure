---
id: B-0002
type: bug
status: open
title: "Changes made inside a merge commit are not checked"
lane: bug
---

# B-0002 Changes made inside a merge commit are not checked

## What happened

A merge commit can hold changes of its own, beyond what its parents bring: `git merge --no-commit`, then an edit, then
`git commit`. In 0.4.0 the `commit-msg` hook and `epicure check --range` both accept such a commit without looking at those
changes:

- code that is in neither parent needs no work item (GOV-001), and so no approved plan (GOV-004);
- a change to a watched dependency file needs no ADR (GOV-002);
- a merge that drops what the other parent brought, such as `git merge -s ours`, passes as well.

The same changes in an ordinary commit are refused. Approvals and the approver lists are not affected: B-0001 made the check
read them in merge commits too. The allowed root entries (GOV-003) are checked at the tip of the range, so they are not
affected either.

GOV-001 and `docs/1.0.md` say that merge commits need no work item because each commit they bring in is checked. That reason
does not cover what the merge commit adds itself.

## What was expected

A change is checked wherever in the range it is made. A merge that only joins its parents needs no work item, as now.

## How to reproduce

`tests/test_merge_changes.py` has a test for each case. They are marked as expected failures until this bug is fixed.

By hand, in a project that uses epicure, on a branch that is behind `main`:

1. `git merge --no-commit --no-ff main`
2. Add a file in a folder that is allowed at the root, or a dependency in a watched file, and `git add` it.
3. `git commit -m "Merge main"`. The hook accepts it.
4. `python3 .epicure/epicure.py check --range main..HEAD` exits with 0.

## To decide in the fix

What counts as the merge's own change. Resolving a conflict has to stay possible without a work item, because GitHub's web
editor makes such merges with a message of its own.

## Done when

- [ ] A merge commit that changes something neither its parents nor a conflict explain is refused unless it cites a work item.
- [ ] A watched dependency file changed that way needs an accepted ADR.
- [ ] A merge that only joins its parents, or only resolves conflicts, still passes.
- [ ] GOV-001, `docs/1.0.md` and the changelog say so.
