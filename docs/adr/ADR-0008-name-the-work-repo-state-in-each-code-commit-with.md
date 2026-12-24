---
id: ADR-0008
status: accepted
title: "Name the work-repo state in each code commit with an Epicure-Work trailer"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0008 Name the work-repo state in each code commit with an Epicure-Work trailer

## Context

A split project keeps its work items in a private work repo, while its code stays in a public repo. In one repo,
`check` and `check --range` read `work/` and `docs/adr/` at the commit being checked. With two repos there is
no shared commit, so a check against the work repo's current `main` breaks old commits as soon as an item
closes or changes. A re-check must give the same answer later.

## Options

### Option A: check against the work repo's current `main`

- ✅ Simple: no new trailer, no new state to record.
- ❌ Not replayable: an item closed later makes old code commits fail a later `--range` re-check.

### Option B: an `Epicure-Work: <sha>` trailer in each code commit

The hook writes the work-repo commit that the commit was checked against. `--range` reads items at that SHA.

- ✅ Exact and replayable: the same commit gives the same answer years later.
- ❌ One more line the hook writes; a squash merge can lose or repeat it.

## Decision

**Option B.** Each code commit that cites an item carries `Epicure-Work: <sha>`, the work-repo commit it was
checked against. `--range` reads items at that SHA. A commit with no trailer, in a split setup, is refused.

**Squash merges.** A squash repeats the trailer of each commit it joins. The last one is the state checked, and the earlier
ones must come before it in the work repo's history. If none survives, the commit is refused.

## Consequences

- An item is closed in the work repo after the code commit that cites it, since that commit is checked against a state
  where the item was still open.
- The work repo's commit must be pushed before CI can check the code commit that names it.
- Commits must be made through the hook, which writes the trailer.
