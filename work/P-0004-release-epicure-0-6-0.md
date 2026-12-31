---
id: P-0004
type: plan
status: approved
title: "Release epicure 0.6.0"
approved_by: christos-grigoras
approved_on: 2026-12-31
---

# P-0004 Release epicure 0.6.0

## Problem

`main` has the approval modes (P-0002, ADR-0014), but no release does. Projects install a tag, so none of them can say yet
whether only people may approve.

## Outcome

`v0.6.0` is tagged and signed, and its changelog says what the modes do and what is refused that 0.5.0 accepted.

## Scope

- The version in `kit/epicure.py`, `pyproject.toml`, `README.md` and `AGENTS.md`, and the changelog section.
- This repository runs 0.6.0.

## Non-scope

- Setting `personal` in this repository. That is task 4 of P-0002; it comes after this release, in a commit the maintainer
  signs.
- Any other change to what epicure checks.
- Upgrading other projects.

## Approach

Follow `docs/releasing.md`. The number is 0.6.0 because the release adds a setting, and because a change to `.epicure/people` now
needs a signature in a project that lists approvers (ADR-0011).

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Prepare 0.6.0 | The version and the changelog say 0.6.0, this repository runs it, and all tests pass, upgrades from 0.3.0, 0.4.0 and 0.5.0 included. |

After the merge, the maintainer signs and pushes the tag.

## Decisions needing an ADR

None. ADR-0011 covers versions, and ADR-0014 the modes.

## Risks and unknowns

- **A project that sets a mode before everyone upgrades.** An older epicure refuses the `[approvals]` section, and says so. The
  guide and the changelog say to upgrade first.
