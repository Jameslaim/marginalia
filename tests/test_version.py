"""The version number is written in three files, and each has a different reader:
pip reads `pyproject.toml`, `marg --version` reads `__init__.py`, and Claude Code
reads `plugin.json`. pip upgrades by number alone, so a release that changes only
some of them leaves a user with old code, or with new code under an old name.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from marginalia import __version__

REPO = Path(__file__).resolve().parents[1]


def test_every_file_that_names_the_version_agrees() -> None:
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    plugin = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert project["project"]["version"] == __version__
    assert plugin["version"] == __version__
