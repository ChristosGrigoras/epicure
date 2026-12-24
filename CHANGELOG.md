# Changelog

Projects pin a version of epicure; every change to a rule or check is listed here.

## Unreleased

## 0.3.0 - 2026-12-24

First public release.

- **The standard:** four rules, GOV-001 to GOV-004, with a quick lane, a bug lane and spikes for smaller work.
- **The checks:** a `commit-msg` hook checks each commit, and `check --range` checks a pull request in CI. A GitHub
  workflow is included, with its actions pinned by commit.
- **The commands:** `init`, `new`, `check`, `status`, `doctor`, `close`, `approve` and `upgrade`.
- **Verified approvals:** with SSH keys listed in `.epicure/approvers`, CI refuses an approval that no listed key signed.
  `.epicure/owners` controls who may change that list.
- **Split projects:** work items can stay in a private repository while the code is public. Repositories may use SHA-1 or
  SHA-256 commits.
- **Licence:** Apache-2.0. `init` and `upgrade` put the text in `.epicure/LICENSE`. It covers epicure's own files, not the
  project's.

This is a 0.x version: a minor version may change what a rule accepts or refuses, and this file says when one does.
`docs/1.0.md` lists what 1.0 will promise.
