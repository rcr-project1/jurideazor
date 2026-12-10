"""Tests: versions_conflicts و rule_refs في نتيجة apply_rules (الأسبوع 5)."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))

from engine import (  # noqa: E402
    apply_rules,
    collect_rule_refs,
    load_data,
    summarize_versions_conflicts,
)

CHUNKS = {
    c["chunk_id"]: c
    for c in json.load(
        open(ROOT / "data" / "processed" / "chunks.json", encoding="utf-8")
    )
}

VERSIONS = load_data()["article_versions"]

# Données fixes pour ne pas dépendre du fichier divergences_ar_fr.json.
DIV = [{
    "law": "90-11",
    "article": "18",
    "value_ar": "six (06) mois",
    "value_fr": "dix (10) mois",
    "reference_edition": "ar",
}]


def summary(question, chunk_ids, divergences=DIV):
    out = apply_rules(question, [CHUNKS[i] for i in chunk_ids])
    return {
        e["article"]: e
        for e in summarize_versions_conflicts(
            question, out["notes"], VERSIONS, divergences
        )
    }


def test_version_in_force_at_a_date():
    e = summary(
        "Quelles sont les fautes graves justifiant un licenciement en 1995 ?",
        ["fr_loi-90-11_73"],
    )["73"]

    assert (
        e["version"], e["date"], e["source"], e["rule"]
    ) == ("v2", "1991-12-21", "loi-91-29", "R9")


def test_ar_fr_gap_is_reported_even_without_history():
    e = summary(
        "Quelle est la durée de la période d'essai ?",
        ["fr_loi-90-11_18"],
    )["18"]

    assert e["conflict"] == "divergence_ar_fr"
    assert e["rule"] == "R12"
    assert e["values"] == {
        "ar": "six (06) mois",
        "fr": "dix (10) mois",
    }


def test_article_without_history():
    e = summary(
        "Le salaire national minimum garanti ?",
        ["fr_loi-90-11_87"],
        [],
    )["87"]

    assert e["status"] == "no_history"
    assert e["version"] is None
    assert e["conflict"] is None


def test_repealed_article():
    e = summary(
        "Que dit cet article ?",
        ["fr_loi-90-11_22"],
        [],
    )["22"]

    assert (e["status"], e["conflict"], e["rule"]) == (
        "repealed", "repealed", "R3"
    )


def test_fields_are_in_apply_rules_output():
    out = apply_rules(
        "Quelles sont les fautes graves en 1995 ?",
        [CHUNKS["fr_loi-90-11_73"]],
    )

    assert "versions_conflicts" in out
    assert "rule_refs" in out
    assert ["90-11", "73-1"] in out["rule_refs"]
    assert ["90-11", "73-1"] in collect_rule_refs(out["notes"])
