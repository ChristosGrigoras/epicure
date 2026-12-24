---
id: ADR-0001
status: accepted
title: How work items get their IDs
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0001 How work items get their IDs

## Context

Every rule depends on IDs: commits cite them, plans list them, checks look them up. Requirements:

1. **Never invented.** Only `epicure new` creates IDs; `epicure check` rejects any ID with no file in `work/`.
2. **No collisions in parallel.** Several agents in separate branches or worktrees create items at the
   same time, often without seeing each other's work until merge.
3. **Works with git alone.** No database, no required platform (ADO / GitHub Issues).
4. **Stable.** An ID never changes once a commit cites it.
5. **Readable enough** to scan in `git log` and say in conversation.

## Decision 1 — IDs are flat; hierarchy lives in the `parent` field

Hierarchical IDs (`T-3.2.4` = epic 3, feature 2, task 4) break requirement 4: moving a task to another
feature or splitting an epic would change its ID after commits already cite it. So the ID only says
*what type* of item it is; *where it belongs* is the `parent` field in its front matter, which can change
freely. `epicure` shows the tree (`E-… › F-… › T-…`) by reading the `parent` fields.

Type prefixes:

| Prefix | Type | Notes |
|--------|------|-------|
| `E` | epic | a large outcome, split into features |
| `F` | feature | written as a user story: "As a *who*, I want *what*, so that *why*", plus acceptance criteria |
| `P` | plan | the approved plan that a piece of work is built from (GOV-004) |
| `T` | task | a unit of building, with acceptance criteria |
| `S` | spike | time-boxed exploration; output is an answer, code is never merged |
| `B` | bug | broken behaviour: what happened, what was expected, how to reproduce; done when a reproducing test passes |
| `ADR` | decision | an architecture decision record |

User stories are a *format* for features, not a level of their own. Epic → feature → story → task is one
level more than one person working with agents needs; features and stories overlap almost completely.
A team that moves to Azure DevOps later maps `F` to Feature and `T` to Task, with the story text in the
description.

## Decision 2 — how the part after the prefix is made

### Option A — sequential numbers with a counter branch (`T-0042`)

`epicure new` fetches a dedicated branch `epicure/ids` that holds one counter file, increments it, and
pushes. Git refuses a push that isn't based on the latest version, so two agents can never get the same
number: the loser re-fetches and retries. `main` stays protected; only the counter branch takes direct pushes.

- ✅ Real numbering: short, ordered, easy to say ("task forty-two").
- ✅ Guaranteed unique, even across branches and worktrees.
- ❌ Needs the remote to create an item. Offline, `epicure new` can only hand out a provisional ID that
  must be swapped before the first commit cites it.
- ❌ More moving parts: the counter branch, retry logic, and a rule that only `epicure` pushes there.

### Option B — short random codes (`T-k3m9qz`)

Six characters from a 32-letter alphabet that avoids look-alikes (no `i l o u`), generated locally.

- ✅ No counter, no network, no coordination: works offline and in any number of parallel worktrees.
- ✅ The simplest thing to build and the hardest to break.
- ❌ Not "numbering": no order, harder to say, easy to misread in a long list.
- ❌ Collisions are possible but rare: about 1 in 2,000 for a project's first 1,000 items. When one happens,
  `epicure check` catches it at merge and the newer item is renamed before anything cites it.

### Rejected

- **Date plus hash (`T-20261107-a3f9`).** Same benefits as B, but twice as long for little gain; the date
  is already in the front matter and git history.
- **Platform issue numbers.** Puts the ledger outside the repo, against "files in git are the database".
  Remains available later for teams that move to GitHub Issues or ADO.

## Recommendation

**Option A.** The point of epicure is proper numbering that agents cannot invent, and A is the only option
that gives numbers *and* guarantees. Its cost is mostly the network requirement, and a project that uses pull
requests already pushes to a remote. Option B is the fallback if offline work turns out to matter.

## Decision

**Option A, sequential numbers with a counter branch**, together with Decision 1 (flat IDs, the type
list above, stories as a format for features).

- Each type has its own counter, padded to four digits: `E-0001`, `F-0001`, `T-0042`.
- The counters live in one file on the `epicure/ids` branch. Only `epicure new` writes to it.

## Consequences

- `epicure new` needs the remote. Offline, it refuses rather than guessing. Provisional IDs would
  need their own ADR, if offline work turns out to matter.
- `epicure check` rejects IDs with no file in `work/`, and duplicate IDs (which should only come from
  someone editing files by hand).
- Repos that adopt epicure must allow direct pushes to `epicure/ids` while protecting `main`.
- Option B stays documented here as the fallback.
