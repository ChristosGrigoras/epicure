---
id: T-0007
type: task
status: done
title: "Ask for a bug-lane test only when a bug is fixed or closed"
parent: P-0005
---

# T-0007 Ask for a bug-lane test only when a bug is fixed or closed

Task 1 of P-0005, as ADR-0015 decides it.

## Done when

Tests show, over a range:

- [x] Filing a `lane: bug` bug and editing its report pass.
- [x] A commit citing it that changes a file outside `work/` needs a test.
- [x] Closing or dropping it needs a test, as before.
- [x] A commit citing it in a split project's code repo needs a test, whatever it changes.
- [x] GOV-004, ADR-0003 and ADR-0010 say so.
