---
id: ADR-0002
status: accepted
title: How projects get epicure and how it reads its files
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0002 How projects get epicure and how it reads its files

## Context

`epicure` has to run in every repo that adopts it: in a `commit-msg` hook on each contributor's
machine, and in CI. Requirements:

1. **Same version everywhere.** The hook on a contributor's machine and the CI job must run the same rules, or a commit
   passes locally and fails in CI (or the reverse) for no visible reason.
2. **Nothing to install.** Adopting epicure must take under a minute, and must not
   depend on a package index, a virtualenv, or a tool the project does not already use.
3. **Any language.** The adopting repo may be Python, JavaScript, Go, anything; epicure must not assume
   a Python project around it.
4. **Stdlib only** (GOV-002 for this repo): no YAML or TOML library, no CLI framework.
5. **Readable and pinned.** A project should be able to see exactly which rules it runs, and upgrade on
   purpose, in a commit.

Four questions follow: how the code gets into a project, which Python, where configuration lives, and
what work-item front matter may contain.

## Decision 1 — one file, vendored into the project

*The first design, amended by [ADR-0004](ADR-0004-vendor-epicure-as-many-small-files.md): epicure is still vendored
into `.epicure/` and run as `python3 .epicure/epicure.py`, but as an entry file plus small modules. The reasons for
vendoring below still hold.*

The whole tool is one file, `kit/epicure.py`. `epicure init` copies it into the adopting repo as
`.epicure/epicure.py`, which the project commits. The hook and CI run that copy:

```sh
python3 .epicure/epicure.py check --commit-msg "$1"
```

- ✅ Same version everywhere: the version is whatever is in the repo at that commit (requirement 1).
- ✅ Nothing to install beyond Python (requirement 2); works offline for everything except `epicure new`.
- ✅ Upgrading is a visible commit that replaces one file, and `CHANGELOG.md` says what changed
  (requirement 5).
- ❌ Every project carries a copy, and copies drift apart across projects. That is the point (each
  project pins), but upgrades are manual.
- ❌ One file must stay small enough to read, and a tool that checks four rules does not. ADR-0004 answers this.

How a project upgrades is decided in ADR-0005.

### Rejected

- **Install from PyPI (`pipx install epicure`).** Each machine runs whatever version it last installed,
  which breaks requirement 1; adds an install step; and the name `epicure` is already taken on PyPI.
  May come later as a convenience for running `epicure init`, never as the way hooks run it.
- **Git submodule or subtree.** Submodules need `--recursive` clones and confuse agents and people alike;
  a subtree is a vendored copy with extra ceremony.
- **The `pre-commit` framework.** A third-party dependency the adopting project may not use. Could be
  offered later as an adapter that calls the vendored file.

## Decision 2 — Python 3.11 or newer

The file needs Python 3.11+ for `tomllib` (Decision 3). It checks the version first and refuses with a
clear message on anything older.

- Python 3.10 reached end of life in October 2026, so 3.11 is the oldest supported Python today.
- The alternative, a hand-written TOML parser to support 3.10, is code that exists only to support an
  unsupported Python.

## Decision 3 — configuration in `.epicure.toml`

Project settings live in `.epicure.toml` at the root of the adopting repo, created by `epicure init` with
defaults. For example:

```toml
[workspace]                 # GOV-003
root = ["src/", "tests/", "docs/", "work/", "README.md", ".gitignore"]

[decisions]                 # GOV-002
watch = ["pyproject.toml", "package.json", "Cargo.toml", "go.mod", "requirements*.txt"]
```

- epicure's own files (`.epicure/`, `.epicure.toml`, `AGENTS.md`, `work/`, `docs/adr/`) and `.git/`
  are always allowed at the root; they need not be listed.
- `init` fills `watch` from the files it finds, so a Go project is not told to watch `package.json`.
- Unknown keys are refused, naming the key, so a typo does not silently disable a check.

### Rejected

- **`[tool.epicure]` in `pyproject.toml`.** Only works for Python projects (requirement 3).
- **YAML or JSON.** YAML needs a third-party parser (requirement 4); JSON has no comments, and the
  allowlist is exactly the kind of file people annotate.

## Decision 4 — work-item front matter is flat `key: value`

Work items and ADRs keep the front matter already in use, restricted to a subset epicure can parse with
the stdlib and that any YAML parser also reads the same way:

- The block opens with `---` on the first line and closes with the next `---`.
- Every line inside is `key: value`. Keys are lowercase letters, digits and `_`.
- Values are strings. A value wrapped in double quotes has the quotes removed, so titles may contain `:`
  or `#`. There are no inline comments.
- No lists, nesting or multi-line values. Blank lines are allowed.
- Unknown keys are kept and ignored, so projects may add their own.

A line that breaks these rules is refused, naming the file and line, rather than guessed at.

- ✅ A few lines of stdlib code; no dependency; the files stay valid YAML for other tools.
- ❌ No lists. When a field needs several values (for example the paths a plan covers), that gets its own ADR: a comma-separated value or a section in the body.

## Consequences

- `epicure init` writes `.epicure/`, `.epicure.toml` and the hook that calls the vendored copy. CI needs Python 3.11 or
  newer on the runner.
- `epicure init` also copies the templates into `.epicure/templates/`, where `epicure new` reads them. They are data,
  not code, and a project may edit its copies.
- The code lives in `kit/`, and the tests import it directly.
- epicure's own repository runs a vendored copy too, so a change to `kit/` takes effect there only when it is copied into
  `.epicure/`, like any project upgrading.
