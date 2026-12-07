"""Experiment 1's LLM half picks its model like the app, then keeps it.
Needs google-genai; skipped in CI."""

import json
import os
import sys

import pytest

pytest.importorskip("google.genai")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "experiments"))

import exp1_reproducibility as exp1  # noqa: E402
from src import llm  # noqa: E402


class _Err(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class _Response:
    text = json.dumps({"target_ipa": "kamsahamnida", "actual_ipa": "kamsahamunida"})


class _Client:
    def __init__(self, failures):
        self.failures, self.tried = failures, []
        self.models = self

    def generate_content(self, model, contents, config):
        self.tried.append(model)
        if model in self.failures:
            raise _Err(self.failures[model])
        return _Response()


def test_an_overloaded_first_model_falls_through_then_stays(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_MODELS", ("a", "b", "c"))
    client = _Client({"a": 503})
    run, model = exp1.run_v1_once(client)
    assert model == "b" and run["score"] > 0
    _, again = exp1.run_v1_once(client, model)
    assert again == "b"
    assert client.tried == ["a", "b", "b"]


def test_no_result_at_all_exits_with_the_error(monkeypatch):
    monkeypatch.setattr(llm, "GEMINI_MODELS", ("a",))
    monkeypatch.setattr(exp1, "_get_client", lambda: _Client({"a": 503}))
    monkeypatch.setattr(exp1.time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", ["exp1", "2", "--out", os.devnull])
    with pytest.raises(SystemExit) as e:
        exp1.main()
    assert "no LLM result" in str(e.value) and "503" in str(e.value)
