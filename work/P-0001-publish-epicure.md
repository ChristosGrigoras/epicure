---
id: P-0001
type: plan
status: approved
title: "Publish epicure"
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# P-0001 Publish epicure

## Problem

epicure governs AI-assisted work, but nobody outside the project can use it, or check what it claims, until it is public.

## Outcome

This repository holds epicure 0.3.0, the first public release, and epicure governs the repository itself. Every plan and
decision in it is approved by a signature that anyone can verify.

## Scope

- The standard, the tool, its templates, tests and documents, as the first commit has them.
- The maintainer's signed approval of this plan and signed acceptance of ADR-0001 to ADR-0013.
- The signed tag `v0.3.0`.

## Non-scope

- A package on PyPI. epicure is installed from a clone.
- Version 1.0. `docs/1.0.md` says what has to be true first.

## Approach

epicure cannot check a repository's first commit, because there is nothing before it to compare with. So the maintainer
reviews and signs that commit. It lists the maintainer's keys in `.epicure/approvers` and `.epicure/owners`, and leaves this
plan and every ADR `proposed`. The maintainer then approves each one in a signed commit, in the first pull request, where
CI verifies the signatures against those lists. From there on, every change goes through a pull request.

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Record the first release | `AGENTS.md` says that the plan and the ADRs are approved, and `CHANGELOG.md` has the release date. |

## Decisions needing an ADR

None beyond ADR-0001 to ADR-0013, which are accepted along with this plan.

## Risks and unknowns

- A squash merge would drop the signatures, so pull requests are merged with a merge commit.
