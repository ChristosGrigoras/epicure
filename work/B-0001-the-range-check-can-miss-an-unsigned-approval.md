---
id: B-0001
type: bug
status: open
title: "The range check can miss an unsigned approval"
lane: bug
---

# B-0001 The range check can miss an unsigned approval

## What happened

In a project that lists approvers, `epicure check --range` accepted some approvals, and some changes to the approver lists,
that no key in force had signed. It compared each ordinary commit with its first parent only.

## What was expected

Every approval and every change to the lists is refused unless a listed key signed it, wherever in the history it is made.

## How to reproduce

`tests/test_approvals_history.py` has a test for each case. They fail on 0.3.0.

## Done when

- [ ] The check refuses an unsigned approval, and an unsigned change to the lists, made in a merge commit.
- [ ] It refuses an unsigned approval in a commit without a parent, and one on a branch older than the lists.
- [ ] It refuses an approval signed with a key that was removed from the lists after the branch began.
- [ ] Ordinary merges still pass, and so does an approver's signed merge.
- [ ] The same holds for the work repo of a split project.
