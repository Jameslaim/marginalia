"""Exa as a search provider, and `search_also`: a second source beside the chain.

No network. Exa's transport and the YouTube API's transport are both fakes.
What is guarded: a video ID read exactly as written (rule 5), results in the
same shape the YouTube provider returns (rule 4), only the filter Exa can
apply claimed as applied (rule 16), errors that carry a status and never a
body, and a second source that adds candidates without ever stopping a search.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import make_config

from marginalia.config import ConfigError, load_config
from marginalia.contracts import SearchFilters
from marginalia.core.ledger import Ledger
from marginalia.flow.search import quota_headroom, run_search
from marginalia.providers import get_search_provider, known_search_providers
from marginalia.providers.base import (
    PermanentError,
    ProviderUnavailable,
    QuotaExhausted,
    SearchResult,
    TransientError,
)
from marginalia.providers.exa import ExaSearchProvider, video_id_from_url
from marginalia.providers.youtube_api import YouTubeApiProvider

A = "dQw4w9WgXcQ"
B = "jNQXAC9IVRw"
C = "aB_cD-eFgH1"


def exa_body(*urls: str, cost: float = 0.007) -> bytes:
    return json.dumps(
        {
            "results": [
                {"url": url, "title": f"Title {i} - YouTube", "author": "Chan", "publishedDate": "2026-05-01T00:00:00.000Z"}
                for i, url in enumerate(urls)
            ],
            "costDollars": {"total": cost},
        }
    ).encode()


class ExaTransport:
    def __init__(self, *responses: tuple[int, bytes] | Exception) -> None:
        self._responses = list(responses)
        self.bodies: list[dict] = []
        self.headers: list[dict] = []

    def __call__(self, url: str, body: bytes, headers: dict, timeout: float) -> tuple[int, bytes]:
        self.bodies.append(json.loads(body))
        self.headers.append(headers)
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def videos_payload(*ids: str) -> bytes:
    return json.dumps(
        {
            "items": [
                {
                    "id": video_id,
                    "snippet": {
                        "title": f"Real title {video_id}",
                        "channelTitle": "Real Channel",
                        "description": "A description",
                        "publishedAt": "2026-04-30T12:00:00Z",
                    },
                    "contentDetails": {"duration": "PT10M5S", "caption": "true"},
                    "statistics": {"viewCount": "4321"},
                }
                for video_id in ids
            ]
        }
    ).encode()


class YtTransport:
    def __init__(self, *responses: bytes | Exception) -> None:
        self._responses = list(responses)
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class FakeQuota:
    def __init__(self, used: int = 0) -> None:
        self.used = used

    def quota_used(self, provider: str) -> int:
        return self.used

    def spend_quota(self, provider: str, units: int) -> int:
        self.used += units
        return self.used

    def quota_exhausted(self, provider: str) -> bool:
        return False

    def mark_quota_exhausted(self, provider: str) -> None:
        pass


def exa(*responses, describer=None) -> tuple[ExaSearchProvider, ExaTransport]:
    transport = ExaTransport(*responses)
    return ExaSearchProvider("exa-key", describer=describer, transport=transport), transport


def describer(*responses, quota=None, daily_units: int = 10_000):
    transport = YtTransport(*responses)
    return YouTubeApiProvider("yt-key", quota=quota, daily_units=daily_units, transport=transport), transport


# -- reading video IDs -------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={A}",
        f"https://m.youtube.com/watch?feature=share&v={A}&t=10",
        f"https://youtu.be/{A}",
        f"https://www.youtube.com/shorts/{A}",
        f"https://www.youtube.com/live/{A}?si=x",
        f"https://www.youtube.com/embed/{A}",
    ],
)
def test_every_video_url_shape_gives_the_id_as_written(url: str) -> None:
    assert video_id_from_url(url) == A


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/@somechannel",
        "https://www.youtube.com/playlist?list=PL123",
        "https://www.youtube.com/channel/UC1234567890",
        f"https://www.youtube.com/watch?v={A}xyz",  # too long to be an ID
    ],
)
def test_a_url_with_no_video_gives_no_id(url: str) -> None:
    assert video_id_from_url(url) is None


def test_an_id_is_never_lowercased() -> None:
    assert video_id_from_url(f"https://youtu.be/{C}") == C


# -- the request -------------------------------------------------------------


def test_the_request_is_limited_to_youtube_and_carries_the_key_in_a_header() -> None:
    provider, transport = exa((200, exa_body()))
    provider.search("  prompt   caching ", limit=10)
    body = transport.bodies[0]
    assert body["query"] == "prompt caching"
    assert body["includeDomains"] == ["youtube.com"]
    assert body["numResults"] == 10
    assert transport.headers[0]["x-api-key"] == "exa-key"
    assert "exa-key" not in json.dumps(body)


def test_the_limit_is_clamped_to_the_api_ceiling() -> None:
    provider, transport = exa((200, exa_body()))
    provider.search("q", limit=500)
    assert transport.bodies[0]["numResults"] == 100


def test_only_the_date_filter_is_sent_and_only_it_is_claimed() -> None:
    provider, transport = exa((200, exa_body()))
    asked = SearchFilters(published_after="2025-01-01", order="date", relevance_language="es")
    provider.search("q", filters=asked)
    assert transport.bodies[0]["startPublishedDate"] == "2025-01-01T00:00:00.000Z"
    assert "order" not in transport.bodies[0]
    assert provider.applied_filters() == SearchFilters(published_after="2025-01-01")


def test_no_filter_means_no_date_and_nothing_claimed() -> None:
    provider, transport = exa((200, exa_body()))
    provider.search("q")
    assert "startPublishedDate" not in transport.bodies[0]
    assert provider.applied_filters() == SearchFilters()


def test_an_empty_query_is_refused_before_sending() -> None:
    provider, transport = exa()
    with pytest.raises(PermanentError):
        provider.search("   ")
    assert transport.bodies == []


def test_no_key_means_unavailable() -> None:
    with pytest.raises(ProviderUnavailable):
        ExaSearchProvider(None)
    with pytest.raises(ProviderUnavailable):
        get_search_provider("exa", exa_api_key="")


# -- results without a YouTube key -------------------------------------------


def test_without_a_describer_results_keep_exas_own_fields() -> None:
    provider, _ = exa((200, exa_body(f"https://www.youtube.com/watch?v={A}")))
    [only] = provider.search("q")
    assert only.video_id == A
    assert only.title == "Title 0"  # the " - YouTube" suffix is not part of a title
    assert only.channel == "Chan"
    assert only.published_at == "2026-05-01T00:00:00.000Z"
    assert only.duration_s is None and only.view_count is None and only.has_captions is None
    assert only.provider == "exa"
    assert provider.units_spent() == 0
    assert provider.units_per_search() == 0


def test_non_videos_and_repeats_are_dropped_in_rank_order() -> None:
    provider, _ = exa(
        (
            200,
            exa_body(
                f"https://www.youtube.com/watch?v={B}",
                "https://www.youtube.com/@channel",
                f"https://youtu.be/{A}",
                f"https://www.youtube.com/shorts/{B}",
            ),
        )
    )
    assert [r.video_id for r in provider.search("q")] == [B, A]


def test_the_cost_exa_reports_is_kept_for_the_last_search() -> None:
    provider, _ = exa((200, exa_body(cost=0.012)))
    provider.search("q")
    assert provider.dollars_spent() == pytest.approx(0.012)


def test_an_empty_answer_skips_the_details_call() -> None:
    yt, yt_transport = describer()
    provider, _ = exa((200, exa_body()), describer=yt)
    assert provider.search("q") == []
    assert yt_transport.urls == []


# -- details from the YouTube API --------------------------------------------


def test_details_replace_exas_fields_in_one_batched_call() -> None:
    quota = FakeQuota()
    yt, yt_transport = describer(videos_payload(A, B), quota=quota)
    provider, _ = exa(
        (200, exa_body(f"https://youtu.be/{B}", f"https://youtu.be/{A}")), describer=yt
    )
    results = provider.search("q")
    assert [r.video_id for r in results] == [B, A]  # Exa's rank, not the API's order
    first = results[0]
    assert first.title == f"Real title {B}"
    assert first.channel == "Real Channel"
    assert first.duration_s == 605
    assert first.view_count == 4321
    assert first.has_captions is True
    assert first.provider == "exa"
    assert len(yt_transport.urls) == 1
    assert "part=snippet%2CcontentDetails%2Cstatistics" in yt_transport.urls[0]
    assert quota.used == 1 and provider.units_spent() == 1
    assert provider.units_per_search() == 1


def test_a_video_the_api_no_longer_serves_is_dropped() -> None:
    yt, _ = describer(videos_payload(A))
    provider, _ = exa((200, exa_body(f"https://youtu.be/{A}", f"https://youtu.be/{B}")), describer=yt)
    assert [r.video_id for r in provider.search("q")] == [A]


@pytest.mark.parametrize("failure", [TransientError("blip"), PermanentError("bad key")])
def test_a_failed_details_call_keeps_exas_results(failure: Exception) -> None:
    yt = YouTubeApiProvider("yt-key", transport=YtTransport())
    yt.describe = lambda ids: (_ for _ in ()).throw(failure)  # type: ignore[method-assign]
    provider, _ = exa((200, exa_body(f"https://youtu.be/{A}")), describer=yt)
    [only] = provider.search("q")
    assert only.video_id == A and only.duration_s is None


def test_no_quota_left_keeps_exas_results_and_spends_nothing() -> None:
    quota = FakeQuota(used=10_000)
    yt, yt_transport = describer(quota=quota)
    provider, _ = exa((200, exa_body(f"https://youtu.be/{A}")), describer=yt)
    [only] = provider.search("q")
    assert only.video_id == A
    assert yt_transport.urls == [] and quota.used == 10_000
    assert provider.units_spent() == 0


def test_describe_batches_fifty_ids_per_unit() -> None:
    ids = [f"{i:011d}" for i in range(51)]
    quota = FakeQuota()
    yt, yt_transport = describer(videos_payload(*ids[:50]), videos_payload(ids[50]), quota=quota)
    described = yt.describe(ids)
    assert len(described) == 51
    assert len(yt_transport.urls) == 2
    assert quota.used == 2 and yt.units_spent() == 2


# -- errors --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (402, QuotaExhausted),
        (429, TransientError),
        (408, TransientError),
        (503, TransientError),
        (400, PermanentError),
        (401, PermanentError),
        (403, PermanentError),
    ],
)
def test_each_status_is_classified_and_the_body_is_never_carried(status: int, kind: type) -> None:
    provider, _ = exa((status, b'{"error": "echo of the secret query"}'))
    with pytest.raises(kind) as caught:
        provider.search("secret query")
    assert "secret" not in str(caught.value)
    assert str(status) in str(caught.value)


def test_a_timeout_is_transient() -> None:
    provider, _ = exa(TimeoutError())
    with pytest.raises(TransientError):
        provider.search("q")


def test_an_unreadable_answer_is_transient() -> None:
    provider, _ = exa((200, b"not json"))
    with pytest.raises(TransientError):
        provider.search("q")


# -- registry and config ---------------------------------------------------------


def test_exa_is_a_known_search_provider() -> None:
    assert "exa" in known_search_providers()


def test_the_factory_gives_exa_a_describer_only_when_there_is_a_youtube_key() -> None:
    with_key = get_search_provider("exa", exa_api_key="k", api_key="yt")
    without = get_search_provider("exa", exa_api_key="k")
    assert with_key.units_per_search() == 1
    assert without.units_per_search() == 0


def _write_config(tmp_path: Path, providers: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(
        f'[library]\npath = "{(tmp_path / "lib").as_posix()}"\n\n[providers]\n{providers}\n\n'
        '[llm]\nbase_url = "https://example.invalid"\nmodel = "m"\n',
        encoding="utf-8",
    )
    return path


def test_config_reads_the_exa_key_and_search_also(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    monkeypatch.setenv("MARGINALIA_CONFIG", str(_write_config(tmp_path, 'exa_api_key = "k"\nsearch_also = ["exa", "exa"]')))
    config = load_config()
    assert config.exa_api_key == "k"
    assert config.search_also == ("exa",)


def test_config_defaults_to_no_second_source_and_the_env_key(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("EXA_API_KEY", "from-env")
    monkeypatch.setenv("MARGINALIA_CONFIG", str(_write_config(tmp_path, "")))
    config = load_config()
    assert config.search_also == ()
    assert config.exa_api_key == "from-env"


def test_config_refuses_a_search_also_that_is_not_a_list(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("MARGINALIA_CONFIG", str(_write_config(tmp_path, 'search_also = "exa"')))
    with pytest.raises(ConfigError):
        load_config()


# -- search_also: a second source beside the chain --------------------------------


def result(video_id: str) -> SearchResult:
    return SearchResult(
        video_id=video_id, title=f"Video {video_id}", channel="c", description="",
        duration_s=600, published_at="2026-01-01T00:00:00Z", view_count=10,
    )


class Fake:
    def __init__(self, name, results=(), raises=None, applied=None, units=0):
        self.name = name
        self._results = list(results)
        self._raises = raises
        self._applied = applied
        self._units = units
        self.calls = 0

    def search(self, query, limit=25, filters=None):
        self.calls += 1
        if self._raises is not None:
            raise self._raises
        self._last = filters or SearchFilters()
        return [replace(r, provider=self.name) for r in self._results]

    def quota_remaining(self):
        return 100

    def units_per_search(self):
        return 101

    def applied_filters(self):
        return self._applied if self._applied is not None else self._last

    def units_spent(self):
        return self._units


@pytest.fixture()
def ledger(tmp_path: Path):
    with Ledger(tmp_path / "library" / "ledger.db") as instance:
        yield instance


def wire(monkeypatch, registry: dict) -> None:
    def factory(name, **_):
        provider = registry[name]
        if isinstance(provider, Exception):
            raise provider
        return provider

    monkeypatch.setattr("marginalia.flow.search.get_search_provider", factory)


def test_the_second_source_adds_its_candidates_after_the_chains(tmp_path, ledger, monkeypatch) -> None:
    primary = Fake("youtube_api", [result(A), result(B)], units=101)
    extra = Fake("exa", [result(B), result(C)], units=1)
    wire(monkeypatch, {"youtube_api": primary, "exa": extra})
    config = make_config(tmp_path, search_order=("youtube_api",), search_also=("exa",))

    run = run_search(config, ledger, "q")

    assert [c.video_id for c in run.candidates] == [A, B, C]
    assert [c.result.provider for c in run.candidates] == ["youtube_api", "youtube_api", "exa"]
    assert run.provider == "youtube_api+exa"
    assert run.quota_units == 102
    assert run.fallbacks == []


def test_the_row_claims_only_the_filters_both_sources_applied(tmp_path, ledger, monkeypatch) -> None:
    asked = SearchFilters(published_after="2025-01-01", relevance_language="es")
    primary = Fake("youtube_api", [result(A)])
    extra = Fake("exa", [result(C)], applied=SearchFilters(published_after="2025-01-01"))
    wire(monkeypatch, {"youtube_api": primary, "exa": extra})
    config = make_config(tmp_path, search_order=("youtube_api",), search_also=("exa",))

    run = run_search(config, ledger, "q", filters=asked)

    assert run.filters == asked
    assert run.filters_applied == SearchFilters(published_after="2025-01-01")


def test_a_second_source_with_nothing_to_add_changes_nothing_on_the_row(tmp_path, ledger, monkeypatch) -> None:
    asked = SearchFilters(relevance_language="es")
    primary = Fake("youtube_api", [result(A)])
    extra = Fake("exa", [], applied=SearchFilters())
    wire(monkeypatch, {"youtube_api": primary, "exa": extra})
    config = make_config(tmp_path, search_order=("youtube_api",), search_also=("exa",))

    run = run_search(config, ledger, "q", filters=asked)

    assert run.provider == "youtube_api"
    assert run.filters_applied == asked


@pytest.mark.parametrize(
    "failure",
    [
        ProviderUnavailable("no key"),
        QuotaExhausted("credits"),
        TransientError("blip"),
        PermanentError("rejected"),
    ],
)
def test_a_failing_second_source_never_stops_the_search(tmp_path, ledger, monkeypatch, failure) -> None:
    primary = Fake("youtube_api", [result(A)])
    extra = failure if isinstance(failure, ProviderUnavailable) else Fake("exa", raises=failure)
    wire(monkeypatch, {"youtube_api": primary, "exa": extra})
    config = make_config(tmp_path, search_order=("youtube_api",), search_also=("exa",))

    run = run_search(config, ledger, "q")

    assert [c.video_id for c in run.candidates] == [A]
    assert run.provider == "youtube_api"
    assert [name for name, _ in run.fallbacks] == ["exa"]
    assert "beside the chain" in run.fallbacks[0][1]


def test_a_source_that_answered_as_the_chain_is_not_asked_twice(tmp_path, ledger, monkeypatch) -> None:
    extra = Fake("exa", [result(A)])
    wire(monkeypatch, {"exa": extra})
    config = make_config(tmp_path, search_order=("exa",), search_also=("exa",))

    run = run_search(config, ledger, "q")

    assert extra.calls == 1
    assert run.provider == "exa"


def test_the_second_source_runs_even_when_the_chain_fell_to_its_overflow(tmp_path, ledger, monkeypatch) -> None:
    primary = Fake("youtube_api", raises=QuotaExhausted("spent"))
    overflow = Fake("ytdlp_search", [result(A)])
    extra = Fake("exa", [result(C)])
    wire(monkeypatch, {"youtube_api": primary, "ytdlp_search": overflow, "exa": extra})
    config = make_config(tmp_path, search_order=("youtube_api", "ytdlp_search"), search_also=("exa",))

    run = run_search(config, ledger, "q")

    assert [c.video_id for c in run.candidates] == [A, C]
    assert run.provider == "ytdlp_search+exa"
    assert [name for name, _ in run.fallbacks] == ["youtube_api"]


def test_exa_key_alone_does_not_enable_exa(tmp_path, ledger, monkeypatch) -> None:
    primary = Fake("youtube_api", [result(A)])
    extra = Fake("exa", [result(C)])
    wire(monkeypatch, {"youtube_api": primary, "exa": extra})
    config = make_config(tmp_path, search_order=("youtube_api",), exa_api_key="k")

    run = run_search(config, ledger, "q")

    assert [c.video_id for c in run.candidates] == [A]
    assert extra.calls == 0


def test_exa_in_the_chain_means_no_quota_ceiling(tmp_path, ledger, monkeypatch) -> None:
    provider = ExaSearchProvider("k", transport=ExaTransport())
    wire(monkeypatch, {"exa": provider})
    config = make_config(tmp_path, search_order=("exa",))
    assert quota_headroom(config, ledger) == (None, 0)
