"""Citations allowed by run_traced: passages, articles they modify or insert, graph and rule references."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search.pipeline import LegalRAGPipeline, expand_target_articles  # noqa: E402

CHUNKS = {c["chunk_id"]: c for c in json.loads((ROOT / "data/processed/chunks.json").read_text(encoding="utf-8"))}


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    return LegalRAGPipeline(cache_path=tmp_path_factory.mktemp("cache") / "responses.jsonl")


def test_article_inserted_by_a_given_passage_is_allowed(pipeline):
    allowed, _ = pipeline._allowed_citations([CHUNKS["fr_loi-22-16_2"]], [], [])
    assert allowed[("22-16", "2")] == "passage"
    assert allowed[("90-11", "56 bis 5")] == "modified_by_passage"


def test_article_modified_by_a_given_passage_is_allowed(pipeline):
    allowed, _ = pipeline._allowed_citations([CHUNKS["fr_loi-17-11_98"]], [], [])
    assert {allowed[("88-07", a)] for a in ("37", "38", "39")} == {"modified_by_passage"}


def test_a_passage_keeps_its_own_origin(pipeline):
    allowed, _ = pipeline._allowed_citations([CHUNKS["fr_loi-17-11_98"], CHUNKS["fr_loi-88-07_37"]], [], [])
    assert allowed[("88-07", "37")] == "passage"


@pytest.mark.parametrize("value, expected", [
    ("37, 38 et 39", ["37", "38", "39"]),
    ("56 bis 5 et 56 bis 6", ["56 bis 5", "56 bis 6"]),
    ("22 à 26", ["22", "23", "24", "25", "26"]),
    ("73-1, 73-2", ["73-1", "73-2"]),
])
def test_expand_target_articles(value, expected):
    assert expand_target_articles(value) == expected
