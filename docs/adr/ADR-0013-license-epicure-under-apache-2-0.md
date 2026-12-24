---
id: ADR-0013
status: accepted
title: "License epicure under Apache-2.0"
date: 2026-12-24
approved_by: christos-grigoras
approved_on: 2026-12-24
---

# ADR-0013 License epicure under Apache-2.0

<!-- GOV-002: a human sets status: accepted, approved_by and approved_on. -->

## Context

Without a licence, nobody may use, copy or change it. `init` copies epicure's
code and templates into each project that adopts it, so the licence must suit projects of any kind, closed ones
included, and must be clear about what it covers there. Companies that adopt it look for an explicit patent grant.

## Options

### Option A — Apache-2.0

- ✅ Permissive, widely accepted by companies, with an explicit patent grant.
- ✅ Contributions come in under the same terms (section 5), so no separate agreement is needed.
- ❌ Anyone who passes the code on must include a copy of the licence, so `init` has to install one.

### Option B — MIT

- ✅ Shorter, and just as permissive.
- ❌ No explicit patent grant.
- ❌ Its notice must travel with the copies too, so it saves no work.

### Option C — Apache-2.0 for the tool, a Creative Commons licence for the standard

- ✅ A licence made for text.
- ❌ Two licences to understand, and the templates sit between the two.

## Decision

**Option A**, for the whole repository: tool, standard, templates and documents.

1. `LICENSE` at the root holds the unmodified licence text. `LICENSE` joins the GOV-003 root list.
2. `init` and `upgrade` install the same text inside `.epicure/`. It covers epicure's own files there. It does not
   apply to the project's code, work items or decisions.
3. There is no `NOTICE` file, because the licence does not require one.
4. `pyproject.toml` states the licence as the SPDX expression `Apache-2.0`, names the author without an email
   address, and gives the public repository's URLs and classifiers. It adds no dependency and no build system: epicure
   is not published as a package.

## Consequences

- Anyone may use, change and redistribute epicure, commercially too, under the licence's terms.
- Changing the licence later would need the agreement of everyone who has contributed by then.
