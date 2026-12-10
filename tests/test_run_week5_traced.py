"""Tests for eval/run_week5_traced.py: no API call, no real pipeline, no 30-question run."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import run_week5_traced  # noqa: E402
from src.search.llm_cache import LLMCache  # noqa: E402


def error_entry():
    """What main() stores for a question whose run_traced raised."""
    return {
        "question_index": 0,
        "question": "q",
        "expected_law": "90-11",
        "out_of_scope": False,
        "answer": None,
        "finish_reason": None,
        "verification_warning": None,
        "error": "GroqRequestError: boom",
        "checker": {},
        "trace": {"question": "q", "steps": [], "missing_parts": []},
    }


def ok_entry():
    return {
        "question_index": 1,
        "question": "q2",
        "expected_law": "90-11",
        "out_of_scope": False,
        "answer": "answer",
        "finish_reason": "stop",
        "verification_warning": None,
        "checker": {"citations": [{"style": "new_format", "status": "valid",
                                   "origin": "passage"}],
                    "valid": 1, "outside": 0, "unresolved": 0, "has_citation": True},
        "trace": {"question": "q2",
                  "steps": [{"step": 1, "name": "search", "status": "ok"}],
                  "missing_parts": []},
    }


def test_summarize_survives_an_error_entry_without_a_checker():
    # The regression: an error entry used to carry no "checker" key at all.
    entry = error_entry()
    entry.pop("checker")

    summary = run_week5_traced.summarize([entry, ok_entry()], generate=True)

    assert summary["errors"] == {"count": 1, "denominator": 2}
    assert summary["answers_with_citation"] == {"count": 1, "denominator": 2}
    assert summary["citations"]["valid"] == 1
    assert summary["answers_cut_off"] == {"count": 0, "denominator": 2,
                                          "measured": True}


def test_error_entry_is_not_a_complete_trace():
    assert run_week5_traced.is_complete(error_entry()) is False


def test_a_filled_entry_is_a_complete_trace():
    assert run_week5_traced.is_complete(ok_entry()) is True


def test_out_of_scope_entry_may_skip_retrieval_parts():
    entry = ok_entry()
    entry["out_of_scope"] = True
    entry["trace"]["missing_parts"] = ["documents", "relations"]
    assert run_week5_traced.is_complete(entry) is True


def test_traces_are_saved_even_if_the_summary_fails(tmp_path, monkeypatch):
    questions = tmp_path / "questions.json"
    questions.write_text(
        json.dumps([{"question": "q", "expected_law": "90-11"}]),
        encoding="utf-8",
    )
    out = tmp_path / "traces.json"

    class FakeTrace:
        def to_dict(self):
            return {"question": "q", "steps": [], "missing_parts": []}

    class FakePipeline:
        model_name = "fake-model"

        def __init__(self, cache_mode="use"):
            self.cache_mode = cache_mode

        def run_traced(self, question, generate=True):
            return {"answer": None, "finish_reason": None,
                    "verification_warning": None, "trace": FakeTrace()}

    def broken_summary(entries, generate):
        raise KeyError("checker")

    monkeypatch.setattr(run_week5_traced, "LegalRAGPipeline", FakePipeline)
    monkeypatch.setattr(run_week5_traced, "summarize", broken_summary)

    with pytest.raises(KeyError):
        run_week5_traced.main(["--no-llm", "--questions", str(questions),
                               "--out", str(out)])

    saved = json.loads(out.read_text(encoding="utf-8"))
    assert "summary" not in saved
    assert saved["traces"][0]["question"] == "q"
    assert saved["run"]["questions"] == 1


def test_existing_output_file_is_never_overwritten(tmp_path, monkeypatch):
    out = tmp_path / "traces.json"
    out.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(run_week5_traced, "LegalRAGPipeline", None)

    assert run_week5_traced.main(["--no-llm", "--out", str(out)]) == 1
    assert out.read_text(encoding="utf-8") == "{}"


# --- Week 6: (a)-(d) metrics and the offline cache mode -------------------

def sections_entry(complete=True, confidence="elevee",
                   citations="[loi 90-11, art. 18]", answer="réponse"):
    """An in-scope entry as main() now stores it (sections included)."""
    entry = ok_entry()
    entry["answer"] = answer
    entry["sections"] = {
        "out_of_scope": False,
        "complete": complete,
        "missing": [] if complete else ["c"],
        "confidence_level": confidence,
        "citations": citations,
    }
    return entry


def refusal_entry():
    entry = sections_entry(complete=False, confidence=None, citations="",
                           answer=run_week5_traced.OUT_OF_SCOPE_SENTINEL)
    entry["out_of_scope"] = True
    entry["sections"]["out_of_scope"] = True
    return entry


def wrong_refusal_entry():
    """In scope, but the model wrongly answered __HORS_CONTEXTE__."""
    entry = sections_entry(complete=False, confidence=None, citations="",
                           answer=run_week5_traced.OUT_OF_SCOPE_SENTINEL)
    entry["sections"] = {"out_of_scope": True, "complete": False, "missing": []}
    return entry


def test_a_wrong_refusal_stays_in_the_denominator():
    entries = [
        sections_entry(),      # in scope, complete
        wrong_refusal_entry(),  # in scope, refused: a failure
        refusal_entry(),       # out of scope, refused: legitimate
    ]

    summary = run_week5_traced.summarize(entries, generate=True)

    assert summary["answers_in_abcd_format"] == {"count": 1, "denominator": 2}
    assert summary["answers_with_citation_in_c"] == {"count": 1, "denominator": 2}
    assert summary["confidence_levels"]["missing"] == 1
    assert summary["confidence_levels"]["denominator"] == 2
    assert summary["in_scope_wrong_refusals"] == {
        "count": 1, "denominator": 2, "measured": True,
    }
    assert summary["out_of_scope_refusals"] == {
        "count": 1, "denominator": 1, "measured": True,
    }


def test_summarize_counts_format_confidence_and_citation_in_c():
    entries = [
        sections_entry(),                                           # complete
        sections_entry(complete=False, confidence=None, citations=""),
        refusal_entry(),                                            # not counted
    ]

    summary = run_week5_traced.summarize(entries, generate=True)

    assert summary["in_scope_answers"] == {"count": 2, "denominator": 2}
    assert summary["answers_in_abcd_format"] == {"count": 1, "denominator": 2}
    assert summary["confidence_levels"] == {
        "elevee": 1, "moyenne": 0, "faible": 0, "missing": 1, "denominator": 2,
    }
    assert summary["answers_with_citation_in_c"] == {"count": 1, "denominator": 2}


def test_new_metrics_are_not_measured_without_llm():
    summary = run_week5_traced.summarize([sections_entry()], generate=False)

    assert summary["answers_in_abcd_format"]["measured"] is False
    assert summary["answers_in_abcd_format"]["count"] is None
    assert summary["confidence_levels"]["measured"] is False
    assert summary["answers_with_citation_in_c"]["count"] is None


def never_called(messages, model):
    raise AssertionError("the model must not be called in --cache only")


def offline_pipeline_class(cache_path):
    """A stand-in pipeline that really uses LLMCache in the requested mode."""

    class OfflinePipeline:
        model_name = "fake-model"

        def __init__(self, cache_mode="use"):
            self.llm_cache = LLMCache(cache_path, mode=cache_mode)

        def run_traced(self, question, generate=True):
            return self.llm_cache.call([{"role": "user", "content": question}],
                                       self.model_name, never_called)

    return OfflinePipeline


def test_cache_only_records_every_question_as_an_error(tmp_path, monkeypatch):
    questions = tmp_path / "questions.json"
    questions.write_text(json.dumps([
        {"question": "q1", "expected_law": "90-11"},
        {"question": "q2", "expected_law": "90-11"},
    ]), encoding="utf-8")
    empty_cache = tmp_path / "responses.jsonl"
    empty_cache.write_text("", encoding="utf-8")
    out = tmp_path / "traces.json"

    monkeypatch.setattr(
        run_week5_traced, "LegalRAGPipeline",
        offline_pipeline_class(empty_cache),
    )

    assert run_week5_traced.main(["--cache", "only",
                                  "--questions", str(questions),
                                  "--out", str(out)]) == 0

    saved = json.loads(out.read_text(encoding="utf-8"))
    assert len(saved["traces"]) == 2
    assert all(entry["answer"] is None for entry in saved["traces"])
    assert all("CacheMiss" in entry["error"] for entry in saved["traces"])
    assert saved["run"]["cache_mode"] == "only"
    assert saved["run"]["api_calls"] == 0
    assert saved["run"]["cache_hits"] == 0
    assert saved["run"]["prompt_version"] == (
        run_week5_traced.answer_format.PROMPT_VERSION
    )

    # The run continues after both errors and still writes its summary + table.
    assert "summary" in saved
    table = (tmp_path / "traces.md").read_text(encoding="utf-8")
    assert "| Erreurs | 2/2 |" in table
    assert "| Appels API | 0 |" in table


def test_overwrite_flag_replaces_the_output(tmp_path, monkeypatch):
    questions = tmp_path / "questions.json"
    questions.write_text(json.dumps([{"question": "q", "expected_law": "90-11"}]),
                        encoding="utf-8")
    empty_cache = tmp_path / "responses.jsonl"
    empty_cache.write_text("", encoding="utf-8")
    out = tmp_path / "traces.json"
    out.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        run_week5_traced, "LegalRAGPipeline",
        offline_pipeline_class(empty_cache),
    )

    assert run_week5_traced.main(["--cache", "only", "--overwrite",
                                  "--questions", str(questions),
                                  "--out", str(out)]) == 0

    saved = json.loads(out.read_text(encoding="utf-8"))
    assert "summary" in saved
    assert saved["traces"][0]["error"].startswith("CacheMiss")
