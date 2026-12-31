# epicure

The name combines *epic* and *cure*: a cure for epic chaos.

It also borrows from Epicurus (341–270 BC, born on Samos, Greece), who taught in his Garden in Athens, Greece. For him
the good life meant freedom from pain and from disturbance of the mind (*ataraxia*), reached by keeping one's needs
simple. The Stoic Epictetus (c. 50–c. 135 AD), born enslaved in Hierapolis (in today's Turkey) and later a teacher in
Nicopolis, Greece, belonged to a rival school but sought the same calm by another route: *"Some things are within our
control, and some things are not."*

What an AI agent does during a run is not within your control. What enters your repository is. epicure keeps the rules
for that part simple and enforces them.

**Version:** 0.5.0

## What it is

epicure is a short set of rules kept in your repository, and a small tool that enforces them for everyone who
contributes: people and AI agents alike.

Every commit names the task it belongs to. Every task belongs to a plan. A plan is built only after a person has
approved it.

None of this is new. It is established project management (epics, plans, tasks, sign-off) and established software
engineering practice (traceability, recorded decisions, review before merge, automated checks), kept in the repository
and enforced by git, so that it holds when the work is done by agents.

## What it looks like

```console
$ git commit -m "improve code"
epicure: GOV-001: the commit message must start with a work item ID and ': ', like 'T-0042: what changed'; got 'improve code'. …

$ git commit -m "T-0001: add dark mode"
epicure: GOV-004: T-0001 belongs to plan P-0001, which is proposed, not approved. …

# the approver reads the plan and signs it with their SSH key
$ python3 .epicure/epicure.py approve P-0001

$ git commit -m "T-0001: add dark mode"
[main 3f2a9c1] T-0001: add dark mode
```

An agent may write a plan, but it cannot approve one: approval is a signature made with an SSH key listed in
`.epicure/approvers`, and CI verifies it.

## Getting started

Requirements: git 2.38 or newer, a git remote (GitHub or another host) and Python 3.11 or newer. No server or account is needed.

```sh
git clone https://github.com/ChristosGrigoras/epicure.git ~/epicure
cd your-project
python3 ~/epicure/kit/epicure.py init
```

`init` writes the rules into `AGENTS.md`, which many agents read on their own, and installs a commit hook and a CI
check. Everyone who clones the repository runs `python3 .epicure/epicure.py init` once to install the hook.

**List your key.** Approvals are signed with an SSH key. Tell git to use yours, and list its public half as an approver:

```sh
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519.pub
echo "you@example.com $(cut -d' ' -f1,2 ~/.ssh/id_ed25519.pub)" > .epicure/approvers
```

Without `.epicure/approvers`, epicure checks that a plan is marked approved, but not by whom. A project can also say whether only
people may approve, or agents with a key of their own too: see [Verified approvals](docs/approvals.md).

**Commit the setup** under a first plan:

```sh
python3 .epicure/epicure.py new plan "Adopt epicure"    # prints work/P-0001-adopt-epicure.md
git add -A
git commit -m "P-0001: adopt epicure"
```

**Make a plan, approve it, build.** You or your agent creates the plan:

```sh
python3 .epicure/epicure.py new plan "Dark mode"        # prints work/P-0002-dark-mode.md
```

Write the plan in that file, set its `status` to `proposed`, and commit it as `P-0002: propose dark mode`. Then the
approver reads it and signs, and the work can start:

```sh
python3 .epicure/epicure.py approve P-0002
python3 .epicure/epicure.py new task "Add dark mode" --parent P-0002    # prints work/T-0001-add-dark-mode.md
```

Commits for that task start with `T-0001: `.

**Make the rules binding.** The hook can be skipped; CI cannot, once the "epicure / check" status check is required on the
main branch. [Adopting epicure](docs/adopting.md) covers this, existing backlogs and daily use.

## The rules

**GOV-001: Every change traces to a work item.** Each commit message starts with a work item ID, and the item has a
file in `work/`. `T-0007: add dark mode` is accepted; `improve code` is not. Any line can later be traced to the reason
it was written.

**GOV-002: Decisions are recorded.** Adding or replacing a dependency, a top-level folder or a component requires an
accepted decision record (ADR) in `docs/adr/`. Each dependency is a long-term cost and risk, and agents add them
readily, so the decision and its reason must be on record.

**GOV-003: The workspace stays tidy.** Only the entries listed in the configuration may sit at the top of the
repository; temporary output belongs in an ignored folder. This prevents stray debug files and partial copies from
accumulating.

**GOV-004: Plan before build.** Every task belongs to a plan that a person approved by signing it with their SSH key.
No one marks a plan as approved by hand. If the work shows that the plan is wrong, the plan is amended and approved
again. The person decides what is built; the agent decides how.

Smaller changes have lighter paths:

- **Quick lane:** a change to one file, with no new dependency and no change in behaviour, needs only a one-line plan
  in the task.
- **Bug lane:** a bug fixed together with a test that reproduces it needs no plan.
- **Spike:** a time-boxed exploration; only its written conclusion reaches the main branch, never its code.

The commit hook checks each commit as it is made; CI checks each pull request as a whole.

## Where things live

```
work/P-0001-dark-mode.md        a plan
work/T-0001-add-dark-mode.md    a task under that plan
docs/adr/ADR-0001-....md        a decision and its reason
```

Everything is plain text in git. The reason behind any line of code can be found with `git blame`.

epicure is designed for parallel work. IDs are reserved on the git remote, so many people and agents can create work
items at the same time, on separate branches, without collisions. Each item is a separate file, which keeps conflicts
rare.

## For audits

Every change points to a work item, and every approved plan to the key that signed it. With approvers listed in
`.epicure/approvers`, an agent cannot forge a signature, and once the epicure check is a required status check on the main
branch, CI refuses work built on an unsigned plan. The git history serves as the audit trail; no separate system is needed.

A signature is as strong as the protection of its key: an agent working in your shell can use a key that is loaded without
confirmation. [Verified approvals](docs/approvals.md) says how to prevent that.

Where plans must remain private while the code is public, work items can be kept in a
[separate repository](docs/split-projects.md).

This is consistent with the direction of regulation such as the EU AI Act, whose central requirements include human
oversight (Article 14) and record-keeping (Article 12). epicure does not by itself make anyone compliant, and the Act's
obligations mainly concern high-risk AI systems. It does, however, give teams that use AI agents a concrete practice
for both: a person approves before an agent builds, and the record of who approved what is kept with the work.

## Beyond code

epicure requires git, not code. Documentation, infrastructure and data can be governed in the same way: whatever an
agent changes in a repository falls under the same rules. In this sense, epicure extends the discipline of software
engineering to work that has rarely had it.

## Works alongside

- **AGENTS.md** states the rules for agents; epicure enforces them.
- **Spec Kit** and similar tools help write the plan; epicure checks that a person approved it before work starts.

## Further reading

- Guides: [adopting epicure](docs/adopting.md), [commands](docs/commands.md), [verified approvals](docs/approvals.md),
  [split projects](docs/split-projects.md), [upgrading](docs/upgrading.md)
- The standard: [`standard/`](standard/)
- The decisions behind epicure: [`docs/adr/`](docs/adr/)
- What version 1.0 will promise: [`docs/1.0.md`](docs/1.0.md)

## About

epicure is designed and maintained by [Christos Grigoras](https://github.com/ChristosGrigoras).

It governs its own development: every change to this repository is traced to a work item, and every plan is
approved under the rules it describes. [Releasing epicure](docs/releasing.md) is for its maintainers.

To report a bug or suggest a change, see [Contributing](.github/CONTRIBUTING.md). To report a vulnerability, see
[Security](.github/SECURITY.md).

License: Apache-2.0. See [`LICENSE`](LICENSE).
