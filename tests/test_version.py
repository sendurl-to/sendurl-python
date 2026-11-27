"""The package's __version__ (and so its User-Agent) is pyproject.toml's version."""

from __future__ import annotations

import re
from pathlib import Path

import sendurl
from sendurl._base import USER_AGENT


def _pyproject_version() -> str:
    text = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    project = text.split("[project]", 1)[1].split("\n[", 1)[0]
    match = re.search(r'^version\s*=\s*"([^"]+)"\s*$', project, re.MULTILINE)
    assert match, "pyproject.toml has no static [project] version"
    return match.group(1)


def test_version_matches_pyproject() -> None:
    assert sendurl.__version__ == _pyproject_version()


def test_user_agent_carries_version() -> None:
    assert f"sendurl-python/{sendurl.__version__}" == USER_AGENT
