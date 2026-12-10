"""Tests for eval/run_week5_traced.py: no API call, no real pipeline, no 30-question run."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import run_week5_traced  # noqa: E402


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
