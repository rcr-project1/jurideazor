"""Date of the facts in a question -> version of each article in force at that date (run_traced)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search.pipeline import LegalRAGPipeline                                   # noqa: E402
from src.search.question_date import articles_named_in_question, extract_question_date  # noqa: E402


@pytest.mark.parametrize("question, expected", [
    ("En 1990, comment la faute grave était-elle définie ?", ("1990-12-31", "year")),
    ("Un salarié licencié le 12/03/1995 peut-il contester ?", ("1995-03-12", "day")),
    ("ما هي مدة العمل سنة 1995؟", ("1995-12-31", "year")),
    ("كم كانت مدة العمل سنة 1995 حسب القانون 90-11 المؤرخ في 21 أبريل سنة 1990؟", ("1995-12-31", "year")),
])
def test_date_of_the_facts_is_read(question, expected):
    found = extract_question_date(question)
    assert (found["date"], found["precision"]) == expected


@pytest.mark.parametrize("question", [
    "Quelles amendes la loi de finances pour 2018 prévoit-elle ?",
    "Que dit la loi n° 90-11 du 21 avril 1990 sur la durée du travail ?",
    "ما هي التعديلات على القانون 90-11 المؤرخ في 21 أبريل سنة 1990؟",
    "Quelle est la durée légale du travail ?",
])
def test_a_law_name_or_no_date_gives_no_date(question):
    assert extract_question_date(question) is None


def test_no_test_question_has_a_date():
    questions = json.loads((ROOT / "eval/test_questions.json").read_text(encoding="utf-8"))
    assert [q["question"] for q in questions if extract_question_date(q["question"])] == []


def test_articles_named_in_question():
    assert articles_named_in_question("En 1990, l'article 73-4 existait-il ?") == [(None, "73-4")]
    assert articles_named_in_question("المادة 143 مكرر من القانون 90-11") == [("90-11", "143 bis")]


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    return LegalRAGPipeline(cache_path=tmp_path_factory.mktemp("cache") / "responses.jsonl")


def test_dated_question_gets_the_version_at_that_date(pipeline):
    result = pipeline.run_traced("En 1990, l'article 73-4 existait-il et pouvait-il être invoqué ?", generate=False)

    assert result["question_date"]["date"] == "1990-12-31"
    [art] = [v for v in result["dated_versions"] if v["article"] == "73-4"]
    assert art["version"] is None and art["has_history"]
    assert [s for s in result["trace"].data["steps"] if s["name"] == "date"]


def test_version_changed_during_the_year_is_flagged(pipeline):
    result = pipeline.run_traced("En 1991, que prévoyait l'article 73 de la loi 90-11 ?", generate=False)

    [art] = [v for v in result["dated_versions"] if v["article"] == "73"]
    assert art["changed_during_year"] and art["change_dates"] == ["1991-12-21"]


def test_undated_question_is_unchanged(pipeline):
    result = pipeline.run_traced("Quelle est la durée légale normale du travail en Algérie ?", generate=False)

    assert result["question_date"] is None and result["dated_versions"] == []
    assert not [s for s in result["trace"].data["steps"] if s["name"] == "date"]
