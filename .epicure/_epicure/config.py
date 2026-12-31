""".epicure.toml, and the file patterns it holds."""

from __future__ import annotations

import fnmatch
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .git import git

CONFIG_FILE = ".epicure.toml"
# Dependency files GOV-002 watches when .epicure.toml does not say (ADR-0002). Lock files are left out:
# they change on every update within range, which needs no ADR.
DEFAULT_WATCH = ["pyproject.toml", "package.json", "Cargo.toml", "go.mod", "requirements*.txt", "Gemfile",
                 "composer.json", "pom.xml", "build.gradle", "build.gradle.kts", "*.csproj"]
# Test files, for the bug lane (GOV-004, ADR-0003). A pattern ending in '/' is a folder at any depth.
DEFAULT_TESTS = ["tests/", "test/", "*_test.*", "test_*.*", "*.test.*"]
CONFIG_KEYS = {"workspace": ("root", "tests"), "decisions": ("watch",), "work": ("remote",),
               "approvals": ("mode",)}
# The [work] remote is a URL, not a list (ADR-0009): CI reads it from the committed file.
STRING_KEYS = {("work", "remote"), ("approvals", "mode")}
# Who may sign approvals, with the two philosophers' names for the same modes (ADR-0014).
APPROVAL_MODES = {"personal": "personal", "delegated": "delegated", "epictetus": "personal", "epicurus": "delegated"}
# The environment variable that overrides the local work-repo checkout for one machine (ADR-0009).
WORK_ENV = "EPICURE_WORK"


class ConfigError(Exception):
    pass


@dataclass
class Config:
    root: list[str] | None = None  # GOV-003 allowlist; None until the project sets one
    watch: list[str] = field(default_factory=lambda: list(DEFAULT_WATCH))
    tests: list[str] = field(default_factory=lambda: list(DEFAULT_TESTS))
    remote: str | None = None  # [work] remote: the work repo's URL, for CI (ADR-0009)
    mode: str | None = None  # [approvals] mode, as written; None when the project does not say (ADR-0014)


def load_config(root: Path) -> Config:
    """Read .epicure.toml from the working tree, refusing unknown keys so a typo cannot silently disable a check."""
    path = root / CONFIG_FILE
    if not path.exists():
        return Config()
    return parse_config(path.read_text(encoding="utf-8"))


def load_config_at(root: Path, rev: str) -> Config:
    """Read .epicure.toml as git has it at `rev`, so a range is judged by its own tip's configuration
    wherever it is run. A `rev` with no .epicure.toml gives the defaults, as a working tree without one does."""
    if not git(root, "ls-tree", "--name-only", rev, "--", CONFIG_FILE).strip():
        return Config()
    return parse_config(git(root, "show", f"{rev}:{CONFIG_FILE}"))


def parse_config(text: str) -> Config:
    import tomllib  # Python 3.11+, checked in main()

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{CONFIG_FILE}: {error}") from None
    config = Config()
    for section, values in data.items():
        if section not in CONFIG_KEYS or not isinstance(values, dict):
            raise ConfigError(f"{CONFIG_FILE}: unknown section [{section}]")
        for key, value in values.items():
            if key not in CONFIG_KEYS[section]:
                raise ConfigError(f"{CONFIG_FILE}: unknown key {key!r} in [{section}]")
            if (section, key) in STRING_KEYS:
                if not isinstance(value, str):
                    raise ConfigError(f"{CONFIG_FILE}: [{section}] {key} must be a string")
            elif not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ConfigError(f"{CONFIG_FILE}: [{section}] {key} must be a list of strings")
            setattr(config, key, value)
    if "approvals" in data:
        if config.mode not in APPROVAL_MODES:
            raise ConfigError(f"{CONFIG_FILE}: [approvals] mode must be one of {', '.join(APPROVAL_MODES)} (ADR-0014)")
        if config.remote is not None:
            raise ConfigError(f"{CONFIG_FILE}: [approvals] belongs in the work repo's {CONFIG_FILE}, where the "
                              "approvals are; it has no effect in this one (ADR-0014)")
    return config


def local_work(environ: Mapping[str, str]) -> Path | None:
    """The work repo's local checkout, from EPICURE_WORK, or None when the variable is unset (ADR-0009)."""
    value = environ.get(WORK_ENV, "")
    return Path(value).expanduser() if value else None


def is_watched(path: str, patterns: list[str]) -> bool:
    """A pattern without '/' matches the file name in any folder; one with '/' matches the whole path."""
    name = path.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(path if "/" in p else name, p) for p in patterns)


def is_test(path: str, patterns: list[str]) -> bool:
    """A pattern ending in '/' matches a folder of that name at any depth; others match like is_watched."""
    folders = path.split("/")[:-1]
    return any(
        any(fnmatch.fnmatchcase(f, p.rstrip("/")) for f in folders) if p.endswith("/") else is_watched(path, [p])
        for p in patterns
    )
