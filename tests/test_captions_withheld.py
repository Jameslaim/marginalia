"""Captions YouTube withheld are not captions the video lacks.

YouTube can ask for a token before it hands over a caption file. yt-dlp drops
those tracks and says so only in a warning, and only to a caller that wants
subtitles, so the video looked like one without captions. It went to
`needs_asr`, which `marg refetch` never retries, over a refusal of the session.

The fake follows yt-dlp 2026.12.12 (`_report_pot_subtitles_skipped`): the
warning goes to the logger when `writesubtitles` is set, and nowhere otherwise.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

from marginalia.contracts import ACQUIRE_FAILED_TRANSIENT, ACQUIRE_NO_CAPTIONS
from marginalia.core.ledger import Ledger
from marginalia.flow.acquire import acquire
from marginalia.providers.base import TransientError, TranslatedOnly
from marginalia.providers.ytdlp import YtDlpProvider

VIDEO = "aaaaaaaaaaa"
AUDIO = {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
         "language": "en", "format_note": "English original (default)"}
CAPTIONS = b"WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nsynthetic words\n"
NO_CUES = b"WEBVTT\nKind: captions\nLanguage: en\n"
DROPPED = (
    f"[youtube] {VIDEO}: There are missing subtitles languages because a PO token was not "
    "provided. Automatic captions for 1 languages are missing."
)
OTHER_TOKEN = (
    f"[youtube] {VIDEO}: Some web client https formats require a GVS PO Token which was not "
    "provided. They will be skipped as they may yield HTTP Error 403."
)


def _track(name: str) -> list[dict]:
    return [{"url": name, "ext": "vtt"}]


def _install(monkeypatch, *, manual=(), automatic=(), warning="", files=None) -> None:
    class YoutubeDL:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, url, download=True):
            assert download is False, "with subtitles wanted, a download would write files"
            if warning and self.options.get("writesubtitles"):
                self.options["logger"].warning(warning)
            return {
                "title": "A synthetic video",
                "duration": 60,
                "formats": [AUDIO],
                "subtitles": {name: _track(name) for name in manual},
                "automatic_captions": {name: _track(name) for name in automatic},
            }

        def urlopen(self, url):
            return types.SimpleNamespace(read=lambda: (files or {}).get(url, CAPTIONS))

    module = types.ModuleType("yt_dlp")
    module.YoutubeDL = YoutubeDL
    monkeypatch.setitem(sys.modules, "yt_dlp", module)


def test_withheld_captions_are_a_transient_failure(monkeypatch) -> None:
    _install(monkeypatch, warning=DROPPED)

    with pytest.raises(TransientError, match="captions withheld"):
        YtDlpProvider().fetch(VIDEO)


def test_a_withheld_original_is_not_translated_only(monkeypatch) -> None:
    """The Spanish track is a translation, and the English one is what yt-dlp
    dropped, so nothing says the video has only translations."""
    _install(monkeypatch, manual=["es"], warning=DROPPED)

    with pytest.raises(TransientError, match="captions withheld"):
        YtDlpProvider().fetch(VIDEO)


def test_a_caption_file_with_no_bytes_is_a_transient_failure(monkeypatch) -> None:
    _install(monkeypatch, automatic=["en-orig"], files={"en-orig": b""})

    with pytest.raises(TransientError, match="captions withheld"):
        YtDlpProvider().fetch(VIDEO)


def test_a_track_that_answers_is_used_after_one_that_does_not(monkeypatch) -> None:
    _install(monkeypatch, manual=["en"], automatic=["en-orig"], warning=DROPPED,
             files={"en": b""})

    result = YtDlpProvider().fetch(VIDEO)

    assert [line.text for line in result.lines] == ["synthetic words"]
    assert result.caption_kind == "auto"


@pytest.mark.parametrize("warning", ["", OTHER_TOKEN], ids=["silent", "about the video streams"])
def test_a_video_without_captions_still_has_none(monkeypatch, warning) -> None:
    _install(monkeypatch, warning=warning)

    assert YtDlpProvider().fetch(VIDEO) is None


def test_a_caption_file_with_no_cues_still_has_none(monkeypatch) -> None:
    _install(monkeypatch, automatic=["en-orig"], files={"en-orig": NO_CUES})

    assert YtDlpProvider().fetch(VIDEO) is None


def test_translated_only_stands_when_nothing_was_withheld(monkeypatch) -> None:
    _install(monkeypatch, manual=["es"])

    with pytest.raises(TranslatedOnly):
        YtDlpProvider().fetch(VIDEO)


def test_one_video_does_not_decide_for_the_next(monkeypatch) -> None:
    provider = YtDlpProvider()
    _install(monkeypatch, warning=DROPPED)
    with pytest.raises(TransientError):
        provider.fetch(VIDEO)

    _install(monkeypatch)
    assert provider.fetch(VIDEO) is None


def test_refetch_finds_a_withheld_video_again(monkeypatch, tmp_path: Path) -> None:
    """The point of the label: the row is one that something retries."""
    with Ledger(tmp_path / "ledger.db") as ledger:
        _install(monkeypatch, warning=DROPPED)
        got = acquire(ledger, VIDEO, [YtDlpProvider()])
        assert (got.outcome, got.detail) == (ACQUIRE_FAILED_TRANSIENT, "captions withheld")
        assert [row.video_id for row in ledger.videos_to_refetch()] == [VIDEO]

        _install(monkeypatch)
        assert acquire(ledger, VIDEO, [YtDlpProvider()]).outcome == ACQUIRE_NO_CAPTIONS
        assert ledger.videos_to_refetch() == []
