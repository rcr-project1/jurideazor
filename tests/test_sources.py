import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))
from sources import format_citation, load_corpus_index, source_ref  # noqa: E402

INDEX = load_corpus_index()


def test_all_chunks_have_a_complete_reference():
    chunks = json.load(
        open(ROOT / "data" / "processed" / "chunks.json", encoding="utf-8")
    )
    refs = [source_ref(chunk, INDEX) for chunk in chunks]
    complete = [
        ref for ref in refs
        if ref and all(ref.get(key) for key in
                       ("law", "article", "date", "jo_issue", "jo_year"))
    ]
    assert len(complete) == len(chunks)


def test_format_citation_fr_and_ar():
    chunk = {
        "chunk_id": "fr_loi-90-11_18",
        "source_file": "texts/1990/loi-90-11.txt",
        "article": "18",
        "lang": "fr",
    }
    ref = source_ref(chunk, INDEX)
    assert format_citation(ref) == (
        "[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990]"
    )
    assert format_citation(ref, "ar") == (
        "[القانون 90-11 المؤرخ في 21/04/1990، المادة 18، ج.ر عدد 17/1990]"
    )


def test_unknown_law_returns_none():
    chunk = {
        "source_file": "texts/2099/loi-99-99.txt",
        "article": "1",
    }
    assert source_ref(chunk, INDEX) is None