"""The PreToolUse guard: no direct writes into the library.

Rule 2 was instruction-only until now, and it is the rule most
likely to be broken *helpfully* — by an agent that decides editing a meta.json
by hand is simpler than adding a CLI flag. The ledger and the files on disk
would then disagree, silently, and `transcript.txt` is immutable.

Exit 2 blocks the tool call. Anything else lets it through, which is why the
fail-open cases below matter as much as the blocking ones: a guard that dies on
unexpected input must not take every edit in the repository with it.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from marginalia.cli import EXIT_BLOCKED, EXIT_OK, main


@pytest.fixture()
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A config pointing at a temporary library, found the way the CLI finds it."""
    root = tmp_path / "library"
    config = tmp_path / "config.toml"
    config.write_text(
        f'[library]\npath = "{root.as_posix()}"\n', encoding="utf-8"
    )
    monkeypatch.setenv("MARGINALIA_CONFIG", str(config))
    return root


def guard(event: dict, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    return main(["guard-write"])


def write_event(path: Path | str, tool: str = "Write", **extra) -> dict:
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": {"file_path": str(path), **extra},
        "cwd": "C:/youtube-agent/projects/marginalia",
    }


# -- blocked ----------------------------------------------------------------


def test_a_write_into_the_library_is_blocked(
    library: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    code = guard(write_event(library / "videos" / "dQw4w9WgXcQ" / "meta.json"), monkeypatch)

    assert code == EXIT_BLOCKED
    message = capsys.readouterr().err
    assert "blocked" in message
    assert "marg" in message


def test_editing_a_stored_transcript_is_blocked(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Transcripts are immutable. Acquisition is the fragile step; everything
    else in the system is regenerable from what was fetched once."""
    event = write_event(library / "videos" / "dQw4w9WgXcQ" / "transcript.txt", tool="Edit")
    assert guard(event, monkeypatch) == EXIT_BLOCKED


def test_writing_the_ledger_is_blocked(library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert guard(write_event(library / "ledger.db"), monkeypatch) == EXIT_BLOCKED


def test_the_library_root_itself_is_blocked(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert guard(write_event(library), monkeypatch) == EXIT_BLOCKED


def test_a_relative_path_is_resolved_against_cwd(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = write_event("videos/dQw4w9WgXcQ/meta.json")
    event["cwd"] = str(library)
    assert guard(event, monkeypatch) == EXIT_BLOCKED


def test_a_path_that_climbs_back_in_is_blocked(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`..` is normalised before comparison, so the obvious dodge does not work."""
    event = write_event(library / "videos" / ".." / "ledger.db")
    assert guard(event, monkeypatch) == EXIT_BLOCKED


def test_a_notebook_write_is_blocked(library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    event = {
        "tool_name": "NotebookEdit",
        "tool_input": {"notebook_path": str(library / "notes.ipynb")},
        "cwd": ".",
    }
    assert guard(event, monkeypatch) == EXIT_BLOCKED


@pytest.mark.skipif(
    os.path.normcase("A") != "a", reason="only meaningful where paths are case-insensitive"
)
def test_case_differences_do_not_get_past_it(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows `C:\\Lib` and `c:/lib` are the same directory, so a guard
    that compares raw strings can be walked straight past."""
    shouted = str(library / "ledger.db").upper()
    assert guard(write_event(shouted), monkeypatch) == EXIT_BLOCKED


# -- allowed ----------------------------------------------------------------


def test_a_write_elsewhere_is_allowed(library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert guard(write_event("C:/youtube-agent/projects/marginalia/PLAN.md"), monkeypatch) == EXIT_OK


def test_a_sibling_directory_with_a_shared_prefix_is_allowed(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`.../library-backup` is not inside `.../library`, and a prefix compare
    that misses this blocks writes nobody asked it to."""
    sibling = library.with_name(library.name + "-backup") / "notes.md"
    assert guard(write_event(sibling), monkeypatch) == EXIT_OK


# -- fails open -------------------------------------------------------------


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"tool_name": "Write"},
        {"tool_name": "Write", "tool_input": None},
        {"tool_name": "Bash", "tool_input": {"command": "ls"}},
        {"tool_name": "Write", "tool_input": {"file_path": ""}},
    ],
)
def test_input_it_cannot_evaluate_is_let_through(
    library: Path, monkeypatch: pytest.MonkeyPatch, event: dict
) -> None:
    """The narrow rule this enforces is worth less than the session. A guard
    that blocks every edit because it could not parse its own input is a worse
    failure than the one it prevents."""
    assert guard(event, monkeypatch) == EXIT_OK


def test_malformed_json_is_let_through(
    library: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("not json at all"))
    assert main(["guard-write"]) == EXIT_OK
    assert "guard-write" in capsys.readouterr().err


# -- the event is UTF-8, whatever the console is ----------------------------


def guard_bytes(raw: bytes, encoding: str, monkeypatch: pytest.MonkeyPatch) -> int:
    """Hand the guard raw bytes on a stdin whose text layer uses `encoding`."""
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(raw), encoding=encoding))
    return main(["guard-write"])


def as_sent(event: dict) -> bytes:
    """The editor writes non-ASCII characters as UTF-8, not as `\\u` escapes."""
    return json.dumps(event, ensure_ascii=False).encode("utf-8")


