"""Changing provider: what each refusal tells the user, and what it costs them to find out.

Offline. The wire tests send the real client library's requests to a server on
127.0.0.1; everything else replays invented failures through an injected
transport. Where a provider's behaviour is imitated, it is one its own
documentation describes.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import make_llm_config
from test_llm import APIConnectionError, FakeResponse, HttpError, client

from marginalia import llm
from marginalia.cli import EXIT_FAILED, EXIT_OK, EXIT_USAGE, main
from marginalia.config import ConfigError, load_config
from marginalia.llm import (
    LlmBillingError,
    LlmClient,
    LlmConfigError,
    LlmError,
    LlmRequestTooLarge,
)

KEY = "sk-secret-0123456789"
ECHO = "words from a transcript"


class Refusal(HttpError):
    """A refusal shaped like the client library's: `code`, `type` and `param`
    lifted from the body, and the body itself in the text."""

    def __init__(self, status: int, text: str = "", **fields: object) -> None:
        super().__init__(status)
        self.args = (f"Error code: {status} - {text}",)
        self.code = fields.get("code")
        self.type = fields.get("type")
        self.param = fields.get("param")


def refused(error: Exception, **config: object) -> str:
    instance, calls = client(error, config=config)
    with pytest.raises(LlmConfigError) as caught:
        instance.complete("s", "u", task="write_brief")
    assert len(calls) == 1
    return str(caught.value)


# -- a refused setting is named, with the place it is set --------------------

TASKS = {"write_brief": {"reasoning_effort": "max"}}


def test_the_setting_a_refusal_names_is_pointed_at() -> None:
    said = refused(
        Refusal(400, code="unsupported_value", param="reasoning_effort"),
        tasks=TASKS, extra={"temperature": 0},
    )
    assert "reasoning_effort, set in [llm.tasks.write_brief] extra" in said
    assert "temperature" not in said and "api_key" not in said


def test_a_setting_named_only_in_the_text_is_found_and_the_text_is_not_repeated() -> None:
    said = refused(
        Refusal(400, f"temperature 0 is not supported. {ECHO}"), tasks=TASKS, extra={"temperature": 0}
    )
    assert "temperature, set in [llm] extra" in said
    assert ECHO not in said


def test_a_refusal_that_names_nothing_lists_the_settings_sent() -> None:
    said = refused(Refusal(422), tasks=TASKS, extra={"temperature": 0})
    assert "llm.model='test-model'" in said
    assert "temperature (set in [llm] extra)" in said
    assert "reasoning_effort (set in [llm.tasks.write_brief] extra)" in said


def test_a_refused_baseline_field_points_at_the_table_that_renames_it() -> None:
    said = refused(Refusal(400, code="unsupported_parameter", param="max_tokens"))
    assert "max_tokens, which [llm.fields] can rename" in said


def test_the_role_on_every_message_is_not_a_refused_user_field() -> None:
    said = refused(Refusal(400, "{'messages': [{'role': 'user', 'content': '...'}]}"))
    assert "[llm.fields]" not in said


# -- a wrong address ---------------------------------------------------------


@pytest.mark.parametrize("status", [401, 403, 404, 405])
def test_a_refusal_a_wrong_address_can_cause_names_the_address(status: int) -> None:
    assert "llm.base_url='https://example.invalid/v1'" in refused(Refusal(status))


def test_no_answer_names_the_address() -> None:
    instance, _ = client(APIConnectionError(), max_attempts=1)
    with pytest.raises(LlmError, match="no answer from llm.base_url='https://example.invalid/v1'"):
        instance.complete("s", "u")


def test_a_web_page_instead_of_an_answer_names_the_address() -> None:
    instance, calls = client("<html>Welcome</html>")
    with pytest.raises(LlmError, match="llm.base_url='https://example.invalid/v1'"):
        instance.complete("s", "u")
    assert len(calls) == 1


@pytest.mark.parametrize(
    "config, says",
    [
        ({"base_url": "localhost:11434/v1"}, "llm.base_url must start with https://"),
        ({"api_key": f"{KEY}\u201d"}, "llm.api_key holds a character"),
        ({"api_key": f"{KEY}\nx"}, "llm.api_key holds a character"),
    ],
)
def test_what_cannot_be_sent_is_refused_before_any_request(config, says) -> None:
    slept: list[float] = []
    instance = LlmClient(make_llm_config(**config), sleep=slept.append)
    with pytest.raises(LlmConfigError, match=says) as caught:
        instance.complete("s", "u")
    assert slept == []
    assert KEY not in str(caught.value)


# -- an unpaid account, and a failure inside a 200 ---------------------------


@pytest.mark.parametrize(
    "fields",
    [
        {"code": "credit_balance_exhausted", "type": "insufficient_quota"},
        {"code": "insufficient_quota"},
        {"code": "project_spend_limit_exceeded"},
        {"type": "exceeded_current_quota_error"},
    ],
)
def test_an_unpaid_account_sent_as_a_429_is_not_waited_out(fields) -> None:
    instance, calls = client(Refusal(429, **fields))
    with pytest.raises(LlmBillingError, match="cannot pay"):
        instance.complete("s", "u")
    assert len(calls) == 1


@pytest.mark.parametrize(
    "fields",
    [
        {"code": "rate_limit_exceeded", "type": "tokens"},
        {"type": "rate_limit_reached_error"},
        {},  # one provider says "you exceeded your current quota" for a per-minute limit
    ],
)
def test_a_rate_limit_is_still_waited_out(fields) -> None:
    limited = Refusal(429, "You exceeded your current quota", **fields)
    instance, calls = client(limited, limited, FakeResponse("ok"))
    assert instance.complete("s", "u").text == "ok"
    assert len(calls) == 3


def body(error: object) -> SimpleNamespace:
    return SimpleNamespace(choices=None, error=error)


def half_an_answer(error: object) -> FakeResponse:
    response = FakeResponse("half an ans")
    response.choices[0].finish_reason = "error"
    response.choices[0].error = error
    return response


def test_half_an_answer_with_no_error_beside_it_is_not_an_answer() -> None:
    instance, calls = client(half_an_answer(None), FakeResponse("whole"))
    assert instance.complete("s", "u").text == "whole"
    assert len(calls) == 2


@pytest.mark.parametrize("failed", [body, half_an_answer])
def test_an_outage_reported_inside_a_200_is_retried(failed) -> None:
    instance, calls = client(failed({"code": 502, "message": ECHO}), FakeResponse("whole"))
    assert instance.complete("s", "u").text == "whole"
    assert len(calls) == 2


@pytest.mark.parametrize("failed, attempts", [(body, 10), (half_an_answer, 4)])
def test_a_failure_part_way_through_an_answer_is_not_waited_out(failed, attempts) -> None:
    """Half an answer was served and is probably billed, so it is not an outage."""
    instance, calls = client(*[failed({"code": 502})] * 12)
    with pytest.raises(LlmError):
        instance.complete("s", "u")
    assert len(calls) == attempts


@pytest.mark.parametrize("failed", [body, half_an_answer])
def test_a_refusal_reported_inside_a_200_is_a_refusal(failed) -> None:
    instance, calls = client(failed({"code": 402, "message": ECHO}))
    with pytest.raises(LlmBillingError) as caught:
        instance.complete("s", "u")
    assert len(calls) == 1
    assert ECHO not in str(caught.value)


def test_an_overflow_reported_inside_a_200_condemns_one_request_only() -> None:
    instance, _ = client(body({"code": 400, "message": "maximum context length exceeded"}))
    with pytest.raises(LlmRequestTooLarge):
        instance.complete("s", "u")


@pytest.mark.parametrize("status", [524, 529])
def test_a_gateway_that_gave_up_is_an_outage(status: int) -> None:
    instance, calls = client(*[Refusal(status)] * 12)
    with pytest.raises(LlmError, match=f"transient HTTP {status}"):
        instance.complete("s", "u")
    assert len(calls) == 10


def test_an_answer_sent_in_parts_is_read_without_its_thinking() -> None:
    parts = [
        {"type": "thinking", "thinking": [{"type": "text", "text": "VERDICT: NO"}]},
        {"type": "text", "text": "VERDICT: "},
        {"type": "text", "text": "YES"},
    ]
    instance, _ = client(FakeResponse(parts))  # type: ignore[arg-type]
    assert instance.complete("s", "u").text == "VERDICT: YES"


# -- waiting -----------------------------------------------------------------


def test_a_long_wait_says_so_once(caplog) -> None:
    instance, _ = client(*[HttpError(503)] * 20, max_attempts=4)
    for _ in range(2):
        with pytest.raises(LlmError):
            instance.complete("s", "u")
    said = [r for r in caplog.records if "still trying" in r.getMessage()]
    assert len(said) == 1
    assert said[0].levelname == "WARNING"
    assert "https://example.invalid/v1" in said[0].getMessage()


def test_a_blip_stays_quiet(caplog) -> None:
    instance, _ = client(HttpError(503), FakeResponse("ok"))
    instance.complete("s", "u")
    assert not [r for r in caplog.records if r.levelname == "WARNING"]


@pytest.mark.parametrize("seconds, attempts", [(420.0, 4), (1.0, 10)])
def test_attempts_that_run_to_the_timeout_count_as_waiting(monkeypatch, seconds, attempts) -> None:
    """Ten attempts of 420s each held one call for more than an hour."""
    now = [0.0]
    monkeypatch.setattr(llm.time, "monotonic", lambda: now[0])
    calls = []

    def transport(**request):
        calls.append(request)
        now[0] += seconds
        raise APIConnectionError()

    instance = LlmClient(make_llm_config(), transport=transport, sleep=lambda s: None)
    with pytest.raises(LlmError):
        instance.complete("s", "u")
    assert len(calls) == attempts


def test_connecting_has_its_own_short_timeout() -> None:
    timeout = LlmClient(make_llm_config(timeout_s=420.0))._openai().timeout
    assert (timeout.connect, timeout.read) == (20.0, 420.0)
    assert LlmClient(make_llm_config(timeout_s=5.0))._openai().timeout.connect == 5.0


# -- on the wire ---------------------------------------------------------------


@pytest.fixture()
def server():
    """A loopback server that keeps each request's body and answers `ready`,
    or `state["refuse"](body)` when that returns a status and a reply."""
    state: dict = {"bodies": [], "refuse": lambda sent: None}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["bodies"].append(sent)
            status, reply = state["refuse"](sent) or (200, {
                "id": "x", "object": "chat.completion", "created": 1, "model": "m",
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": "ready"}}],
            })
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: object) -> None:
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, args=(0.01,), daemon=True).start()
    state["address"] = f"127.0.0.1:{httpd.server_port}/v1"
    yield state
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture()
def configured(tmp_path: Path, monkeypatch, server):
    """Write a config for the loopback server; more TOML goes at its end."""
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    path = tmp_path / "config.toml"
    monkeypatch.setenv("MARGINALIA_CONFIG", str(path))

    def write(more: str = "", address: str | None = None) -> Path:
        path.write_text(
            f'[library]\npath = "{(tmp_path / "library").as_posix()}"\n\n[llm]\nprovider = "p"\n'
            f'api_key = "{KEY}"\nbase_url = "{address or "http://" + server["address"]}"\n'
            f'model = "m"\nmax_tokens = 64\n{more}',
            encoding="utf-8",
        )
        return path

    return write


def test_without_a_fields_table_the_request_is_the_baseline(configured, server) -> None:
    configured()
    LlmClient(load_config().llm).complete("s", "u")
    assert set(server["bodies"][0]) == {"model", "messages", "max_tokens", "user"}


def test_the_fields_table_renames_the_ceiling_and_leaves_out_the_user(configured, server) -> None:
    configured('[llm.fields]\nmax_tokens = "max_completion_tokens"\nuser = ""\n')
    LlmClient(load_config().llm).complete("s", "u", max_tokens=99)
    sent = server["bodies"][0]
    assert set(sent) == {"model", "messages", "max_completion_tokens"}
    assert sent["max_completion_tokens"] == 99


@pytest.mark.parametrize(
    "reply, says",
    [
        ([{"error": {"code": 400, "message": "Invalid reasoning_effort: max"}}],
         "reasoning_effort, set in [llm.tasks.t] extra"),
        ({"detail": [{"type": "extra_forbidden", "loc": ["body", "user"], "input": "x"}]},
         "user, which [llm.fields] can rename"),
    ],
)
def test_a_refusal_with_no_error_object_is_read_too(configured, server, reply, says) -> None:
    """The client library leaves such a body out of its message."""
    configured('[llm.tasks.t]\nextra = { reasoning_effort = "max" }\n')
    server["refuse"] = lambda sent: (422, reply)
    with pytest.raises(LlmConfigError) as caught:
        LlmClient(load_config().llm).complete("s", "u", task="t")
    assert says in str(caught.value)


def test_an_overflow_with_no_error_object_condemns_one_request_only(configured, server) -> None:
    configured()
    server["refuse"] = lambda sent: (
        400, {"object": "error", "message": f"Prompt 9 > 5 maximum context length {ECHO}"}
    )
    with pytest.raises(LlmRequestTooLarge) as caught:
        LlmClient(load_config().llm).complete("s", "u")
    assert ECHO not in str(caught.value)


@pytest.mark.parametrize(
    "table, says",
    [
        ('temperature = "t"', "temperature"),
        ('max_tokens = ""', "cannot be left out"),
        ("user = false", "table of field names"),
    ],
)
def test_a_fields_table_that_cannot_work_is_refused(configured, table, says) -> None:
    configured(f"[llm.fields]\n{table}\n")
    with pytest.raises(ConfigError, match=says):
        load_config()


# -- `marg llm-check` --------------------------------------------------------


def test_llm_check_asks_once_when_the_provider_is_down(configured, server, monkeypatch, capsys) -> None:
    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail("llm-check waited"))
    configured()
    server["refuse"] = lambda sent: (503, {})
    assert main(["llm-check"]) == EXIT_USAGE
    assert len(server["bodies"]) == 1


BLOCKS = (
    '[llm.tasks.write_brief]\nextra = { reasoning_effort = "max" }\n'
    '[llm.tasks.write_note]\nextra = { reasoning_effort = "low" }\n'
    '[llm.tasks.mark_note]\nextra = { reasoning_effort = "low" }\n'
)


def test_llm_check_says_which_settings_it_did_not_test(configured, server, capsys) -> None:
    configured(BLOCKS)
    assert main(["llm-check"]) == EXIT_OK
    assert len(server["bodies"]) == 1
    assert "3 task(s)" in capsys.readouterr().out


def test_llm_check_tasks_finds_the_block_a_provider_refuses(configured, server, capsys) -> None:
    configured(BLOCKS)
    server["refuse"] = lambda sent: (
        (400, {"error": {"message": f"reasoning_effort: {ECHO}"}})
        if sent.get("reasoning_effort") == "max" else None
    )
    assert main(["llm-check", "--tasks"]) == EXIT_FAILED
    out = capsys.readouterr().out
    assert len(server["bodies"]) == 3, "one plain, and one per different block"
    assert "for write_brief: FAILED" in out
    assert "for write_note, mark_note: accepted" in out
    assert ECHO not in out


# -- secrets -----------------------------------------------------------------


def test_a_key_in_the_address_is_never_printed_or_logged(configured, server, tmp_path, capsys) -> None:
    configured(address=f"http://me:{KEY}@{server['address']}?key={KEY}")
    main(["llm-check"])
    server["refuse"] = lambda sent: (404, {})
    main(["llm-check"])
    captured = capsys.readouterr()
    assert server["address"] in captured.out and server["address"] in captured.err
    logs = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "library").rglob("*.log"))
    assert KEY not in captured.out + captured.err + logs


@pytest.mark.parametrize(
    "address",
    [
        f"https://me:{KEY}@[::1/v1",  # a bracket left open
        f"https://me:{KEY}@[bad]/v1",
        f"https://me:{KEY}@exa\u2100mple/v1",  # Python's own parser quotes this one whole
        f"https://me:{KEY}@127.0.0.1:port/v1",
    ],
)
def test_an_address_that_cannot_be_read_is_refused_without_repeating_it(
    configured, tmp_path, capsys, address
) -> None:
    configured(address=address)

    assert main(["llm-check"]) == EXIT_USAGE
    assert main(["brief", "widgets"]) == EXIT_FAILED

    said = capsys.readouterr().err
    assert said.count("llm.base_url is not a web address that can be used") == 2, said
    assert KEY not in said and "still trying" not in said
    assert all(KEY not in log.read_text(encoding="utf-8") for log in tmp_path.rglob("*.log"))


@pytest.mark.parametrize("password", [f"{KEY}[x", f"{KEY}]x", f"{KEY}@x"])
def test_an_address_the_client_library_takes_is_not_refused(
    configured, server, capsys, password
) -> None:
    configured(address=f"http://me:{password}@{server['address']}")

    assert main(["llm-check"]) == EXIT_OK
    out = capsys.readouterr().out
    assert f"base_url=http://{server['address']}" in out and KEY not in out


def test_a_config_printed_whole_does_not_hold_its_keys(configured, monkeypatch) -> None:
    monkeypatch.setenv("YOUTUBE_API_KEY", "youtube-secret")
    configured()
    shown = repr(load_config())
    assert KEY not in shown and "youtube-secret" not in shown


def test_a_providers_reply_does_not_reach_the_log_file(configured, server, tmp_path) -> None:
    """The error itself carried none of it. The traceback logged beside the
    error printed its cause, which is the client library's, body and all."""
    configured()
    server["refuse"] = lambda sent: (
        400, {"error": {"message": f"maximum context length exceeded: {ECHO}"}}
    )
    assert main(["brief", "widgets"]) == EXIT_FAILED
    logs = [p.read_text(encoding="utf-8") for p in (tmp_path / "library").rglob("*.log")]
    assert logs and ECHO not in "".join(logs)
