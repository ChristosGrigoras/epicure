# Releasing epicure

For the maintainers of epicure itself.

1. Change `VERSION` in `kit/epicure.py` and `version` in `pyproject.toml` to the same new number
   (a test fails when they differ). The commit cites ADR-0011, because `pyproject.toml` is on the watch list.
2. In `CHANGELOG.md`, rename "Unreleased" to `X.Y.Z - <date>` and add an empty "Unreleased" above it.
3. Regenerate `kit/MANIFEST` (`python3 tests/update_manifest.py`), run `python3 kit/epicure.py upgrade` here,
   and commit the upgraded `.epicure/` on its own.
4. Merge the pull request with a merge commit, so signatures stay in the history. Then tag the merge commit on
   `main` with a signed tag, and push it:
   `git tag -s vX.Y.Z -m "epicure X.Y.Z" && git push origin vX.Y.Z`.

Nothing checks that the changelog was cut; step 2 is a habit.

The GitHub workflows, here and in `templates/`, pin each action to a commit, with its version in a comment. Nothing updates
the pins, so look for newer versions when you make a release.

## What is in the repository

| Folder | What |
|--------|------|
| `standard/` | The numbered rules (GOV-001, GOV-002, …): what each requires and why |
| `kit/` | The `epicure` command, stdlib-only Python: an entry file and small modules (see `kit/README.md`) |
| `templates/` | Work item, ADR, `AGENTS.md` and CI templates that `init` and `new` copy into projects |
| `adapters/` | Per-tool instructions and skills that teach agents the rules (none yet) |
| `tests/` | Tests for the kit: `python3 -m pytest tests` |
| `work/` | This repo's own work items (epicure is governed by itself) |
| `docs/adr/` | This repo's own architecture decisions |
| `.epicure/` | The copy of epicure this repo runs on itself |
