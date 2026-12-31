---
id: P-0007
type: plan
status: approved
title: "Release epicure 0.8.0 with who may settle a refused list change"
approved_by: christos-grigoras
approved_on: 2026-12-31
---

# P-0007 Release epicure 0.8.0 with who may settle a refused list change

## Problem

In a split project, the code repo's check reads the approvals in the work repo's history. That history cannot be rewritten, so a
later valid change of the approver lists settles an earlier refused one. Which keys may do that is not strict enough in 0.4.0 to
0.7.0. An owner whose key a refused change took out also cannot restore the lists.

This is a security fix. The advisory that is published with the release has the details. Unsplit projects are not affected in the
same way: there, every commit of a pull request is judged by itself.

## Outcome

`v0.8.0` is tagged and signed. Only a key that could change the lists before a refused change can settle it.

## Scope

- The code repo's check of the approvals in its work repo, and its tests.
- The guides and GOV-004: how an owner settles a refused change, what to do when every owner key is lost, and why the work repo's
  main branch needs protection.
- The version, the changelog, and this repository running 0.8.0.

## Non-scope

- Someone who can push to the work repo's main branch directly. They can replace the copy of epicure that CI runs. No check in that
  repo can stop this; protecting the branch can, and the guides will say so.
- Unsplit projects.
- Upgrading other projects.

## Approach

ADR-0016 has the rule. The check keeps, for each commit of the work repo, the lists in force: those of the last change that was not
refused. It judges signatures by them, not by what is in the files.

The release follows `docs/releasing.md`. The number is 0.8.0 because a check refuses more (ADR-0011).

## Tasks

| ID | Task | Done when |
|----|------|-----------|
| 1 | Judge approvals by the lists in force | Tests cover what must be refused and what must keep working, all tests pass, and the guides and GOV-004 say how a refused change is settled, how a project recovers without owner keys, and that the work repo's main branch needs protection. |
| 2 | Prepare 0.8.0 | The version and the changelog say 0.8.0, the changelog starts with the security fix, this repository runs it, and all tests pass, upgrades from every earlier public version included. |

After the merge, the maintainer signs and pushes the tag, and publishes the advisory the same day.

## Decisions needing an ADR

- Who may settle a refused list change, and how a project recovers when every owner key is lost (ADR-0016).

## Risks and unknowns

- **A project that passes today can be refused,** when its work repo settled a change with a key that the change brought in. An owner
  from before that change settles it. If no such key is left, the project starts a new work repo. The changelog says so.
- **The change shows what it fixes.** So the merge, the tag and the advisory follow the signatures as soon as possible.
- **The fix has not run on GitHub in a split project.** It is tested with the real command on fresh clones, as the workflow does it.
