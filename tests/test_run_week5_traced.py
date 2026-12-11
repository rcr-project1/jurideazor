"""Tests for eval/run_week5_traced.py: no API call, no real pipeline, no 30-question run."""
import csv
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


# --- Week 6: expected (law, article) references and the judging sheet ------

CHUNK_ID = "fr_loi-90-11_2"


def chunks_file(tmp_path):
    path = tmp_path / "chunks.json"
    path.write_text(json.dumps([{
        "chunk_id": CHUNK_ID,
        "source_file": "texts/1990/loi-90-11.txt",
        "article": "2",
        "lang": "fr",
    }]), encoding="utf-8")
    return path


def questions_file(tmp_path):
    path = tmp_path / "questions.json"
    path.write_text(json.dumps([
        {
            "question": "Quelle est la durée légale ?",
            "lang": "fr",
            "expected_law": "loi-90-11",
            "expected_article": "Art. 2",
            "expected_answer": "40 heures.",
            "key_points": ["40 h", "5 jours"],
            "source": "Q1 test",
        },
        {
            "question": "Question hors contexte ?",
            "lang": "fr",
            "expected_law": "__HORS_CONTEXTE__",
            "expected_article": "",
            "expected_answer": "",
            "key_points": [],
            "source": "Q2 test",
        },
    ]), encoding="utf-8")
    return path


def answer_result(question):
    """What run_traced returns when the model answered and cited article 2."""
    class FakeTrace:
        def to_dict(self):
            return {
                "question": question,
                "documents": [{"chunk_id": CHUNK_ID, "score": 1.0}],
                "checker": {
                    "citations": [{"style": "law_then_article", "law": "90-11",
                                   "article": "2", "status": "valid",
                                   "origin": "passage"}],
                    "valid": 1, "outside": 0, "unresolved": 0,
                    "has_citation": True,
                },
                "steps": [], "missing_parts": [],
            }

    return {
        "answer": "La durée légale est de 40 heures (loi 90-11, art. 2).",
        "finish_reason": "stop",
        "verification_warning": None,
        "sections": {"out_of_scope": False, "complete": True, "missing": [],
                     "confidence_level": "elevee",
                     "citations": "[loi 90-11, art. 2]"},
        "trace": FakeTrace(),
    }


def answered_pipeline_class(tmp_path):
    class AnsweredPipeline:
        model_name = "fake-model"

        def __init__(self, cache_mode="use"):
            pass

        def run_traced(self, question, generate=True):
            if question.startswith("Question hors contexte"):
                result = answer_result(question)
                result["answer"] = run_week5_traced.OUT_OF_SCOPE_SENTINEL
                result["sections"] = {"out_of_scope": True, "complete": False,
                                      "missing": []}
                return result
            return answer_result(question)

    return AnsweredPipeline


def no_llm_pipeline_class():
    class NoLLMPipeline:
        model_name = "fake-model"

        def __init__(self, cache_mode="use"):
            pass

        def run_traced(self, question, generate=True):
            result = answer_result(question)
            result["answer"] = None
            result["sections"] = None
            return result

    return NoLLMPipeline


def test_expected_retrieval_and_citation_helpers():
    question = {"lang": "fr", "expected_law": "loi-90-11",
                "expected_article": "Art. 2"}
    chunks = {CHUNK_ID: {"chunk_id": CHUNK_ID,
                         "source_file": "texts/1990/loi-90-11.txt",
                         "article": "2", "lang": "fr"}}
    pairs_by_lang = run_week5_traced.expected_refs.pairs_by_language(chunks)
    entry = {
        "out_of_scope": False,
        "answer": "voir loi 90-11, art. 2",
        "checker": {"citations": [{"law": "90-11", "article": "2"}]},
        "trace": {"documents": [{"chunk_id": CHUNK_ID}]},
    }

    assert run_week5_traced.expected_retrieval(
        entry, question, chunks, pairs_by_lang
    ) == {"found": 1, "expected": 1, "measured": True}
    assert run_week5_traced.expected_citation(entry, question, True) == {
        "found": 1, "expected": 1, "measured": True,
    }


def _real_retrieval_metric(index, documents):
    """expected_retrieval on the real questions/chunks, without the model."""
    chunks = run_week5_traced.load_chunks_by_id()
    pairs_by_lang = run_week5_traced.expected_refs.pairs_by_language(chunks)
    questions = json.loads(
        (ROOT / "eval" / "test_questions.json").read_text(encoding="utf-8")
    )
    entry = {"out_of_scope": False,
             "trace": {"documents": [{"chunk_id": chunk_id}
                                     for chunk_id in documents]}}
    return run_week5_traced.expected_retrieval(
        entry, questions[index], chunks, pairs_by_lang
    )


