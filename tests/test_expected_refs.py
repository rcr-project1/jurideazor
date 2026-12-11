"""Tests for eval/expected_refs.py: every shape used by eval/test_questions.json.

The table below is the printed output of the 27 distinct (expected_law,
expected_article) fields of the file, plus the four out-of-scope questions.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import expected_refs  # noqa: E402
from expected_refs import (  # noqa: E402
    chunk_pair,
    expected_pairs,
    normalise_article,
    normalise_law,
    pairs_by_language,
    pairs_of_chunks,
    retrievable_pairs,
)

CASES = [
    # (expected_law, expected_article, normalised pairs)
    ("ordonnance-97-03", "Art. 2", {("97-03", "2")}),
    ("loi-90-11", "Art. 31, Art. 32",
     {("90-11", "31"), ("90-11", "32")}),
    ("loi-88-07", "Art. 4, Art. 6", {("88-07", "4"), ("88-07", "6")}),
    ("loi-90-03, loi-90-11", "Art. 2 / Art. 138",
     {("90-03", "2"), ("90-11", "138")}),
    ("loi-90-11", "Art. 73, Art. 73-1, Art. 73-2",
     {("90-11", "73"), ("90-11", "73-1"), ("90-11", "73-2")}),
    ("loi-90-04", "Art. 4, Art. 5", {("90-04", "4"), ("90-04", "5")}),
    ("loi-90-11", "Art. 8, Art. 11", {("90-11", "8"), ("90-11", "11")}),
    ("loi-90-11", "Art. 12", {("90-11", "12")}),
    ("loi-90-11", "Art. 39, Art. 40, Art. 41",
     {("90-11", "39"), ("90-11", "40"), ("90-11", "41")}),
    ("loi-90-11", "Art. 63", {("90-11", "63")}),
    ("loi-90-03", "Art. 12", {("90-03", "12")}),
    ("loi-90-04", "Art. 6", {("90-04", "6")}),
    ("loi-88-07", "Art. 13, Art. 14",
     {("88-07", "13"), ("88-07", "14")}),
    ("loi-90-11", "Art. 66", {("90-11", "66")}),
    ("loi-90-11", "Art. 114", {("90-11", "114")}),
    ("loi-17-11", "Art. 98", {("17-11", "98")}),
    # Arabic spelling of the same article label, article 1 written in words.
    ("loi-90-11", "المادة 1", {("90-11", "1")}),
    ("loi-91-29", "المادة 2, المادة 3",
     {("91-29", "2"), ("91-29", "3")}),
    ("ordonnance-97-03", "المادة 2, المادة 8",
     {("97-03", "2"), ("97-03", "8")}),
    ("loi-22-16", "المادة 1, المادة 2",
     {("22-16", "1"), ("22-16", "2")}),
    # Two laws, two articles, no "/": every law with every article.
    ("loi-90-11, loi-91-29", "المادة 73-3, المادة 73-4",
     {("90-11", "73-3"), ("90-11", "73-4"),
      ("91-29", "73-3"), ("91-29", "73-4")}),
    ("loi-90-04", "المادة 19", {("90-04", "19")}),
    ("loi-90-11", "المادة 5, المادة 6",
     {("90-11", "5"), ("90-11", "6")}),
    ("ordonnance-97-03", "المادة 2", {("97-03", "2")}),
    ("ordonnance-97-02", "المادة 2, المادة 3, المادة 4",
     {("97-02", "2"), ("97-02", "3"), ("97-02", "4")}),
    ("loi-90-03", "المادة 1, المادة 2",
     {("90-03", "1"), ("90-03", "2")}),
]


@pytest.mark.parametrize("law_field,article_field,expected", CASES)
def test_every_question_shape(law_field, article_field, expected):
    question = {"expected_law": law_field, "expected_article": article_field}
    assert expected_pairs(question) == expected


def test_the_26_in_scope_shapes_are_distinct():
    # 26 in-scope shapes + the four out-of-scope rows = 27 raw pairs in the file.
    assert len({(law, article) for law, article, _ in CASES}) == 26


def test_out_of_scope_has_no_expected_pair():
    for article in ("", "Art. 2"):
        question = {"expected_law": "__HORS_CONTEXTE__",
                    "expected_article": article}
        assert expected_pairs(question) == set()


def test_missing_fields_are_out_of_scope():
    assert expected_pairs({}) == set()
    assert expected_pairs({"expected_law": "", "expected_article": "Art. 2"}) == set()


def test_the_real_file_has_26_in_scope_questions():
    questions = json.loads(
        (ROOT / "eval" / "test_questions.json").read_text(encoding="utf-8")
    )
    in_scope = [q for q in questions if expected_pairs(q)]
    out_of_scope = [q for q in questions if not expected_pairs(q)]
    assert len(questions) == 30
    assert len(in_scope) == 26
    assert len(out_of_scope) == 4
    # Every in-scope question must be covered by the table above.
    known = {frozenset(expected) for _, _, expected in CASES}
    for question in in_scope:
        assert frozenset(expected_pairs(question)) in known


def test_law_normalisation():
    assert normalise_law("loi-90-11") == "90-11"
    assert normalise_law("ordonnance-97-03") == "97-03"
    assert normalise_law("decret-legislatif-94-03") == "94-03"
    assert normalise_law("texts/1990/loi-90-11.txt") == "90-11"
    # U+2011 non-breaking hyphen and U+2212 minus sign.
    assert normalise_law("loi\u201190-11") == "90-11"
    assert normalise_law("loi\u221290-11") == "90-11"
    assert normalise_law("") is None
    assert normalise_law("loi") is None


def test_article_normalisation():
    assert normalise_article("Art. 2") == "2"
    assert normalise_article("Art 2") == "2"
    assert normalise_article("article 2") == "2"
    assert normalise_article("ART. 2") == "2"
    assert normalise_article("Art. 73-1") == "73-1"
    assert normalise_article("Art. 73\u20101") == "73-1"
    assert normalise_article("Art. 73\u22121") == "73-1"
    assert normalise_article("المادة 2") == "2"
    assert normalise_article("المادة الأولى") == "1"
    assert normalise_article("المادة 1er") == "1"
    assert normalise_article("12 bis") == "12bis"
    assert normalise_article("12\u00a0bis") == "12bis"
    assert normalise_article("") is None
    assert normalise_article("preambule") == "preambule"


def test_slash_pairs_by_index():
    question = {"expected_law": "loi-90-03, loi-90-11",
                "expected_article": "Art. 2 / Art. 138"}
    assert expected_pairs(question) == {("90-03", "2"), ("90-11", "138")}


def test_slash_without_one_group_per_law_is_an_error():
    question = {"expected_law": "loi-90-03, loi-90-11",
                "expected_article": "Art. 2 / Art. 138 / Art. 1"}
    with pytest.raises(ValueError):
        expected_pairs(question)


def test_chunk_pair_reads_the_chunk_index():
    chunks = {
        "fr_loi-90-11_12_bis": {
            "chunk_id": "fr_loi-90-11_12_bis",
            "source_file": "texts/1990/loi-90-11.txt",
            "article": "12 bis",
        },
        "ar_loi-91-29_3": {
            "chunk_id": "ar_loi-91-29_3",
            "source_file": "texts/1991/loi-91-29.txt",
            "article": "المادة 3",
        },
        "bad": {"chunk_id": "bad", "source_file": "", "article": "2"},
    }
    assert chunk_pair("fr_loi-90-11_12_bis", chunks) == ("90-11", "12bis")
    assert chunk_pair("ar_loi-91-29_3", chunks) == ("91-29", "3")
    assert chunk_pair("missing", chunks) is None
    assert chunk_pair("bad", chunks) is None
    assert pairs_of_chunks(
        ["fr_loi-90-11_12_bis", "missing", "ar_loi-91-29_3"], chunks
    ) == {("90-11", "12bis"), ("91-29", "3")}


def test_pairs_by_language_only_keeps_existing_chunks():
    chunks = {
        "fr_loi-90-11_73-3": {
            "chunk_id": "fr_loi-90-11_73-3",
            "source_file": "texts/1990/loi-90-11.txt",
            "article": "73-3",
            "lang": "fr",
        },
        "ar_loi-91-29_73-3": {
            "chunk_id": "ar_loi-91-29_73-3",
            "source_file": "texts/1991/loi-91-29.txt",
            "article": "73-3",
            "lang": "ar",
        },
        "ar_loi-91-29_73-4": {
            "chunk_id": "ar_loi-91-29_73-4",
            "source_file": "texts/1991/loi-91-29.txt",
            "article": "73-4",
            "lang": "ar",
        },
    }
    by_lang = pairs_by_language(chunks)

    assert by_lang["fr"] == {("90-11", "73-3")}
    assert by_lang["ar"] == {("91-29", "73-3"), ("91-29", "73-4")}
    # A French-only pair is not expected for an Arabic question.
    assert ("90-11", "73-3") not in retrievable_pairs({"lang": "ar"}, by_lang)
    assert retrievable_pairs({"lang": "ar"}, by_lang) == by_lang["ar"]
    assert retrievable_pairs({"lang": "fr"}, by_lang) == by_lang["fr"]
    # A language with no chunk cannot retrieve anything.
    assert retrievable_pairs({"lang": "es"}, by_lang) == set()
    # Without a lang, do not silently drop pairs.
    assert retrievable_pairs({}, by_lang) == (
        by_lang["fr"] | by_lang["ar"]
    )
