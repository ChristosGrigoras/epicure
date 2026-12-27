---
id: P-0003
type: plan
status: approved
title: "Release epicure 0.5.0"
approved_by: christos-grigoras
approved_on: 2026-12-27
---

# P-0003 Release epicure 0.5.0

## Problem

`main` checks what a merge commit changes itself (B-0002), but no release has that check. Projects install a tag, so they still
run 0.4.0, which accepts such changes without a work item or an ADR.

## Outcome

`v0.5.0` is tagged and signed, and its changelog says what it refuses that 0.4.0 did not.

## Scope

- The version in `kit/epicure.py`, `pyproject.toml`, `README.md` and `AGENTS.md`, and the changelog section.
- This repository runs 0.5.0.

## Non-scope

- Approval modes (P-0002). They come in a later version.
- Any other change to what epicure checks.
- Upgrading other projects.

## Approach

Follow `docs/releasing.md`. The number is 0.5.0 because a check refuses something it did not before (ADR-0011).

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Prepare 0.5.0 | The version and the changelog say 0.5.0, this repository runs it, and all tests pass, upgrades from 0.3.0 and 0.4.0 included. |

After the merge, the maintainer signs and pushes the tag.

## Decisions needing an ADR

None. ADR-0011 covers versions.

## Risks and unknowns

- **Older git.** The new check needs git 2.38. With an older git, the hook lets merges through and says so, and
  `check --range` refuses them. The changelog says it.