def test_q21_expected_is_limited_to_the_arabic_chunks():
    # Q21 (index 20, Arabic) lists loi-90-11 and loi-91-29, but Arabic has no
    # article 73-3/73-4 for loi-90-11: 4 pairs become 2.
    metric = _real_retrieval_metric(20, ["ar_loi-91-29_73-4"])
    assert metric == {"found": 1, "expected": 2, "measured": True}


def test_q4_expected_stays_two_in_french():
    metric = _real_retrieval_metric(3, ["fr_loi-90-11_138"])
    assert metric == {"found": 1, "expected": 2, "measured": True}


def test_q21_cited_keeps_the_full_cross_language_set():
    # A citation may name a French article even for an Arabic question.
    questions = json.loads(
        (ROOT / "eval" / "test_questions.json").read_text(encoding="utf-8")
    )
    entry = {
        "out_of_scope": False,
        "answer": "loi 90-11, art. 73-3 ; loi 91-29, art. 73-4",
        "checker": {"citations": [
            {"law": "90-11", "article": "73-3"},
            {"law": "91-29", "article": "73-4"},
        ]},
        "trace": {"documents": []},
    }

    metric = run_week5_traced.expected_citation(entry, questions[20], True)

    assert metric == {"found": 2, "expected": 4, "measured": True}


def test_zero_expected_in_language_is_explicit():
    chunks = run_week5_traced.load_chunks_by_id()
    pairs_by_lang = run_week5_traced.expected_refs.pairs_by_language(chunks)
    question = {"lang": "ar", "expected_law": "loi-90-11",
                "expected_article": "Art. 73-3"}
    entry = {"out_of_scope": False, "trace": {"documents": []}}

    metric = run_week5_traced.expected_retrieval(
        entry, question, chunks, pairs_by_lang
    )

    assert metric == {
        "found": 0, "expected": 0, "measured": True,
        "note": "no expected article in this language",
    }


def test_expected_citation_is_not_measured_without_a_checker():
    question = {"expected_law": "loi-90-11", "expected_article": "Art. 2"}
    entry = {"out_of_scope": False, "answer": "loi 90-11, art. 2",
             "checker": {}, "trace": {}}

    metric = run_week5_traced.expected_citation(entry, question, True)

    assert metric["measured"] is False
    assert metric["found"] is None
    assert metric["expected"] == 1
    assert "citation_check" in metric["note"]


def test_summarize_counts_expected_articles():
    def entry(found_retrieved, expected, cited_found):
        return {
            **ok_entry(),
            "out_of_scope": False,
            "expected_retrieved": {"found": found_retrieved,
                                   "expected": expected, "measured": True},
            "expected_cited": {"found": cited_found, "expected": expected,
                               "measured": True},
        }

    entries = [
        entry(2, 2, 2),   # all retrieved, all cited
        entry(1, 2, 0),   # one retrieved, none cited
        refusal_entry(),  # out of scope: not in the denominator
    ]

    summary = run_week5_traced.summarize(entries, generate=True)

    assert summary["expected_article_retrieved"] == {
        "count": 2, "all_found": 1, "denominator": 2, "measured": True,
    }
    assert summary["expected_article_cited"] == {
        "count": 1, "all_found": 1, "denominator": 2, "measured": True,
    }


def test_an_expected_zero_question_is_not_counted_as_all_found():
    entry = {
        **ok_entry(),
        "out_of_scope": False,
        "expected_retrieved": {"found": 0, "expected": 0, "measured": True,
                               "note": "no expected article in this language"},
        "expected_cited": {"found": None, "expected": 0, "measured": False},
    }

    summary = run_week5_traced.summarize([entry], generate=True)

    assert summary["expected_article_retrieved"]["count"] == 0
    assert summary["expected_article_retrieved"]["all_found"] == 0


def test_expected_cited_is_not_measured_without_llm():
    entry = {
        **sections_entry(),
        "expected_retrieved": {"found": 1, "expected": 1, "measured": True},
        "expected_cited": {"found": None, "expected": 1, "measured": False,
                           "note": "no LLM answer (--no-llm)"},
    }

    summary = run_week5_traced.summarize([entry], generate=False)

    assert summary["expected_article_retrieved"]["count"] == 1
    assert summary["expected_article_cited"]["measured"] is False
    assert summary["expected_article_cited"]["count"] is None


