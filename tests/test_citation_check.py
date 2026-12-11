import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))
from citation_check import check_citations, extract_citations, graph_refs  # noqa: E402


def styles(text):
    return [(c["style"], c.get("law"), c.get("article")) for c in extract_citations(text)]


def test_special_characters_are_cleaned():
    # شرطة غير منكسرة U+2011 ومسافة ضيقة U+202F كما يكتبها النموذج فعلاً
    assert styles("loi 97‑03, article 2") == [("law_then_article", "97-03", "2")]


def test_the_five_styles():
    assert styles("[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990]") == [("new_format", "90-11", "18")]
    assert styles("[القانون 90-11 المؤرخ في 21/04/1990، المادة 18، ج.ر عدد 17/1990]") == [("new_format_ar", "90-11", "18")]
    assert styles("(article 31, loi 90-11)") == [("article_then_law", "90-11", "31")]
    assert styles("المادة 2 من القانون 91-29") == [("ar_article_then_law", "91-29", "2")]
    assert styles("المادة 157 من هذا القانون") == [("article_without_law", None, "157")]


def test_valid_outside_unresolved_and_origin():
    allowed = {("90-11", "18"): "passage", ("90-11", "73-4"): "graph"}
    r = check_citations("[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990] ; loi 90-11, art. 73-4 ; "
                        "loi 90-11, art. 99 ; (art. 4)", allowed)
    assert (r["valid"], r["outside"], r["unresolved"]) == (2, 1, 1)
    assert [c.get("origin") for c in r["citations"] if c["status"] == "valid"] == ["passage", "graph"]


def test_bare_article_without_any_law_stays_unresolved():
    r = check_citations("L'article 12 prévoit les cas du CDD.", {("90-11", "12"): "passage"})
    assert (r["valid"], r["outside"], r["unresolved"]) == (0, 0, 1)


def test_article_in_parentheses_is_not_paired_with_the_next_law():
    # Before: "(article 8) [loi 90-11 ..." was read as 90-11 art. 8.
    assert styles("l'ordonnance n° 97-03 (article 8) [loi 90-11 du 21/04/1990, art. 22, JO n° 17/1990]") == [
        ("new_format", "90-11", "22"), ("article_without_law", None, "8")]


def test_law_in_parentheses_after_the_article_is_still_read():
    assert styles("l'article 41 (loi 90-11)") == [("article_then_law", "90-11", "41")]


def test_bare_article_keeps_its_full_number_and_gets_no_law():
    assert styles("l'article 73-1 et l'article 56 bis 2") == [
        ("article_without_law", None, "73-1"), ("article_without_law", None, "56 bis 2")]


def test_passage_number_is_resolved_with_the_passage_list():
    r = check_citations("【Passage 2】", {("90-11", "18"): "passage"}, passages=[("97-03", "2"), ("90-11", "18")])
    assert r["valid"] == 1


def test_graph_refs():
    ctx = "Loi 91-29 art. 3 --completes--> loi 90-11 art. 73-1, 73-2\nArticle 73 (loi 90-11): statut = modified"
    assert graph_refs(ctx) == {("91-29", "3"), ("90-11", "73-1"), ("90-11", "73-2")}
def test_bis_numbered_and_existing_article_forms():
    assert styles(
        "[loi 90-11 du 21/04/1990, art. 56 bis 2, JO n° 17/1990]"
    ) == [("new_format", "90-11", "56 bis 2")]

    assert styles(
        "[القانون 22-16 المؤرخ في 20/07/2022، المادة 56 مكرر 2، ج.ر عدد 49/2022]"
    ) == [("new_format_ar", "22-16", "56 bis 2")]

    assert styles("loi 90-11, art. 73-1") == [
        ("law_then_article", "90-11", "73-1")
    ]
    assert styles("loi 90-11, art. 87 bis") == [
        ("law_then_article", "90-11", "87 bis")
    ]
    assert styles("المادة 143 مكرر من القانون 90-11") == [
        ("ar_article_then_law", "90-11", "143 bis")
    ]

def test_prose_mention_before_its_own_bracket_is_counted_once():
    assert styles("l'inspection du travail (article 1) [loi 90-03 du 06/02/1990, art. 1, JO n° 6/1990].") == [
        ("new_format", "90-03", "1")]
    assert styles("c'est l'article 41 de la même loi [loi 90-11 du 21/04/1990, art. 41, JO n° 17/1990]") == [
        ("new_format", "90-11", "41")]


def test_quater_suffix_is_kept():
    # 90-11 art. 52 quater exists (inserted by ordonnance 97-02); it was read as art. 52.
    assert styles("[loi 90-11, art. 52 quater]")[0][1:] == ("90-11", "52 quater")
