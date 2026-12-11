"""Week 6, step 2: the JSONL response cache.

Every test uses a temporary file: the committed data/llm_cache/responses.jsonl
must never be touched by a test run.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src" / "search"))

from src.search import answer_format  # noqa: E402
from src.search import pipeline as pipeline_module  # noqa: E402
from src.search.llm_cache import (  # noqa: E402
    DEFAULT_PATH,
    CacheMiss,
    LLMCache,
    cache_key,
)
from src.search.pipeline import LegalRAGPipeline  # noqa: E402

MESSAGES = [
    {"role": "system", "content": "Tu es un assistant juridique."},
    {"role": "user", "content": "Quelle est la durée de la période d'essai ?\n"
                                "Passage 1 : loi 90-11, art. 18."},
]

MODEL = "fake-model"


class FakeModel:
    """A call_fn that records its calls and never touches the network."""

    def __init__(self, answer="six (06) mois.", finish_reason="stop"):
        self.answer = answer
        self.finish_reason = finish_reason
        self.calls = []

    def __call__(self, messages, model):
        self.calls.append({"messages": messages, "model": model})
        return self.answer, self.finish_reason


def never_called(messages, model):
    raise AssertionError("the model must not be called")


def test_miss_then_hit_calls_the_model_once(tmp_path):
    cache = LLMCache(tmp_path / "responses.jsonl")
    fake = FakeModel()

    first = cache.call(MESSAGES, MODEL, fake)
    second = cache.call(MESSAGES, MODEL, fake)

    assert len(fake.calls) == 1
    assert first == ("six (06) mois.", "stop", False)
    assert second[0] == first[0]
    assert second[1] == first[1]
    assert second[2] is True
    assert (cache.hits, cache.api_calls) == (1, 1)


def test_different_messages_have_different_keys():
    other = [dict(message) for message in MESSAGES]
    other[1]["content"] += " Passage 2 : loi 90-11, art. 20."

    assert cache_key(MODEL, MESSAGES) != cache_key(MODEL, other)
    assert cache_key(MODEL, MESSAGES) != cache_key("other-model", MESSAGES)


def test_mode_only_raises_a_cache_miss_without_calling(tmp_path):
    path = tmp_path / "responses.jsonl"
    cache = LLMCache(path, mode="only")
    fake = FakeModel()

    with pytest.raises(CacheMiss) as caught:
        cache.call(MESSAGES, MODEL, fake)

    assert caught.value.key == cache_key(MODEL, MESSAGES)
    assert fake.calls == []
    assert path.exists() is False


def test_mode_refresh_calls_again_and_the_new_answer_wins(tmp_path):
    path = tmp_path / "responses.jsonl"
    LLMCache(path).call(MESSAGES, MODEL, FakeModel("first answer"))

    refresh = LLMCache(path, mode="refresh")
    fake = FakeModel("second answer")
    assert refresh.call(MESSAGES, MODEL, fake)[0] == "second answer"
    assert len(fake.calls) == 1

    reloaded = LLMCache(path)
    assert reloaded.call(MESSAGES, MODEL, never_called)[0] == "second answer"


def test_a_failed_call_writes_nothing(tmp_path):
    path = tmp_path / "responses.jsonl"

    def boom(messages, model):
        raise RuntimeError("API down")

    cache = LLMCache(path)
    with pytest.raises(RuntimeError):
        cache.call(MESSAGES, MODEL, boom)

    assert path.exists() is False
    assert cache.hits == 0
    # The key is still absent: the next call must reach the model again.
    assert cache.get(MESSAGES, MODEL) is None


def test_the_file_is_valid_jsonl_without_any_key(tmp_path):
    path = tmp_path / "responses.jsonl"
    LLMCache(path).call(MESSAGES, MODEL, FakeModel())

    text = path.read_text(encoding="utf-8")
    entries = [json.loads(line) for line in text.splitlines() if line.strip()]

    assert len(entries) == 1
    entry = entries[0]
    assert entry["key"] == cache_key(MODEL, MESSAGES)
    assert entry["model"] == MODEL
    assert entry["prompt_version"] == answer_format.PROMPT_VERSION
    assert entry["finish_reason"] == "stop"
    assert entry["answer"] == "six (06) mois."
    assert entry["messages"] == MESSAGES
    assert entry["prompt_chars"] == sum(len(m["content"]) for m in MESSAGES)
    assert entry["question"].startswith("Quelle est la durée")
    assert entry["created"]
    assert "gsk_" not in text
    assert "GROQ_API_KEY" not in text


def test_default_path_is_the_committed_file():
    assert DEFAULT_PATH == ROOT / "data" / "llm_cache" / "responses.jsonl"


def test_run_traced_reports_hit_and_counts_api_calls(tmp_path, monkeypatch):
    """The pipeline, not just the module: miss then hit, one real call."""
    pipeline = LegalRAGPipeline(cache_path=tmp_path / "responses.jsonl")
    fake = FakeModel("(a) six (06) mois.\n(b) art. 18.\n(c) art. 18.\n(d) moyenne.")
    monkeypatch.setattr(pipeline_module.graph_rag_compare, "call_llm", fake)

    first = pipeline.run_traced("Quelle est la durée de la période d'essai ?",
                                generate=True)
    second = pipeline.run_traced("Quelle est la durée de la période d'essai ?",
                                 generate=True)

    assert len(fake.calls) == 1
    assert first["trace"].to_dict()["model"]["cache"] == "miss"
    assert second["trace"].to_dict()["model"]["cache"] == "hit"
    assert first["answer"] == second["answer"]
    assert second["cache_stats"] == {"mode": "use", "hits": 1, "api_calls": 1}
