---
id: ADR-0009
status: accepted
title: "Point a code repo at its work repo with a committed URL and an EPICURE_WORK override"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0009 Point a code repo at its work repo with a committed URL and an EPICURE_WORK override

## Context

A code repo in a split setup must know where its work repo is. CI needs that location from a committed file,
since no one's local path exists there. A developer's local checkout may sit somewhere else. The committed
file must carry no private content.

## Options

### Option A: a committed file holding the work repo's remote URL only

- ✅ CI can find the work repo; the URL names the private repo and reveals nothing in it.
- ❌ A developer whose checkout sits elsewhere has no way to point at it, unless a second mechanism exists.

### Option B: an environment variable only

- ✅ Flexible for each checkout.
- ❌ CI would need the variable set in every run; nothing in the repo says where the work repo is.

## Decision

**Both.** A committed file holds the work repo's remote URL, which CI needs. The environment variable
`EPICURE_WORK` overrides the local path for each checkout. The URL shows only the private repo's name,
which is acceptable.

## Consequences

- `epicure init --work-repo PATH` writes the URL into `.epicure.toml` as `[work] remote`, and a hook that knows PATH.
- Without a checkout of the work repo, a local commit goes through and says it was not checked. CI still checks it.
- CI needs read access to the work repo. A pull request from a fork gets none, so it is reported as not checked.
