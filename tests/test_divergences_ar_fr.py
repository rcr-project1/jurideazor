"""Arabic/French gaps of loi 90-11 checked on the JO n° 17 PDF pages (art. 18, 99, 101, 157).

Each entry of data/processed/divergences_ar_fr.json must be flagged by the rules
engine (R12) and by the GraphRAG context when its article is among the passages.
Article 150 is not in the file: its 1990 gap disappeared when loi 17-11 (2017)
rewrote the article identically in both editions.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))
sys.path.insert(0, str(ROOT))

import engine  # noqa: E402
from src.search import graph_rag_compare as graph  # noqa: E402

DIVERGENCES = json.loads((ROOT / "data/processed/divergences_ar_fr.json").read_text(encoding="utf-8"))
CHUNKS = {c["chunk_id"]: c for c in json.loads((ROOT / "data/processed/chunks.json").read_text(encoding="utf-8"))}
FIELDS = {"law", "article", "topic_fr", "value_ar", "value_fr", "ref_ar", "ref_fr", "reference_edition"}


def test_file_lists_the_four_checked_gaps():
    assert [(d["law"], d["article"]) for d in DIVERGENCES] == [
        ("90-11", "18"), ("90-11", "99"), ("90-11", "101"), ("90-11", "157")]
    for d in DIVERGENCES:
        assert set(d) == FIELDS
        assert d["reference_edition"] == "ar"
        assert d["value_ar"] and d["value_fr"] and d["value_ar"] != d["value_fr"]


@pytest.mark.parametrize("article, ar_part, fr_part", [
    ("99", "161", "151"),
    ("101", "(30)", "(3)"),
    ("157", "16", "8 novembre"),
])
def test_engine_flags_the_gap_with_both_values(article, ar_part, fr_part):
    chunk = CHUNKS[f"fr_loi-90-11_{article}"]
    result = engine.apply_rules(f"Que dit l'article {article} de la loi 90-11 ?", articles=[chunk])

    assert "R12" in result["rules_applied"]
    [entry] = [e for e in result["versions_conflicts"] if e["article"] == article]
    assert entry["conflict"] == "divergence_ar_fr"
    assert ar_part in entry["values"]["ar"] and fr_part in entry["values"]["fr"]
    assert entry["reference_edition"] == "ar"


def test_article_150_is_not_flagged():
    chunk = CHUNKS["fr_loi-90-11_150"]
    result = engine.apply_rules("Sanction du retard de paiement du salaire ?", articles=[chunk])

    assert not [e for e in result["versions_conflicts"] if e.get("conflict") == "divergence_ar_fr"]


def test_graphrag_context_reports_the_gap_of_article_99():
    chunk = CHUNKS["fr_loi-90-11_99"]
    relations = json.loads((ROOT / "data/processed/relations.json").read_text(encoding="utf-8"))
    versions = json.loads((ROOT / "data/processed/article_versions.json").read_text(encoding="utf-8"))

    text = graph.build_graph_context("Combien de délégués du personnel ?", [chunk], relations, versions)

    assert "161" in text and "151" in text
