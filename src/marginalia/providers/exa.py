"""Exa web search, limited to youtube.com — a second way of finding videos.

Exa searches by meaning over its own crawl of the web, so it finds a different
set of videos from YouTube's own search. Measured on 24 queries replayed from
real runs (three topics, 2026-12-05): 213 videos, of which 200 had never been
returned by YouTube's search for the same topic, for $0.17 of Exa credit. Its
relevance is looser — off-brief and very-low-view results among them — which
is what the judges exist to filter.

One ``POST /search`` per query (about $0.007), then one batched YouTube
``videos.list`` (1 unit per 50 IDs) for the facts Exa does not return:
duration, channel, publish date, view count, captions. That second call goes
through :meth:`YouTubeApiProvider.describe`, so it is charged to the same
daily quota the YouTube provider keeps. Without a YouTube key, or when that
call fails, the results keep Exa's own fields and lack the rest — exactly as
the YouTube provider keeps its search when its own details call fails.

**Filters.** Exa applies ``publishedAfter`` (its ``startPublishedDate``, which
it estimates from the page) and nothing else: it has no sort order, no
language ranking and no duration band. ``applied_filters`` says so, and the
chain records it.

**Errors** carry the status, never the body. A rejected key (401, 403) or a
bad request (400) surfaces; spent credits (402) are this provider's quota and
fall through; a timeout, rate limit or server error is transient.

Plain ``urllib``, as the YouTube API is reached. The transport is injectable so
tests never touch the network.
"""

from __future__ import annotations

import json
import logging
import re
import socket
import urllib.error
import urllib.request
from typing import Any, Callable

from .base import (
    PermanentError,
    ProviderError,
    ProviderUnavailable,
    QuotaExhausted,
    SearchFilters,
    SearchResult,
    TransientError,
)

log = logging.getLogger(__name__)

__all__ = ["ExaSearchProvider", "API_URL", "MAX_RESULTS", "video_id_from_url"]

API_URL = "https://api.exa.ai/search"
# The API's public ceiling per request.
MAX_RESULTS = 100
_TIMEOUT_S = 30.0
_RETRYABLE = frozenset({408, 409, 429, 500, 502, 503, 504})
_REJECTED = frozenset({400, 401, 403, 404})

# watch?v=ID, youtu.be/ID, /shorts/ID, /live/ID, /embed/ID. The ID is taken as
# written: never lowercased (rule 5).
_VIDEO_ID_RE = re.compile(
    r"(?:[?&]v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])"
)
_TITLE_SUFFIX = " - YouTube"

# (url, body bytes, headers, timeout) -> (status, response bytes)
Transport = Callable[[str, bytes, dict, float], tuple[int, bytes]]


def _urllib_post(url: str, body: bytes, headers: dict, timeout: float) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() or b""


def video_id_from_url(url: str) -> str | None:
    """The video ID in a YouTube URL, or None for a channel, playlist or page."""
    match = _VIDEO_ID_RE.search(url or "")
    return match.group(1) if match else None


