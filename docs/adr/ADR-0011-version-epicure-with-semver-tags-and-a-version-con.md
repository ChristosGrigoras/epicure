---
id: ADR-0011
status: accepted
title: "Version epicure with semver tags and a VERSION constant in the entry file"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0011 Version epicure with semver tags and a VERSION constant in the entry file

<!-- GOV-002: a human sets status: accepted, approved_by and approved_on. -->

## Context

Projects vendor epicure into `.epicure/` (ADR-0002) and replace it with `upgrade` (ADR-0005). Unless
something in a vendored copy says which version it is, a project can only pin commit SHAs, and cannot see what
changed between them. Any option must work for a copy that is only files in another repo, with
no package manager, and must not weaken the MANIFEST check (ADR-0004).

## Options

### Option A — The version in `pyproject.toml` only, plus git tags

- ✅ The usual place for a Python project's version.
- ❌ `pyproject.toml` is not vendored, so a project's copy still cannot say which version it is.

### Option B — A `VERSION` constant in `kit/epicure.py`, `pyproject.toml` kept equal, semver tags

- ✅ Every vendored copy carries its version, covered by MANIFEST's hash like any other code.
- ✅ `epicure --version` and `upgrade` can report it without git or network access.
- ❌ Two places hold the version; a test must keep them equal.

### Option C — Derive the version from git tags at run time

- ✅ One source of truth.
- ❌ A vendored copy is not in epicure's repo, so it has no tags to read.

## Decision

Option B. The version has to travel with the vendored code, and the entry file is the one file every copy
has. Versions follow semver below 1.0: the minor version goes up when a rule or check accepts or refuses
something it did not before; the patch version goes up for fixes and docs that do not. Each release is an
annotated tag `vX.Y.Z` on `main`, with a matching section in `CHANGELOG.md`.

## Consequences

- `epicure --version` prints the copy's version; `upgrade` says which version it replaced and installed.
- A release means bumping `VERSION` and `pyproject.toml`, cutting the changelog, merging, then tagging.
- A copy with no `VERSION` reports its version as unknown.
- A test fails when `VERSION` and `pyproject.toml` disagree.
