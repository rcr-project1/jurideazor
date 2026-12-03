
"""
Legal Rules Engine for JuriDeazor.

Main flow:
    Question + retrieved chunks
        -> Load legal data
        -> Extract articles
        -> Apply rules R1-R10
        -> Build enriched context
        -> Return context for the LLM prompt

Important:
- The latest recorded version is not automatically legally applicable.
- A publication date is not automatically an effective date.
- Relations are evidence, not proof of cross-article dependency.
- Structural article numbering alone does not prove legal dependency.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path


# ============================================================
# 1. PATHS
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "processed"

VERSIONS_PATH = DATA_DIR / "article_versions.json"
RELATIONS_PATH = DATA_DIR / "relations.json"
RULES_PATH = Path(__file__).parent / "rules.json"


# ============================================================
# 2. DATA LOADING
# ============================================================

def load_json(path):
    """Read a JSON file without modifying it."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_data():
    """Load legal versions, relations and rules configuration."""

    article_versions = load_json(VERSIONS_PATH)
    relations = load_json(RELATIONS_PATH)

    rules = (
        load_json(RULES_PATH)
        if RULES_PATH.exists()
        else {}
    )

    if not isinstance(article_versions, list):
        raise ValueError(
            "article_versions.json must contain a list."
        )

    if not isinstance(relations, list):
        raise ValueError(
            "relations.json must contain a list."
        )

    return {
        "article_versions": article_versions,
        "relations": relations,
        "rules": rules,
    }


# ============================================================
# 3. NORMALIZATION
# ============================================================

def as_list(value):
    if value is None:
        return []

    return value if isinstance(value, list) else [value]


def normalize_law(value):
    """Normalize law identifiers such as 90-11 or loi-90-11."""

    if value is None:
        return ""

    value = str(value).strip().lower()
    value = value.replace(" ", "")

    value = re.sub(r"^(loi|law|قانون)-?", "", value)

    return value


def normalize_article(value):
    if value is None:
        return ""

    value = str(value).strip().lower()
    value = re.sub(r"\s+", "", value)

    return value


# ============================================================
# 4. DATE HELPERS
# ============================================================

def parse_date(value):
    if not value:
        return None

    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def version_date(version):
    """
    Prefer explicit effective_date.
    Otherwise classify date as publication/recorded date.
    """

    effective = parse_date(
        version.get("effective_date")
    )

    if effective:
        return effective, "effective_date"

    recorded = parse_date(
        version.get("date")
    )

    if recorded:
        return recorded, "publication_or_recorded_date"

    return None, "unknown"


def sort_versions(versions):

    def sort_key(version):
        parsed, _ = version_date(version)

        return (
            parsed is None,
            parsed or date.max
        )

    return sorted(versions, key=sort_key)


def extract_year(question):
    match = re.search(
        r"\b(19|20)\d{2}\b",
        question or ""
    )

    return int(match.group(0)) if match else None


# ============================================================
# 5. ARTICLE DATA LOOKUP
# ============================================================

def get_article_data(article, article_versions):
    """Find an article by number and, when available, its law."""

    if isinstance(article, dict):

        number = normalize_article(
            article.get("article")
            or article.get("article_number")
            or article.get("number")
        )

        law = normalize_law(
            article.get("law")
            or article.get("law_id")
        )

    else:
        number = normalize_article(article)
        law = ""

    matches = []

    for item in article_versions:

        if not isinstance(item, dict):
            continue

        item_number = normalize_article(
            item.get("article")
        )

        item_law = normalize_law(
            item.get("law")
        )

        if item_number != number:
            continue

        if law and item_law != law:
            continue

        matches.append(item)

    if not matches:
        return None

    # If no law was supplied, avoid silently selecting
    # an ambiguous article from another law.
    if not law and len(matches) > 1:
        return None

    return matches[0]


def get_versions(article_data):

    if not article_data:
        return []

    versions = as_list(
        article_data.get("versions")
    )

    versions = [
        version
        for version in versions
        if isinstance(version, dict)
    ]

    return sort_versions(versions)


