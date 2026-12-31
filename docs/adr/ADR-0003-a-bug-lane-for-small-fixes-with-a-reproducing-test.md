---
id: ADR-0003
status: accepted
title: "A bug lane for small fixes with a reproducing test"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0003 A bug lane for small fixes with a reproducing test

## Context

GOV-004 lets a change skip the plan document only in the quick lane: one file, no new dependency and
**no behaviour change**. Every bug fix changes behaviour, so without another lane even a one-line fix needs a plan, a
human approval, and the commits to record both.

That cost has two bad effects on agents. They put off small fixes, or they stretch the quick lane and
call a fix "no behaviour change". Both defeat the rule. What a plan protects against, building the wrong
thing, matters less for a bug: the bug report already says what is wrong and what is expected, and a
reproducing test makes the fix checkable.

Requirements: a small fix must be cheap; the rule must stay checkable by `epicure check`; anything that
deserves a plan (new dependency, new behaviour, a wide change) must still need one.

## Options

### Option A — a bug lane, checked in CI

A bug may be marked `lane: bug` instead of having an approved plan, when:

- its file says what happened, what was expected and how to reproduce (the bug template already asks);
- the commits citing it change at least one test file, so a reproducing test exists;
- they change no watched dependency file (GOV-002 applies as usual) and no root entry (GOV-003).

`epicure check --range` refuses a `lane: bug` item whose commits in the range change no file matching
`[workspace] tests` in `.epicure.toml` (default `["tests/", "test/", "*_test.*", "test_*.*", "*.test.*"]`).
Like `lane: quick`, the lane only counts from the commit after it is set.
ADR-0010 widens this: a commit citing the bug that changed a test earlier, in the history the range builds
on, counts too. ADR-0015 narrows when it is asked for: filing a bug or editing its report needs no test.

- ✅ A one-line fix is one bug item and one or two commits; no approval round trip.
- ✅ The test requirement is checked, unlike most of the quick lane's conditions.
- ❌ "Small" is not checked: a large change could ride the lane if it touches a test. The pull request
  review is the guard, as for the quick lane today.
- ❌ One more config key, and one more thing to explain.

### Option B — widen the quick lane to allow fixes

Let the quick lane cover "a fix to one file, with its test".

- ✅ No new lane.
- ❌ The quick lane is one file; a fix plus its test is two. Redefining it muddles a rule people already
  know, and the test requirement could not be checked without the same machinery as A.

### Option C — keep things as they are

- ✅ No change; strictest.
- ❌ The cost of a one-line fix stays, and so does the pressure to stretch the quick lane.

## Decision

**Option A**, a `lane: bug` checked in CI by the presence of a test change.

## Consequences

- GOV-004 in `standard/` gains the bug lane as a third exception, with its check.
- `epicure check` (range only) gains the test-change rule; the hook cannot see the whole range, so it
  accepts `lane: bug` and leaves the test check to CI.
- `.epicure.toml` gains `[workspace] tests`; `epicure init` writes the default.
- The bug template mentions the lane; the `AGENTS.md` section explains it.
