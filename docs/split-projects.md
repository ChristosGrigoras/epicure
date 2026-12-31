# Split projects: work items in a private repo

A public code repo can keep its work items (plans, tasks, ADRs, the vendored `.epicure/`) in a separate
private repo, so nothing private is committed to the public one (ADR-0008, ADR-0009).

## Setup

1. Create the private work repo with a remote, and clone it locally, for example at `../project-work`.
2. In the code repo, run `python3 ~/epicure/kit/epicure.py init --work-repo ../project-work`. It sets up
   the work repo (`.epicure/`, `work/`, `docs/adr/`, the config, `epicure/ids` on its remote), records the
   work repo's URL in the code repo's `.epicure.toml` as `[work] remote`, and installs a hook that runs the
   work repo's copy of epicure. It writes the split CI workflow into `.github/workflows/epicure.yml`.
3. Commit and push the work repo's setup under a plan there, and the code repo's `.epicure.toml` change
   under a work item.
4. In the code repo's CI settings, add two secrets: `EPICURE_WORK_REPO` (`owner/name` of the work repo)
   and `EPICURE_WORK_DEPLOY_KEY` (a read-only deploy key for it).

Each clone of the code repo sets `EPICURE_WORK` to its work-repo checkout if that checkout is not where
`init` found it. Without a checkout, a commit goes through and says `NOT CHECKED`; CI still checks it.

## Day to day

- Items, ADRs and approvals live in the work repo. Create and approve them there: run
  `python3 .epicure/epicure.py new ...` and `approve ...` inside the work repo, not the code repo. Running
  `new` in the code repo would create a work item in the public repo.
- Each code commit starts with its work item's ID and gets an `Epicure-Work: <sha>` trailer. The hook
  writes the trailer, naming the work repo's commit it was checked against. Do not remove it. Commit
  through the hook, not with `--no-verify`: CI refuses a commit without the trailer.
- To finish a task, commit the code while the task is `open`, then close it in one work-repo commit.
  Closing it before citing it is refused, as it is in an unsplit project.
- A pull request from a fork gets no secrets, so CI reports `NOT CHECKED` for it instead of checking it.
  A maintainer with access has to check it before merging.

## Known limits

- A squash merge repeats each squashed commit's trailer. The last one is the state checked, and the
  earlier ones must be in order in the work repo's history.
- Approvals are checked in a split project too. CI reads the approvals in the work repo's history up to
  each commit's trailer (ADR-0006, ADR-0007). The work repo's `.epicure.toml` sets `[approvals] mode`, and the code repo's may
  not (ADR-0014).
