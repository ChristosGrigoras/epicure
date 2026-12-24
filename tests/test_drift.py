"""This repo runs its vendored copy in .epicure/; fail when it drifts from kit/ and templates/.

A change to the kit takes effect here only when it is copied into .epicure/ (ADR-0002). These tests make
that copy part of the same pull request, so this repo always runs the epicure it ships.
"""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = sorted(p for p in (REPO / "templates").iterdir() if p.name != "README.md")
HOW_TO_FIX = "run python3 kit/epicure.py upgrade, and commit the result on its own (ADR-0005)"


def same(a: Path, b: Path) -> bool:
    return b.exists() and a.read_bytes() == b.read_bytes()


CODE = ["epicure.py", "MANIFEST", "LICENSE", *sorted(p.relative_to(REPO / "kit").as_posix()
                                         for p in (REPO / "kit" / "_epicure").glob("*.py"))]


@pytest.mark.parametrize("name", CODE)
def test_vendored_tool_matches_kit(name):
    assert same(REPO / "kit" / name, REPO / ".epicure" / name), HOW_TO_FIX


def test_no_vendored_module_is_left_over():
    folder = REPO / ".epicure" / "_epicure"
    extra = {p.name for p in folder.glob("*.py")} - {Path(name).name for name in CODE} if folder.exists() else set()
    assert not extra, f"in .epicure/_epicure/ but not in kit/_epicure/: {sorted(extra)}"


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_vendored_templates_match(template):
    assert same(template, REPO / ".epicure" / "templates" / template.name), HOW_TO_FIX


def test_no_vendored_template_is_left_over():
    shipped = {p.name for p in TEMPLATES}
    extra = {p.name for p in (REPO / ".epicure" / "templates").iterdir()} - shipped
    assert not extra, f"in .epicure/templates/ but not in templates/: {sorted(extra)}"


def test_ci_workflow_matches_its_template():
    assert same(REPO / "templates" / "github-workflow.yml", REPO / ".github" / "workflows" / "epicure.yml"), HOW_TO_FIX


def test_agents_section_matches_its_template():
    text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    start, end = text.index("<!-- epicure:start"), text.index("<!-- epicure:end -->") + len("<!-- epicure:end -->")
    expected = (REPO / "templates" / "agents-section.md").read_text(encoding="utf-8").strip()
    assert text[start:end] == expected, HOW_TO_FIX
