---
id: GOV-003
title: The workspace stays tidy
---

# GOV-003 The workspace stays tidy

## Requirement

Every file and folder that git tracks at the root of the repo is on the project's allowlist. Throwaway
output (scratch scripts, logs, generated reports) goes in a gitignored folder such as `.scratch/`, never
at the root.

The allowlist is `[workspace] root` in `.epicure.toml`. epicure's own entries are always allowed and need
not be listed: `.git/`, `.epicure/`, `.epicure.toml`, `AGENTS.md`, `work/`, `docs/`.

## Why

Agents leave things behind: `test_output.txt`, `notes.md`, `fix_script.py`, a second config file next to
the first. Each is harmless; together they bury the files that matter and make the root a record of every
past session. A short, fixed list of what belongs at the root keeps the project's shape visible, and makes
adding something to it a deliberate act.

## Exceptions

- Untracked and gitignored files are not checked; the rule is about what gets committed.
- Changing the allowlist is allowed in any change; adding a top-level folder to it is a decision under
  GOV-002.

## How it is checked

`epicure check` lists the root entries git tracks at the tip of the range and refuses any that are not
on the allowlist, naming each one. It runs in CI.

## When a change is refused

Move the file into the folder it belongs in, put throwaway output in `.scratch/`, or, if it really
belongs at the root, add it to `[workspace] root` in `.epicure.toml` in the same change.
