"""GraphRAG comparison: RAG-only vs RAG + Knowledge Graph context.

Runs selected questions through two pipelines:
  1. RAG-only: E5 search → top-k chunks → LLM
  2. GraphRAG: E5 search → top-k chunks + graph context → LLM

Uses pre-computed search results from comparison_results.json (built by
search_compare.py) so this script does NOT need faiss, sentence_transformers,
or rank_bm25 installed. The graph context comes from relations.json and
article_versions.json.

Run from the repository root:
    python src/search/graph_rag_compare.py
    python src/search/graph_rag_compare.py --dry-run   # show prompts, skip API
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.search import engine

DATA = ROOT / "data"
CHUNKS_PATH = DATA / "processed" / "chunks.json"
SEARCH_RESULTS_PATH = DATA / "search" / "comparison_results.json"
# Retrieval whose top-k results feed the LLM: "e5", "hybrid" or "bm25" (keys of
# comparison_results.json). Week 5: E5 alone, the best article-level Hit@5 and MRR
# on the test set (25/26, 0.75) and on the held-out set (9/10, 0.73).
RETRIEVAL = "e5"
RELATIONS_PATH = DATA / "processed" / "relations.json"
VERSIONS_PATH = DATA / "processed" / "article_versions.json"
DIVERGENCES_PATH = DATA / "processed" / "divergences_ar_fr.json"
QUESTIONS_PATH = ROOT / "eval" / "test_questions.json"
OUTPUT_PATH = ROOT / "eval" / "graphrag_results_full.json"

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_COMPLETION_TOKENS = 3000
HTTP_TIMEOUT_SECONDS = 30.0
MAX_API_ATTEMPTS = 6
BASE_RETRY_DELAY_SECONDS = 1.0

SELECTED = list(range(30))
API_CALL_COUNT = 0
MAX_GRAPH_RELATIONS = 20
MAX_GRAPH_VERSIONS = 20
OUT_OF_SCOPE_SENTINEL = "__HORS_CONTEXTE__"

LAW_NUM_RE = re.compile(r"(\d{2,4})\s*[-–—]\s*(\d{1,3})")
SPECIAL_LAW_ID_RE = re.compile(
    r"(?:arrete|décret|decret)-\d{4}-p\d+-\d+", re.IGNORECASE
)
ARABIC_RE = re.compile(r"[؀-ۿ]")
ARTICLE_NUMBER_PATTERN = (
    r"\d+(?:\s*[-–—]\s*\d+)?"
    r"(?:\s+(?:bis|مكرر)(?:\s*\d+)?)?"
    r"(?:\s+(?:à|a|–|—)\s*\d+)?"
)
ARTICLE_CITATION_RE = re.compile(
    rf"(?:\barticles?\b|\bart(?:icle)?\.?(?=\s)|المادة|المواد|المادتين)\s*("
    rf"{ARTICLE_NUMBER_PATTERN}(?:\s*(?:,|et|و)\s*"
    rf"{ARTICLE_NUMBER_PATTERN})*)",
    re.IGNORECASE,
)
ARTICLE_NUMBER_RE = re.compile(ARTICLE_NUMBER_PATTERN, re.IGNORECASE)
ARABIC_DIGIT_TRANSLATION = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"
)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_chunks() -> dict[str, dict]:
    """Load chunks keyed by chunk_id for fast lookup."""
    raw = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    return {c["chunk_id"]: c for c in raw}


def load_search_results() -> dict:
    return json.loads(SEARCH_RESULTS_PATH.read_text(encoding="utf-8"))


def load_relations() -> list[dict]:
    return json.loads(RELATIONS_PATH.read_text(encoding="utf-8"))


def load_versions() -> list[dict]:
    return json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))


def load_divergences() -> list[dict]:
    return json.loads(DIVERGENCES_PATH.read_text(encoding="utf-8"))


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))


def validate_alignment(
    questions: list[dict],
    search_results: dict,
) -> None:
    """Require exactly 30 aligned questions and baseline details."""
    if len(questions) != 30:
        raise ValueError(
            f"Attendu 30 questions dans {QUESTIONS_PATH}, "
            f"mais {len(questions)} trouvées."
        )

    details = search_results.get("details")
    if not isinstance(details, list):
        raise ValueError(
            f"Invalid baseline data: 'details' must be a list in "
            f"{SEARCH_RESULTS_PATH}"
        )
    if len(details) != 30:
        raise ValueError(
            f"Attendu 30 entrées dans 'details' de {SEARCH_RESULTS_PATH}, "
            f"mais {len(details)} trouvées."
        )

    for index, (question, detail) in enumerate(zip(questions, details)):
        question_text = question.get("question")
        detail_text = detail.get("question")
        if question_text != detail_text:
            raise ValueError(
                f"Désalignement à l'index {index} (question Q{index + 1}) : "
                "la question ne correspond pas au résultat de même position "
                "dans comparison_results.json."
            )


def detect_lang(text: str) -> str:
    arabic_chars = len(ARABIC_RE.findall(text))
    return "ar" if arabic_chars > len(text) * 0.3 else "fr"


# ---------------------------------------------------------------------------
# Graph context builder
# ---------------------------------------------------------------------------

def extract_law_number(source_file: str) -> str | None:
    """texts/1990/loi-90-11.txt → 90-11"""
    if not isinstance(source_file, str) or not source_file.strip():
        return None
    name = Path(source_file).stem
    special_id = SPECIAL_LAW_ID_RE.search(name)
    if special_id:
        return special_id.group(0).casefold()
    m = LAW_NUM_RE.search(name)
    return f"{m.group(1)}-{m.group(2)}" if m else None


def extract_law_numbers_from_text(text: str) -> list[str]:
    text = text.translate(ARABIC_DIGIT_TRANSLATION)
    text = ARTICLE_CITATION_RE.sub(" ", text)
    return [f"{m.group(1)}-{m.group(2)}" for m in LAW_NUM_RE.finditer(text)]


def _normalize_article_number(value: object) -> str:
    if value is None:
        return ""
    article = str(value).strip().casefold()
    article = re.sub(r"^art(?:icle)?\.?\s*", "", article)
    article = article.translate(ARABIC_DIGIT_TRANSLATION)
    article = re.sub(
        r"(\d+)\s*مكرر(?:\s*(\d+))?",
        lambda match: (
            f"{match.group(1)} bis {match.group(2)}"
            if match.group(2)
            else f"{match.group(1)} bis"
        ),
        article,
    )
    article = article.replace("–", "-").replace("—", "-")
    article = re.sub(r"\s*-\s*", "-", article)
    return re.sub(r"\s+", " ", article).strip(" .;")


def extract_article_numbers_from_text(text: str) -> list[str]:
    text = text.translate(ARABIC_DIGIT_TRANSLATION)
    articles = []
    for citation in ARTICLE_CITATION_RE.finditer(text):
        articles.extend(
            _normalize_article_number(match.group())
            for match in ARTICLE_NUMBER_RE.finditer(citation.group(1))
        )
    return articles


def _article_reference_matches(article: object, references: object) -> bool:
    def split_references(value: object) -> list[str]:
        normalized = _normalize_article_number(value)
        if not normalized:
            return []
        return [
            part.strip()
            for part in re.split(r"\s*(?:,|;|\bet\b|و)\s*", normalized)
            if part.strip()
        ]

    def numeric_range(value: str) -> tuple[int, int] | None:
        match = re.fullmatch(r"(\d+)\s+(?:à|a)\s+(\d+)", value)
        if not match:
            return None
        start, end = int(match.group(1)), int(match.group(2))
        return (start, end) if start <= end else None

    for article_part in split_references(article):
        for reference_part in split_references(references):
            if article_part == reference_part:
                return True
            article_range = numeric_range(article_part)
            reference_range = numeric_range(reference_part)
            if article_part.isdigit() and reference_range:
                if reference_range[0] <= int(article_part) <= reference_range[1]:
                    return True
            if reference_part.isdigit() and article_range:
                if article_range[0] <= int(reference_part) <= article_range[1]:
                    return True
    return False


def _relation_key(relation: dict) -> tuple[str, str, str, str, str]:
    source_article = _normalize_article_number(
        relation.get("source_article", "")
    )
    target_articles = _normalize_relation_articles(
        relation.get("target_articles", "")
    )
    return (
        str(relation.get("source_law", "")).casefold().strip(),
        source_article,
        str(relation.get("relation", "")).casefold().strip(),
        str(relation.get("target_law", "")).casefold().strip(),
        target_articles,
    )


def _normalize_relation_articles(value: object) -> str:
    normalized = _normalize_article_number(value)
    parts = re.split(r"\s*(?:,|;|\bet\b|و)\s*", normalized)
    canonical_parts = set()
    for part in parts:
        part = re.sub(r"(\d+)\s*مكرر(?:\s*(\d+))?", r"\1 bis \2", part)
        part = re.sub(r"\s+", " ", part).strip()
        if part:
            canonical_parts.add(part)
    return ",".join(sorted(canonical_parts))


def _selected_questions_are_out_of_scope(selected: list[int]) -> bool:
    if not selected:
        return False
    questions = load_questions()
    return all(
        0 <= index < len(questions)
        and questions[index].get("expected_law") == OUT_OF_SCOPE_SENTINEL
        for index in selected
    )


def _relation_nodes(relation: dict) -> list[tuple[str, str]]:
    nodes = []
    source_law = str(relation.get("source_law", "")).strip()
    source_article = _normalize_article_number(
        relation.get("source_article", "")
    )
    if source_law and source_article:
        nodes.append((source_law, source_article))

    target_law = str(relation.get("target_law", "")).strip()
    target_articles = _normalize_article_number(
        relation.get("target_articles", "")
    )
    if target_law and target_articles:
        nodes.append((target_law, target_articles))
    return nodes


def _relation_source_node(relation: dict) -> tuple[str, str] | None:
    source_law = str(relation.get("source_law", "")).strip()
    source_article = _normalize_article_number(
        relation.get("source_article", "")
    )
    if source_law and source_article:
        return source_law, source_article
    return None


def _relation_target_node(relation: dict) -> tuple[str, str] | None:
    target_law = str(relation.get("target_law", "")).strip()
    target_articles = _normalize_article_number(
        relation.get("target_articles", "")
    )
    if target_law and target_articles:
        return target_law, target_articles
    return None


def _nodes_match(left: tuple[str, str], right: tuple[str, str]) -> bool:
    return (
        left[0] == right[0]
        and bool(left[1])
        and bool(right[1])
        and (
            _article_reference_matches(left[1], right[1])
            or _article_reference_matches(right[1], left[1])
        )
    )


def _relation_matches_anchors(
    relation: dict, anchors: set[tuple[str, str]]
) -> bool:
    return any(
        _nodes_match(endpoint, anchor)
        for endpoint in _relation_nodes(relation)
        for anchor in anchors
    )


def _divergence_warning(hop0_anchors: set[tuple[str, str]]) -> str:
    for divergence in load_divergences():
        law = str(divergence.get("law", "")).strip()
        article = _normalize_article_number(
            divergence.get("article", "")
        )
        if not any(
            anchor_law == law
            and _article_reference_matches(anchor_article, article)
            for anchor_law, anchor_article in hop0_anchors
        ):
            continue

        value_ar = divergence.get("value_ar", "")
        value_fr = divergence.get("value_fr", "")
        ref_ar = divergence.get("ref_ar", "")
        ref_fr = divergence.get("ref_fr", "")
        reference_edition = divergence.get("reference_edition", "")

        return "\n".join([
            "=== Écart constaté entre les éditions officielles ===",
            f"Valeur arabe : {value_ar}",
            f"Référence arabe : {ref_ar}",
            f"Valeur française : {value_fr}",
            f"Référence française : {ref_fr}",
            (
                f"Édition de référence : {reference_edition}. "
                "La réponse doit suivre l'édition arabe "
                "car les éditions officielles divergent."
            ),
            (
                "La confiance est réduite parce que les éditions "
                "officielles présentent un écart."
            ),
        ])
    return ""


def _node_has_version(
    node: tuple[str, str], versions: list[dict]
) -> bool:
    return any(
        str(version.get("law", "")).strip() == node[0]
        and _article_reference_matches(
            version.get("article", ""), node[1]
        )
        for version in versions
    )


def _deduplicate_relations(
    relations: list[dict], preferred_lang: str
) -> list[dict]:
    exact: dict[tuple[str, str, str, str, str], dict] = {}
    for relation in relations:
        key = _relation_key(relation)
        existing = exact.get(key)
        if existing is None or (
            existing.get("lang") != preferred_lang
            and relation.get("lang") == preferred_lang
        ):
            exact[key] = relation

    grouped: dict[tuple[str, str, str, str], list[dict]] = {}
    for relation in exact.values():
        grouped.setdefault(_relation_key(relation)[:4], []).append(relation)

    deduplicated = []
    for group in grouped.values():
        selected: list[dict] = []
        candidates = sorted(
            group,
            key=lambda relation: (
                len(_relation_key(relation)[4].split(",")),
                relation.get("lang") == preferred_lang,
            ),
            reverse=True,
        )
        for relation in candidates:
            target_set = set(_relation_key(relation)[4].split(","))
            duplicate_index = next(
                (
                    index
                    for index, existing in enumerate(selected)
                    if existing.get("lang") != relation.get("lang")
                    and target_set.intersection(
                        _relation_key(existing)[4].split(",")
                    )
                ),
                None,
            )
            if duplicate_index is None:
                selected.append(relation)
        deduplicated.extend(selected)
    return deduplicated


def build_graph_context_with_trace(
    question: str,
    top_chunks: list[dict],
    relations: list[dict],
    versions: list[dict],
) -> dict:
    """Build focused graph context using law/article anchors and two hops."""
    q_laws = set(extract_law_numbers_from_text(question))
    q_articles = set(extract_article_numbers_from_text(question))
    question_anchors: set[tuple[str, str]] = set()
    chunk_anchors: set[tuple[str, str]] = set()
    for c in top_chunks:
        source_file = c.get("source_file") or c.get("source") or ""
        law = extract_law_number(source_file)
        article = _normalize_article_number(c.get("article", ""))
        if law and article:
            chunk_anchors.add((law, article))

    if len(q_laws) == 1:
        law = next(iter(q_laws))
        question_anchors.update((law, article) for article in q_articles)
    elif not q_laws and q_articles:
        question_anchors.update(
            (law, chunk_article)
            for law, chunk_article in chunk_anchors
            if any(
                _article_reference_matches(chunk_article, query_article)
                for query_article in q_articles
            )
        )

    hop0_anchors = question_anchors | chunk_anchors

    # Hop 0 is the set of laws/articles named in the question or retrieved by RAG.
    # Hop 1 prioritizes question anchors, then uses directly retrieved articles.
    question_law_pair = len(q_laws) > 1
    law_only_question_anchor = (
        next(iter(q_laws))
        if len(q_laws) == 1 and not q_articles and
        not any(law == next(iter(q_laws)) for law, _ in chunk_anchors)
        else None
    )
    question_hop1 = []
    retrieval_hop1 = []
    for r in relations:
        sl = str(r.get("source_law", "")).strip()
        tl = str(r.get("target_law", "")).strip()
        question_anchor_match = _relation_matches_anchors(r, question_anchors)
        explicit_law_pair = (
            question_law_pair and sl in q_laws and tl in q_laws
        )
        law_only_match = law_only_question_anchor in {sl, tl}
        if question_anchor_match or explicit_law_pair or law_only_match:
            question_hop1.append(r)
        if _relation_matches_anchors(r, chunk_anchors):
            retrieval_hop1.append(r)

    question_hop1 = _deduplicate_relations(
        question_hop1, detect_lang(question)
    )
    question_nodes = [
        node for relation in question_hop1 for node in _relation_nodes(relation)
    ]
    if question_hop1:
        hop1_relations = question_hop1 + [
            relation
            for relation in retrieval_hop1
            if any(
                _nodes_match(endpoint, question_node)
                for endpoint in _relation_nodes(relation)
                for question_node in question_nodes
            )
        ]
    else:
        hop1_relations = retrieval_hop1
    hop1_relations = _deduplicate_relations(
        hop1_relations, detect_lang(question)
    )
    hop1_keys = {_relation_key(r) for r in hop1_relations}
    discovered_nodes = [
        target_node
        for relation in hop1_relations
        for target_node in [_relation_target_node(relation)]
        if target_node
        and not any(_nodes_match(target_node, anchor) for anchor in hop0_anchors)
        and _node_has_version(target_node, versions)
    ]

    # Hop 2 follows newly reached articles with a tracked temporal history;
    # untracked law-only or unrelated graph nodes are not expanded.
    hop2_relations = []
    for r in relations:
        if _relation_key(r) in hop1_keys:
            continue
        target_node = _relation_target_node(r)
        if not target_node:
            continue
        if any(
            _nodes_match(target_node, discovered)
            for discovered in discovered_nodes
        ) and not _relation_matches_anchors(r, hop0_anchors):
            hop2_relations.append(r)
    hop2_relations = _deduplicate_relations(
        hop2_relations, detect_lang(question)
    )

    # Version histories are included only for Hop 0 articles and articles
    # explicitly touched by a selected relation, including repeals and additions.
    version_anchors = set(hop0_anchors)
    for relation in hop1_relations:
        source_node = _relation_source_node(relation)
        if source_node and any(
            _nodes_match(source_node, anchor) for anchor in question_anchors
        ):
            target_node = _relation_target_node(relation)
            if target_node:
                version_anchors.add(target_node)
        elif question_law_pair or law_only_question_anchor:
            target_node = _relation_target_node(relation)
            if target_node:
                version_anchors.add(target_node)
    for relation in hop2_relations:
        target_node = _relation_target_node(relation)
        if target_node:
            version_anchors.update(
                node
                for node in discovered_nodes
                if _nodes_match(target_node, node)
            )
    matched_versions = []
    for v in versions:
        article = v.get("article", "")
        law = str(v.get("law", "")).strip()
        if article and law and any(
            law == anchor_law
            and _article_reference_matches(article, anchor_article)
            for anchor_law, anchor_article in version_anchors
        ):
            matched_versions.append(v)
    relevant_versions = matched_versions[:MAX_GRAPH_VERSIONS]
    if len(hop1_relations) >= MAX_GRAPH_RELATIONS:
        hop1_relations = hop1_relations[:MAX_GRAPH_RELATIONS]
        hop2_relations = []
    else:
        hop2_relations = hop2_relations[
            : MAX_GRAPH_RELATIONS - len(hop1_relations)
        ]

    # --- Format ---
    lang = detect_lang(question)
    summary_key = "summary_ar" if lang == "ar" else "summary_fr"
    lines = []

    divergence_warning = _divergence_warning(hop0_anchors)
    if divergence_warning:
        lines.append(divergence_warning)
        lines.append("")

    if relevant_versions:
        lines.append("=== Historique des versions (article_versions.json) ===")
        for v in relevant_versions:
            status = v.get("current_status", "unknown")
            replaced = v.get("replaced_by", "")
            header = (
                f"Article {v.get('article', '?')} (loi {v.get('law', '?')}): "
                f"statut = {status}"
            )
            if replaced:
                header += f" — remplacé par {replaced}"
            lines.append(header)

            for ver in v.get("versions", []):
                action = ver.get("action", "")
                source = ver.get("source", "")
                src_art = ver.get("source_article", "")
                origin = f"{source} art. {src_art}" if src_art else source
                date = ver.get("date", "")
                summary = ver.get(summary_key, ver.get("summary_fr", ""))
                lines.append(
                    f"  v{ver.get('version', '?')} ({date}, {action}, "
                    f"source: {origin}): {summary[:250]}"
                )
            lines.append("")

    # What the model is shown for each relation (target articles narrowed to the
    # anchors), so the trace records exactly that, not the full relation.
    shown_target_articles: dict[int, str] = {}
    for hop_name, hop_relations in (
        ("Hop 1 — relations directement ancrées", hop1_relations),
        ("Hop 2 — relations via les articles découverts", hop2_relations),
    ):
        if not hop_relations:
            continue
        lines.append(f"=== {hop_name} (relations.json) ===")
        for r in hop_relations:
            source_law = r.get("source_law") or "?"
            source_article = r.get("source_article") or "?"
            relation_type = r.get("relation") or "?"
            target_law = r.get("target_law") or "?"
            target_articles = r.get("target_articles") or "?"
            matched_target_articles = sorted({
                article
                for law, article in hop0_anchors
                if law == target_law
                and _article_reference_matches(
                    article, r.get("target_articles", "")
                )
            })
            target_article_label = (
                ", ".join(matched_target_articles)
                if matched_target_articles
                else target_articles
            )
            shown_target_articles[id(r)] = target_article_label
            lines.append(
                f"Loi {source_law} art. {source_article} "
                f"--{relation_type}--> loi {target_law} art. "
                f"{target_article_label}"
            )
            evidence = str(r.get("evidence", "")).strip()
            if evidence:
                lines.append(f"  Preuve : {evidence[:240]}")

    text = (
        "\n".join(lines)
        if lines
        else "(aucun contexte de graphe trouvé pour cette question)"
    )

    anchor_trace = [
        {"law": law, "article": article}
        for law, article in sorted(hop0_anchors)
    ]
    relation_trace = []
    for hop, selected_relations in (
        (1, hop1_relations),
        (2, hop2_relations),
    ):
        for relation in selected_relations:
            relation_trace.append({
                "source_law": relation.get("source_law") or "?",
                "source_article": relation.get("source_article") or "?",
                "relation": relation.get("relation") or "?",
                "target_law": relation.get("target_law") or "?",
                "target_articles": shown_target_articles.get(
                    id(relation), relation.get("target_articles") or "?"
                ),
                "target_articles_full": relation.get("target_articles") or "?",
                "evidence": str(relation.get("evidence", "")).strip(),
                "hop": hop,
            })

    versions_used = [dict(version) for version in relevant_versions]
    for divergence in load_divergences():
        law = str(divergence.get("law", "")).strip()
        article = _normalize_article_number(
            divergence.get("article", "")
        )
        if any(
            anchor_law == law
            and _article_reference_matches(anchor_article, article)
            for anchor_law, anchor_article in hop0_anchors
        ) and divergence_warning:
            divergence_trace = dict(divergence)
            divergence_trace["divergence_ar_fr"] = "true"
            versions_used.append(divergence_trace)

    return {
        "text": text,
        "anchors": anchor_trace,
        "relations_used": relation_trace,
        "versions_used": versions_used,
    }


def build_graph_context(
    question: str,
    top_chunks: list[dict],
    relations: list[dict],
    versions: list[dict],
) -> str:
    """Compatibility wrapper returning the formatted graph context text."""
    return build_graph_context_with_trace(
        question,
        top_chunks,
        relations,
        versions,
    )["text"]


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

SCOPE_INSTRUCTIONS = """\
Le périmètre pris en charge est le droit algérien, principalement le droit \
du travail algérien couvert par le corpus fourni.
Si la question concerne le droit d'un autre pays ou un domaine juridique \
hors du corpus pris en charge, réponds exactement __HORS_CONTEXTE__ et \
n'ajoute aucun autre texte.
N'invente aucune règle et n'utilise pas de connaissances juridiques externes \
pour combler les lacunes des sources.
Si la question porte sur le droit du travail algérien mais que les sources \
fournies ne suffisent pas, indique clairement que les sources disponibles ne \
contiennent pas assez d'informations pour répondre, dans la langue de la question.
"""

CONSIGNE_RAG = f"""\
Tu es un assistant juridique spécialisé en droit du travail algérien.
{SCOPE_INSTRUCTIONS}
Réponds à la question en utilisant UNIQUEMENT les passages fournis.
Cite le numéro de la loi et l'article pour chaque affirmation.
Réponds dans la langue de la question."""

CONSIGNE_GRAPHRAG = f"""\
Tu es un assistant juridique spécialisé en droit du travail algérien.
{SCOPE_INSTRUCTIONS}
Réponds à la question en utilisant les passages fournis ET le contexte \
du graphe de connaissances.
Le graphe de connaissances fournit :
- Quels articles ont été modifiés, complétés ou abrogés
- Le statut actuel des articles (en vigueur, abrogé, modifié)
- Les relations entre lois (quelle loi modifie/abroge/complète quelle autre)
IMPORTANT : si le graphe indique qu'un article a été abrogé ou remplacé, \
utilise la version en vigueur et signale l'abrogation.
Cite le numéro de la loi et l'article pour chaque affirmation.
Réponds dans la langue de la question."""


def format_chunks_for_prompt(chunks: list[dict]) -> str:
    parts = []
    for i, c in enumerate(chunks, 1):
        law = extract_law_number(
            c.get("source_file", c.get("source", ""))
        ) or "?"
        art = c.get("article", "?")
        lang = c.get("lang", "?")
        content = c["content"][:800]
        parts.append(
            f"[Passage {i}] loi {law}, article {art} ({lang})\n{content}"
        )
    return "\n\n".join(parts)


def build_rag_messages(question: str, chunks: list[dict]) -> list[dict]:
    passages = format_chunks_for_prompt(chunks)
    return [
        {"role": "system", "content": CONSIGNE_RAG},
        {"role": "user", "content": f"Passages :\n{passages}\n\nQuestion : {question}"},
    ]


def build_graphrag_messages(
    question: str, chunks: list[dict], graph_context: str
) -> list[dict]:
    passages = format_chunks_for_prompt(chunks)
    return [
        {"role": "system", "content": CONSIGNE_GRAPHRAG},
        {
            "role": "user",
            "content": (
                f"Passages :\n{passages}\n\n"
                f"Contexte du graphe de connaissances :\n{graph_context}\n\n"
                f"Question : {question}"
            ),
        },
    ]


def build_rules_graphrag_messages(
    question: str, top_chunks: list[dict], graph_context: str
) -> tuple[list[dict], list[str]]:
    messages = build_graphrag_messages(
        question, top_chunks, graph_context
    )
    rules = engine.apply_rules(
        question,
        articles=top_chunks,
    )
    messages[0]["content"] += (
        "\n\nConsignes supplémentaires :\n"
        "Utilise également le contexte enrichi fourni "
        "par le moteur juridique engine.py.\n"
        "Respecte les versions et relations juridiques "
        "indiquées par ce moteur.\n"
        "Si le moteur a effectué un calcul, utilise ce résultat "
        "tel quel et explique-le ; ne refais pas le calcul.\n"
        "Ne réponds jamais à partir d'un article marqué "
        "ABROGÉ ; appuie-toi sur le texte de la loi "
        "abrogeante indiquée par le moteur.\n"
        "Ne présente pas une information absente des "
        "sources comme un fait certain.\n"
        "Si les passages ne permettent pas de répondre, "
        "signale clairement cette limite."
    )
    messages[1]["content"] += (
        "\n\nContexte juridique enrichi "
        "(Rules Engine) :\n"
        + rules["enriched_context"]
    )
    return messages, rules["rules_applied"]


# ---------------------------------------------------------------------------
# LLM call
# ---------------------------------------------------------------------------

class GroqRequestError(RuntimeError):
    """Sanitized Groq failure that never includes request credentials."""

    def __init__(
        self,
        message: str,
        exception_type: str = "GroqRequestError",
        status_code: int | None = None,
    ) -> None:
        self.exception_type = exception_type
        self.status_code = status_code
        super().__init__(message)

    def as_dict(self) -> dict[str, str | int | None]:
        return {
            "exception_type": self.exception_type,
            "status_code": self.status_code,
            "message": str(self),
        }


def _safe_error_message(error: Exception, api_key: str) -> str:
    message = str(error)
    if api_key:
        message = message.replace(api_key, "[REDACTED]")
    message = re.sub(
        r"""(?i)(["']?(?:authorization|x-api-key|api-key)["']?\s*[:=]\s*["']?)(?:bearer\s+)?[^"'\s,;}]+["']?""",
        r"\1[REDACTED]",
        message,
    )
    message = re.sub(r"\bgsk_[A-Za-z0-9_-]+\b", "[REDACTED]", message)
    return message[:500] or "No additional error details."


