---
id: ADR-0004
status: accepted
title: "Vendor epicure as many small files"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0004 Vendor epicure as many small files

## Context

ADR-0002 Decision 1 made epicure one vendored file. The checks for four rules, the commands and the reading of git and
work items come to well over what anyone reads in one go. Many small files are easier to read, review and change: each
piece is readable on its own, a diff shows which part changed, and an agent can read and change a unit reliably.

The reasons for vendoring still hold and must survive the split:

1. **Pinned:** a project runs exactly the code in its own git history.
2. **Nothing to install** beyond Python 3.11+.
3. **Readable:** every file is small enough to read in one go.
4. **Whole:** a project never runs a mix of two versions after a partial upgrade.
5. **No migration pain:** the hook, CI workflow and docs call `python3 .epicure/epicure.py`, and that
   command should keep working.

The code falls into natural modules: front matter, work items, git, configuration, checks, commit ranges, IDs, item
files, init.

## Options

### Option A — a thin entry file and a private package beside it

```text
.epicure/
  epicure.py          entry: puts its folder on sys.path, checks the manifest, runs the CLI
  _epicure/           the code, one module per concern, each under the per-file limit
    __init__.py
    frontmatter.py  work.py  git.py  config.py  rules.py  ranges.py  ids.py  items.py  init.py  cli.py
  MANIFEST            one line per code file: sha256 and path
  templates/          unchanged
```

- The entry keeps its path, so the hook, the CI workflow and every doc keep working (requirement 5).
- `_epicure` has a leading underscore so it cannot clash with a project's own modules or the stdlib.
- The entry re-exports the public names (`check_message`, `read_work`, `init`, …), so code and tests
  that `import epicure` keep working.
- Before running, the entry hashes the code files and compares them with `MANIFEST`. A mismatch is
  refused: "epicure is partly upgraded: these files differ from MANIFEST …" (requirement 4). Templates
  are left out of the manifest, because projects may edit them.
- ✅ Meets every requirement; no change for people who run it.
- ❌ A little plumbing: the `sys.path` line in the entry, and a manifest to keep up to date. In this repo
  a test rebuilds the manifest and fails if it is stale.

### Option B — run the package folder directly (`python3 .epicure/epicure`)

A folder with a `__main__.py` can be run by Python as a script.

- ✅ No entry file.
- ❌ Changes the command in the hook, the CI workflow and the docs, so existing projects must migrate.
- ❌ Python puts the folder itself on `sys.path`, so modules import as top-level names (`rules`,
  `config`) and can shadow a project's own.

### Option C — small files in `kit/`, one built file vendored

Keep sources small, and build a single file or a `.pyz` zipapp for projects.

- ✅ Projects still copy one file.
- ❌ What projects commit is generated, and a `.pyz` is a zip, so it cannot be read or reviewed in a
  diff (requirement 3). It also adds a build step to a stdlib-only project.

## Decision

**Option A.** One entry file, `.epicure/epicure.py`, and a private package, `_epicure/`, with
**no file over 300 lines**, comments included. A `MANIFEST` guards against partial upgrades.

## Consequences

- ADR-0002 Decision 1 is amended: still vendored, but not one file. Its other decisions stand.
- `epicure init` copies the entry, `_epicure/` and `MANIFEST`. It never overwrites them.
  Upgrading means replacing all three (ADR-0005), which the manifest check enforces.
- In this repo, tests check that no file in `kit/` is over 300 lines and that `MANIFEST` is current; the
  drift test covers the whole folder.
- A file that would pass 300 lines is split along a seam, not exempted. Raising the limit needs an ADR.
