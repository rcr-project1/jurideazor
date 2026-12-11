"""Week 5: run_traced on the real data, with generate=False (no API call).

The two tests asked in the guide (section 5.4) — the overtime tool and the
article 18 FR/AR gap — need R11 and versions_conflicts, which live in
teammates' branches. They are skipped (with the reason) until those merge,
and the run_traced fallbacks are tested instead.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search import engine as rules_engine            # noqa: E402
from src.search import graph_rag_compare                 # noqa: E402
from src.search.answer_trace import Trace                # noqa: E402
from src.search.pipeline import LegalRAGPipeline, parse_cli  # noqa: E402

OVERTIME_QUESTION = (
    "Un salarié a travaillé 45 heures cette semaine à 600 DA de l'heure, "
    "combien pour les heures supplémentaires ?"
)
ESSAI_QUESTION = "Quelle est la durée de la période d'essai ?"

# What is merged into this branch right now (guide 5.3).
R11_AVAILABLE = hasattr(rules_engine, "apply_r11")
VERSIONS_AVAILABLE = "versions_conflicts" in rules_engine.apply_rules("q", [])
GRAPH_TRACE_AVAILABLE = hasattr(
    graph_rag_compare, "build_graph_context_with_trace"
)

try:  # Hadil's W1
    from src.search import sources  # noqa: F401
    SOURCES_AVAILABLE = True
except Exception:
    SOURCES_AVAILABLE = False


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    # Temp cache: tests must never write into the committed data/llm_cache/.
    return LegalRAGPipeline(
        cache_path=tmp_path_factory.mktemp("cache") / "responses.jsonl"
    )


@pytest.fixture(scope="module")
def overtime_result(pipeline):
    return pipeline.run_traced(OVERTIME_QUESTION, generate=False)


@pytest.fixture(scope="module")
def essai_result(pipeline):
    return pipeline.run_traced(ESSAI_QUESTION, generate=False)


def test_trace_object_is_returned(overtime_result):
    assert isinstance(overtime_result["trace"], Trace)


def test_steps_are_recorded_in_pipeline_order(overtime_result):
    steps = overtime_result["trace"].to_dict()["steps"]
    assert [s["step"] for s in steps] == list(range(1, len(steps) + 1))
    # "citations" belongs to step 1 (one reference per retrieved passage).
    main_steps = [s["name"] for s in steps if s["name"] != "citations"]
    assert main_steps == ["search", "scope", "graph", "rules", "prompt", "llm", "checker", "act"]


def test_documents_are_the_retrieved_passages_with_a_citation(overtime_result):
    documents = overtime_result["trace"].to_dict()["documents"]
    assert len(documents) == len(overtime_result["retrieved_chunks"])
    assert len(documents) > 0
    assert all(d["chunk_id"] and d["citation"] for d in documents)


def test_rules_come_from_a_single_engine_call(overtime_result):
    # apply_legal_rules is called once in run_traced; the prompt is built from
    # that same result, so the trace and the model cannot disagree.
    rules = overtime_result["trace"].to_dict()["rules"]
    assert rules["applied"] == overtime_result["rules_applied"]
    assert set(rules) == {"applied", "versions_conflicts", "rule_refs"}


def test_llm_and_checker_are_skipped_without_generate(overtime_result):
    statuses = {
        s["name"]: s["status"]
        for s in overtime_result["trace"].to_dict()["steps"]
    }
    assert statuses["llm"] == "skipped"
    assert statuses["checker"] == "skipped"
    assert overtime_result["finish_reason"] is None
    assert overtime_result["trace"].to_dict()["model"] == {}


def test_no_warning_without_a_checker(overtime_result):
    # checked only when generate=True: nothing is claimed about citations here.
    assert overtime_result["verification_warning"] is None


@pytest.mark.skipif(VERSIONS_AVAILABLE, reason="versions_conflicts merged: fallback not exercised")
def test_missing_versions_conflicts_is_recorded_as_partial(overtime_result):
    steps = {s["name"]: s for s in overtime_result["trace"].to_dict()["steps"]}
    # apply_rules ran (rules_applied is there); only its week 5 fields are missing.
    assert steps["rules"]["status"] == "partial"
    assert steps["rules"]["applied"] == overtime_result["rules_applied"]
    assert overtime_result["versions_conflicts"] == []


@pytest.mark.skipif(GRAPH_TRACE_AVAILABLE, reason="graph trace merged: fallback not exercised")
def test_missing_graph_trace_is_recorded_as_unavailable(overtime_result):
    steps = {s["name"]: s for s in overtime_result["trace"].to_dict()["steps"]}
    assert steps["graph"]["status"] == "unavailable"
    assert overtime_result["relations_used"] == []


@pytest.mark.skipif(SOURCES_AVAILABLE, reason="sources.py merged: fallback not exercised")
def test_missing_sources_still_give_one_reference_per_passage(overtime_result):
    trace = overtime_result["trace"].to_dict()
    steps = {s["name"]: s for s in trace["steps"]}
    assert steps["citations"]["status"] == "unavailable"
    assert all(d["citation"].startswith("[Passage ") for d in trace["documents"])


@pytest.mark.skipif(not R11_AVAILABLE, reason="R11 (engine.apply_r11) not merged yet")
def test_overtime_tool_is_recorded_with_its_result(overtime_result):
    tools = [t for t in overtime_result["trace"].to_dict()["tools"]
             if t["name"] == "overtime_pay"]
    assert len(tools) == 1
    assert tools[0]["status"] == "ok"
    assert tools[0]["result"]["total_min"] == 4500


def r11_rules_result(hours_worked, legal_hours=40, wage=600):
    """A rules_result with the R11 note shape engine.apply_r11 produces (branch #62)."""
    overtime_hours = max(0, hours_worked - legal_hours)
    base = overtime_hours * wage
    return {
        "rules_applied": ["R11"],
        "notes": [{
            "rule": "R11",
            "status": "applied",
            "message": "Calcul effectué par le moteur.",
            "details": {"hours_worked": hours_worked, "legal_hours": legal_hours,
                        "overtime_hours": overtime_hours, "base": base,
                        "majoration_min": base * 0.5, "total_min": base * 1.5,
                        "max_overtime_hours": legal_hours * 0.2,
                        "exceeds_legal_cap": overtime_hours > legal_hours * 0.2},
        }],
        "versions_conflicts": [],
        "rule_refs": [],
    }


def fake_engine_with_parser(hours_worked, hourly_wage):
    class FakeEngine:
        @staticmethod
        def parse_overtime_question(question):
            return (hours_worked, hourly_wage)
    return FakeEngine


def test_r11_note_becomes_an_overtime_tool_call(pipeline, monkeypatch):
    import src.search.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "rules_engine",
                        fake_engine_with_parser(45, 600))

    trace = Trace("45 heures à 600 DA")
    pipeline._trace_rules(
        "Un salarié a travaillé 45 heures à 600 DA de l'heure",
        r11_rules_result(45), trace,
    )

    tools = trace.to_dict()["tools"]
    assert len(tools) == 1
    assert tools[0]["name"] == "overtime_pay"
    assert tools[0]["status"] == "ok"
    assert tools[0]["arguments"] == {"hours_worked": 45, "hourly_wage": 600}
    assert tools[0]["result"]["total_min"] == 4500


