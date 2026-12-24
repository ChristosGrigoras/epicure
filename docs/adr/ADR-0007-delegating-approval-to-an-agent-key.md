---
id: ADR-0007
status: accepted
title: "Delegating approval to an agent key"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0007 Delegating approval to an agent key

## Context

ADR-0006 has CI check that approvals are signed by a key in `.epicure/approvers`. Some projects will
want an agent to approve on a person's behalf, for example in private or low-risk work. There are three ways:

1. The agent signs with the maintainer's key: every approval then looks like the maintainer's, so the
   record no longer tells the truth.
2. The agent gets **its own key**, listed separately: the record shows which key approved.
3. Approval stays with a person, and the lanes for small changes do the rest. This is the default, and it needs nothing
   new.

This decision is about the second, for projects that choose it.

With ADR-0006 alone, every listed key has the same power. An agent key could therefore also change
`.epicure/approvers`: add keys, or remove the maintainer's. Delegating approval must not delegate control
of who may approve.

Requirements:

1. **Truthful record:** an approval shows which key signed it, and `approved_by` says the same.
2. **Control stays with owners:** only an owner's key may change who may approve.
3. **Revocable:** removing the agent's line ends the delegation.
4. **Compatible:** a project with only `.epicure/approvers` works as in ADR-0006.

## Options

### Option A — a second file, `.epicure/owners`

`.epicure/owners`, in the same `allowed_signers` format, lists the keys that may change the two files.

- An approval or ADR acceptance needs a key in `approvers` or `owners`.
- A change to `.epicure/approvers` or `.epicure/owners` needs a key in `owners`, as it was before the
  commit. Without an `owners` file, a key in `approvers` is needed, as in ADR-0006 (requirement 4).
- ✅ Plain to read: who controls, who approves. Git's own format; nothing new to parse.
- ❌ Two files to keep.

### Option B — mark roles inside `.epicure/approvers`

Put a role in each line, for example in the principal (`owner:alice@example.com`).

- ✅ One file.
- ❌ Overloads git's format with epicure's meaning; a typo in a principal silently changes a role.

## Decision

**Option A**, and:

1. **The agent's key** is made by the agent (`ssh-keygen`, often with no passphrase, so any agent
   working in that shell can use it). Its principal names it as an agent, for example
   `claude-agent@example`. The maintainer decides to list it in `.epicure/approvers`; it is never in
   `owners`.
2. **`epicure approve --key <public key>`** signs with that key instead of `user.signingkey`, so an agent
   can sign as itself without changing the maintainer's git settings.
3. **`approved_by` is written from the signing key's principal** in `approvers` or `owners` (for example
   `claude-agent@example`), not from `git config user.name`, which an agent shares with the maintainer.
4. **The AGENTS.md section** keeps "never run `epicure approve`" as the default. A project that delegates
   says so in its own part of `AGENTS.md`, outside epicure's markers, naming the key and what the agent may
   approve.

## Consequences

- Delegation is a project's choice, and off until an owner lists an agent's key. The agent can then approve plans and
  accept ADRs, and the record shows that it did. It cannot change who may approve.
- Delegating to the agent that builds removes the separation GOV-004 is for: the builder approves its own plan. A project
  that needs that separation should not delegate.
- **epicure's own repository does not delegate.** Its `approvers` and `owners` list only the maintainer's keys, so every
  approval there is the maintainer's own signature.
- ADR-0006 is amended by this decision; its other parts stand.