def get_article_status(article_data):

    if not article_data:
        return None

    return str(
        article_data.get("current_status") or ""
    ).strip().lower()


# ============================================================
# 6. ARTICLE EXTRACTION FROM RAG CHUNKS
# ============================================================

def article_number_from_chunk(chunk):
    """Extract article number from a RAG chunk."""

    if not isinstance(chunk, dict):
        return None

    metadata = chunk.get("metadata", {})

    if not isinstance(metadata, dict):
        metadata = {}

    for source in (chunk, metadata):

        for key in (
            "article",
            "article_number",
            "article_id",
            "number",
        ):

            value = source.get(key)

            if value:
                return normalize_article(value)

    text = str(
        chunk.get("text")
        or chunk.get("content")
        or chunk.get("page_content")
        or ""
    )

    patterns = [
        r"\barticle\s+(\d+\s*(?:bis|ter)?)\b",
        r"\bart\.\s*(\d+\s*(?:bis|ter)?)\b",
        r"المادة\s+(\d+(?:\s*مكرر|\s*مكررًا)?)",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:
            return normalize_article(
                match.group(1)
            )

    return None


def extract_articles(items):
    """
    Extract article and law information.

    Accepts:
    - RAG chunks
    - article dictionaries
    - article numbers
    """

    results = []

    for item in as_list(items):

        if isinstance(item, dict):

            metadata = item.get("metadata", {})

            if not isinstance(metadata, dict):
                metadata = {}

            number = (
                item.get("article")
                or item.get("article_number")
                or item.get("number")
                or metadata.get("article")
                or metadata.get("article_number")
                or article_number_from_chunk(item)
            )

            law = (
                item.get("law")
                or item.get("law_id")
                or metadata.get("law")
                or metadata.get("law_id")
            )

            if number:

                results.append({
                    "article": normalize_article(number),
                    "law": law,
                    "original": item,
                })

        elif item is not None:

            results.append({
                "article": normalize_article(item),
                "law": None,
                "original": item,
            })

    # Remove duplicate articles.
    unique = []
    seen = set()

    for item in results:

        key = (
            item["article"],
            normalize_law(item["law"])
        )

        if key not in seen:
            seen.add(key)
            unique.append(item)

    return unique


# ============================================================
# 7. RELATIONS
# ============================================================

def parse_target_articles(value):
    """
    Parse target_articles.

    Examples:
        73
        73;74
        73,74
        73-1
        73 à 75

    Structural article numbers are preserved.
    """

    if value is None:
        return []

    if isinstance(value, list):

        result = []

        for item in value:
            result.extend(
                parse_target_articles(item)
            )

        return list(dict.fromkeys(result))

    text = str(value).strip()

    if not text:
        return []

    text = re.sub(
        r"^\s*[\w.-]+\s*:\s*",
        "",
        text
    )

    parts = re.split(r"[;,]", text)

    results = []

    for part in parts:

        part = part.strip()

        if not part:
            continue

        # Preserve structural article numbers.
        if re.fullmatch(r"\d+-\d+", part):

            results.append(
                normalize_article(part)
            )

            continue

        # Expand explicitly written ranges only.
        range_match = re.fullmatch(
            r"(\d+)\s*(?:à|to)\s*(\d+)",
            part,
            re.IGNORECASE,
        )

        if range_match:

            start, end = map(
                int,
                range_match.groups()
            )

            if 0 <= end - start <= 100:

                results.extend(
                    str(number)
                    for number in range(start, end + 1)
                )

                continue

        results.append(
            normalize_article(part)
        )

    return list(dict.fromkeys(results))


def find_relations_for_article(article, relations):
    """
    Find legal events affecting the target article.

    Relation direction:
        source_law/source_article
            ->
        target_law/target_articles

    When the article law is known, relations without a matching
    target_law are excluded.
    """

    if isinstance(article, dict):

        number = normalize_article(
            article.get("article")
        )

        law = normalize_law(
            article.get("law")
        )

    else:

        number = normalize_article(article)
        law = ""

    matches = []

    for relation in relations:

        if not isinstance(relation, dict):
            continue

        target_law = normalize_law(
            relation.get("target_law")
        )

        # Do not mix articles belonging to different laws.
        if law and target_law != law:
            continue

        targets = parse_target_articles(
            relation.get("target_articles")
        )

        if number in targets:
            matches.append(relation)

    return matches


def find_incoming_relations_for_law(law, relations):
    """Return recorded relations targeting a given law."""

    normalized = normalize_law(law)

    return [
        relation
        for relation in relations
        if (
            isinstance(relation, dict)
            and normalize_law(
                relation.get("target_law")
            ) == normalized
        )
    ]


# ============================================================
# 8. STRUCTURAL ARTICLES
# ============================================================

def find_structural_children(
    article_number,
    article_versions,
):
    """
    Find structural children.

    Example:
        73 -> 73-1, 73-2, ..., 73-6

    Structural association does not prove legal dependency.
    """

    parent = normalize_article(article_number)

    children = []

    for item in article_versions:

        if not isinstance(item, dict):
            continue

        candidate = normalize_article(
            item.get("article")
        )

        if re.fullmatch(
            re.escape(parent) + r"-\d+",
            candidate
        ):
            children.append(item)

    return children


def find_structural_parent(
    article_number,
    article_versions,
):
    """Find the parent of a structural article."""

    number = normalize_article(article_number)

    if "-" not in number:
        return None

    parent_number = number.split("-", 1)[0]

    for item in article_versions:

        if not isinstance(item, dict):
            continue

        if (
            normalize_article(item.get("article"))
            == parent_number
        ):
            return item

    return None


# ============================================================
# 9. RESULT HELPERS
# ============================================================

def add_result(
    results,
    rule_id,
    message,
    details=None,
    status="applied",
):

    results.append({
        "rule": rule_id,
        "status": status,
        "message": message,
        "details": details or {},
    })


# ============================================================
# 10. RULES R1-R10
# ============================================================

def apply_r1(article_data, results):
    """
    R1: Record version history.

    Does not automatically declare the latest version
    legally applicable.
    """

    versions = get_versions(article_data)

    if not versions:
        return

    add_result(
        results,
        "R1",
        "Historique des versions enregistré. "
        "La dernière version enregistrée ne prouve pas, "
        "à elle seule, qu'elle est actuellement applicable.",
        {
            "number_of_versions": len(versions),
            "last_recorded_version": versions[-1],
            "legal_applicability_confirmed": False,
        },
    )


def apply_r2(article_data, results):
    """
    R2: Lex specialis.

    Not implemented because the available dataset
    does not provide enough verified conditions.
    """

    add_result(
        results,
        "R2",
        "Règle R2 non appliquée : les données disponibles "
        "ne permettent pas de vérifier ses conditions juridiques.",
        {
            "status": "not_implemented",
            "reason": "insufficient_verified_data",
        },
        status="not_implemented",
    )


def apply_r3(article_data, question, results):
    """R3: Check repeal status."""

    status = get_article_status(article_data)

    if status not in (
        "repealed",
        "abrogated",
        "abrogé",
        "abroge",
    ):
        return

    versions = get_versions(article_data)

    year = extract_year(question)

    repeal_records = [
        version
        for version in versions
        if str(
            version.get("action", "")
        ).strip().lower() in (
            "repealed",
            "repeal",
            "abrogated",
            "abrogation",
            "abrogé",
        )
    ]

    add_result(
        results,
        "R3",
        "Le dataset indique que cet article est abrogé. "
        "La date et la source de l'abrogation doivent être "
        "vérifiées avant de conclure sur sa situation "
        "à une date donnée.",
        {
            "current_status_in_dataset": status,
            "repeal_records": repeal_records,
            "requested_year": year,
            "historical_status_confirmed": False,
        },
    )


def apply_r4(
    article_data,
    article_versions,
    relations,
    results,
):
    """
    R4: Find structural children and relations
    affecting the exact article and law.
    """

    article_number = article_data.get("article")
    law = article_data.get("law")

    children = find_structural_children(
        article_number,
        article_versions,
    )

    # Keep only children belonging to the same law.
    if law:

        children = [
            child
            for child in children
            if normalize_law(child.get("law"))
            == normalize_law(law)
        ]

    # Use the complete article data to filter relations.
    affecting = find_relations_for_article(
        article_data,
        relations,
    )

    if not children and not affecting:
        return

    add_result(
        results,
        "R4",
        "Des articles structurellement liés et/ou des relations "
        "juridiques affectant cet article ont été trouvés. "
        "Leur portée doit être vérifiée dans les textes sources.",
        {
            "parent_article": article_number,
            "law": law,
            "structural_children": [
                {
                    "article": child.get("article"),
                    "law": child.get("law"),
                    "current_status": child.get("current_status"),
                    "article_data": child,
                }
                for child in children
            ],
            "affecting_relations": affecting,
            "dependency_proven": False,
        },
    )


def apply_r5(
    article_number,
    article_data,
    relations,
    results,
):
    """
    R5: Record legal relations affecting the article.

    The relation schema does not prove a dependency cascade.
    """

    related = find_relations_for_article(
        article_data or article_number,
        relations,
    )

    if not related:
        return

    add_result(
        results,
        "R5",
        "Des relations juridiques affectant cet article ont été trouvées. "
        "Elles ne suffisent pas à prouver une cascade d'abrogation "
        "ou une dépendance entre articles.",
        {
            "affecting_relations": related,
            "status": "dependency_not_proven",
        },
        status="evidence_only",
    )


def apply_r6(
    article_number,
    article_data,
    article_versions,
    results,
):
    """R6: Find the structural parent article."""

    parent = find_structural_parent(
        article_number,
        article_versions,
    )

    if not parent:
        return

    law = article_data.get("law")

    if law and normalize_law(parent.get("law")) != normalize_law(law):
        return

    add_result(
        results,
        "R6",
        "Une disposition structurellement liée a été trouvée. "
        "Il faut vérifier le texte de l'article principal "
        "avec celui de l'article associé.",
        {
            "child_article": article_number,
            "parent_article": parent.get("article"),
            "parent_status": parent.get("current_status"),
            "parent_data": parent,
            "dependency_proven": False,
        },
    )


def apply_r7(article_data, results):
    """R7: Return the recorded version history."""

    versions = get_versions(article_data)

    if not versions:
        return

    history = []

    for version in versions:

        parsed, date_type = version_date(version)

        history.append({
            "version": version.get("version"),
            "date": version.get("date"),
            "effective_date": version.get("effective_date"),
            "date_used_for_ordering": (
                parsed.isoformat() if parsed else None
            ),
            "date_type": date_type,
            "source": version.get("source"),
            "source_article": version.get("source_article"),
            "action": version.get("action"),
            "summary_fr": version.get("summary_fr"),
            "summary_ar": version.get("summary_ar"),
        })

    add_result(
        results,
        "R7",
        "Historique chronologique des versions enregistrées.",
        {
            "history": history,
            "warning": (
                "L'ordre chronologique des enregistrements "
                "ne suffit pas à établir seul la version "
                "juridiquement applicable."
            ),
        },
    )


def apply_r8(article_data, relations, results):
    """R8: Show incoming relations for the article's law."""

    if not article_data:
        return

    law = article_data.get("law")

    if not law:
        return

    incoming = find_incoming_relations_for_law(
        law,
        relations,
    )

    if not incoming:
        return

    add_result(
        results,
        "R8",
        "Relations juridiques entrantes trouvées pour cette loi. "
        "Elles représentent les relations enregistrées dans le dataset, "
        "pas nécessairement l'intégralité de la chaîne juridique.",
        {
            "target_law": law,
            "incoming_relations": incoming,
            "complete_chain_confirmed": False,
        },
        status="evidence_only",
    )


def apply_r9(article_data, question, results):
    """
    R9: Filter recorded versions by requested year.

    A year-only question does not provide an exact date.
    Publication dates are not automatically effective dates.
    """

    year = extract_year(question)

    if not year or not article_data:
        return

    selected = []
    unknown_dates = []

    for version in get_versions(article_data):

        parsed, date_type = version_date(version)

        if parsed is None:

            unknown_dates.append(version)
            continue

        if parsed.year <= year:

            selected.append({
                **version,
                "_date_used": parsed.isoformat(),
                "_date_type": date_type,
            })

    add_result(
        results,
        "R9",
        f"Versions enregistrées jusqu'à l'année {year}. "
        "Ce filtre est historique et approximatif : "
        "l'année demandée ne fournit pas une date exacte "
        "d'entrée en vigueur.",
        {
            "requested_year": year,
            "versions_up_to_year": selected,
            "versions_with_unknown_dates": unknown_dates,
            "precision": "year_only",
            "legal_applicability_confirmed": False,
        },
    )


def apply_r10(
    article_number,
    article_data,
    article_versions,
    results,
):
    """
    R10: Find structural children and parent
    belonging to the same law.
    """

    law = article_data.get("law")

    children = find_structural_children(
        article_number,
        article_versions,
    )

    if law:

        children = [
            child
            for child in children
            if normalize_law(child.get("law"))
            == normalize_law(law)
        ]

    parent = find_structural_parent(
        article_number,
        article_versions,
    )

    if parent and law:

        if normalize_law(parent.get("law")) != normalize_law(law):
            parent = None

    if not children and not parent:
        return

    add_result(
        results,
        "R10",
        "Vérifier les articles structurellement liés avant "
        "de formuler une réponse juridique complète.",
        {
            "article": article_number,
            "law": law,
            "parent": parent.get("article") if parent else None,
            "children": [
                child.get("article")
                for child in children
            ],
            "dependency_proven": False,
        },
    )


# ============================================================
# 11. ENRICHED CONTEXT BUILDER
# ============================================================

def chunk_text(chunk):

    if isinstance(chunk, str):
        return chunk

    if isinstance(chunk, dict):

        return str(
            chunk.get("text")
            or chunk.get("content")
            or chunk.get("page_content")
            or ""
        )

    return str(chunk)


def build_enriched_context(
    question,
    top_chunks,
    notes,
):
    """
    Build a textual context to append to the LLM prompt.

    Original retrieved chunks are preserved.
    """

    sections = []

    sections.append("QUESTION:")
    sections.append(str(question))

    sections.append("\nRETRIEVED LEGAL CHUNKS:")

    for index, chunk in enumerate(
        as_list(top_chunks),
        start=1,
    ):

        text = chunk_text(chunk).strip()

        if text:

            sections.append(
                f"\n[Chunk {index}]"
            )

            sections.append(text)

    sections.append(
        "\nLEGAL RULES ENGINE RESULTS:"
    )

    if not notes:

        sections.append(
            "Aucune note juridique supplémentaire."
        )

    for note in notes:

        sections.append(
            f"\n[{note['rule']} - {note['status']}] "
            f"{note['message']}"
        )

        details = note.get("details", {})

        if details:

            sections.append(
                json.dumps(
                    details,
                    ensure_ascii=False,
                    indent=2,
                    default=str,
                )
            )

    sections.append(
        "\nIMPORTANT LEGAL LIMITATIONS:\n"
        "- Ne pas considérer la dernière version enregistrée "
        "comme automatiquement applicable.\n"
        "- Ne pas confondre date de publication et date d'entrée en vigueur.\n"
        "- Ne pas déduire une dépendance ou une cascade d'abrogation "
        "sans preuve juridique.\n"
        "- Vérifier les articles liés et les sources officielles."
    )

    return "\n".join(sections)


# ============================================================
# 12. MAIN API
# ============================================================

def apply_rules(
    question,
    articles=None,
    article_versions=None,
    relations=None,
    rules_config=None,
):
    """
    Main Rules Engine API.

    Supported calls:

        apply_rules(question, top_chunks)

        apply_rules(question, articles=[...])

        apply_rules(
            question,
            articles,
            article_versions,
            relations
        )

    Data is loaded only when an argument is None.
    Explicit empty lists are respected.
    """

    loaded = None

    if (
        article_versions is None
        or relations is None
        or rules_config is None
    ):

        loaded = load_data()

    if article_versions is None:
        article_versions = loaded["article_versions"]

    if relations is None:
        relations = loaded["relations"]

    if rules_config is None:
        rules_config = loaded["rules"]

    if articles is None:
        articles = []

    top_chunks = as_list(articles)

    extracted = extract_articles(
        top_chunks
    )

    results = []
    processed_articles = []

    for item in extracted:

        number = item["article"]
        law = item["law"]

        article_data = get_article_data(
            {
                "article": number,
                "law": law,
            },
            article_versions,
        )

        if article_data is None:

            add_result(
                results,
                "DATA_WARNING",
                f"Aucune entrée article_versions trouvée "
                f"pour l'article {number}.",
                {
                    "article": number,
                    "law": law,
                },
                status="warning",
            )

            continue

        processed_articles.append(number)

        # R1-R3: Versions and repeal status
        apply_r1(
            article_data,
            results,
        )

        apply_r2(
            article_data,
            results,
        )

        apply_r3(
            article_data,
            question,
            results,
        )

        # R4-R6: Relations and structural articles
        apply_r4(
            article_data,
            article_versions,
            relations,
            results,
        )

        apply_r5(
            number,
            article_data,
            relations,
            results,
        )

        apply_r6(
            number,
            article_data,
            article_versions,
            results,
        )

        # R7-R10: History, incoming relations and completeness
        apply_r7(
            article_data,
            results,
        )

        apply_r8(
            article_data,
            relations,
            results,
        )

        apply_r9(
            article_data,
            question,
            results,
        )

        apply_r10(
            number,
            article_data,
            article_versions,
            results,
        )

    enriched_context = build_enriched_context(
        question,
        top_chunks,
        results,
    )

    rules_applied = list(dict.fromkeys(
        result["rule"]
        for result in results
        if result["status"] == "applied"
    ))

    return {
        "question": question,
        "top_chunks": top_chunks,
        "notes": results,
        "rules_applied": rules_applied,
        "articles_processed": processed_articles,
        "enriched_context": enriched_context,
        "context": enriched_context,
        "rules_config_loaded": bool(rules_config),
    }


# ============================================================
# 13. RAG COMPATIBILITY
# ============================================================

def apply_rules_to_chunks(question, top_chunks):
    """
    Apply legal rules to the chunks retrieved for this question.
    """

    return apply_rules(
        question=question,
        articles=top_chunks,
    )



# ============================================================
# 14. STANDALONE RULES ENGINE
# ============================================================

def main():
    """
    Run the Rules Engine independently.

    The engine receives a question and applies legal rules
    to the provided test chunks.
    """

    import sys

    if len(sys.argv) < 2:
        print('Usage: python src/search/engine.py "question"')
        sys.exit(1)

    question = " ".join(sys.argv[1:])

    # Temporary input for testing the Rules Engine.
    # Replace with real Hybrid Search results during integration.
    test_chunks = [
        {
            "article": "73",
            "content": "Test chunk for article 73."
        }
    ]

    try:
        # STEP 1: Receive question and retrieved chunks.
        print("\nQUESTION:")
        print(question)

        # STEP 2: Apply legal rules using article versions
        # and legal relations.
        result = apply_rules(
            question=question,
            articles=test_chunks
        )

        # STEP 3: Display processed articles.
        print("\nARTICLES PROCESSED:")
        print(result["articles_processed"])

        # STEP 4: Display applied rules.
        print("\nRULES APPLIED:")
        print(result["rules_applied"])

        # STEP 5: Display number of notes.
        print("\nNUMBER OF NOTES:")
        print(len(result["notes"]))

        # STEP 6: Display enriched context.
        print("\nENRICHED CONTEXT:")
        print(result["enriched_context"])

    except Exception as error:
        print(f"\nERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
