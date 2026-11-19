"""Coaching-model fallback (src/llm.py). Needs google-genai; skipped in CI."""

import pytest

pytest.importorskip("google.genai")

from src import llm  # noqa: E402


class _Err(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class _Client:
    """Fails with the given code per model; answers 'ok' otherwise."""

    def __init__(self, failures):
        self.failures, self.tried = failures, []
        self.models = self

    def generate_content(self, model, contents, config):
        self.tried.append(model)
        if model in self.failures:
            raise _Err(self.failures[model])
        return "ok"


def test_falls_through_overloaded_and_unavailable_models(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_MODELS", ("a", "b", "c"))
    client = _Client({"a": 503, "b": 404})
    assert llm._generate(client, "x", None) == ("ok", "c")
    assert client.tried == ["a", "b", "c"]


class ReadTimeout(Exception):
    """Named like httpx's: a client-side timeout carries no status code."""


def test_a_model_that_times_out_falls_through(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_MODELS", ("a", "b", "c"))
    client = _Client({"a": 504})
    real = client.generate_content

    def generate(model, contents, config):
        if model == "b":
            client.tried.append(model)
            raise ReadTimeout()
        return real(model, contents, config)

    client.generate_content = generate
    assert llm._generate(client, "x", None) == ("ok", "c")
    assert client.tried == ["a", "b", "c"]


def test_the_client_has_a_timeout(monkeypatch):
    monkeypatch.setattr(llm, "get_gemini_api_key", lambda: "k")
    client = llm._get_client()
    assert client._api_client._http_options.timeout == llm._TIMEOUT_MS


def test_other_errors_are_not_retried_on_another_model(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_MODELS", ("a", "b"))
    client = _Client({"a": 400})
    with pytest.raises(_Err):
        llm._generate(client, "x", None)
    assert client.tried == ["a"]


def test_raises_the_last_error_when_every_model_fails(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_MODELS", ("a", "b"))
    with pytest.raises(_Err) as e:
        llm._generate(_Client({"a": 503, "b": 429}), "x", None)
    assert e.value.code == 429


class _Resp:
    def __init__(self, status, content=""):
        self.status_code, self.text = status, content
        self._content = content

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


def test_openai_falls_through_its_own_models(monkeypatch):
    monkeypatch.setattr(llm, "OPENAI_MODELS", ("x", "y"))
    calls = []

    def post(url, json, headers, timeout):
        calls.append(json["model"])
        return _Resp(503) if json["model"] == "x" else _Resp(200, '{"a": 1}')

    assert llm._openai_generate("k", "p", True, post=post) == ('{"a": 1}', "y")
    assert calls == ["x", "y"]


def test_coaching_falls_back_to_openai_when_gemini_fails(monkeypatch):
    def gemini_down(*a, **k):
        raise _Err(503)

    monkeypatch.setattr(llm, "_generate", gemini_down)
    monkeypatch.setattr(llm, "get_gemini_api_key", lambda: "g")
    monkeypatch.setattr(llm, "get_openai_api_key", lambda: "o")
    monkeypatch.setattr(llm, "_openai_generate",
                        lambda key, prompt, json_mode: ('{"feedback_jp": "x"}', "gpt-test"))
    out = llm.generate_feedback("가", "가", "ka", "가", "가", "ka", 100, [])
    assert out == {"feedback_jp": "x", "model": "gpt-test"}


def test_without_an_openai_key_the_gemini_error_stands(monkeypatch):
    def gemini_down(*a, **k):
        raise _Err(503)

    monkeypatch.setattr(llm, "_generate", gemini_down)
    monkeypatch.setattr(llm, "get_gemini_api_key", lambda: "g")
    monkeypatch.setattr(llm, "get_openai_api_key", lambda: None)
    with pytest.raises(llm.GeminiUnavailableError):
        llm.translate_jp_to_kr("こんにちは")
