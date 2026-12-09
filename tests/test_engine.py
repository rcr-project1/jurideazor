
"""Tests for the legal reasoning engine."""

import sys
import json
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "search")
)

from engine import (
    apply_rules,
    get_article_data,
    apply_r1,
    apply_r3,
    apply_r9,
    overtime_pay,
    parse_overtime_question,
)


def load_versions():
    """Load article versions from the project dataset."""

    path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "processed"
        / "article_versions.json"
    )

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_lex_posterior_detects_multiple_versions():
    """R1: Article 73 has multiple recorded versions."""

    versions_data = load_versions()

    entry = get_article_data(
        {"article": "73", "law": "90-11"},
        versions_data
    )

    assert entry is not None

    notes = []
    apply_r1(entry, notes)

    assert len(notes) >= 1
    assert notes[0]["rule"] == "R1"

    versions = entry["versions"]

    assert len(versions) >= 2

    assert any(
        version.get("version") == 2
        and "loi-91-29" in str(version.get("source", ""))
        for version in versions
    )


def test_lex_posterior_single_version():
    """R1: One recorded version should not generate a note."""

    single = {
        "article": "1",
        "law": "90-11",
        "versions": [
            {
                "version": 1,
                "date": "1990-04-21",
                "source": "loi-90-11",
                "action": "original"
            }
        ]
    }

    notes = []
    apply_r1(single, notes)

    assert len(notes) == 0


def test_repeal_check():
    """R3: A repealed article should generate a warning."""

    repealed = {
        "article": "99",
        "law": "90-11",
        "current_status": "repealed"
    }

    notes = []

    apply_r3(
        repealed,
        "What is the status of article 99?",
        notes
    )

    assert len(notes) == 1
    assert notes[0]["rule"] == "R3"
    assert "abrogé" in notes[0]["message"].lower()


def test_temporal_scope_1990():
    """R9: A question about 1990 should select the appropriate version."""

    versions_data = load_versions()

    entry = get_article_data(
        {"article": "73", "law": "90-11"},
        versions_data
    )

    assert entry is not None

    notes = []

    apply_r9(
        entry,
        "En 1990, quelles étaient les causes de licenciement ?",
        notes
    )

    assert len(notes) == 1
    assert notes[0]["rule"] == "R9"

    details = notes[0]["details"]

    assert details["requested_year"] == 1990

    selected_version = details["selected_version"]

    assert selected_version is not None
    assert selected_version.get("version") == 1


def test_apply_rules_returns_structure():
    """apply_rules should return the expected result structure."""

    versions_data = load_versions()

    chunks = [
        {
            "article": "73",
            "law": "90-11",
            "content": "...",
            "source_file": "texts/1990/loi-90-11.txt"
        }
    ]

    result = apply_rules(
        question="Causes de licenciement ?",
        articles=chunks,
        article_versions=versions_data,
        relations=[],
        rules_config={}
    )

    assert "notes" in result
    assert "rules_applied" in result
    assert "context" in result

    assert isinstance(result["notes"], list)
    assert isinstance(result["rules_applied"], list)
    assert isinstance(result["context"], str)


if __name__ == "__main__":

    test_lex_posterior_detects_multiple_versions()
    print("OK: test_lex_posterior_detects_multiple_versions")

    test_lex_posterior_single_version()
    print("OK: test_lex_posterior_single_version")

    test_repeal_check()
    print("OK: test_repeal_check")

    test_temporal_scope_1990()
    print("OK: test_temporal_scope_1990")

    test_apply_rules_returns_structure()
    print("OK: test_apply_rules_returns_structure")

    print("\nAll tests passed!")
# ============================================================
# R11: OVERTIME CALCULATION
# ============================================================

CASE1_OVERTIME = (
    "Un salarié effectue 45 heures pendant une semaine normale. "
    "Son salaire horaire normal est de 600 DA. "
    "Quel est le montant minimal dû pour ses heures supplémentaires ?"
)


def test_overtime_pay_case1():
    result = overtime_pay(45, 600)

    assert result["overtime_hours"] == 5
    assert result["base"] == 3000
    assert result["majoration_min"] == 1500
    assert result["total_min"] == 4500
    assert result["exceeds_legal_cap"] is False


def test_overtime_pay_no_overtime():
    result = overtime_pay(38, 600)

    assert result["overtime_hours"] == 0
    assert result["total_min"] == 0


def test_overtime_pay_over_cap():
    result = overtime_pay(50, 600)

    assert result["overtime_hours"] == 10
    assert result["exceeds_legal_cap"] is True


def test_parse_does_not_invent_numbers():
    question = "Peut-on calculer son nombre exact de jours de congé ?"

    assert parse_overtime_question(question) is None


def test_r11_in_context():
    result = apply_rules(CASE1_OVERTIME, articles=[])

    assert "R11" in result["rules_applied"]
    assert "4500" in result["context"].replace(" ", "")
    # ============================================================
# R12: ARABIC / FRENCH DIVERGENCE
# ============================================================

def test_r12_detects_ar_fr_divergence():
    divergence = {
        "law": "90-11",
        "article": "18",
        "topic_fr": "durée maximale de la période d'essai",
        "value_ar": "six (06) mois",
        "value_fr": "dix (10) mois",
        "ref_ar": "JORADP n° 17, édition arabe",
        "ref_fr": "JORADP n° 17, édition française",
        "reference_edition": "ar",
    }

    result = apply_rules(
        question="Quelle est la durée maximale de la période d'essai ?",
        articles=[
            {
                "article": "18",
                "law": "90-11",
                "content": "Article 18 - période d'essai.",
                "source_file": "texts/1990/loi-90-11.txt",
            }
        ],
        article_versions=[],
        relations=[],
        rules_config={},
        divergences=[divergence],
    )

    assert "R12" in result["rules_applied"]
    assert "six (06) mois" in result["context"]
    assert "dix (10) mois" in result["context"]
    assert "édition arabe" in result["context"]
    assert "confiance réduite" in result["context"]