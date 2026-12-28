"""Captions survive a video whose streams yt-dlp cannot use.

yt-dlp selects a download format even with `skip_download`, and raises
"Requested format is not available" when nothing matches. When it can use none
of a video's streams it may still list the storyboard images and the captions,
so an error about a stream nobody asked for cost the transcript.

The fake follows yt-dlp's order (read at its commit 526601c4a391): a refusal
YouTube words itself is raised while extracting, unless
`ignore_no_formats_error` silences it, and format selection comes after. Its
formats have the shape yt-dlp gives them.
"""

from __future__ import annotations

import sys
import types

import pytest

from marginalia.providers.base import PermanentError, TransientError
from marginalia.providers.ytdlp import YtDlpProvider

VIDEO = "aaaaaaaaaaa"
STORYBOARD = {"format_id": "sb0", "format_note": "storyboard", "ext": "mhtml",
              "vcodec": "none", "acodec": "none"}
AUDIO = {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
         "language": "en", "format_note": "English original (default)"}
PICTURE = {"format_id": "137", "ext": "mp4", "vcodec": "avc1", "acodec": "none"}
CAPTIONS = b"WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nsynthetic words\n"


def _selects(spec: str, formats: list[dict]) -> bool:
    """Whether yt-dlp's selector would pick anything. Only the terms used here."""
    video = any(f["vcodec"] != "none" for f in formats)
    audio = any(f["acodec"] != "none" for f in formats)
    terms = {
        "bestvideo*+bestaudio": video and audio,
        # One file with both, or the only kind there is.
        "best": any("none" not in (f["vcodec"], f["acodec"]) for f in formats)
        or video != audio,
        "mhtml": any(f["ext"] == "mhtml" and f["vcodec"] == f["acodec"] == "none"
                     for f in formats),
    }
    return any(terms[term] for term in spec.split("/"))


def _install(monkeypatch, formats: list[dict], *, refusal: str = "") -> None:
    class YoutubeDL:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, url, download=False):
            ignored = self.options.get("ignore_no_formats_error")
            if refusal and not ignored:
                raise RuntimeError(f"ERROR: [youtube] {VIDEO}: {refusal}")
            spec = self.options.get("format") or "bestvideo*+bestaudio/best"
            if not _selects(spec, formats) and not ignored:
                raise RuntimeError(
                    f"ERROR: [youtube] {VIDEO}: Requested format is not available. "
                    "Use --list-formats for a list of available formats"
                )
            return {
                "title": "A synthetic video",
                "duration": 60,
                "formats": formats,
                "subtitles": {},
                "automatic_captions": (
                    {} if refusal else {"en-orig": [{"url": "en-orig", "ext": "vtt"}]}
                ),
            }

        def urlopen(self, url):
            return types.SimpleNamespace(read=lambda: CAPTIONS)

    module = types.ModuleType("yt_dlp")
    module.YoutubeDL = YoutubeDL
    monkeypatch.setitem(sys.modules, "yt_dlp", module)


@pytest.mark.parametrize(
    "formats",
    [[STORYBOARD], [STORYBOARD, AUDIO], [STORYBOARD, AUDIO, PICTURE]],
    ids=["images only", "audio only", "all present"],
)
def test_captions_are_read_whatever_streams_are_listed(monkeypatch, formats) -> None:
    _install(monkeypatch, formats)

    result = YtDlpProvider().fetch(VIDEO)

    assert [line.text for line in result.lines] == ["synthetic words"]
    assert (result.language, result.caption_track) == ("en", "en-orig")


def test_metadata_is_read_with_only_images_listed(monkeypatch) -> None:
    _install(monkeypatch, [STORYBOARD])

    assert YtDlpProvider().fetch_metadata(VIDEO)["title"] == "A synthetic video"


@pytest.mark.parametrize(
    ("refusal", "error", "label"),
    [
        ("Private video. Sign in if you've been granted access to this video",
         PermanentError, "private"),
        ("Video unavailable. This content isn't available, try again later. The current "
         "session has been rate-limited by YouTube for up to an hour",
         TransientError, "rate limited"),
    ],
    ids=["private", "rate limited"],
)
def test_youtubes_own_refusal_is_still_raised(monkeypatch, refusal, error, label) -> None:
    """The shortcut, `ignore_no_formats_error`, would read these as a video
    with no captions and send it to `needs_asr`, which nothing retries."""
    _install(monkeypatch, [], refusal=refusal)

    with pytest.raises(error, match=label):
        YtDlpProvider().fetch(VIDEO)
