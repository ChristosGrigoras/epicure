# templates/

The files `epicure new` and `epicure init` copy into projects.

| File | Used by | Creates |
|------|---------|---------|
| `epic.md`, `feature.md`, `plan.md`, `task.md`, `spike.md`, `bug.md` | `epicure new <type>` | `work/<ID>-<slug>.md` |
| `adr.md` | `epicure new adr` | `docs/adr/<ID>-<slug>.md` |
| `agents-section.md` | `epicure init` | the epicure section of the project's `AGENTS.md` |
| `github-workflow.yml` | `epicure init` | `.github/workflows/epicure.yml`, which runs `check --range` on pull requests |
| `github-workflow-split.yml` | `epicure init --work-repo` | the same file in a split project's code repo |
| `github-workflow-work.yml` | `epicure init --work-repo` | the same file in a split project's work repo |

## Placeholders

`epicure new` replaces `{{id}}`, `{{title}}`, `{{parent}}` and `{{date}}` (`YYYY-MM-DD`) by plain text
substitution. A front-matter line whose placeholder has no value, such as `parent:` when no parent is
given, is left out. A title containing `"` is refused, since front matter has no escapes (ADR-0002).

Starting statuses follow GOV-001 and GOV-004: epics, features and plans start as `draft`; tasks, bugs and
spikes start as `open`; ADRs start as `proposed`.

Text in `<!-- -->` comments is guidance for whoever fills the item in; delete it once the section is
written.

## The `AGENTS.md` section

`agents-section.md` sits between `<!-- epicure:start ... -->` and `<!-- epicure:end -->` markers.
`epicure init` appends it to `AGENTS.md`, or replaces what is between the markers if they are already
there, so running `init` twice changes nothing.
