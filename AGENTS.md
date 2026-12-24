# epicure — agent instructions

This repo builds a governance standard and its enforcement tool, and is governed by it: its own copy of
epicure in `.epicure/` checks every commit (the `commit-msg` hook) and every pull request (CI). A human
maintainer reviews every change.

<!-- epicure:start (written by epicure init; edit outside these markers, not inside) -->
## How work is done here (epicure)

This project follows the epicure rules. `epicure check` enforces them in the `commit-msg` hook and in
CI, and refuses a change that breaks one, naming the rule. Run the tool with
`python3 .epicure/epicure.py`.

**GOV-001 Every change traces to a work item.**
Every commit message starts with a work item ID: `T-0042: <what changed>`. The item has a file in
`work/`; tasks, bugs and spikes must be `open`. Never invent an ID: create items with
`epicure new <type> "<title>" --parent <ID>`.
Close an item with `epicure close <ID>`: it sets `status: done`, ticks the boxes under "Done when" and prints
the commit subject. That commit is the last one that can cite the item, so anything else that mentions the
close, such as a line in `AGENTS.md`, goes in it.

**GOV-002 Decisions are recorded.**
Adding or replacing a dependency, a top-level folder or a component needs an ADR in `docs/adr/`
(`epicure new adr "<title>"`), in the same pull request or before.

**GOV-003 The workspace stays tidy.**
Only the entries listed under `[workspace] root` in `.epicure.toml` may sit at the root. Put throwaway
output in a gitignored folder such as `.scratch/`.

**GOV-004 Plan before build.**
Build only from a plan a human has approved: every task and bug has an approved plan as its `parent`.
Never set `status: approved`, `approved_by` or `approved_on` yourself, never run `epicure approve`, and
never sign commits for a human: approvals are signed with the approver's key and checked in CI. If building shows the plan is
wrong, stop, amend the plan, set it back to `proposed` and ask for approval again.
- *Quick lane:* a change to one file, with no new dependency and no behaviour change, may mark its task
  `lane: quick` and give a one-line plan in the task instead of a plan document.
- *Bug lane:* a bug fixed with a test that reproduces it may mark itself `lane: bug` instead of having a
  plan. CI refuses it unless a commit citing the bug changes a test file. Give the bug its lane when you
  create it; a lane added to an existing item counts only from the next commit.
- *Spike:* time-boxed exploration that answers a question a plan needs. Only its written answer, in its
  own work item file, reaches `main`; its code never does.

### Work items

One file per item in `work/`, named `<ID>-<slug>.md`, starting with flat `key: value` front matter: no
lists, no nesting, no inline comments, and quotes around values that contain `:` or `#`.

| Prefix | Type | Notes |
|--------|------|-------|
| `E` | epic | a large outcome, split into features |
| `F` | feature | a user story: "As a *who*, I want *what*, so that *why*", plus acceptance criteria |
| `P` | plan | what is built and how; needs human approval |
| `T` | task | a unit of building, with acceptance criteria |
| `S` | spike | time-boxed exploration; output is an answer |
| `B` | bug | what happened, what was expected, how to reproduce |

`parent` says where an item belongs; IDs never encode the hierarchy.
<!-- epicure:end -->

## Specific to this repo

- The full rules are in `standard/`; decisions are in `docs/adr/`.
- The kit is stdlib-only Python 3.11+; any third-party runtime dependency needs an ADR first (ADR-0002).
- This repo runs its vendored copy, `.epicure/epicure.py` and `.epicure/templates/`, not `kit/` and
  `templates/` directly. A change to the kit takes effect here only when it is copied into `.epicure/`,
  in a commit of its own, like any project upgrading (ADR-0002).
- After a change in `kit/`, run `python3 tests/update_manifest.py`, then `python3 kit/epicure.py upgrade`. `upgrade` leaves
  templates alone, so copy a changed file in `templates/` to `.epicure/templates/` by hand.
- Run the tests with `python3 -m pytest tests`, with bytecode writing on, as CI does (`PYTHONDONTWRITEBYTECODE` unset).
- After cloning, run `python3 .epicure/epicure.py init` once to install the hook.
- Throwaway output goes in `.scratch/` (gitignored).
- **Only the maintainer approves.** An agent never runs `epicure approve` and never signs with any key, even when asked to
  get something approved. It sets the plan or ADR to `proposed`, pushes the branch, and gives the maintainer the commands
  to run. A change to `.epicure/approvers` or `.epicure/owners` is the maintainer's to sign too; an agent may only draft it.
- Merge pull requests with a merge commit: a squash drops the signatures.
- No co-author lines in commit messages or pull requests, for people or for AI tools.

## Current state

- epicure is at **v0.4.0** (`python3 .epicure/epicure.py --version`). 0.3.0 was the first public version.
  `python3 .epicure/epicure.py status` lists the open work.
- Commands: `check`, `new`, `init`, `upgrade`, `approve`, `status`, `doctor` and `close`.
- P-0001 is approved and ADR-0001 to ADR-0013 are accepted, each in a commit signed by the maintainer.
- ADR-0011 numbers versions; ADR-0012 and `docs/1.0.md` say what 1.0 will promise and what must be true before it is
  tagged; ADR-0013 is the licence.
