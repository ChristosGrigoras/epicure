---
id: B-0003
type: bug
status: done
title: "Closing a bug-lane bug under another item skips the test check"
lane: bug
---

# B-0003 Closing a bug-lane bug under another item skips the test check

## What happened

`epicure check --range` asks for a test only for a `lane: bug` bug that a commit in the range cites. A commit that cites another
item, such as an epic, can set the bug to `done`, and nobody asks for the test. The same commit citing the bug is refused.

So a bug can be closed with no fix and no test. ADR-0010 kept the check on closes to prevent that.

## What was expected

A `lane: bug` bug set to `done` needs a commit citing it that changed a test, whichever item the closing commit cites.

## How to reproduce

`tests/test_bug_lane.py` has a test for it, marked as an expected failure until this bug is fixed.

By hand, in a project with an open epic E-0001 and an open `lane: bug` bug B-0001 on `main`, and no test for the bug:

1. On a branch, set `status: done` in the bug's file.
2. Commit it as `E-0001: close B-0001`.
3. `python3 .epicure/epicure.py check --range main..HEAD` exits with 0. With the subject `B-0001: close`, it exits with 1.

## Notes

Setting a bug to `dropped` in a commit that cites another item passes too. This bug is not about that: a report made by mistake
has no fix to test.

## Done when

- [x] A test that reproduces the bug fails before the fix and passes after it.
- [x] A close citing another item passes when a commit citing the bug changed a test, in the range or before it.
- [x] GOV-004 and the changelog say so.
