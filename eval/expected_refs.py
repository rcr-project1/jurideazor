"""Expected (law, article) pairs of the 30 test questions, normalised.

eval/test_questions.json writes the same article in several ways:
"Art. 31", "المادة 1", "Art. 73-1", "Art. 2 / Art. 138" (one article per
law), or several articles sharing several laws (every combination). This
module turns those strings into one comparable (law, article) set, and does
the same for a retrieved chunk, so the run can measure how many expected
articles were actually retrieved or cited.
"""
import re
import unicodedata

# U+2010..U+2015, U+2011 and U+2212 are all written as a plain hyphen.
_DASHES = {code: "-" for code in
           (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212)}
# Narrow and non-breaking spaces carry no meaning here.
_SPACES = {0x00A0: " ", 0x202F: " ", 0x2009: " "}

_LAW_RE = re.compile(r"(\d{2,4})\s*-\s*(\d{1,3})")
_ARTICLE_PREFIX_RE = re.compile(r"^(?:المواد|المادتان|المادتين|المادة|مادة)\s*")
_ART_PREFIX_RE = re.compile(r"^ar?t(?:icle)?\.?\s*")
_ARABIC_ONE = ("الأولى", "الاولى", "الأول", "الاول")
_ORDINAL_RE = re.compile(r"^(\d+)ers?$")

OUT_OF_SCOPE_PREFIX = "__"


def normalise_law(value: str) -> str | None:
    """"loi-90-11", "decret-legislatif-94-03", "texts/1990/loi-90-11.txt" -> "90-11"."""
    text = (value or "").translate(_DASHES).translate(_SPACES)
    text = unicodedata.normalize("NFKC", text).casefold()
    match = _LAW_RE.search(text)
    return f"{match.group(1)}-{match.group(2)}" if match else None


def normalise_article(value: str) -> str | None:
    """Strip the label and spacing; keep the number and its suffix ("73-1", "12bis")."""
    text = (value or "").translate(_DASHES).translate(_SPACES)
    text = unicodedata.normalize("NFKC", text).casefold().strip()
    text = _ARTICLE_PREFIX_RE.sub("", text)
    text = _ART_PREFIX_RE.sub("", text)
    text = text.strip()

    if text in _ARABIC_ONE:
        return "1"

    text = re.sub(r"\s+", "", text)
    text = _ORDINAL_RE.sub(r"\1", text)
    return text or None


def _split_laws(field: str) -> list[str]:
    laws = []
    for part in (field or "").split(","):
        law = normalise_law(part)
        if law and law not in laws:
            laws.append(law)
    return laws


def _split_articles(field: str) -> list[str]:
    articles = []
    for part in (field or "").split(","):
        article = normalise_article(part)
        if article and article not in articles:
            articles.append(article)
    return articles


def expected_pairs(question: dict) -> set[tuple[str, str]]:
    """The expected (law, article) pairs of one question; empty when out of scope.

    "loi-90-03, loi-90-11" + "Art. 2 / Art. 138" pairs by position (2, 138).
    Without "/", every listed article goes with every listed law.
    """
    law_field = (question.get("expected_law") or "").strip()
    article_field = (question.get("expected_article") or "").strip()

    if not law_field or law_field.startswith(OUT_OF_SCOPE_PREFIX):
        return set()

    laws = _split_laws(law_field)

    if "/" in article_field:
        groups = [group for group in article_field.split("/") if group.strip()]
        if len(groups) != len(laws):
            raise ValueError(
                f"{len(laws)} law(s) but {len(groups)} article group(s) "
                f"separated by '/': {law_field!r} + {article_field!r}"
            )
        return {
            (laws[index], article)
            for index, group in enumerate(groups)
            for article in _split_articles(group)
        }

    return {(law, article) for law in laws
            for article in _split_articles(article_field)}


def chunk_pair(chunk_id: str, chunks_by_id: dict) -> tuple[str, str] | None:
    """(law, article) of a retrieved chunk, from data/processed/chunks.json."""
    chunk = chunks_by_id.get(chunk_id)
    if not chunk:
        return None
    law = normalise_law(chunk.get("source_file") or "")
    article = normalise_article(str(chunk.get("article") or ""))
    if not law or not article:
        return None
    return law, article


def pairs_of_chunks(chunk_ids, chunks_by_id: dict) -> set[tuple[str, str]]:
    """Every (law, article) pair covered by these chunk ids."""
    pairs = set()
    for chunk_id in chunk_ids:
        pair = chunk_pair(chunk_id, chunks_by_id)
        if pair:
            pairs.add(pair)
    return pairs


def pairs_by_language(chunks_by_id: dict) -> dict[str, set[tuple[str, str]]]:
    """{lang: {(law, article)}} of the pairs that exist in each language.

    A law can be stored in one language only (e.g. loi-90-11 has French
    articles 73-3/73-4 but no Arabic chunk for them): an Arabic question
    cannot retrieve a pair that only exists in French.
    """
    by_lang: dict[str, set[tuple[str, str]]] = {}
    for chunk_id, chunk in chunks_by_id.items():
        pair = chunk_pair(chunk_id, chunks_by_id)
        if not pair:
            continue
        lang = (chunk.get("lang") or "").strip().lower()
        if lang:
            by_lang.setdefault(lang, set()).add(pair)
    return by_lang


def retrievable_pairs(question: dict,
                      pairs_by_lang: dict[str, set[tuple[str, str]]]
                      ) -> set[tuple[str, str]]:
    """The pairs that exist in the question's language (all when lang is absent)."""
    lang = (question.get("lang") or "").strip().lower()
    if not lang:
        return set().union(*pairs_by_lang.values()) if pairs_by_lang else set()
    return pairs_by_lang.get(lang, set())
