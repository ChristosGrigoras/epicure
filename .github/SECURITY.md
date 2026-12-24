# Security

## Reporting a vulnerability

Please report it in private: open the repository's **Security** tab and choose **Report a vulnerability**
([direct link](https://github.com/ChristosGrigoras/epicure/security/advisories/new)). Do not open a public issue.

Say which version you used, what you did, and what epicure accepted or did that it should not have. epicure is maintained
by one person, so there is no promised response time.

## Supported versions

Only the latest release gets fixes.

## What counts

epicure's checks are what people rely on, so these matter most:

- CI accepts an approval, or a change to `.epicure/approvers` or `.epicure/owners`, that no listed key signed.
- `check --range` accepts a commit that a rule should refuse.
- A repository, a commit or a file name makes epicure run something it should not.

These are known limits, not vulnerabilities:

- `--no-verify` skips the local hook. CI is the gate, once its check is required on the main branch.
- Without `.epicure/approvers`, epicure does not check who approved.
- Someone, or an agent, who can use an approver's key can approve. See [Verified approvals](../docs/approvals.md).
- CI runs the workflow and the `.epicure/` code that a pull request contains, so a pull request that changes either can
  turn the check off for itself. Review changes to both.
