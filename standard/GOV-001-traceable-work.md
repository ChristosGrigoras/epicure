---
id: GOV-001
title: Every change traces to a work item
---

# GOV-001 Every change traces to a work item

## Requirement

Every commit message starts with the ID of a work item, a colon and a space:

```text
T-0042: refuse commits with unknown IDs
```

- The ID must have exactly one file in `work/`, named `<ID>-<slug>.md`, whose `id` field matches.
- The item must be in a status that allows work on it:

| Type | May be cited while |
|------|--------------------|
| task, bug, spike | `open` |
| plan | `draft`, `proposed` or `approved` (writing and approving a plan is work too) |
| epic, feature | any status except `done` and `dropped` |

- The status is read as it was **before** the commit, so the commit that closes a task (`open` → `done`)
  may cite it. An item the commit itself creates is read as it is after the commit.
- IDs are never invented. They come from `epicure new` (ADR-0001); an ID with no file is refused.

Other IDs may be mentioned anywhere in the message body; only the leading one is checked.

Anything after the ID and `": "` is the project's own. A project that writes conventional commits keeps its
prefix: `T-0042: feat: refuse commits with unknown IDs`. The ID has to come first (`feat: T-0042: ...` and
`feat(T-0042): ...` are refused), because the check reads the start of the subject.

## Why

A change with no work item has no recorded reason. Months later nobody can say why it was made, what
it was meant to achieve, or whether it was finished. Agents make this worse: they produce many small
changes quickly, and without a required ID they cite nothing, or cite an ID that sounds right but does
not exist.

Requiring the item to be open stops work from piling onto things already declared finished or abandoned.
If a `done` task needs more work, that is a new task or a bug.

## Exceptions

- **Merge commits** that only join their parents, or only resolve conflicts between them, need no work item: each commit
  they bring in is checked. A merge commit that changes anything else, or drops what one side brought, is checked like any
  other commit, by every rule. Approvals and approver lists are checked in every merge commit (GOV-004).
- **Quick lane and spikes** still need a work item; they are exceptions to GOV-004, not to this rule.

## How it is checked

`epicure check` reads every file in `work/` and refuses a commit whose message:

- does not start with `<ID>: `;
- cites an ID with no file, or with more than one file;
- cites an item whose type and status are not allowed above.

It runs in the `commit-msg` hook on each commit, and in CI on every commit of a pull request.

For a merge commit, `epicure check` lets git make the same merge again and compares the two. A file that differs, and was not in
conflict, is the merge's own change. This needs git 2.38 or newer: with an older git the hook lets the merge through and says
so, and the range check refuses it.

Not checked, and left to review: what a merge commit does inside a file that was in conflict.

## When a commit is refused

- **No ID or unknown ID:** find the item the change belongs to in `work/`, or create one with
  `epicure new`. Do not make up an ID.
- **Item done or dropped:** create a new task or bug for the further work.
- **Closing an item:** run `epicure close <ID>`. It sets `status: done` (or `dropped` with `--dropped`), ticks the
  boxes under "Done when" or "Acceptance criteria", and prints the commit subject. It refuses an item that is
  already closed, and a plan, epic or feature with an unfinished child. For a `lane: bug` bug it warns when no
  commit citing the bug changes a test, because CI will refuse the close until one does. The closing commit is
  the last that can cite the item, so any other line that mentions the close, such as one in `AGENTS.md`,
  belongs in it.
- **Task not yet open:** its plan is not approved yet; see GOV-004.
