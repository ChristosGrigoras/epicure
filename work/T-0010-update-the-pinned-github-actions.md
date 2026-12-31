---
id: T-0010
type: task
status: done
title: "Update the pinned GitHub actions"
parent: P-0006
---

# T-0010 Update the pinned GitHub actions

Task 1 of P-0006.

`actions/checkout` goes from 4.4.0 to 7.0.1 and `actions/setup-python` from 5.6.0 to 7.1.0. The options the workflows use are the
same in both. What changed: they run on Node.js 24, `checkout` refuses a fork's code in two kinds of workflow that these are not,
and `setup-python` dropped `pip-install`, which these do not use.

## Done when

- [x] All five workflow files pin the new versions by commit.
- [x] This repository's CI passes with them, without the Node.js 20 warning.
- [x] The changelog says how a project updates its own workflow.