def test_r11_note_without_overtime_still_records_the_wage(pipeline, monkeypatch):
    """38 h: base is 0, so the wage can only come from the parser, never from arithmetic."""
    import src.search.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "rules_engine",
                        fake_engine_with_parser(38, 600))

    trace = Trace("38 heures à 600 DA")
    pipeline._trace_rules(
        "Un salarié a travaillé 38 heures à 600 DA de l'heure",
        r11_rules_result(38), trace,
    )

    tool = trace.to_dict()["tools"][0]
    assert tool["arguments"] == {"hours_worked": 38, "hourly_wage": 600}
    assert tool["result"]["overtime_hours"] == 0


def test_r11_note_without_parser_does_not_invent_the_wage(pipeline, monkeypatch):
    """No parse_overtime_question merged: arguments stay what the note really holds."""
    import src.search.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "rules_engine", object())

    trace = Trace("45 heures à 600 DA")
    pipeline._trace_rules(
        "Un salarié a travaillé 45 heures à 600 DA de l'heure",
        r11_rules_result(45), trace,
    )

    tool = trace.to_dict()["tools"][0]
    assert tool["arguments"] == {"hours_worked": 45}
    assert "hourly_wage" not in tool["arguments"]


@pytest.mark.skipif(not VERSIONS_AVAILABLE, reason="versions_conflicts (Rania, W5) not merged yet")
def test_article_18_reports_the_ar_fr_gap(essai_result):
    conflicts = essai_result["trace"].to_dict()["rules"]["versions_conflicts"]
    entry = [e for e in conflicts if e["article"] == "18"]
    assert entry
    assert entry[0]["conflict"] == "divergence_ar_fr"


def test_failing_checker_is_recorded_not_raised(pipeline, monkeypatch):
    """A broken checker is an observation in the trace, not a crash (TP07)."""
    import src.search.pipeline as pipeline_module

    class Boom:
        @staticmethod
        def check_citations(answer, allowed, passages):
            raise ValueError("bad input")

    monkeypatch.setattr(pipeline_module, "_optional_module",
                        lambda name: Boom() if name == "citation_check" else None)

    trace = Trace("q")
    assert pipeline._run_citation_checker("answer", [], [], [], trace) == {}

    tools = trace.to_dict()["tools"]
    assert tools[0]["name"] == "check_citations"
    assert tools[0]["status"] == "error"
    assert "ValueError" in tools[0]["error"]


def test_checker_result_fills_the_checker_part(pipeline, monkeypatch):
    import src.search.pipeline as pipeline_module

    class FakeChecker:
        @staticmethod
        def check_citations(answer, allowed, passages):
            return {"citations": [], "valid": 1, "outside": 0, "unresolved": 0,
                    "has_citation": True}

    monkeypatch.setattr(pipeline_module, "_optional_module",
                        lambda name: FakeChecker() if name == "citation_check" else None)

    trace = Trace("q")
    checker = pipeline._run_citation_checker("answer", [], [], [], trace)

    assert checker["valid"] == 1
    assert trace.to_dict()["checker"]["has_citation"] is True
    assert trace.to_dict()["tools"][0]["status"] == "ok"


def test_trace_flag_is_not_part_of_the_question():
    positional, generate, trace_path, cache_mode = parse_cli(
        ["--trace", "/tmp/t.json", "--no-llm", "Quelle loi ?"]
    )
    assert (positional, generate, trace_path, cache_mode) == (
        ["Quelle loi ?"], False, "/tmp/t.json", "use"
    )


def test_cli_without_trace_is_unchanged():
    assert parse_cli(["--no-llm", "question"]) == (["question"], False, None, "use")


def test_cache_flag_is_parsed_in_both_forms():
    assert parse_cli(["--cache", "only", "q"])[3] == "only"
    assert parse_cli(["--cache=refresh", "q"])[3] == "refresh"

    with pytest.raises(SystemExit):
        parse_cli(["--cache", "sometimes", "q"])
