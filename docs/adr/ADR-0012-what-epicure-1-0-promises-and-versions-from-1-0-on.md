---
id: ADR-0012
status: accepted
title: "What epicure 1.0 promises, and versions from 1.0 on"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0012 What epicure 1.0 promises, and versions from 1.0 on

<!-- GOV-002: a human sets status: accepted, approved_by and approved_on. -->

## Context

ADR-0011 numbers versions below 1.0: the minor version goes up when a rule or check accepts or refuses something
it did not before. It says nothing about 1.0 itself. A project that pins epicure cannot tell what may change
under it, or when epicure is finished enough to rely on.

Whatever 1.0 promises has to be something a pin can rely on: a pinned project's CI that passes today must
keep passing on a later 1.x. It must also leave room to fix things, such as making a refusal clearer or adding
a command.

## Options

### Option A — Promise everything a project can see

- ✅ Simple to state: nothing visible changes within 1.x.
- ❌ Freezes refusal wording, `status` and `doctor` output, and the templates. Every clearer message becomes a
  major version, so fixes wait or majors pile up.

### Option B — Promise the interfaces a project builds on, as listed in `docs/1.0.md`

- ✅ Covers what a pinned project's CI and scripts depend on: the rules, the commands, options and exit codes,
  the config keys, the front matter, the formats in git, the rule or decision ID a refusal starts with, and
  upgrades from any public tag, 0.3.0 and on.
- ✅ Leaves wording, human-facing output and templates free to improve.
- ❌ A script that parses refusal text or `status` output can break in a minor version. The document says
  so, and points such scripts to the ID a refusal starts with, and to a `--json` option if one is needed.

### Option C — Tag no 1.0; stay on 0.x

- ✅ No promise to keep.
- ❌ Adopters never learn what is stable, which is the problem this decision is for.

## Decision

Option B. `docs/1.0.md` lists what 1.0 promises, what must be true before 1.0 is tagged, and what stays a
review question for good. From 1.0:

- The major version goes up when anything promised changes or is removed, or when a rule refuses something it
  accepted.
- The minor version goes up for a new command, option or config key, or when a rule refuses less. The
  changelog names each loosening.
- The patch version goes up for fixes and docs that change nothing promised.

Below 1.0, ADR-0011 still applies. 1.0 is tagged only when every line of "Before 1.0" in `docs/1.0.md` is
ticked; a change to that list or to the promise is made by amending this ADR.

## Consequences

- Refusals must keep starting with their rule or decision ID, and a test holds that.
- Projects can read `docs/1.0.md` to see what they may depend on now, even before 1.0.

## Conditions for 1.0

A reader must be able to check each condition from public evidence. "Before 1.0" in `docs/1.0.md` tracks them:

- Two public projects not run by the maintainer, at least one of them split, have each upgraded from one public tag to
  a newer one, with links. The maintainer's own projects do not count.
- Bugs reported from those projects are closed, or declined with a reason.
- No rule changed what it accepts or refuses in the last two minor versions, as the public changelog shows.
- Every "not checked" line in the standard is either checked or listed as left to review.
- The upgrade test covers every public tag from 0.3.0 on.
- This ADR is accepted with the maintainer's signature in the public repository.

The upgrade promise starts at 0.3.0, the first public tag.

1.0 therefore depends on adoption by others, so it may take a long time. The alternative, counting the maintainer's own
projects, would be quicker but would prove less.
