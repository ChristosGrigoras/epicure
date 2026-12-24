"""The setting that points a code repo at its work repo (ADR-0009)."""

from pathlib import Path

import pytest

import epicure


def test_no_config_means_no_work_remote(tmp_path):
    assert epicure.load_config(tmp_path).remote is None


def test_work_remote_is_read_from_the_committed_config(tmp_path):
    (tmp_path / ".epicure.toml").write_text('[work]\nremote = "git@github.com:example/project-work.git"\n')
    assert epicure.load_config(tmp_path).remote == "git@github.com:example/project-work.git"


@pytest.mark.parametrize("text", ['[work]\nremote = ["a"]\n', "[work]\nremote = 3\n"])
def test_work_remote_must_be_a_string(tmp_path, text):
    (tmp_path / ".epicure.toml").write_text(text)
    with pytest.raises(epicure.ConfigError, match="remote must be a string"):
        epicure.load_config(tmp_path)


def test_unknown_key_in_work_is_refused(tmp_path):
    (tmp_path / ".epicure.toml").write_text('[work]\npath = "../work"\n')
    with pytest.raises(epicure.ConfigError, match="unknown key 'path' in \\[work\\]"):
        epicure.load_config(tmp_path)


def test_epicure_work_overrides_the_local_checkout():
    assert epicure.local_work({"EPICURE_WORK": "~/project-work"}) == Path("~/project-work").expanduser()


@pytest.mark.parametrize("environ", [{}, {"EPICURE_WORK": ""}])
def test_no_epicure_work_means_no_local_checkout(environ):
    assert epicure.local_work(environ) is None
