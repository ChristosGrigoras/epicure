---
id: T-0008
type: task
status: done
title: "Look for a split project's bug-lane test in its code repo"
parent: P-0005
---

# T-0008 Look for a split project's bug-lane test in its code repo

Task 2 of P-0005, as ADR-0015 decides it.

## Done when

Tests show, in a work repo:

- [x] A close passes when the code repo has a commit citing the bug that changes a test.
- [x] It is refused when that commit is missing, changes no test, or cites another bug.
- [x] It is refused without `EPICURE_CODE`, and when the checkout names another work repo. The refusal says what to do.
- [x] `epicure close` warns in the same cases.
- [x] In an unsplit project, `EPICURE_CODE` changes nothing.
