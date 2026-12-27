"""Transcript and search providers.

Imports of concrete providers are deliberately lazy so that importing this
package — or running the tests — never requires yt-dlp to be installed.

The factories take explicit arguments rather than a ``Config``: providers must
be constructible in a test without a config file, and must not learn the shape
of one.
"""

from __future__ import annotations

import sys

from .base import (
    PermanentError,
    ProviderError,
    ProviderUnavailable,
    QuotaExhausted,
    QuotaLedger,
    SearchProvider,
    SearchResult,
    TranscriptLine,
    TranscriptProvider,
    TranscriptResult,
    TransientError,
)

__all__ = [
    "PermanentError",
    "ProviderError",
    "ProviderUnavailable",
    "QuotaExhausted",
    "QuotaLedger",
    "SearchProvider",
    "SearchResult",
    "TranscriptLine",
    "TranscriptProvider",
    "TranscriptResult",
    "TransientError",
    "get_provider",
    "get_search_provider",
    "known_providers",
    "known_search_providers",
    "get_web_search_provider",
]


def known_providers() -> tuple[str, ...]:
    return ("ytdlp",)


def known_search_providers() -> tuple[str, ...]:
    return ("youtube_api", "ytdlp_search")


def _require_yt_dlp() -> None:
    """Checked when a provider is chosen, not when it first fetches: a missing
    package fails every video identically, so it is not a fact about any one."""
    try:
        import yt_dlp  # noqa: F401
    except ImportError as exc:
        raise ProviderUnavailable(
            f"the yt-dlp package could not be imported by {sys.executable}; run "
            "`python -m pip install -e .` in the marginalia checkout with that Python"
        ) from exc


def get_provider(name: str) -> TranscriptProvider:
    """Instantiate a transcript provider by name.

    Raises ``KeyError`` if unknown, and :class:`ProviderUnavailable` if the
    library it needs is not installed.
    """
    if name == "ytdlp":
        _require_yt_dlp()
        from .ytdlp import YtDlpProvider

        return YtDlpProvider()
    raise KeyError(name)


def get_search_provider(
    name: str,
    *,
    api_key: str | None = None,
    quota: QuotaLedger | None = None,
    daily_units: int | None = None,
) -> SearchProvider:
    """Instantiate a search provider by name.

    Raises ``KeyError`` if unknown, and :class:`ProviderUnavailable` if the
    provider exists but has nothing to run with — a missing API key.
    """
    if name == "youtube_api":
        from .youtube_api import DEFAULT_DAILY_UNITS, YouTubeApiProvider

        return YouTubeApiProvider(
            api_key,
            quota=quota,
            daily_units=DEFAULT_DAILY_UNITS if daily_units is None else daily_units,
        )
    if name == "ytdlp_search":
        _require_yt_dlp()
        from .ytdlp_search import YtDlpSearchProvider

        return YtDlpSearchProvider()
    raise KeyError(name)


def get_web_search_provider(name: str, *, api_key: str | None, base_url: str):
    """The start-of-run web lookup's provider (step 4). Raises ``KeyError`` if
    unknown, and ``WebSearchRefused`` when there is no key to run with."""
    if name == "host_search":
        from .host_search import HostSearchProvider

        return HostSearchProvider(api_key, base_url)
    raise KeyError(name)
