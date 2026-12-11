"""Out-of-scope gate: below the calibrated best E5 score, run_traced refuses before the LLM."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search import answer_format, graph_rag_compare  # noqa: E402
from src.search import pipeline as pipeline_module       # noqa: E402
from src.search.pipeline import LegalRAGPipeline         # noqa: E402

GOOD_ANSWER = ("(a) Réponse courte : 40 h.\n(b) Explication : texte.\n"
               "(c) Articles cités et version : [loi 97-03, art. 2] — v1.\n(d) Confiance et limites : élevée.")


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    return LegalRAGPipeline(cache_path=tmp_path_factory.mktemp("cache") / "responses.jsonl")


@pytest.fixture
def llm_calls(monkeypatch):
    calls = []
    def fake_call_llm(messages, model=None):
        calls.append(model)
        return GOOD_ANSWER, "stop"
    monkeypatch.setattr(graph_rag_compare, "call_llm", fake_call_llm)
    return calls


def best_score(pipeline, question):
    return max(c["retrieval_score"] for c in pipeline.retrieve(question))


def test_question_below_threshold_is_refused_without_llm_call(pipeline, llm_calls, monkeypatch):
    question = "Quelle est la recette traditionnelle du couscous ?"
    monkeypatch.setattr(pipeline_module, "load_scope_threshold", lambda: best_score(pipeline, question) + 0.01)
    monkeypatch.setattr(pipeline_module, "load_bm25_thresholds", lambda: {})

    result = pipeline.run_traced(question, generate=True)

    assert llm_calls == []
    assert result["answer"] == graph_rag_compare.OUT_OF_SCOPE_SENTINEL
    assert result["refused_before_llm"] is True
    scope = [s for s in result["trace"].data["steps"] if s["name"] == "scope"]
    assert scope and scope[0]["status"] == "refused"


def test_question_above_threshold_reaches_the_llm(pipeline, llm_calls, monkeypatch):
    question = "Quelle est la durée légale normale du travail en Algérie ?"
    monkeypatch.setattr(pipeline_module, "load_scope_threshold", lambda: best_score(pipeline, question) - 0.01)
    monkeypatch.setattr(pipeline_module, "load_bm25_thresholds", lambda: {})

    result = pipeline.run_traced(question, generate=True)

    assert len(llm_calls) == 1
    assert result.get("refused_before_llm") is None
    assert [s["status"] for s in result["trace"].data["steps"] if s["name"] == "scope"] == ["ok"]


def test_no_calibration_file_means_no_gate(tmp_path):
    assert pipeline_module.load_scope_threshold(tmp_path / "missing.json") is None


@pytest.mark.parametrize("answer", ["__HORS_CONTEXTE__", "HORS_CONTEXTE", "**HORS_CONTEXTE**", " `__HORS_CONTEXTE__` "])
def test_refusal_word_variants(answer):
    assert answer_format.is_refusal(answer)


@pytest.mark.parametrize("answer", ["(a) Réponse courte : HORS_CONTEXTE n'est pas utilisé ici.", "", None, GOOD_ANSWER])
def test_not_a_refusal(answer):
    assert not answer_format.is_refusal(answer)


def test_committed_threshold_follows_its_rule():
    data = json.loads((ROOT / "src/search/scope_threshold.json").read_text(encoding="utf-8"))
    ins = [q["score"] for q in data["questions"]["in_scope"]]
    outs = [q["score"] for q in data["questions"]["out_of_scope"]]
    below = [s for s in outs if s < min(ins)]
    assert data["threshold"] == round((min(ins) + max(below)) / 2, 4)
    assert all(s >= data["threshold"] for s in ins)


def test_bm25_below_its_threshold_refuses_even_when_e5_passes(pipeline, llm_calls, monkeypatch):
    question = "Quelle est la durée légale normale du travail en Algérie ?"
    monkeypatch.setattr(pipeline_module, "load_scope_threshold", lambda: 0.0)
    bm25 = pipeline_module.best_bm25_score(question)
    monkeypatch.setattr(pipeline_module, "load_bm25_thresholds", lambda: {"fr": bm25 + 1.0})

    result = pipeline.run_traced(question, generate=True)

    assert llm_calls == []
    [scope] = [s for s in result["trace"].data["steps"] if s["name"] == "scope"]
    assert scope["status"] == "refused" and scope["reason"].startswith("BM25")
    assert scope["bm25_score"] == round(bm25, 4)


def test_bm25_threshold_of_the_other_language_is_not_used(pipeline, llm_calls, monkeypatch):
    question = "Quelle est la durée légale normale du travail en Algérie ?"
    monkeypatch.setattr(pipeline_module, "load_scope_threshold", lambda: 0.0)
    monkeypatch.setattr(pipeline_module, "load_bm25_thresholds", lambda: {"ar": 10_000.0})

    result = pipeline.run_traced(question, generate=True)

    # The answer may come from the cache filled by an earlier test: check the gate, not the call.
    assert result.get("refused_before_llm") is None
    [scope] = [s for s in result["trace"].data["steps"] if s["name"] == "scope"]
    assert scope["status"] == "ok" and scope["bm25_threshold"] is None


def test_committed_bm25_thresholds_follow_their_rule():
    data = json.loads((ROOT / "src/search/scope_threshold.json").read_text(encoding="utf-8"))
    for lang, t in data["bm25_thresholds"].items():
        ins = [q["bm25"] for q in data["questions"]["in_scope"] if q["detected_lang"] == lang]
        outs = [q["bm25"] for q in data["questions"]["out_of_scope"] if q["detected_lang"] == lang]
        below = [s for s in outs if s < min(ins)]
        assert t == round((min(ins) + max(below)) / 2, 4)
        assert all(s >= t for s in ins)