def _api_error(error: Exception, api_key: str) -> GroqRequestError:
    status_code = getattr(error, "status_code", None)
    if not isinstance(status_code, int):
        status_code = None
    message = _safe_error_message(error, api_key)
    detail = f"{type(error).__name__}"
    if status_code is not None:
        detail += f" (HTTP {status_code})"
    return GroqRequestError(
        f"Groq API request failed: {detail}: {message}",
        exception_type=type(error).__name__,
        status_code=status_code,
    )


def _is_retryable_api_error(error: Exception) -> bool:
    retryable_names = {
        "APIConnectionError",
        "APITimeoutError",
        "ConnectError",
        "ConnectTimeout",
        "NetworkError",
        "PoolTimeout",
        "ReadTimeout",
        "TimeoutException",
        "WriteTimeout",
    }
    current: BaseException | None = error
    while current is not None:
        status_code = getattr(current, "status_code", None)
        if isinstance(status_code, int):
            return status_code in {408, 429, 500, 502, 503, 504}
        if isinstance(current, (ConnectionError, TimeoutError, OSError)):
            return True
        if type(current).__name__ in retryable_names:
            return True
        current = current.__cause__ or current.__context__
    return False


def _retry_after_seconds(error: Exception) -> float | None:
    current: BaseException | None = error
    while current is not None:
        response = getattr(current, "response", None)
        headers = getattr(response, "headers", None)
        if headers is None:
            headers = getattr(current, "headers", None)
        if headers is not None:
            retry_after = next(
                (
                    value
                    for key, value in headers.items()
                    if str(key).lower() == "retry-after"
                ),
                None,
            )
            if retry_after is not None:
                try:
                    delay = float(retry_after)
                    if math.isfinite(delay):
                        return max(0.0, delay)
                except (TypeError, ValueError):
                    try:
                        retry_date = parsedate_to_datetime(str(retry_after))
                        if retry_date.tzinfo is None:
                            retry_date = retry_date.replace(tzinfo=timezone.utc)
                        return max(
                            0.0,
                            (retry_date - datetime.now(timezone.utc)).total_seconds(),
                        )
                    except (TypeError, ValueError, OverflowError):
                        pass
        current = current.__cause__ or current.__context__
    return None


