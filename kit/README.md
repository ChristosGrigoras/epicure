# kit/

The `epicure` command: stdlib-only Python 3.11+, laid out as ADR-0004 decides. `epicure init` copies these
files into a project's `.epicure/`, and the project runs that copy; `epicure upgrade` replaces that copy
with a newer one.

| File | What |
|------|------|
| `epicure.py` | The entry: checks `MANIFEST`, then runs the command. Re-exports the public names, so `import epicure` works |
| `_epicure/frontmatter.py` | Reads the flat `key: value` front matter (ADR-0002) |
| `_epicure/work.py` | Work items: types, statuses, reading `work/` from disk or from a commit |
| `_epicure/git.py` | Running git |
| `_epicure/config.py` | `.epicure.toml` |
| `_epicure/rules.py` | The checks for GOV-001 to GOV-004 |
| `_epicure/ranges.py` | `check --range`: every commit in a range, as CI runs it |
| `_epicure/merges.py` | What a merge commit changes itself, for the hook and `check --range` (GOV-001) |
| `_epicure/ids.py` | Allocating IDs from the `epicure/ids` branch (ADR-0001) |
| `_epicure/items.py` | `epicure new`: templates and item files |
| `_epicure/init.py` | `epicure init` |
| `_epicure/approvals.py` | `check --range`: approvals signed by a listed key, list changes by an owner (ADR-0006, ADR-0007) |
| `_epicure/people.py` | The approval mode, and which listed keys are people's (ADR-0014) |
| `_epicure/approve.py` | `epicure approve`: a signed approval commit, with `--key` for a delegated key (ADR-0006, ADR-0007) |
| `_epicure/upgrade.py` | `epicure upgrade`: replaces a project's copy as a whole (ADR-0005) |
| `_epicure/cli.py` | The command line |
| `MANIFEST` | sha256 of each code file. epicure refuses to run when its code does not match, as after a partial upgrade |
| `LICENSE` | The Apache-2.0 text, the same as at the root. `init` and `upgrade` copy it with the code (ADR-0013) |

No file here may pass 300 lines; split it along a seam instead (ADR-0004). After changing any code file,
run `python3 tests/update_manifest.py`. The tests fail while `MANIFEST` is stale, a file is over the
limit, or this repo's `.epicure/` differs from `kit/`.
