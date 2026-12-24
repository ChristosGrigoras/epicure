# Adopting epicure

You need git, Python 3.11 or newer, a project whose `origin` you can push to (IDs are handed out through
a branch there), and a copy of epicure: `git clone https://github.com/ChristosGrigoras/epicure.git ~/epicure`.

1. In your project, run `python3 ~/epicure/kit/epicure.py init`. It is safe to run again and never
   overwrites your files.
   If the project already has a `commit-msg` hook, `init` leaves it alone and prints a `note` with the
   line to add to it; that is not a failure.
2. Review `.epicure.toml`: `[workspace] root` lists what may sit at the root (filled from what is there
   now), and `[decisions] watch` lists the dependency files that need an ADR when they change.
3. Commit the setup under a plan, as in [Getting started](../README.md#getting-started), and push it. If the
   project already has a backlog or plan documents, see [beside an existing backlog](#beside-an-existing-backlog).
4. Make CI the gate. CI (`.github/workflows/epicure.yml`) runs `epicure check --range` on every pull
   request; the hook can be skipped with `--no-verify`, CI cannot. In your branch protection settings for
   the main branch, mark the "epicure / check" status check as required.
5. Everyone who clones the repo runs `python3 .epicure/epicure.py init` once, to install the hook.
6. Have CI check *who* approved, with [signed approvals](approvals.md).

## Beside an existing backlog

A project that already tracks work in an issue tracker, a backlog file or a `docs/plans/` folder does not
have to move any of it.

- **Old work stays where it is.** epicure governs new commits, so nothing already done needs an item.
- **New work gets items in `work/`.** The first plan can be "Adopt epicure". A plan
  that already exists as a document is not copied: the plan item says what is built, and links to the
  document for the detail.
- **An issue or ticket is linked, not replaced.** Put its link in the item's body. The ID in `work/` is what
  commits cite.
- **Your commit prefixes stay.** `T-0042: feat: add the parser` passes; the ID only has to come first.
- **Two folders is fine.** `work/` holds epicure's items with their front matter; the old folder keeps
  whatever it held. Move an old plan into `work/` only when it is about to be built, so it gets an ID and
  an approval.

## Day to day

All commands are `python3 .epicure/epicure.py <command>`; [Commands](commands.md) lists them.

- **Plan first.** `new plan "<title>"`, write it, and have a human approve it (`approve <ID>` with
  verified approvals).
- **Build in tasks.** `new task "<title>" --parent P-0001`; every commit starts with its ID,
  `T-0002: what changed`, and the task is set to `done` in the commit that finishes it. Commit a new task
  while it is `open` first: a task created and closed in the same commit is refused.
  Keep your own commit prefixes after the ID: `T-0002: feat: add the parser` passes. The ID has to come
  first.
- **Small things skip the plan.** A bug fixed with a test that reproduces it: `new bug`, with `lane: bug`.
  A one-file change with no new behaviour: a task with `lane: quick` and a one-line plan.
- **Record decisions.** A new dependency, top-level folder or component: `new adr "<title>"`, accepted by
  a human.
- **See what is open.** `status` lists the unfinished items by status, and ends with "Possibly stale" for an
  approved plan whose tasks are all done, a feature whose plans are all done, or an open task under a
  finished plan. It is a hint to look, and changes nothing.
- **When something looks wrong, run `doctor` first.** A commit that was never checked, a CI run that fails on
  a file that is there locally, a missing `epicure/ids`: `doctor [--offline]` prints one line per check
  (`ok`, `warn`, `missing` or `skipped`) with the command that fixes each one. In a split project it also
  checks that `EPICURE_WORK` points to the work repo. It changes nothing, and exits 1 when something is
  `missing`.
- **Close with the command.** `close <ID>` sets the item to `done`, ticks its "Done when" boxes and prints each,
  then gives the commit subject. Write the criteria before you run it: it ticks what is there. It refuses an
  item that is already closed or a plan with unfinished tasks, and warns when a `lane: bug` bug has no test in
  its history. That commit is the last that can cite the item, so put anything else that mentions the close in
  it. `close <ID> --dropped` drops an item instead.
- **If the plan turns out wrong,** stop, amend it, set it back to `proposed`, and get it approved again.
