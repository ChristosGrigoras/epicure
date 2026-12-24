---
id: ADR-0006
status: accepted
title: "How epicure verifies who approved"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0006 How epicure verifies who approved

## Context

GOV-004 says building starts only from a plan a human approved, and GOV-002 says a human accepts an ADR.
epicure checks the *status* (`approved`, `accepted`) but, without this decision, not *who* set it. An
agent that writes `status: approved` passes both the hook and CI; only the pull request review stands
in the way.

An agent usually runs in the maintainer's shell, with the maintainer's git config and GitHub token, so the commits it
makes carry the maintainer's name. So anything based on
*names* (commit author, `approved_by`, the GitHub account that opened or reviewed a PR) cannot tell the
maintainer from an agent acting for them.

Requirements:

1. **Proof, not a name:** an approval must carry something an agent cannot produce on its own.
2. **Any git host:** checked by `epicure check --range` from the repository alone, like the other rules.
3. **Stdlib only:** Python plus git and the tools git already uses; no API calls from CI.
4. **Opt-in:** a project without approvers set up keeps working, and is told approvals are not
   verified.
5. **Honest about its limit:** it says what it guarantees and what it does not.

## Options

### Option A — a list of approver names

`.epicure.toml` lists who may approve; CI refuses an approval in a commit whose author is not listed.

- ✅ Trivial to build and set up.
- ❌ Fails requirement 1: an agent in the approver's shell commits under the approver's name.

### Option B — signed approval commits, verified against keys kept in the repo

An approver signs the commit that approves (git's own commit signing with an SSH key, `git commit -S`).
The repo lists approvers' public keys in `.epicure/approvers`, in the `allowed_signers` format git already
reads. CI verifies each approving commit with `git verify-commit` against that file.

- ✅ Proof (requirement 1) — as strong as the key's protection: a key that needs a touch (a hardware key)
  or a confirmation per use (`ssh-add -c`) cannot be used by an agent without the human noticing.
- ✅ Works on any host and offline; uses git and `ssh-keygen`, which ship with git (requirements 2, 3).
- ❌ Setup per approver: a signing key, two git settings, a line in `.epicure/approvers`.
- ❌ A key that is in an unlocked agent with no confirmation can be used by an agent; epicure cannot tell.

### Option C — GitHub pull request reviews

CI asks GitHub's API whether a listed approver approved the pull request that contains the approval.

- ✅ No keys; reviewers already use the GitHub UI.
- ❌ GitHub only, and API calls from CI (requirements 2, 3).
- ❌ A solo maintainer cannot approve their own pull request, and an agent holding the maintainer's token
  can review a pull request opened by anyone else.

### Option D — keep relying on pull request review

- ✅ Nothing to build.
- ❌ The gap stays; GOV-004's central promise is checked only by people reading diffs.

## Decision

**Option B.** It is the only option that gives proof rather than a name.

1. **What needs a signature.** In `check --range`, a commit that sets a plan to `approved` or an ADR to
   `accepted`, or changes their `approved_by` or `approved_on`, must be signed by a key listed in
   `.epicure/approvers` as it was *before* that commit. Otherwise CI refuses it, naming the item and how to
   sign.
2. **Protecting the list.** A commit that changes `.epicure/approvers` must itself be signed by a key that
   was listed before it. Creating the file the first time needs no signature; that first commit is the one
   the pull request reviewer must check.
3. **Opt-in.** With no `.epicure/approvers`, nothing changes, and `check --range` prints a notice that
   approvals are not verified.
4. **The hook does not check.** A `commit-msg` hook runs before git signs the commit, so the check is in CI
   only, like GOV-002 and GOV-003.
5. **`epicure approve <ID>`** sets the status, `approved_by` (the name the lists give the key, ADR-0007) and
   `approved_on` (today) on a plan or ADR, and makes the signed commit. It is a command for the human; the `AGENTS.md`
   section tells agents never to run it.
6. **The docs say the limit plainly:** the check proves an approver's key signed; how well that key is
   guarded is the approver's part. They recommend a hardware key or `ssh-add -c`.

## Consequences

- In a project that lists approvers, an agent writes the plan and a human runs `epicure approve`. An agent cannot record
  an approval at someone's word.
- Squash merges on GitHub replace the approver's signature with GitHub's; the check runs on the pull
  request before merging, so it still holds, but `main`'s history no longer shows the signature. Merge
  commits keep it.
- Marking a plan `done` is left unsigned: it records an outcome, not a permission to build.
- Contributors on Windows need git's bundled `ssh-keygen` on their path to verify locally; CI runs on Linux.

## Amended by ADR-0007

ADR-0007 adds `.epicure/owners`, the keys that may change who may approve, so that a project can delegate approval to an
agent's own key without delegating control of the approver list.
