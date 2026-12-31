# Commands

All are run as `python3 .epicure/epicure.py <command>`.

| Command | Does |
|---------|------|
| `new <type> "<title>" [--parent ID]` | Creates a work item (`epic`, `feature`, `plan`, `task`, `spike`, `bug`) or an `adr`, with the next ID |
| `check` | Checks the work items in `work/` |
| `check --commit-msg FILE` | Checks one commit message (the hook) |
| `check --range BASE..TIP [--into-main]` | Checks every commit in a range (CI) |
| `init` | Sets epicure up in a repo, or fills in what is missing |
| `status [--all]` | Lists the unfinished work items by status, and flags statuses that look stale; changes nothing |
| `doctor [--offline]` | Checks the setup of this checkout (hook, config, files CI needs, `epicure/ids`, approvers, approval mode, version) and names the fix for each problem; changes nothing |
| `close <ID> [--dropped]` | Sets an item to `done` (or `dropped`), ticks its "Done when" boxes and prints the commit subject; refuses what the rules would refuse later |
| `--version` | Prints the version of this copy of epicure |
| `upgrade` | Replaces the repo's `.epicure/` with the epicure being run; run it from the newer epicure |
| `approve <ID> [--cite ID] [--key PATH]` | A human approves a plan or accepts an ADR, in a signed commit; see [Verified approvals](approvals.md) |
