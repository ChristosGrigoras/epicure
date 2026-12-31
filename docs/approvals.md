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

**List two owner keys,** and keep one of them offline. If every owner key is lost, nobody can change the lists again, by design.

## Say who may approve: `personal` or `delegated`

A listed key says who may approve, but not whether it belongs to a person or to an agent. A project can say that too
(ADR-0014), in `.epicure.toml`:

```toml
[approvals]
mode = "personal"    # only people may approve
# mode = "delegated" # other listed approvers, such as an agent, may approve too
```

People's keys go in `.epicure/people`, in the same format as `.epicure/approvers`.

| | `personal` | `delegated` |
|---|---|---|
| May approve | A key in `approvers` or `owners` that is also in `people` | Any key in `approvers` or `owners` |
| An approver that is not in `people` | Is refused | Counts as an agent, and may approve |

`epictetus` and `epicurus` are other names for `personal` and `delegated`. Without the setting, any listed key may approve.

To set it up:

1. Upgrade epicure first, in a pull request of its own: an older version refuses the `[approvals]` section.
2. List every key that a person signs with in `.epicure/people`. Every key in `.epicure/owners` must be there. Keys are
   compared, not names. Being in `people` gives no power by itself.
3. Set the mode in the same commit, signed by an owner, or by an approver in a project without `.epicure/owners`.
4. Bring open pull requests up to date, so that they are checked again. `doctor` names the mode and any approver that is not in
   `people`.

From then on, a change to the mode or to any of the three lists must be signed by a key that controls the lists and is in
`people`. So an agent cannot change the mode or list itself as a person, in either mode. A change that would leave nobody able to
change the lists is refused.

In a split project, all of this goes in the work repo.

**What `personal` does not prove.** It means that the key is listed as a person's, not that a person was at the keyboard. An
agent that can use a person's key signs as that person, so protect the key as described above. And if an owner lists an agent's
key in `people`, that agent can approve; the signed commit shows who listed it.
