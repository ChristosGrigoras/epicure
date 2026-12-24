# standard/

The numbered rules. Each file: what the rule requires, why, the exceptions, how `epicure check` enforces
it, and what to do when a change is refused.

| Rule | Title | Checked in |
|------|-------|------------|
| [GOV-001](GOV-001-traceable-work.md) | Every change traces to a work item | hook, CI |
| [GOV-002](GOV-002-recorded-decisions.md) | Decisions are recorded | CI |
| [GOV-003](GOV-003-tidy-workspace.md) | The workspace stays tidy | CI |
| [GOV-004](GOV-004-plan-before-build.md) | Plan before build | hook, CI |

Local hooks can be skipped with `--no-verify`; CI is the real gate.
