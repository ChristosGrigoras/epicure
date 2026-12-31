---
id: ADR-0015
status: accepted
title: "Look for a split project's bug-lane test in its code repo"
date: 2026-12-31
approved_by: christos-grigoras
approved_on: 2026-12-31
---

# ADR-0015 Look for a split project's bug-lane test in its code repo

## Context

ADR-0003 lets a small bug fix skip the plan when a commit citing the bug changes a test. ADR-0010 lets that commit be anywhere in
the history, so that a bug can be closed after its fix merged. Both assume that the bug and the test are in one repo. In a split
project (ADR-0008, ADR-0009) the bug is closed in the work repo and the test is in the code repo, so the work repo's check
refuses every close (P-0005).

The check also refuses a pull request that only files a bug, in any project, because nothing has been tested yet.

Requirements:

1. **No close without a test:** a bug that was never fixed with a test is still refused, as ADR-0010 requires.
2. **Unsplit projects stay as strict** about closing a bug as they are now.
3. **Fails closed:** a missing or wrong setting refuses a close; it never lets one through.
4. **Small:** no new format in commits or items unless it is needed.

## Options

### Option A: skip the test check in a work repo, and leave it to the code repo

- ✅ Simplest. The code repo already asks for a test when a code commit cites the bug.
- ❌ Fails requirement 1: a bug closed with no code commit at all is never checked. ADR-0010 rejected exempting closes for this
  reason.

### Option B: look in the code repo's history, from a checkout named by `EPICURE_CODE`

- ✅ Uses the lookup of ADR-0010, in the repo where the test is.
- ✅ Nothing is exempt. The variable only adds a place to look.
- ✅ Mirrors `EPICURE_WORK`, and needs no new config key, which an older epicure would refuse.
- ❌ The answer depends on the code repo's history when the check runs, not only on the commits checked.
- ❌ The work repo's CI needs to read the code repo.

### Option C: name the code commit in an `Epicure-Code: <sha>` trailer on the closing commit

- ✅ Exact and repeatable, as `Epicure-Work` is.
- ✅ Someone reading the close sees which commit fixed the bug.
- ❌ A new permanent format, which someone or some hook has to write. The check still needs the code repo to verify it.

### Option D: a `[work] code` URL in the work repo's `.epicure.toml`

- ✅ The work repo itself says that it is one.
- ❌ It repeats what the code repo's `[work] remote` already says, and the check still needs a checkout.
- ❌ An older epicure refuses the unknown key.

## Decision

**Option B**, and a test is asked for only when a bug is fixed or closed.

1. **When a test is needed.** A `lane: bug` bug needs one when a commit in the range that cites it changes a file outside `work/`,
   or leaves the bug with a status other than `open`. Filing a bug and editing its report need none. In a split project's code
   repo, every commit citing the bug needs one, as now.
2. **Where it is looked for.** In the range, then in the history of the checked tip (ADR-0010), then in the history of the code
   repo's checkout at `EPICURE_CODE`, up to its `HEAD`. The code repo's `[workspace] tests` says what a test is there.
3. **Which checkout counts.** Only one whose committed `.epicure.toml` has a `[work] remote` naming the `origin` of the repo being
   checked. IDs repeat between projects, so another project's B-0001 must not count.
4. **Without a usable checkout,** the close is refused as before, and the refusal says what to set.

Option B is not fully repeatable, and that is accepted here. History on a default branch normally only grows, so a close that
passed keeps passing, and one refused too early passes once the fix has merged. Option C can be added later if that is not enough.

## Consequences

- A split project can close a bug-lane bug in its work repo, after the fix and its test have merged in the code repo.
- The work repo's CI checks out the code repo. A private code repo needs a read-only deploy key for that. An existing work repo
  adds the step by hand.
- If the code repo squash-merges with a subject that does not cite the bug, the test is not found, as in ADR-0010.
- Rewriting the code repo's history can make an old close fail a later check.
- ADR-0003 and ADR-0010 hold otherwise. ADR-0010 no longer asks for a test in a range that only files a bug or edits its report.
- `check` accepts something it refused, so the release is a new minor version (ADR-0011). The condition for 1.0 that no rule
  changed in the last two minor versions starts again.