def call_llm(messages: list[dict], model: str = DEFAULT_MODEL) -> tuple[str, str]:
    global API_CALL_COUNT

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise GroqRequestError("GROQ_API_KEY is not set.")

    try:
        from groq import Groq
    except ImportError:
        raise GroqRequestError("The Groq SDK is not installed.") from None

    try:
        client = Groq(
            api_key=api_key,
            timeout=HTTP_TIMEOUT_SECONDS,
            max_retries=0,
        )
    except Exception as error:
        raise _api_error(error, api_key) from None

    for attempt in range(1, MAX_API_ATTEMPTS + 1):
        try:
            API_CALL_COUNT += 1
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.1,
                max_tokens=MAX_COMPLETION_TOKENS,
            )
        except Exception as error:
            if not _is_retryable_api_error(error):
                raise _api_error(error, api_key) from None
            if attempt == MAX_API_ATTEMPTS:
                final_error = _api_error(error, api_key)
                raise GroqRequestError(
                    f"{final_error} after {MAX_API_ATTEMPTS} attempts.",
                    exception_type=final_error.exception_type,
                    status_code=final_error.status_code,
                ) from None
            retry_after = _retry_after_seconds(error)
            delay = (
                retry_after
                if retry_after is not None
                else BASE_RETRY_DELAY_SECONDS * (2 ** (attempt - 1))
            )
            time.sleep(delay)
            continue

        try:
            choice = response.choices[0]
            content = choice.message.content
            finish_reason = choice.finish_reason
            if not isinstance(content, str) or not isinstance(finish_reason, str):
                raise TypeError("response content or finish_reason has an invalid type")
            return content.strip(), finish_reason
        except (AttributeError, IndexError, TypeError, KeyError) as error:
            raise GroqRequestError(
                f"Groq API returned a malformed response: {type(error).__name__}.",
                exception_type="MalformedResponse",
            ) from None

    raise GroqRequestError("Groq API request failed.")


