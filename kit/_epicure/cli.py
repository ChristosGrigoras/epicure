"""The command line: check, new and init."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .approvals import NOT_VERIFIED, verified
from .approve import ApprovalError, approve
from .close import CloseError, close_item, next_steps
from .config import CONFIG_FILE, WORK_ENV, Config, ConfigError, load_config, load_config_at, local_work
from .doctor import exit_code, render as render_checks, run_checks
from .git import GitError, git, has_commit, is_git_repo
from .ids import PREFIXES, AllocationError
from .init import init, init_split
from .items import new_item
from .merges import explained, own_merge_changes
from .ranges import check_range, range_problem, range_tip
from .rules import check_message, cited_id, commit_subject
from .split import with_trailer
from .status import render
from .upgrade import read_version, upgrade
from .work import Work, read_work, read_work_at

MIN_PYTHON = (3, 11)
ENTRY = Path(__file__).resolve().parent.parent / "epicure.py"  # where VERSION lives (ADR-0011)
AMEND_HINT = (" If you are amending the last commit (git commit --amend), the hook cannot tell; run"
              " git reset --soft HEAD^ and commit again instead.")


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root)
    if args.range and (problem := range_problem(args.range)):
        return report([problem])
    try:  # a range is judged by the config at its tip, including whether the project is split
        config = load_config_at(root, range_tip(args.range)) if args.range else load_config(root)
    except (ConfigError, GitError) as error:
        return report([str(error)])
    if config.remote is not None:  # ADR-0009: the work items are in the work repo
        return check_split(root, args, config)
    if args.range:
        try:
            refusals = check_range(root, args.range, config, args.into_main)
            if not verified(root, range_tip(args.range)):
                print(NOT_VERIFIED)
        except GitError as error:
            refusals = [str(error)]
        return report(refusals)
    before = None
    if args.commit_msg and is_git_repo(root):
        # commit-msg hook: the index is what is being committed, HEAD is the state before it.
        work = read_work_at(root, ":")
        before = read_work_at(root, "HEAD") if has_commit(root, "HEAD") else Work()
    else:
        work = read_work(root / "work")
    refusals = list(work.problems)
    merged = own_merge_changes(root) if before is not None else None
    if args.commit_msg and merged != []:
        message = Path(args.commit_msg).read_text(encoding="utf-8")
        refused = check_message(message, work, before)
        if merged:
            refused = explained(refused, merged)
        elif refused and before is not None and may_be_amend(root, message):
            parent = read_work_at(root, "HEAD^") if has_commit(root, "HEAD^") else Work()
            if not check_message(message, work, parent):
                refused = [refused[0] + AMEND_HINT, *refused[1:]]
        refusals += refused
    return report(refusals)


def check_split(root: Path, args: argparse.Namespace, config: Config) -> int:
    """`check` in a project whose work items live in a work repo (ADR-0008, ADR-0009). The work repo's checkout
    comes from EPICURE_WORK."""
    work_root = local_work(os.environ)
    if work_root is None or not is_git_repo(work_root):
        # As for a checkout without .epicure/: let it through, and say so. CI checks it.
        print(f"epicure: NOT CHECKED: this project keeps its work items in a work repo, and {WORK_ENV} does not "
              "point to a checkout of it, so nothing was checked here. CI checks it.", file=sys.stderr)
        return 0
    if args.range:
        try:
            refusals = check_range(root, args.range, config, args.into_main, work_root=work_root)
        except GitError as error:
            refusals = [str(error)]
        return report(refusals)
    if args.commit_msg:
        return report(commit_split(root, work_root, Path(args.commit_msg)))
    try:
        return report(read_work_at(work_root, "HEAD").problems)
    except GitError as error:
        return report([f"cannot read the work repo at {work_root}: {error}"])


def commit_split(root: Path, work_root: Path, message_file: Path) -> list[str]:
    """The commit-msg hook in a split project: check the message against the work repo's HEAD, and write the
    trailer that names it (ADR-0008). Refusals are returned; the trailer is written only when there are none."""
    try:
        sha = git(work_root, "rev-parse", "HEAD").strip()
        work = read_work_at(work_root, sha)
    except GitError as error:
        return [f"cannot read the work repo at {work_root}: {error}"]
    message = message_file.read_text(encoding="utf-8")
    merged = own_merge_changes(root)
    if merged == []:
        return list(work.problems)
    refused = check_message(message, work)
    refusals = [*work.problems, *(explained(refused, merged) if merged else refused)]
    if not refusals:
        message_file.write_text(with_trailer(message, sha), encoding="utf-8")
    return refusals


def may_be_amend(root: Path, message: str) -> bool:
    """Whether this commit may be `git commit --amend` of HEAD: it cites the same item as HEAD.

    git does not tell the hook about an amend, and a new commit after the one that closed its task looks
    the same. Both stay refused; the refusal only adds AMEND_HINT when the commit would pass against HEAD's
    parent, as the amended commit did.
    """
    item_id = cited_id(commit_subject(message))
    if item_id is None or not has_commit(root, "HEAD"):  # a first commit has nothing to amend
        return False
    return item_id == cited_id(git(root, "log", "-1", "--format=%s", "HEAD").strip())


def report(refusals: list[str]) -> int:
    annotate = os.environ.get("GITHUB_ACTIONS") == "true"
    for refusal in refusals:
        print(f"epicure: {refusal}", file=sys.stderr)
        if annotate:  # shows each refusal on the pull request's checks page
            print(f"::error title=epicure::{refusal.splitlines()[0]}")
    return 1 if refusals else 0


def cmd_new(args: argparse.Namespace) -> int:
    root = Path(args.root)
    try:
        split = load_config(root).remote is not None
    except ConfigError as error:
        return report([str(error)])
    if split:  # work items belong in the work repo, never in the public code repo
        return report(["this project keeps its work items in a work repo (the [work] remote is set), so run "
                       "new there. A work item created here would be committed to the public code repo."])
    try:
        path = new_item(root, args.type, args.title, args.parent, args.remote)
    except (AllocationError, GitError) as error:
        return report([str(error)])
    print(path.relative_to(root) if path.is_relative_to(root) else path)
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    if args.work_repo:  # a split project
        done, problems = init_split(Path(args.root), Path(args.work_repo), args.remote)
    else:
        done, problems = init(Path(args.root), args.remote)
    for line in done:
        print(line)
    if f"created  {CONFIG_FILE}" in done and not problems:  # first setup only
        print(
            "\nNext: review .epicure.toml, then commit the setup under a plan, for example:\n"
            '  python3 .epicure/epicure.py new plan "Adopt epicure"\n'
            "  git add .epicure .epicure.toml AGENTS.md work && git commit -m \"P-0001: adopt epicure\"\n"
            "Everyone who clones the repo runs epicure init once, to install the hook."
        )
    return report(problems)


def cmd_upgrade(args: argparse.Namespace) -> int:
    done, problems = upgrade(Path(args.root))
    for line in done:
        print(line)
    if any(line.startswith(("created", "updated", "removed")) for line in done) and not problems:
        print("\nNext: review the changes (git status, which also shows added files, and git diff), then commit\n"
              "them under a work item, on their own.")
    return report(problems)


def cmd_status(args: argparse.Namespace) -> int:
    root = Path(args.root)
    try:
        split = load_config(root).remote is not None
    except ConfigError as error:
        return report([str(error)])
    if split:  # ADR-0009: the work items are in the work repo
        work_root = local_work(os.environ)
        if work_root is None:
            return report([f"this project keeps its work items in a work repo, and {WORK_ENV} does not point to a "
                           "checkout of it, so there is nothing to list."])
        root = work_root
    folder = root / "work"
    if not folder.is_dir():
        return report([f"{folder}: no work/ folder"])
    work = read_work(folder)
    print("\n".join(render(work, args.all)))
    for problem in work.problems:
        print(f"epicure: {problem}", file=sys.stderr)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    checks = run_checks(Path(args.root).resolve(), read_version(ENTRY), args.offline)
    print("\n".join(render_checks(checks)))
    return exit_code(checks)


def cmd_close(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    try:
        split = load_config(root).remote is not None
        if split:  # as for new: the work items are in the work repo, never in the code repo
            raise CloseError("this project keeps its work items in a work repo (the [work] remote is set), so run "
                             "close there, in the work repo's own checkout.")
        closed = close_item(root, args.id, args.dropped)
    except (CloseError, ConfigError, GitError) as error:
        return report([str(error)])
    print(f"{args.id}: status set to {'dropped' if args.dropped else 'done'}")
    for box in closed.ticked:
        print(f"  ticked: {box}")
    for warning in closed.warnings:
        print(f"warning: {warning}")
    print("\n".join(next_steps(root, closed.item, args.dropped)))
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    try:
        sha = approve(Path(args.root), args.id, args.cite, key=args.key)
    except ApprovalError as error:
        return report([str(error)])
    print(f"{args.id}: committed and signed as {sha}. CI checks the signature against .epicure/approvers.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="epicure", description="Enforce the epicure standard.")
    parser.add_argument("--root", default=".", help="repository root (default: current folder)")
    parser.add_argument("--version", action="version", version=f"epicure {read_version(ENTRY)}")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check work items, and a commit message or a range of commits")
    target = check.add_mutually_exclusive_group()
    target.add_argument("--commit-msg", metavar="FILE", help="commit message file, as git passes to commit-msg")
    target.add_argument("--range", metavar="BASE..TIP", help="every commit in a range, as CI checks a pull request")
    check.add_argument("--into-main", action="store_true",
                       help="with --range: the range is going into main, so spike code is refused (GOV-004)")
    check.set_defaults(run=cmd_check)
    new = commands.add_parser("new", help="create a work item or ADR with the next ID from epicure/ids")
    new.add_argument("type", choices=list(PREFIXES))
    new.add_argument("title")
    new.add_argument("--parent", metavar="ID", help="where the item belongs, such as its plan")
    new.add_argument("--remote", default="origin", help="the remote holding epicure/ids (default: origin)")
    new.set_defaults(run=cmd_new)
    setup = commands.add_parser("init", help="set epicure up in this repo; safe to run again")
    setup.add_argument("--remote", default="origin", help="the remote to hold epicure/ids (default: origin)")
    setup.add_argument("--work-repo", metavar="PATH", help="set up a split project whose work items live in the "
                       "work repo at PATH (ADR-0009)")
    setup.set_defaults(run=cmd_init)
    newer = commands.add_parser("upgrade", help="replace this repo's .epicure/ with the epicure being run (ADR-0005)")
    newer.set_defaults(run=cmd_upgrade)
    listing = commands.add_parser("status", help="list the unfinished work items by status; changes nothing")
    listing.add_argument("--all", action="store_true", help="also list items that are done or dropped")
    listing.set_defaults(run=cmd_status)
    look = commands.add_parser("doctor", help="check the setup of this checkout and name the fix for each problem; "
                               "changes nothing")
    look.add_argument("--offline", action="store_true", help="skip the check that needs the remote")
    look.set_defaults(run=cmd_doctor)
    closer = commands.add_parser("close", help="close a work item: set it done and tick its boxes; changes only "
                                 "its file")
    closer.add_argument("id", help="the item to close, such as T-0042")
    closer.add_argument("--dropped", action="store_true", help="set it dropped instead of done, ticking nothing")
    closer.set_defaults(run=cmd_close)
    grant = commands.add_parser("approve", help="approve a plan or accept an ADR, in a signed commit; for humans only")
    grant.add_argument("id", help="the plan or ADR, such as P-0005 or ADR-0006")
    grant.add_argument("--cite", metavar="ID", help="the work item the commit cites (needed for an ADR)")
    grant.add_argument("--key", metavar="PATH", help="sign with this SSH key instead of user.signingkey (ADR-0007)")
    grant.set_defaults(run=cmd_approve)
    return parser


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < MIN_PYTHON:
        print(f"epicure: needs Python {'.'.join(map(str, MIN_PYTHON))} or newer (ADR-0002)", file=sys.stderr)
        return 2
    args = build_parser().parse_args(argv)
    return args.run(args)
