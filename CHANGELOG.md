# Changelog

Projects pin a version of epicure; every change to a rule or check is listed here.

## Unreleased

## 0.8.0 - 2026-12-31

**Security fix for split projects.** Versions 0.4.0 to 0.7.0 are affected: someone who could push any branch to the work repo
could make a plan or an ADR count as approved without an approver's signature. Upgrade the work repo, whose copy of epicure does
the check, and protect its main branch (`docs/split-projects.md`). Unsplit projects are not affected in this way.

- **Refuses more, in split projects:** a refused change of the approver lists or of `[approvals] mode` takes no effect. Only a key
  that could change the lists before it can settle it, in a commit that changes the same lists (ADR-0016). Before, the key that the
  refused change brought in could.
- **Refuses less, in split projects:** an owner whose key a refused change took out can settle it.
- If your work repo has settled a refused change with a key that the change brought in, the code repo's check refuses it after the
  upgrade. "When a change of the approver lists was refused" in `docs/split-projects.md` says what to do.

## 0.7.0 - 2026-12-31

- **Refuses more:** setting a `lane: bug` bug to `done` needs a commit citing the bug that changed a test, whichever item the
  closing commit cites. Before, a commit citing another item, such as an epic, could close it with no test (B-0003). Bugs that
  are already closed are not affected.
- **Refuses less:** a pull request that only files a `lane: bug` bug, or edits its report, no longer needs a test. Fixing,
  closing or dropping the bug still does (GOV-004, ADR-0015).
- **Refuses less, in split projects:** a work repo accepts the close of a `lane: bug` bug whose test is in the code repo. Set the
  new `EPICURE_CODE` to a checkout of the code repo; without it, the close is refused as before (ADR-0015).
- `init --work-repo` gives a new work repo a CI workflow that checks out the code repo. An existing work repo adds that by hand:
  see "Closing bugs" in `docs/split-projects.md`.
- The workflow templates pin `actions/checkout` 7.0.1 and `actions/setup-python` 7.1.0, because GitHub has deprecated the Node.js 20
  that the older ones use. `upgrade` keeps your workflow and templates and names the ones that differ: copy the new pins from the
  file it names. A self-hosted runner needs version 2.327.1 or newer.

## 0.6.0 - 2026-12-31

- **New setting:** `[approvals] mode` in `.epicure.toml` says who may sign approvals. With `personal`, only keys that are also
  listed in the new `.epicure/people` may; with `delegated`, any listed approver may, an agent's key included. `epictetus` and
  `epicurus` are other names for the two (ADR-0014, `docs/approvals.md`). Without the setting, any listed key may approve, as
  before.
- With a mode set, a change to it or to a list needs the key of a person who controls the lists, and lists that do not fit the
  mode are refused. Adding or changing `.epicure/people` needs an owner's signature even without a mode.
- `doctor` names the mode and the approvers that are not in `.epicure/people`, and `approve` stops before it makes an approval
  that the mode would refuse.
- Upgrade before setting a mode: an older epicure refuses the `[approvals]` section.

## 0.5.0 - 2026-12-27

- **Refuses more:** a merge commit that changes something beyond joining its parents and resolving their conflicts is now
  checked like any other commit, in the hook and in `check --range`. It needs a work item (GOV-001), and an accepted ADR when
  it changes a watched dependency file (GOV-002). Before, such changes were not checked (B-0002).
- That check needs git 2.38 or newer. With an older git, the hook lets merges through and says so, and `check --range` refuses
  them.

## 0.4.0 - 2026-12-24

- **Security fix:** in a project that lists approvers, `check --range` could accept an approval, or a change to the approver
  lists, that no key in force had signed. It now checks every commit in the range, merge commits included, against the lists in
  force. Upgrade if you use `.epicure/approvers`, and see the security advisory.
- After removing a key, bring open pull requests up to date, so that they are checked again (`docs/approvals.md`).

## 0.3.0 - 2026-12-24

First public release.

- **The standard:** four rules, GOV-001 to GOV-004, with a quick lane, a bug lane and spikes for smaller work.
- **The checks:** a `commit-msg` hook checks each commit, and `check --range` checks a pull request in CI. A GitHub
  workflow is included, with its actions pinned by commit.
- **The commands:** `init`, `new`, `check`, `status`, `doctor`, `close`, `approve` and `upgrade`.
- **Verified approvals:** with SSH keys listed in `.epicure/approvers`, CI refuses an approval that no listed key signed.
  `.epicure/owners` controls who may change that list.
- **Split projects:** work items can stay in a private repository while the code is public. Repositories may use SHA-1 or
  SHA-256 commits.
- **Licence:** Apache-2.0. `init` and `upgrade` put the text in `.epicure/LICENSE`. It covers epicure's own files, not the
  project's.

This is a 0.x version: a minor version may change what a rule accepts or refuses, and this file says when one does.
`docs/1.0.md` lists what 1.0 will promise.