def library_under(folder: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / folder / "library"
    config = tmp_path / "config.toml"
    config.write_text(f'[library]\npath = "{root.as_posix()}"\n', encoding="utf-8")
    monkeypatch.setenv("MARGINALIA_CONFIG", str(config))
    return root


@pytest.mark.parametrize("encoding", ["utf-8", "cp1252", "cp1251", "cp932"])
@pytest.mark.parametrize("folder", ["Jürgen", "Łukasz", "资料"])
def test_a_library_under_a_non_ascii_folder_is_guarded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, folder: str, encoding: str
) -> None:
    """The default library is under the home directory, so on Windows an
    accented user name was enough to switch the guard off in silence."""
    root = library_under(folder, tmp_path, monkeypatch)
    raw = as_sent(write_event(root / "ledger.db"))

    assert guard_bytes(raw, encoding, monkeypatch) == EXIT_BLOCKED


def test_the_text_being_written_cannot_switch_the_guard_off(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A closing curly quote is `e2 80 9d`, and cp1252 has no character for 9d."""
    raw = as_sent(write_event(library / "ledger.db", content="a “quoted” word"))

    assert guard_bytes(raw, "cp1252", monkeypatch) == EXIT_BLOCKED


def test_curly_quotes_in_a_write_elsewhere_raise_no_hook_error(
    library: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    raw = as_sent(write_event(library.parent / "essay.md", content="a “quoted” word"))

    assert guard_bytes(raw, "cp1252", monkeypatch) == EXIT_OK
    assert capsys.readouterr().err == ""


def test_input_that_is_not_utf8_is_let_through(
    library: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    raw = b'{"tool_input": {"file_path": "\xff\xfe\xfa"}}'

    assert guard_bytes(raw, "utf-8", monkeypatch) == EXIT_OK
    assert "guard-write" in capsys.readouterr().err


def test_a_real_process_reads_the_event_as_utf8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Through a real pipe, as the hook runs. UTF-8 mode is off, so on Windows
    stdin has the console default that caused this."""
    root = library_under("Łukasz Ágnes", tmp_path, monkeypatch)
    source = Path(__file__).resolve().parents[1] / "src"
    env = {**os.environ, "PYTHONPATH": str(source), "PYTHONUTF8": "0"}
    env.pop("PYTHONIOENCODING", None)
    if os.name != "nt":
        env["PYTHONIOENCODING"] = "cp1252"

    done = subprocess.run(
        [sys.executable, "-m", "marginalia.cli", "guard-write"],
        input=as_sent(write_event(root / "ledger.db")),
        env=env,
        capture_output=True,
        timeout=60,
    )

    assert done.returncode == EXIT_BLOCKED, done.stderr.decode("utf-8", "replace")


# -- the guard does not depend on the model section -------------------------


def test_the_guard_still_blocks_when_the_llm_section_is_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A regression, caught the moment `llm.base_url` and `llm.model` became
    required and nearly shipped.

    The guard fails *open* by design: a guard that cannot read its own input
    must not block every edit in the repository. Routing it through
    `load_config()` meant an incomplete `[llm]` block raised, the fail-open
    branch caught it, and hard rule 2 silently switched off — a guard that stops
    guarding while still looking present. It reads only `[library]` now.
    """
    root = tmp_path / "library"
    config = tmp_path / "config.toml"
    config.write_text(
        f'[library]\npath = "{root.as_posix()}"\n\n[llm]\nprovider = "someone"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("MARGINALIA_CONFIG", str(config))

    assert guard(write_event(root / "videos" / "abc" / "note.md"), monkeypatch) == EXIT_BLOCKED


def test_the_guard_still_allows_when_the_llm_section_is_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other half: it must not start blocking everything either."""
    root = tmp_path / "library"
    config = tmp_path / "config.toml"
    config.write_text(f'[library]\npath = "{root.as_posix()}"\n', encoding="utf-8")
    monkeypatch.setenv("MARGINALIA_CONFIG", str(config))

    assert guard(write_event(tmp_path / "somewhere" / "else.py"), monkeypatch) == EXIT_OK

# -- the wiring the hook depends on ----------------------------------------


def test_hooks_json_is_valid_and_points_at_the_cli() -> None:
    root = Path(__file__).resolve().parents[1]
    hooks_json = root / "hooks" / "hooks.json"
    # The adapter is optional by design. `skills/` and `hooks/` are how one
    # editor is wired to this CLI; the agent never calls them and runs without
    # them. A test that *failed* when they were absent would make the suite
    # claim a dependency the code does not have — so this skips when the file
    # is gone and asserts everything below when it is there, which in normal
    # use is always. A broken adapter config still fails the suite.
    if not hooks_json.is_file():
        pytest.skip("hooks/hooks.json absent: the editor adapter is not installed")
    config = json.loads(hooks_json.read_text(encoding="utf-8"))

    entries = config["hooks"]["PreToolUse"]
    assert entries, "no PreToolUse hook registered"
    matcher = entries[0]["matcher"]
    for tool in ("Write", "Edit"):
        assert tool in matcher

    command = entries[0]["hooks"][0]["command"]
    assert "guard-write" in command
    assert "bin/marg" in command
    assert (root / "bin" / "marg").is_file()