def initialize_live_output(path: Path) -> None:
    """Create the live result file exclusively so existing results are safe."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output_file:
        json.dump([], output_file, ensure_ascii=False)


def save_progress(path: Path, results: list[dict]) -> None:
    """Atomically persist completed question results."""
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as output_file:
            temporary_path = output_file.name
            json.dump(results, output_file, ensure_ascii=False, indent=2)
            output_file.flush()
            os.fsync(output_file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


def _has_answer(answer: object) -> bool:
    return isinstance(answer, str) and bool(answer.strip())


def _completion_status(answer: object, finish_reason: object) -> str:
    if not _has_answer(answer):
        return "error"
    if finish_reason == "length":
        return "truncated"
    if finish_reason == "stop":
        return "completed"
    return "error"


# ---------------------------------------------------------------------------
# Main comparison
# ---------------------------------------------------------------------------

def run_comparison(
    selected: list[int],
    dry_run: bool,
    progress_path: Path | None = None,
    model: str = DEFAULT_MODEL,
) -> list[dict]:
    global API_CALL_COUNT

    print("Loading data...")
    questions = load_questions()
    chunk_map = load_chunks()
    search_results = load_search_results()
    relations = load_relations()
    versions = load_versions()
    validate_alignment(questions, search_results)
    if any(qi < 0 or qi >= len(questions) for qi in selected):
        raise ValueError(
            "Indice de question invalide. Les indices valides vont de 0 à 29."
        )
    if progress_path is not None:
        initialize_live_output(progress_path)
    API_CALL_COUNT = 0
    print(
        f"  {len(chunk_map)} chunks, {len(relations)} relations, "
        f"{len(versions)} article histories"
    )

    results = []

    for qi in selected:
        q = questions[qi]
        detail = search_results["details"][qi]
        qnum = qi + 1
        question = q["question"]
        lang = q.get("lang", detect_lang(question))
        expected_law = q.get("expected_law", "")
        expected_article = q.get("expected_article", "")

        print(f"\n{'='*70}")
        print(f"Q{qnum} [{lang}]: {question}")
        print(f"  Expected: {expected_law}, {expected_article}")

        # Get top-k chunks from the pre-computed results of RETRIEVAL
        retrieved_top = detail.get(f"{RETRIEVAL}_top_k", [])
        top_chunks = []
        for entry in retrieved_top:
            cid = entry["chunk_id"]
            if cid in chunk_map:
                top_chunks.append(chunk_map[cid])
            else:
                top_chunks.append({
                    "chunk_id": cid,
                    "source_file": entry.get("source", ""),
                    "source": entry.get("source", ""),
                    "article": entry.get("article", ""),
                    "content": f"(chunk {cid} not found in chunks.json)",
                    "lang": lang,
                })

        print(f"  Retrieved {len(top_chunks)} chunks ({RETRIEVAL}, from comparison_results.json):")
        for i, entry in enumerate(retrieved_top):
            print(
                f"    [{i+1}] {entry['chunk_id']}, art. {entry['article']} "
                f"(score={entry.get('score', entry.get('rrf_score', 0)):.4f})"
            )

        # Explicit gold labels prevent irrelevant retrieval context from being
        # presented for the benchmark's known out-of-scope questions.
        out_of_scope = expected_law == OUT_OF_SCOPE_SENTINEL
        if out_of_scope:
            graph_context = (
                "(question annotée hors périmètre; "
                "contexte juridique ignoré)"
            )
            graph_relations_used = []
            print("  Scope: hors périmètre (question explicitement annotée)")
        else:
            graph_trace = build_graph_context_with_trace(
                question,
                top_chunks,
                relations,
                versions,
            )
            graph_context = graph_trace["text"]
            graph_relations_used = graph_trace["relations_used"]
        ctx_lines = graph_context.split("\n")
        print(f"\n  Graph context ({len(graph_context)} chars):")
        for line in ctx_lines[:20]:
            print(f"    {line}")
        if len(ctx_lines) > 20:
            print(f"    ... ({len(ctx_lines) - 20} more lines)")

        # Build prompts
        rag_msgs = build_rag_messages(question, top_chunks)
        graphrag_msgs = build_graphrag_messages(
            question, top_chunks, graph_context
        )
        rules_graphrag_msgs, rules_applied = (
            build_rules_graphrag_messages(
                question, top_chunks, graph_context
            )
        )

        question_api_calls_before = API_CALL_COUNT
        error_message = None
        if dry_run:
            print("\n  [DRY RUN] Skipping API calls")
            rag_answer = None
            graphrag_answer = None
            rules_graphrag_answer = None
            rag_finish_reason = None
            graphrag_finish_reason = None
            rules_graphrag_finish_reason = None
            rag_status = "dry_run"
            graphrag_status = "dry_run"
            rules_graphrag_status = "dry_run"
            status = "dry_run"
            rag_error = None
            graphrag_error = None
            rules_graphrag_error = None
        elif out_of_scope:
            print(
                "\n  Question hors périmètre : marqueur exact enregistré "
                "sans appel API."
            )
            rag_answer = OUT_OF_SCOPE_SENTINEL
            graphrag_answer = OUT_OF_SCOPE_SENTINEL
            rules_graphrag_answer = OUT_OF_SCOPE_SENTINEL
            rag_finish_reason = None
            graphrag_finish_reason = None
            rules_graphrag_finish_reason = None
            rag_status = "out_of_scope"
            graphrag_status = "out_of_scope"
            rules_graphrag_status = "out_of_scope"
            status = "out_of_scope"
            rag_error = None
            graphrag_error = None
            rules_graphrag_error = None
        else:
            rag_answer = None
            graphrag_answer = None
            rules_graphrag_answer = None
            rag_finish_reason = None
            graphrag_finish_reason = None
            rules_graphrag_finish_reason = None
            rag_status = "error"
            graphrag_status = "error"
            rules_graphrag_status = "error"
            rag_error = None
            graphrag_error = None
            rules_graphrag_error = None
            errors: list[str] = []
            for pipeline_name, messages in (
                ("RAG-only", rag_msgs),
                ("GraphRAG", graphrag_msgs),
                ("Rules + GraphRAG", rules_graphrag_msgs),
            ):
                print(f"\n  Calling LLM ({pipeline_name})...")
                try:
                    answer, finish_reason = call_llm(messages, model)
                except GroqRequestError as error:
                    if pipeline_name == "RAG-only":
                        rag_error = error.as_dict()
                    elif pipeline_name == "GraphRAG":
                        graphrag_error = error.as_dict()
                    else:
                        rules_graphrag_error = error.as_dict()
                    errors.append(f"{pipeline_name}: {error}")
                    print(f"  {pipeline_name} failed: {error}")
                    continue

                if pipeline_name == "RAG-only":
                    rag_answer = answer
                    rag_finish_reason = finish_reason
                    rag_status = _completion_status(answer, finish_reason)
                    if rag_status == "error":
                        message = (
                            "Groq returned an empty answer."
                            if not _has_answer(answer)
                            else f"Unexpected finish_reason: {finish_reason}."
                        )
                        rag_error = {
                            "exception_type": "InvalidCompletion",
                            "status_code": None,
                            "message": message,
                        }
                        errors.append(f"RAG-only: {message}")
                elif pipeline_name == "GraphRAG":
                    graphrag_answer = answer
                    graphrag_finish_reason = finish_reason
                    graphrag_status = _completion_status(answer, finish_reason)
                    if graphrag_status == "error":
                        message = (
                            "Groq returned an empty answer."
                            if not _has_answer(answer)
                            else f"Unexpected finish_reason: {finish_reason}."
                        )
                        graphrag_error = {
                            "exception_type": "InvalidCompletion",
                            "status_code": None,
                            "message": message,
                        }
                        errors.append(f"GraphRAG: {message}")
                else:
                    rules_graphrag_answer = answer
                    rules_graphrag_finish_reason = finish_reason
                    rules_graphrag_status = _completion_status(
                        answer, finish_reason
                    )
                    if rules_graphrag_status == "error":
                        message = (
                            "Groq returned an empty answer."
                            if not _has_answer(answer)
                            else f"Unexpected finish_reason: {finish_reason}."
                        )
                        rules_graphrag_error = {
                            "exception_type": "InvalidCompletion",
                            "status_code": None,
                            "message": message,
                        }
                        errors.append(
                            f"Rules + GraphRAG: {message}"
                        )
                print(f"  {pipeline_name} answer:\n    {answer[:300]}")

            pipeline_statuses = (
                rag_status,
                graphrag_status,
                rules_graphrag_status,
            )
            if "error" in pipeline_statuses:
                status = "error"
            elif "truncated" in pipeline_statuses:
                status = "truncated"
            else:
                status = "completed"
            if errors:
                error_message = "; ".join(errors)
            else:
                error_message = None

        results.append({
            "question_index": qi,
            "question_number": qnum,
            "question": question,
            "status": status,
            "rag_status": rag_status,
            "graphrag_status": graphrag_status,
            "rules_graphrag_status": rules_graphrag_status,
            "model": model,
            "rag_finish_reason": rag_finish_reason,
            "graphrag_finish_reason": graphrag_finish_reason,
            "rag_error": rag_error,
            "graphrag_error": graphrag_error,
            "rules_graphrag_error": rules_graphrag_error,
            "error": error_message,
            "api_calls": API_CALL_COUNT - question_api_calls_before,
            "lang": lang,
            "expected_law": expected_law,
            "expected_article": expected_article,
            "retrieved_articles": [
                {
                    "chunk_id": entry["chunk_id"],
                    "article": entry.get("article", ""),
                }
                for entry in retrieved_top
            ],
            "retrieval": RETRIEVAL,
            "retrieval_hit": detail.get(f"{RETRIEVAL}_hit", None),
            "retrieval_rank": detail.get(f"{RETRIEVAL}_rank", None),
            "retrieved_chunks": [
                {
                    "chunk_id": e["chunk_id"],
                    "source": e.get("source", ""),
                    "article": e.get("article", ""),
                    "score": e.get("score", e.get("rrf_score", 0)),
                }
                for e in retrieved_top
            ],
            "graph_context": graph_context,
            "graph_relations_used": graph_relations_used,
            "rag_prompt_prepared": True,
            "graphrag_prompt_prepared": True,
            "rules_graphrag_prompt_prepared": True,
            "rag_answer": rag_answer,
            "graphrag_answer": graphrag_answer,
            "rules_graphrag": {
                "answer": rules_graphrag_answer,
                "finish_reason": rules_graphrag_finish_reason,
                "rules_applied": rules_applied,
            },
        })
        if progress_path is not None:
            save_progress(progress_path, results)

    return results


def print_summary(results: list[dict]) -> None:
    print(f"\n{'='*70}")
    print("RÉSUMÉ : RAG vs GraphRAG")
    print(f"{'='*70}\n")

    for r in results:
        qnum = f"Q{r['question_number']}"
        # results written before week 5 used the hybrid and its field names
        hit_value = r.get("retrieval_hit", r.get("hybrid_hit"))
        rank_value = r.get("retrieval_rank", r.get("hybrid_rank"))
        hit = "✓" if hit_value else "✗"
        expected = f"{r['expected_law']}, {r['expected_article']}"

        print(f"{qnum} [{r['lang']}] — Recherche {r.get('retrieval', 'hybrid')} (loi) : {hit} (rang {rank_value})")
        print(
            f"  Status: {r.get('status', 'unknown')} "
            f"(RAG: {r.get('rag_status', 'unknown')}; "
            f"GraphRAG: {r.get('graphrag_status', 'unknown')})"
        )
        print(f"  Expected: {expected}")
        rag_answer = r["rag_answer"]
        graphrag_answer = r["graphrag_answer"]
        rag_missing = (
            "(aucune réponse; status error)"
            if r.get("rag_status") == "error"
            else "(prompts préparés, mode dry-run)"
        )
        graphrag_missing = (
            "(aucune réponse; status error)"
            if r.get("graphrag_status") == "error"
            else "(prompts préparés, mode dry-run)"
        )
        print(
            f"  RAG:      "
            f"{rag_answer[:150] if _has_answer(rag_answer) else rag_missing}"
        )
        print(
            f"  GraphRAG: "
            f"{graphrag_answer[:150] if _has_answer(graphrag_answer) else graphrag_missing}"
        )
        if r.get("error"):
            print(f"  Error: {r['error']}")
        print()


def print_run_summary(
    results: list[dict],
    output_path: Path,
    model: str = DEFAULT_MODEL,
) -> None:
    evaluated_results = [
        result for result in results if result.get("status") != "out_of_scope"
    ]
    out_of_scope = sum(
        result.get("status") == "out_of_scope" for result in results
    )
    both_succeeded = sum(
        result.get("rag_status") == "completed"
        and result.get("graphrag_status") == "completed"
        for result in evaluated_results
    )
    rag_only_succeeded = sum(
        result.get("rag_status") == "completed"
        and result.get("graphrag_status") != "completed"
        for result in evaluated_results
    )
    graphrag_only_succeeded = sum(
        result.get("rag_status") != "completed"
        and result.get("graphrag_status") == "completed"
        for result in evaluated_results
    )
    both_failed = sum(
        result.get("rag_status") != "completed"
        and result.get("graphrag_status") != "completed"
        for result in evaluated_results
    )
    print("\nRésumé final GraphRAG Live")
    print(f"  RAG et GraphRAG réussis : {both_succeeded}")
    print(f"  RAG réussi / GraphRAG échoué : {rag_only_succeeded}")
    print(f"  GraphRAG réussi / RAG échoué : {graphrag_only_succeeded}")
    print(f"  RAG et GraphRAG échoués : {both_failed}")
    print(f"  Refus hors périmètre explicites : {out_of_scope}")
    for pipeline, answer_key, status_key in (
        ("RAG", "rag_answer", "rag_status"),
        ("GraphRAG", "graphrag_answer", "graphrag_status"),
    ):
        completed = sum(
            result.get(status_key) == "completed" for result in results
        )
        truncated = sum(
            result.get(status_key) == "truncated" for result in results
        )
        out_of_scope_answers = sum(
            result.get(status_key) == "out_of_scope" for result in results
        )
        empty = sum(
            not _has_answer(result.get(answer_key)) for result in results
        )
        print(
            f"  {pipeline} : completed={completed}, "
            f"truncated={truncated}, empty={empty}, "
            f"out_of_scope={out_of_scope_answers}"
        )
    print(f"  Modèle : {model}")
    print(f"  Nombre d'appels API : {API_CALL_COUNT}")
    print(f"  Fichier JSON : {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="GraphRAG comparison")
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=(
            f"Model for the run (default: {DEFAULT_MODEL}); alternate models "
            "require --allow-diagnostic-model and are for controlled diagnostics only"
        ),
    )
    parser.add_argument(
        "--allow-diagnostic-model",
        action="store_true",
        help="Permit --model to select a non-default model for diagnostics.",
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Show prompts and graph context, skip API calls")
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_PATH,
        help=f"Live results output path (default: {OUTPUT_PATH})",
    )
    parser.add_argument(
        "--questions", type=int, nargs="*", default=None,
        help="0-indexed question positions (default: all 30 questions, 0 to 29)"
    )
    args = parser.parse_args()

    selected = args.questions if args.questions is not None else SELECTED
    output_path = args.output.expanduser().resolve()
    if args.model != DEFAULT_MODEL and not args.allow_diagnostic_model:
        parser.error(
            "a non-default model requires --allow-diagnostic-model; "
            "the project evaluation model remains the default"
        )
    if len(selected) == 0:
        print("Error: at least one question index must be selected.")
        sys.exit(1)

    if not args.dry_run:
        if output_path.exists():
            print(
                f"Error: output already exists; refusing to overwrite "
                f"{output_path}."
            )
            sys.exit(1)
        if not _selected_questions_are_out_of_scope(selected):
            try:
                from dotenv import load_dotenv
                load_dotenv(ROOT / ".env")
            except ImportError:
                pass
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                print(
                    "Error: GROQ_API_KEY is not set. Add it to the project-root "
                    ".env file or export it as an environment variable."
                )
                sys.exit(1)

    try:
        results = run_comparison(
            selected,
            args.dry_run,
            progress_path=None if args.dry_run else output_path,
            model=args.model,
        )
    except FileExistsError:
        print(
            f"Error: output already exists; refusing to overwrite "
            f"{output_path}."
        )
        sys.exit(1)
    except GroqRequestError as error:
        print(f"Error: {error}")
        sys.exit(1)

    print_summary(results)

    if args.dry_run:
        print("Dry-run terminé : aucun appel API effectué et aucun fichier live écrasé.")
    else:
        print_run_summary(results, output_path, args.model)


if __name__ == "__main__":
    main()
