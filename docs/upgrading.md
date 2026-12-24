# Upgrading epicure

To upgrade, update your checkout of epicure (`git -C ~/epicure pull`), then run it in your project:

```sh
python3 ~/epicure/kit/epicure.py upgrade
```

It replaces the code in `.epicure/` as a whole and refreshes the `AGENTS.md` section and the hook. Your
templates, CI workflow and `.epicure.toml` are never overwritten: missing ones are added, and ones that
differ from the newer version are listed for you to compare. It commits nothing; review the diff and
commit it under a work item. (ADR-0005)

## Versions

epicure is released as tags, `v0.3.0` and on (ADR-0011); `CHANGELOG.md` lists what each release changed.
Every copy knows its version: `python3 .epicure/epicure.py --version` prints it, and `upgrade` says which
version it replaced and which it installed, for example `version  0.3.0 -> 0.4.0` (`unknown` for a copy from
before versions).

To pin a version and upgrade to it, check out its tag and run `upgrade` from there:

```sh
git -C ~/epicure checkout v0.3.0
python3 ~/epicure/kit/epicure.py upgrade
```

Commit the result under a work item, and name the version in its title, such as "Upgrade epicure to
0.3.0". Below 1.0, the minor version goes up when a rule or check accepts or refuses something it did not
before, so read the changelog before moving to a new minor version. A patch release only fixes bugs and docs.
[What 1.0 means](1.0.md) lists what epicure 1.0 will promise, and what must be true before it (ADR-0012).
