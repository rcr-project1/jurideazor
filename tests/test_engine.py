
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
    """R1: One recorded version should generate a history note."""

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

    assert len(notes) == 1
    assert notes[0]["rule"] == "R1"
    assert notes[0]["details"]["number_of_versions"] == 1
    assert notes[0]["details"]["legal_applicability_confirmed"] is False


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
    """R9: A question about 1990 should filter recorded versions."""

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

    selected_versions = details["versions_up_to_year"]

    assert any(
        version.get("version") == 1
        for version in selected_versions
    )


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
