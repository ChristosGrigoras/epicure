---
id: GOV-002
title: Decisions are recorded
---

# GOV-002 Decisions are recorded

## Requirement

A decision that shapes the project beyond a single task is recorded as an architecture decision record
(ADR) in `docs/adr/`, in the same change that acts on it or before. This covers at least:

- adding, removing or replacing a dependency;
- adding a top-level folder;
- adding a new component (a service, a package, a tool the project ships).

An ADR is one markdown file, `docs/adr/ADR-<NNNN>-<slug>.md`, with front matter `id`, `status`
(`proposed`, `accepted`, `rejected` or `superseded`), `title` and `date`. It states the context, the
options considered, the decision and its consequences. A human sets `status: accepted`, with
`approved_by` and `approved_on`, best with `epicure approve <ADR-ID> --cite <ID>`, in a signed commit.

## Why

Dependencies and structure are the decisions that are cheapest to make and most expensive to undo. An
agent adds a library in seconds because it solves the problem in front of it; the project then carries
it for years. Writing the ADR forces the question "what else could we have done, and what does this
cost?" to be asked once, and leaves the answer where the next person, or agent, will find it.

## Exceptions

- Updating a dependency within the version range already allowed needs no ADR, but changing the
  watched file still triggers the check; cite the ADR that introduced the dependency.
- Quick lane and spikes are not exceptions: a spike may try out a dependency, but adopting it on `main`
  needs an ADR.

## How it is checked

`epicure check` looks at a range of commits (in CI, a pull request's commits). If the range changes
a watched dependency file, an ADR must count: its status is `accepted` at the tip of the range, and it is
either changed in the range (a file in `docs/adr/`) or cited by ID in a commit message of the range. A
`proposed`, `rejected` or `superseded` ADR does not count, nor does one whose front matter cannot be read. An
ADR proposed and then accepted inside the same range counts. The refusal names each ADR it found and its status.

Watched files are listed under `[decisions] watch` in `.epicure.toml` (`pyproject.toml`, `package.json`,
`Cargo.toml`, `go.mod`, `requirements*.txt` and similar; `epicure init` fills it from what the project
uses). This check runs in CI only; a single commit is too small a unit to judge.

With `.epicure/approvers`, CI also refuses an ADR acceptance whose commit is not signed by a listed key,
as for plan approvals (GOV-004, ADR-0006). `[approvals] mode` applies to both (ADR-0014).

Not checked, and left to review:

- whether the ADR is actually about the dependency: a typo fix in an unrelated ADR that is already
  `accepted` still passes;
- new top-level folders (GOV-003 refuses them until the allowlist is changed, which reviewers should
  treat as needing an ADR) and new components.

## When a range is refused

Write an ADR for the change (`epicure new adr "<title>"`) and add it to the pull request, then have a human
accept it: `epicure approve ADR-NNNN --cite <ID>`. Or cite, in one of the commit messages, an accepted ADR that
already covers the dependency; if the one you cited was superseded, cite the ADR that replaced it.
