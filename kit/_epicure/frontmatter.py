"""Work-item front matter: flat `key: value` lines between `---` (ADR-0002)."""

from __future__ import annotations

import re
from pathlib import Path

KEY_RE = re.compile(r"[a-z0-9_]+")
# Unquoted values that a YAML parser would read as something other than a plain string (ADR-0002).
YAML_SPECIAL_START = tuple("[{|>&*!%@`'\"") + ("- ",)

class FrontMatterError(Exception):
    """A front-matter line that breaks the ADR-0002 rules."""

    def __init__(self, path: Path, line: int, message: str):
        super().__init__(f"{path}: line {line}: {message}")
        self.path = path
        self.line = line


def parse_front_matter(text: str, path: Path) -> dict[str, str]:
    """Parse flat `key: value` front matter between `---` lines. Refuse anything else."""
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        raise FrontMatterError(path, 1, "front matter must start with '---' on the first line")

    fields: dict[str, str] = {}
    for number, raw in enumerate(lines[1:], start=2):
        line = raw.rstrip()
        if line == "---":
            return fields
        if not line:
            continue
        if line[0].isspace():
            raise FrontMatterError(path, number, "indented line: front matter has no nesting")
        key, sep, value = line.partition(":")
        if not sep:
            raise FrontMatterError(path, number, "expected 'key: value'")
        if not KEY_RE.fullmatch(key):
            raise FrontMatterError(path, number, f"key {key!r} must be lowercase letters, digits and '_'")
        if key in fields:
            raise FrontMatterError(path, number, f"key {key!r} appears twice")
        if not value.startswith(" ") or not value.strip():
            raise FrontMatterError(path, number, f"key {key!r} needs a value after ': '")
        fields[key] = _parse_value(value[1:], path, number, key)

    raise FrontMatterError(path, len(lines), "front matter is never closed with '---'")


def _parse_value(value: str, path: Path, number: int, key: str) -> str:
    if value.startswith('"'):
        if len(value) < 2 or not value.endswith('"') or '"' in value[1:-1]:
            raise FrontMatterError(path, number, f"value of {key!r}: quotes must wrap the whole value, with none inside")
        return value[1:-1]
    if value.startswith(YAML_SPECIAL_START):
        raise FrontMatterError(path, number, f"value of {key!r}: lists and special values are not allowed; quote it")
    if "#" in value or ": " in value:
        raise FrontMatterError(path, number, f"value of {key!r} contains '#' or ': '; wrap it in double quotes")
    return value