def test_judging_sheet_is_written_with_the_answers(tmp_path, monkeypatch):
    out = tmp_path / "traces.json"
    monkeypatch.setattr(run_week5_traced, "LegalRAGPipeline",
                        answered_pipeline_class(tmp_path))

    assert run_week5_traced.main([
        "--questions", str(questions_file(tmp_path)),
        "--chunks", str(chunks_file(tmp_path)),
        "--out", str(out),
    ]) == 0

    sheet = tmp_path / "traces_judging.csv"
    assert sheet.exists()
    assert sheet.read_bytes().startswith(b"\xef\xbb\xbf")

    with sheet.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert tuple(rows[0]) == run_week5_traced.JUDGING_COLUMNS
    assert len(rows) == 2
    assert rows[0]["question_index"] == "1"
    assert rows[0]["expected_law"] == "loi-90-11"
    assert rows[0]["expected_answer"] == "40 heures."
    assert rows[0]["key_points"] == "40 h | 5 jours"
    assert rows[0]["system_answer"].startswith("La durée légale")
    assert rows[0]["expected_retrieved"] == "1/1"
    assert rows[0]["expected_cited"] == "1/1"
    assert rows[0]["verdict"] == ""
    assert rows[0]["judge"] == ""
    assert rows[1]["expected_law"] == "__HORS_CONTEXTE__"
    assert rows[1]["expected_retrieved"] == "—"
    assert rows[1]["expected_cited"] == "—"


def test_an_existing_judging_sheet_is_never_overwritten(tmp_path, monkeypatch):
    out = tmp_path / "traces.json"
    out.write_text("{}", encoding="utf-8")
    sheet = tmp_path / "traces_judging.csv"
    sheet.write_text("keep me", encoding="utf-8")

    monkeypatch.setattr(run_week5_traced, "LegalRAGPipeline",
                        answered_pipeline_class(tmp_path))

    assert run_week5_traced.main([
        "--overwrite",
        "--questions", str(questions_file(tmp_path)),
        "--chunks", str(chunks_file(tmp_path)),
        "--out", str(out),
    ]) == 0

    assert sheet.read_text(encoding="utf-8") == "keep me"
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert "summary" in saved


def test_no_judging_sheet_without_llm(tmp_path, monkeypatch):
    out = tmp_path / "traces.json"
    monkeypatch.setattr(run_week5_traced, "LegalRAGPipeline",
                        no_llm_pipeline_class())

    assert run_week5_traced.main([
        "--no-llm",
        "--questions", str(questions_file(tmp_path)),
        "--chunks", str(chunks_file(tmp_path)),
        "--out", str(out),
    ]) == 0

    assert not (tmp_path / "traces_judging.csv").exists()
    saved = json.loads(out.read_text(encoding="utf-8"))
    # Retrieval is measured without the model; citations are not.
    assert saved["summary"]["expected_article_retrieved"]["count"] == 1
    assert saved["summary"]["expected_article_cited"]["measured"] is False


def test_judging_rows_cover_the_real_30_questions():
    questions = json.loads(
        (ROOT / "eval" / "test_questions.json").read_text(encoding="utf-8")
    )
    entries = [{
        "question_index": index,
        "question": question["question"],
        "lang": question["lang"],
        "expected_law": question["expected_law"],
        "expected_article": question["expected_article"],
        "expected_answer": question["expected_answer"],
        "key_points": question["key_points"],
        "out_of_scope": question["expected_law"].startswith("__"),
        "answer": "fake answer",
        "expected_retrieved": {"found": 0, "expected": 0, "measured": False},
        "expected_cited": {"found": None, "expected": 0, "measured": False},
    } for index, question in enumerate(questions)]

    rows = run_week5_traced.judging_rows(entries)

    assert len(rows) == 30
    assert [row["question_index"] for row in rows] == list(range(1, 31))
    assert all(tuple(row) == run_week5_traced.JUDGING_COLUMNS for row in rows)
    assert rows[0]["key_points"] == " | ".join(questions[0]["key_points"])
    assert rows[26]["expected_law"] == "__HORS_CONTEXTE__"
    assert rows[26]["expected_retrieved"] == "—"


def _entry(steps, missing, error=None, out_of_scope=False):
    return {"error": error, "out_of_scope": out_of_scope,
            "trace": {"steps": [{"name": n, "status": st} for n, st in steps], "missing_parts": missing}}


def test_graph_with_zero_relation_is_a_complete_trace():
    entry = _entry([("search", "ok"), ("graph", "ok"), ("llm", "ok")], ["relations"])
    assert run_week5_traced.is_complete(entry)


def test_missing_relations_without_a_graph_step_is_incomplete():
    entry = _entry([("search", "ok"), ("graph", "unavailable"), ("llm", "ok")], ["relations"])
    assert not run_week5_traced.is_complete(entry)


def test_refused_before_llm_is_a_complete_trace():
    entry = _entry([("search", "ok"), ("scope", "refused")], ["relations", "model", "checker"], out_of_scope=True)
    assert run_week5_traced.is_complete(entry)


def test_failed_question_is_never_complete_even_with_zero_relation():
    entry = _entry([("search", "ok"), ("graph", "ok")], ["relations"], error="HTTP 413")
    assert not run_week5_traced.is_complete(entry)
