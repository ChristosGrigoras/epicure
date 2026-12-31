---
id: P-0006
type: plan
status: approved
title: "Release epicure 0.7.0"
approved_by: christos-grigoras
approved_on: 2026-12-31
---

# P-0006 Release epicure 0.7.0

## Problem

`main` has changes to the bug lane that no release has: the bug lane in split projects (P-0005, ADR-0015), and the test that a
bug needs when it is closed under another item (B-0003). Projects install a tag, so none of them have these yet.

The CI workflows also pin versions of `actions/checkout` and `actions/setup-python` that were made for Node.js 20. GitHub has
deprecated that, runs them on Node.js 24 instead, and warns about it on every run. `init` copies the same pins into projects.

## Outcome

`v0.7.0` is tagged and signed. Its changelog says what it accepts and refuses that 0.6.0 did not, and its workflows run
without that warning.

## Scope

- The pins of the two actions, in this repository's workflows and in the three workflow templates.
- The version in `kit/epicure.py`, `pyproject.toml`, `README.md` and `AGENTS.md`, and the changelog section.
- This repository runs 0.7.0.

## Non-scope

- Any other change to what epicure checks.
- Setting `personal` in this repository, which is task 4 of P-0002.
- Upgrading other projects.

## Approach

**The actions.** Move each pin to a commit of the newest release, with its version in a comment, as now. First read what each
major version since the pinned one changed, and check that the options the templates use still work the same: `ref`,
`fetch-depth`, `repository`, `ssh-key`, `path` and `python-version`. If an option does not, stop at the newest version where all
of them do.

**The release.** Follow `docs/releasing.md`. The number is 0.7.0 because the release changes what a check accepts and refuses
(ADR-0011).

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Update the pinned actions | All five workflow files pin the new versions by commit, this repository's CI passes with them and without the Node.js 20 warning, and the changelog says how a project updates its own workflow. |
| 2 | Prepare 0.7.0 | The version and the changelog say 0.7.0, this repository runs it, and all tests pass, upgrades from 0.3.0, 0.4.0, 0.5.0 and 0.6.0 included. |

After the merge, the maintainer signs and pushes the tag.

## Decisions needing an ADR

None. ADR-0011 covers versions, and ADR-0015 the bug lane in split projects.

## Risks and unknowns

- **A project that passes today can be refused.** That happens when a pull request closes a `lane: bug` bug under another item and
  no commit citing the bug changed a test. The changelog names it first.
- **The two workflows for split projects do not run in this repository.** Its CI shows that the new actions work, but not that the
  second checkout does. The workflow for work repos is new and has not run on GitHub at all. Until a split project has used it,
  `docs/split-projects.md` says how to run the same check by hand.
- **Projects keep their old pins.** `upgrade` never replaces a workflow that differs; it only says so.
