# Contributing to epicure

Bug reports, questions and suggestions are welcome as [issues](https://github.com/ChristosGrigoras/epicure/issues). epicure
is maintained by one person, so an answer may take a while.

Please be respectful, and keep to the subject. Behaviour that breaks GitHub's rules can be
[reported to GitHub](https://docs.github.com/en/communities/maintaining-your-safety-on-github/reporting-abuse-or-spam).
Report a vulnerability in private, as [SECURITY.md](SECURITY.md) says, not in an issue.

## Changing something

epicure follows its own rules, so a change starts with a work item, not with a pull request.

1. **Open an issue.** Say what is wrong or missing. For a bug, say how to reproduce it.
2. **Wait for an ID.** If the change is wanted, the maintainer creates the work item on `main` and puts its ID in the
   issue. A larger change needs a plan first, which the maintainer approves. Please do not create items yourself: IDs come
   from this repository's `epicure/ids` branch, so one made in a fork would clash with another.
3. **Fork, and install the hook** in your clone. You need Python 3.11 or newer:

   ```sh
   python3 .epicure/epicure.py init
   ```

4. **Make the change** on a branch. Start each commit message with the ID, such as `B-0012: say which file is missing`.
   A bug fix needs a test that fails without it.
5. **Run the tests**, with [pytest](https://docs.pytest.org) installed:

   ```sh
   python3 -m pytest tests
   ```

6. **Open a pull request.** CI runs the tests and the epicure check. The maintainer reviews it, and closes the work item.

If you change a file in `kit/`, run `python3 tests/update_manifest.py`. Then run `python3 kit/epicure.py upgrade` and commit
the updated `.epicure/` on its own, because this repository runs its own copy. If you change a file in `templates/`, copy
it to `.epicure/templates/` too.

## What fits

- epicure stays small: Python's standard library only, and few rules.
- A new rule, dependency or component needs a recorded decision in `docs/adr/`, so ask first.
- AI agents may do the work. You are responsible for what you submit, so read it first.

Contributions are licensed under [Apache-2.0](../LICENSE), like the rest of epicure.
