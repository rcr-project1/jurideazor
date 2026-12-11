import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "search"))
from answer_trace import Trace  # noqa: E402


def fake_trace():
    t = Trace("Quelle est la durée de la période d'essai ?")
    t.step("search", top_k=5)
    t.set("documents", [{"chunk_id": "fr_loi-90-11_18", "citation": "[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990]"}])
    t.step("graph")
    t.set("relations", [{"source_law": "91-29", "source_article": "2", "relation": "modifies",
                         "target_law": "90-11", "target_articles": "73", "evidence": "…", "hop": 1}])
    t.step("rules")
    t.set("rules", {"applied": ["R12"], "versions_conflicts": [
        {"law": "90-11", "article": "18", "version": None, "date": None, "source": None,
         "conflict": "divergence_ar_fr", "values": {"ar": "six (06) mois", "fr": "dix (10) mois"}}], "rule_refs": [["90-11", "18"]]})
    t.tool("overtime_pay", {"hours_worked": 45, "hourly_wage": 600}, result={"overtime_pay": 4500})
    t.tool("check_citations", {"answer_chars": 120}, error="ValueError: bad input")
    t.step("llm")
    t.set("model", {"name": "openai/gpt-oss-120b", "finish_reason": "stop"})
    t.set("checker", {"valid": 1, "outside": 0, "unresolved": 0, "has_citation": True})
    t.set("answer", "Six mois selon l'édition arabe [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].")
    return t


def test_complete_trace_has_no_missing_part():
    assert fake_trace().missing_parts() == []


def test_empty_trace_reports_its_missing_parts():
    assert Trace("q").missing_parts() == ["documents", "relations", "rules", "tools", "model", "checker"]


def test_failed_tool_is_recorded_not_raised():
    tools = fake_trace().to_dict()["tools"]
    assert [t["status"] for t in tools] == ["ok", "error"]


def test_steps_are_numbered_in_order():
    assert [s["step"] for s in fake_trace().to_dict()["steps"]] == [1, 2, 3, 4]


def test_save_and_readable_text(tmp_path):
    t = fake_trace()
    t.save(tmp_path / "t.json")
    assert json.loads((tmp_path / "t.json").read_text(encoding="utf-8"))["answer"].startswith("Six mois")
    text = t.to_text()
    assert "CONFLIT : divergence_ar_fr" in text and "overtime_pay" in text and "ValueError" in text
