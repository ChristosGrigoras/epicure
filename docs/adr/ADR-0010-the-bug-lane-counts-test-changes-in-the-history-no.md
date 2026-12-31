---
id: ADR-0010
status: accepted
title: "The bug lane counts test changes in the history, not only the range"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0010 The bug lane counts test changes in the history, not only the range

<!-- GOV-002: a human sets status: accepted, approved_by and approved_on. -->

## Context

ADR-0003 made the bug lane: a bug fixed with a reproducing test needs no plan, and CI refuses it unless a
commit citing it changes a test. It checks that over the pull request's range only. When a bug's fix and
test merge first and its status is set to `done` in a later pull request, the later range has no test
change, and it is refused. Any option must still refuse a bug that was never fixed with a
test, and must keep the check deterministic: the same commits give the same answer.

## Options

### Option A — Keep the range-only check

- ✅ Simplest; reads nothing outside the range.
- ❌ A bug cannot be closed after its fix merged without padding a test, or the close must ride in the fix
  commit.

### Option B — Count a test change anywhere in the tip's history

- ✅ A close-only pull request passes when a commit citing the bug changed a test before; a bug never
  tested is still refused.
- ✅ Deterministic: it reads only history reachable from the checked tip.
- ❌ Reads more history, though only for bugs that would otherwise be refused.
- ❌ A squash merge whose subject does not cite the bug hides that test commit.

### Option C — Exempt a commit that only sets a bug to `done`

- ✅ No history lookup.
- ❌ A special case in the rule, and it would let a bug that never had a test close without one.

## Decision

Option B. It keeps the rule's purpose, a test for every bug-lane fix, while dropping the requirement that
the test sit in the same pull request as everything else that cites the bug. It matches GOV-004's own
wording, which never limited the rule to the range.

## Consequences

- A bug can be closed in a pull request of its own after its fix and test merged.
- `check --range` runs one `git log` per bug-lane item that has no test change in the range.
- ADR-0003 still holds, except that the test-change rule looks at the tip's history, not only the range.
- ADR-0015 amends this: a range that only files a bug or edits its report needs no test.
- In a project that squash-merges with subjects that do not cite the bug, a later close still needs a test.
