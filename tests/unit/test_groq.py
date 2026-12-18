import json
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from mudhakir.cli import app
from mudhakir.config import GROQ_MODEL, GROQ_URL, Settings, load
from mudhakir.errors import ProviderFailure, StudyError
from mudhakir.llm import provider
from mudhakir.llm.groq import GroqProvider
from mudhakir.tasks.run import study


def test_consent_and_host(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(StudyError, match="allow-remote"):
        provider(Settings(provider="groq"), print)
    with pytest.raises(ProviderFailure, match="GROQ_API_KEY"):
        provider(Settings(provider="groq", allow_remote=True), print)
    with pytest.raises(StudyError):
        load(provider="groq", base_url="https://example.org")
    with pytest.raises(StudyError):
        GroqProvider(Settings(provider="groq"))
    assert Settings(provider="groq").model == GROQ_MODEL
    assert load(provider="groq", model="custom").model == "custom"
    runner = CliRunner()
    args = ["summarize", "examples/water.md", "--provider", "groq"]
    assert runner.invoke(app, args).exit_code == 2
    assert runner.invoke(app, args + ["--offline"]).exit_code == 0


def intercept(monkeypatch, responses):
    seen = []
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")

    def fake(self, url, *, json, headers):
        assert url == GROQ_URL + "/chat/completions"
        assert headers == {"Authorization": "Bearer fake-key"}
        assert self.trust_env is False and not self.follow_redirects
        seen.append(json)
        return responses.pop(0)

    monkeypatch.setattr(httpx.Client, "post", fake)
    return seen


def test_contract_retry_and_cache(monkeypatch, tmp_path):
    path = tmp_path / "عربي.md"
    path.write_text("الطاقة هي القدرة على العمل.")
    seen = intercept(
        monkeypatch,
        [
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]}),
            httpx.Response(
                200,
                json={
                    "choices": [
                        {"message": {"content": '{"points":["الطاقة هي القدرة على العمل."]}'}}
                    ]
                },
            ),
        ],
    )
    cfg = Settings(provider="groq", allow_remote=True)
    warnings = []
    for _ in range(2):
        assert (
            study(path, cfg, "summary", warn=warnings.append).summary[0].text.startswith("الطاقة")
        )
    assert len(seen) == 3 and seen[0]["model"] == GROQ_MODEL
    assert seen[0]["response_format"]["type"] == "json_object"
    assert "points" in seen[0]["messages"][0]["content"]
    assert "missing" in seen[-1]["messages"][1]["content"]
    assert "Groq" in warnings[0] and "fake-key" not in json.dumps([warnings, seen])
    assert b"fake-key" not in (Path.home() / ".cache/mudhakir/results.db").read_bytes()


@pytest.mark.parametrize("status", [302, 400, 401, 403, 413, 429, 500, 503, 200])
def test_abort_without_leak(monkeypatch, status):
    seen = intercept(
        monkeypatch,
        [httpx.Response(status, headers={"Retry-After": "90"}, text="private fake-key")],
    )
    with pytest.raises(ProviderFailure) as e:
        study(Path("examples/water.md"), Settings(provider="groq", allow_remote=True), "all")
    assert "private" not in str(e.value) and "fake-key" not in str(e.value)
    assert len(seen) == 1


def test_groq_ask_explicit(monkeypatch):
    seen = intercept(
        monkeypatch,
        [
            httpx.Response(
                200,
                json={"choices": [{"message": {"content": '{"answer":"بخار","references":[1]}'}}]},
            )
        ],
    )
    args = [
        "ask",
        "ما هو التبخر؟",
        "examples/water.md",
        "examples/geometry.md",
        "--generate",
        "--provider",
        "groq",
    ]
    cli = CliRunner()
    assert cli.invoke(app, args).exit_code == 2 and not seen
    result = cli.invoke(app, args + ["--allow-remote"])
    assert result.exit_code == 0 and "بخار" in result.stdout
    assert "القطر" not in seen[0]["messages"][1]["content"]


def test_abort_between_requests(monkeypatch):
    from mudhakir.llm.groq import check_connection

    def cancelled():
        raise ProviderFailure("أُلغي / Cancelled")

    seen = intercept(monkeypatch, [])
    token = check_connection.set(cancelled)
    try:
        with pytest.raises(ProviderFailure, match="Cancelled"):
            GroqProvider(Settings(provider="groq", allow_remote=True)).generate("نص", {})
    finally:
        check_connection.reset(token)
    assert not seen
    with pytest.raises(StudyError):
        load(provider="groq", model="gsk_invalid")
