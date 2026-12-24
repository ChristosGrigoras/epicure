# Verified approvals

By default epicure checks that a plan says `approved`, not who wrote it. An agent works in your shell
with your git name, so names cannot tell you apart. To have CI check that a human approved, approvers
sign their approvals with an SSH key (ADR-0006):

1. Tell git to sign with your SSH key, in this repo or globally:
   `git config gpg.format ssh` and `git config user.signingkey ~/.ssh/<your key>.pub`.
2. Add your public key to `.epicure/approvers` (git's `allowed_signers` format), and commit it:
   `echo "you@example.com $(cut -d' ' -f1,2 ~/.ssh/<your key>.pub)" >> .epicure/approvers`. From then on, a
   change to that file must be signed by a key already in it.
3. Approve with `python3 .epicure/epicure.py approve P-0007`, or accept an ADR with
   `approve ADR-0005 --cite P-0007`. It writes the fields and makes the signed commit.

CI then refuses approvals and ADR acceptances not signed by a listed key. This is only as strong as your
key's protection: an agent in the same shell can use a key that is loaded with no confirmation. Use a
hardware key that needs a touch, or `ssh-add -c` so each use asks you first.

A check that already passed is not repeated when a key is removed later. So after removing a key, bring open pull requests up
to date with the main branch, which runs their checks again. GitHub can demand that for every merge: turn on "Require branches
to be up to date before merging" beside the required status checks.

## Owners, and delegating to an agent

Put the keys that control the lists in `.epicure/owners`: then only an owner's key may change `.epicure/approvers` or `.epicure/owners`. To let an
agent approve, give it its own key, with a name that says it is an agent (`claude-agent@example`), and
list it in `approvers`, never in `owners`. It signs with `approve <ID> --key <its key>`; `approved_by` is
the key's name from the list, so the history shows which approvals were delegated. Remove its line to end
the delegation (ADR-0007). Say in your own part of `AGENTS.md` that the agent may approve, and what.
