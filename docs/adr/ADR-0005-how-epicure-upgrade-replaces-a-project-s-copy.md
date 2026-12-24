---
id: ADR-0005
status: accepted
title: "How epicure upgrade replaces a project's copy"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0005 How epicure upgrade replaces a project's copy

## Context

A project runs its own copy of epicure in `.epicure/` (ADR-0002, ADR-0004). Upgrading it by hand means
copying `epicure.py`, `_epicure/` and `MANIFEST`, deleting modules the new version no longer has,
then running `init` to refresh the `AGENTS.md` section and the hook. That is easy to get wrong. `epicure upgrade` makes
it one command. It must:

1. **Stay whole:** the code is replaced as one set, so the manifest check (ADR-0004) passes afterwards.
2. **Never lose a project's edits** to the files a project is allowed to change: its templates, its CI
   workflow and `.epicure.toml`.
3. **Leave a reviewable change:** the upgrade is a diff the project reviews and commits under a work item,
   like any other change. epicure does not commit for the project.
4. **Stay stdlib-only and offline:** no download. The newer epicure is a checkout or copy on disk.

## Options

### Option A — run the newer epicure in the project; replace the code, report the rest

`python3 ~/epicure/kit/epicure.py upgrade`, run in the project, as `init` is today.

- **Code** (`epicure.py`, `_epicure/`, `MANIFEST`): replaced from the newer epicure, as a whole. Modules
  that the newer version does not have are removed.
- **epicure's own marked parts** (the `AGENTS.md` section between its markers, the hook it wrote):
  replaced, as `init` already does.
- **Files a project may edit** (templates, `.github/workflows/epicure.yml`, `.epicure.toml`): missing ones
  are added; ones that differ from the newer version are kept and listed, so the project can compare them.
- **Refuses** when `.epicure/` has uncommitted changes (nothing is lost, and the upgrade is its own diff),
  when the project has no `.epicure/` (run `init` first), or when run from the project's own copy (there
  is nothing newer to copy).
- Prints what changed and the next step: review the diff and commit it under a work item.
- ✅ Meets all four requirements; works like `init`, which people already know.
- ❌ Changed templates and workflows are only reported; merging in improvements stays manual.

### Option B — as A, but overwrite templates and the workflow, saving the old ones beside them

- ✅ A project always gets the newest templates.
- ❌ Leaves `.orig` files to clean up, and silently undoes a project's choices until someone notices
  (requirement 2).

### Option C — the project's copy fetches the newer version itself (`epicure upgrade --from <url>`)

- ✅ No need for a local checkout of epicure.
- ❌ Network code, and trusting what it downloads, in a tool that is otherwise offline (requirement 4).

## Decision

**Option A.**

## Consequences

- `init` and `upgrade` share the code that writes the `AGENTS.md` section and the hook.
- `upgrade` prints the version it replaced and the one it installed (ADR-0011). It does not refuse an older one.
- The licence text is epicure's own too, so `upgrade` replaces it with the code (ADR-0013).
