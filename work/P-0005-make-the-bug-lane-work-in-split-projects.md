---
id: P-0005
type: plan
status: approved
title: "Make the bug lane work in split projects"
approved_by: christos-grigoras
approved_on: 2026-12-31
---

# P-0005 Make the bug lane work in split projects

## Problem

A `lane: bug` bug needs no plan, but a commit citing it must change a test (GOV-004, ADR-0003). `check --range` applies this
in every repo it runs in, and that goes wrong in two ways:

- **Closing in a split project.** The bug is closed in the work repo, and its test is in the code repo. The work repo's check
  looks only at its own history, so it refuses every close, even when the fix and its test are merged.
- **Filing, in any project.** A pull request that only files a bug, or only edits its report, is refused, although there is no
  fix to test yet. In a split project, that is every filing that cites the bug.

A work repo's check is therefore often red for no reason, and a real problem there is easy to miss.

## Outcome

- A pull request that only files a `lane: bug` bug, or edits its report, passes.
- A work repo accepts the close of a `lane: bug` bug when a commit citing it changed a test in the code repo, and refuses it
  otherwise.
- An unsplit project is exactly as strict about closing a bug as it is now.

## Scope

- When the test is needed, in `check --range`.
- Finding the code repo from the work repo: a new environment variable, `EPICURE_CODE`.
- The warning that `epicure close` gives, which is wrong in a work repo today.
- The work repo's CI workflow, the standard, the guides, `docs/1.0.md` and the changelog.

## Non-scope

- Dropping a bug. A commit citing a `lane: bug` bug that drops it without a test stays refused.
- Closing a bug in a commit that cites another item, which the check does not see today. That is a bug of its own.
- A work repo that serves several code repos. `EPICURE_CODE` names one.
- Checking that the test reproduces the bug, which stays with the reviewer.

## Approach

ADR-0015 records the decisions and the options that were rejected.

**When the test is needed.** For each commit citing a `lane: bug` bug, the check asks whether the commit changes a file outside
`work/`, or leaves the bug with a status other than `open`. If no commit in the range does either, no test is asked for. The
commits of a split project's code repo always need the test, because a `work/` folder there may hold code.

**Where the test is looked for.** As now, first in the range and then in the history. If there is none and `EPICURE_CODE` points
to a checkout of this project's code repo, the check then looks in that repo's history, with the same function
(`tested_before`) and the test patterns of the code repo's own `.epicure.toml`.

**Which repo is trusted.** The checkout counts only if its committed `.epicure.toml` has a `[work] remote` that names this
repo's `origin`. Two projects can both have a B-0001, so a variable left over from another project must not count.

**When it cannot look.** Without a usable checkout, the close is refused as it is now. The refusal adds what to do: set
`EPICURE_CODE`, or correct the remote that does not match.

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Ask for a test only when a bug is fixed or closed | Tests show, over a range: filing a bug and editing its report pass; a commit citing it that changes a file outside `work/` needs a test; closing or dropping it needs a test, as now; a commit in a split project's code repo needs one whatever it changes. GOV-004, ADR-0003 and ADR-0010 say so. |
| 2 | Look for the test in the code repo | Tests show, in a work repo: a close passes when the code repo has a commit citing the bug that changes a test; it is refused when that commit is missing, changes no test, or cites another bug; it is refused without `EPICURE_CODE`, and when the checkout names another work repo. `epicure close` warns in the same cases. In an unsplit project, `EPICURE_CODE` changes nothing. |
| 3 | CI and documents | `init --work-repo` gives a new work repo a workflow that checks out the code repo, public or private. `docs/split-projects.md` says how to add that to an existing work repo and how to run the check by hand. `docs/1.0.md` lists `EPICURE_CODE`, and the changelog names both changes. |

The release, 0.7.0 under ADR-0011, gets a plan of its own.

## Decisions needing an ADR

- When a bug-lane test is needed, and where a work repo looks for it (ADR-0015). It amends ADR-0003 and ADR-0010.

## Risks and unknowns

- **The order of merging.** A close checked before the fix has merged is refused, and passes when CI is run again after the
  merge. The refusal has to say so.
- **A stale or unmerged checkout.** Run by hand, the check reads whatever the code checkout has at `HEAD`. CI reads the default
  branch.
- **SSH host aliases.** A clone whose `origin` uses an alias does not match the URL in `[work] remote`, so its close is refused
  when checked by hand. `doctor` already warns about such a mismatch.