class ExaSearchProvider:
    name = "exa"

    def __init__(
        self,
        api_key: str | None,
        *,
        describer: Any | None = None,
        transport: Transport | None = None,
    ) -> None:
        if not api_key:
            raise ProviderUnavailable(
                "no API key: set EXA_API_KEY or providers.exa_api_key in config.toml"
            )
        self._key = api_key
        # A `YouTubeApiProvider`, or anything with its `describe` and
        # `units_spent`. None means results keep Exa's fields only.
        self._describer = describer
        self._post = transport or _urllib_post
        self._units_spent = 0
        self._dollars_spent = 0.0
        self._applied = SearchFilters()

    # -- the SearchProvider protocol -------------------------------------------

    def search(
        self, query: str, limit: int = 25, filters: SearchFilters | None = None
    ) -> list[SearchResult]:
        query = " ".join(query.split())
        if not query:
            raise PermanentError("empty query")
        self._units_spent = 0
        self._dollars_spent = 0.0
        published_after = filters.published_after if filters else None
        self._applied = SearchFilters(published_after=published_after)

        body: dict[str, Any] = {
            "query": query,
            "numResults": max(1, min(MAX_RESULTS, int(limit))),
            "type": "auto",
            "includeDomains": ["youtube.com"],
        }
        if published_after:
            body["startPublishedDate"] = _iso_datetime(published_after)
        data = self._send(body)

        found = self._found(data)
        self._dollars_spent = _dollars(data)
        log.info("exa: %d video(s) for $%.4f", len(found), self._dollars_spent)
        if not found:
            return []
        return self._describe(found)

    def quota_remaining(self) -> int | None:
        # Exa bills credits rather than a daily allowance of units, so nothing
        # here runs out before a round. Spent credits arrive as a 402, which is
        # raised as QuotaExhausted and falls through like any other.
        return None

    def units_per_search(self) -> int:
        """YouTube units per search: the one ``videos.list``, when there is a key."""
        return 1 if self._describer is not None else 0

    def applied_filters(self) -> SearchFilters:
        return self._applied

    def units_spent(self) -> int:
        """YouTube units the last search spent on details: 0 or more."""
        return self._units_spent

    def dollars_spent(self) -> float:
        """What Exa reported the last search cost, in US dollars."""
        return self._dollars_spent

    # -- internals -------------------------------------------------------------

    def _send(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {"x-api-key": self._key, "Content-Type": "application/json"}
        try:
            status, raw = self._post(API_URL, json.dumps(body).encode("utf-8"), headers, _TIMEOUT_S)
        except (TimeoutError, socket.timeout) as exc:
            raise TransientError("exa: timeout") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise TransientError(f"exa: connection failed ({type(exc).__name__})") from exc
        # Status codes only, never the body: an error body can echo the request.
        if status == 402:
            raise QuotaExhausted("exa: credits exhausted (HTTP 402)")
        if status in _RETRYABLE:
            raise TransientError(f"exa: HTTP {status}")
        if status in _REJECTED:
            raise PermanentError(f"exa: request rejected (HTTP {status})")
        if status != 200:
            raise TransientError(f"exa: unexpected status {status}")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise TransientError("exa: unreadable response") from exc
        if not isinstance(data, dict) or not isinstance(data.get("results", []), list):
            raise TransientError("exa: unexpected response shape")
        return data

    def _found(self, data: dict[str, Any]) -> list[SearchResult]:
        """Exa's results as videos, in its rank order, one per ID."""
        seen: set[str] = set()
        found: list[SearchResult] = []
        skipped = 0
        for item in data.get("results") or []:
            if not isinstance(item, dict):
                continue
            video_id = video_id_from_url(str(item.get("url") or ""))
            if video_id is None:
                skipped += 1
                continue
            if video_id in seen:
                continue
            seen.add(video_id)
            found.append(_from_exa(item, video_id))
        if skipped:
            log.info("exa: %d result(s) were not videos (channel, playlist or page)", skipped)
        return found

    def _describe(self, found: list[SearchResult]) -> list[SearchResult]:
        """Swap each result for YouTube's own description of it, when possible.

        A failure keeps Exa's fields: the search is already paid for, and a
        result without duration is a smaller loss than no result. A video the
        API does not return once the call succeeded is no longer served, and is
        dropped and counted.
        """
        if self._describer is None:
            return found
        try:
            described = self._describer.describe([result.video_id for result in found])
        except ProviderError as exc:
            log.warning(
                "exa: videos.list failed after the search (%s); "
                "results lack duration, channel and caption status",
                exc,
            )
            self._units_spent = int(self._describer.units_spent())
            return found
        self._units_spent = int(self._describer.units_spent())
        kept: list[SearchResult] = []
        for result in found:
            full = described.get(result.video_id)
            if full is None:
                continue
            full.provider = self.name
            kept.append(full)
        gone = len(found) - len(kept)
        if gone:
            log.info("exa: %d video(s) are no longer served by YouTube and were dropped", gone)
        return kept


def _from_exa(item: dict[str, Any], video_id: str) -> SearchResult:
    title = " ".join(str(item.get("title") or "").split())
    if title.endswith(_TITLE_SUFFIX):
        title = title[: -len(_TITLE_SUFFIX)].rstrip()
    published = item.get("publishedDate")
    return SearchResult(
        video_id=video_id,
        title=title,
        channel=" ".join(str(item.get("author") or "").split()),
        description="",
        duration_s=None,
        published_at=published if isinstance(published, str) and published else None,
        view_count=None,
        provider=ExaSearchProvider.name,
    )


def _iso_datetime(day: str) -> str:
    """``YYYY-MM-DD`` -> midnight UTC, the wider end of the day."""
    return f"{day}T00:00:00.000Z" if len(day) == 10 else day


def _dollars(data: dict[str, Any]) -> float:
    cost = data.get("costDollars")
    total = cost.get("total") if isinstance(cost, dict) else None
    return float(total) if isinstance(total, (int, float)) else 0.0
