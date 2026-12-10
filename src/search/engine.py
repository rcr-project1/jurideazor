"""
Legal Rules Engine for JuriDeazor.

Main flow:
    Question + retrieved chunks
        -> Load legal data
        -> Extract articles and laws
        -> Apply rules R1-R10
        -> Build enriched context
        -> Return context for the LLM prompt

Important:
- The engine DECIDES which version to use (R1 = latest version,
  R9 = latest version on or before the requested year) and tells
  the LLM explicitly.
- A repealed article is flagged decisively (R3) and its chunk is
  labelled in the context so the LLM does not mix it with the
  repealing text.
- Every chunk is labelled with its law and article so the LLM never
  sees chunks from different laws as a single text.
- Publication date is not automatically an effective date.
- Relations are evidence, not proof of legal dependency.
- Structural article numbering does not prove legal dependency.
- An article number without a verified law must never be used
  to guess an article from another law.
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
DIVERGENCES_PATH = DATA_DIR / "divergences_ar_fr.json"
# Shared vocabularies (used by R1, R3 and the chunk labelling).
REPEALED_STATUSES = ("repealed", "abrogated", "abrogé", "abroge")
REPEAL_ACTIONS = (
    "repealed",
    "repeal",
    "abrogated",
    "abrogation",
    "abrogé",
    "abroge",
)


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
    """Load legal versions, relations, divergences and rules configuration."""

    article_versions = load_json(VERSIONS_PATH)
    relations = load_json(RELATIONS_PATH)
    divergences = load_json(DIVERGENCES_PATH)

    rules = (
        load_json(RULES_PATH)
        if RULES_PATH.exists()
        else {}
    )

    if not isinstance(article_versions, list):
        raise ValueError("article_versions.json must contain a list.")

    if not isinstance(relations, list):
        raise ValueError("relations.json must contain a list.")

    if not isinstance(divergences, list):
        raise ValueError("divergences_ar_fr.json must contain a list.")

    if not isinstance(rules, (dict, list)):
        raise ValueError("rules.json must contain a JSON object or list.")

    return {
        "article_versions": article_versions,
        "relations": relations,
        "divergences": divergences,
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
    """Normalize identifiers such as 90-11 or loi-90-11."""

    if value is None:
        return ""

    value = str(value).strip().lower()
    value = value.replace(" ", "")

    value = re.sub(
        r"^(loi|law|قانون|decret|décret|ordonnance)-?",
        "",
        value,
        flags=re.IGNORECASE,
    )

    return value.replace("_", "-")


def normalize_article(value):
    """Normalize article identifiers such as 73 bis or 73-1."""

    if value is None:
        return ""

    value = str(value).strip().lower()
    value = re.sub(r"\s+", "", value)

    return value


def law_from_source_file(source_file):
    """
    Extract a law identifier from a source filename.

    Examples:
        texts/1990/loi-90-11.txt -> 90-11
        texts/1988/decret-88-08.txt -> 88-08

    Return None when no clear identifier is found.
    """

    if not source_file:
        return None

    filename = Path(
        str(source_file).replace("\\", "/")
    ).stem.lower()

    match = re.search(
        r"(?:loi|law|decret|décret|ordonnance|ord|arrete|arrêté)"
        r"[-_ ]*(\d{2,4}[-_]\d{1,3})",
        filename,
        re.IGNORECASE,
    )

    if not match:
        return None

    return match.group(1).replace("_", "-")


# ============================================================
# 4. DATE HELPERS
# ============================================================

def parse_date(value):
    """Parse an ISO-like date."""

    if not value:
        return None

    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def version_date(version):
    """
    Prefer explicit effective_date.

    If unavailable, use date as a publication/recorded date.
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
    """Sort versions chronologically; undated versions come last."""

    def sort_key(version):
        parsed, _ = version_date(version)

        return (
            parsed is None,
            parsed or date.max,
        )

    return sorted(versions, key=sort_key)


def extract_year(question):
    """Extract a year between 1900 and 2099."""

    match = re.search(
        r"\b(19|20)\d{2}\b",
        question or "",
    )

    return int(match.group(0)) if match else None


def version_label_of(version):
    """Return a label such as 'v2', or 'non identifiée'."""

    number = version.get("version")

    if number is None or str(number).strip() == "":
        return "non identifiée"

    text = str(number).strip()

    return text if text.lower().startswith("v") else f"v{text}"


# ============================================================
# 5. ARTICLE DATA LOOKUP
# ============================================================

def get_article_data(article, article_versions):
    """
    Find an article using both its number and its law.

    Strict behavior:
    - Unknown law -> no lookup.
    - No guessing from article number alone.
    """

    if not isinstance(article, dict):
        return None

    number = normalize_article(
        article.get("article")
        or article.get("article_number")
        or article.get("number")
    )

    law = normalize_law(
        article.get("law")
        or article.get("law_id")
    )

    if not number or not law:
        return None

    for item in article_versions:

        if not isinstance(item, dict):
            continue

        item_number = normalize_article(
            item.get("article")
        )

        item_law = normalize_law(
            item.get("law")
        )

        if item_number == number and item_law == law:
            return item

    return None


def get_versions(article_data):
    """Return sorted version dictionaries."""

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


def is_repeal_action(version):
    return str(
        version.get("action", "")
    ).strip().lower() in REPEAL_ACTIONS


# ============================================================
# 6. ARTICLE EXTRACTION FROM RAG CHUNKS
# ============================================================

SOURCE_FILE_KEYS = (
    "source_file",
    "source",
    "file",
    "filename",
    "file_name",
    "path",
)


def first_source_file(*containers):
    """Return the first source-file-like value found in the containers."""

    for container in containers:

        if not isinstance(container, dict):
            continue

        for key in SOURCE_FILE_KEYS:

            value = container.get(key)

            if value:
                return value

    return None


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
        r"\barticle\s+(\d+\s*(?:bis|ter|quater)?)\b",
        r"\bart\.\s*(\d+\s*(?:bis|ter|quater)?)\b",
        # Matches both "المادة" and "المادّة" (with shadda).
        r"المادّ?ة\s+(\d+(?:\s*مكرر|\s*مكررًا)?)",
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE,
        )

        if match:
            return normalize_article(
                match.group(1)
            )

    return None


def extract_articles(items):
    """
    Extract article number and law identifier.

    Accepts:
    - RAG chunks
    - article dictionaries
    - bare article numbers

    Bare article numbers have no verified law and cannot be looked up.
    The law is taken from the chunk fields, or else from the
    source filename (e.g. texts/1990/loi-90-11.txt -> 90-11).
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

            source_file = first_source_file(item, metadata)

            if not law:
                law = law_from_source_file(source_file)

            if number:

                results.append({
                    "article": normalize_article(number),
                    "law": law,
                    "source_file": source_file,
                    "original": item,
                })

        elif item is not None:

            results.append({
                "article": normalize_article(item),
                "law": None,
                "source_file": None,
                "original": item,
            })

    # Remove duplicate article/law pairs.
    unique = []
    seen = set()

    for item in results:

        key = (
            item["article"],
            normalize_law(item["law"]),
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
        73 et 74
        73-1
        73 bis
        73 à 75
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
        text,
    )

    parts = re.split(
        r"[;,]|\s+(?:et|and)\s+|\s+و\s*",
        text,
        flags=re.IGNORECASE,
    )

    results = []

    for part in parts:

        part = part.strip()

        if not part:
            continue

        # Preserve structural article numbers.
        structural_match = re.fullmatch(
            r"\d+(?:-\d+|bis|ter|quater)",
            normalize_article(part),
            re.IGNORECASE,
        )

        if structural_match:
            results.append(
                normalize_article(part)
            )
            continue

        # Expand explicitly written numeric ranges only.
        range_match = re.fullmatch(
            r"(\d+)\s*(?:à|to)\s*(\d+)",
            part,
            re.IGNORECASE,
        )

        if range_match:

            start, end = map(
                int,
                range_match.groups(),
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

    if not number or not law:
        return []

    matches = []

    for relation in relations:

        if not isinstance(relation, dict):
            continue

        target_law = normalize_law(
            relation.get("target_law")
        )

        if target_law != law:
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

    if not normalized:
        return []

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
    law=None,
):
    """
    Find structural children.

    Examples:
        73 -> 73-1, 73-2, 73bis, 73ter, 73quater

    Structural association does not prove legal dependency.
    """

    parent = normalize_article(article_number)

    if not parent:
        return []

    pattern = re.compile(
        rf"^{re.escape(parent)}(?:-\d+|bis|ter|quater)$",
        re.IGNORECASE,
    )

    children = []

    for item in article_versions:

        if not isinstance(item, dict):
            continue

        candidate = normalize_article(
            item.get("article")
        )

        if not pattern.fullmatch(candidate):
            continue

        if (
            law
            and normalize_law(item.get("law"))
            != normalize_law(law)
        ):
            continue

        children.append(item)

    return children


def find_structural_parent(
    article_number,
    article_versions,
    law=None,
):
    """Find the numeric parent of N-x, Nbis, Nter or Nquater."""

    number = normalize_article(article_number)

    match = re.fullmatch(
        r"(\d+)(?:-\d+|bis|ter|quater)",
        number,
        re.IGNORECASE,
    )

    if not match:
        return None

    parent_number = match.group(1)

    for item in article_versions:

        if not isinstance(item, dict):
            continue

        if (
            normalize_article(item.get("article"))
            != parent_number
        ):
            continue

        if (
            law
            and normalize_law(item.get("law"))
            != normalize_law(law)
        ):
            continue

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
    R1 (lex posterior): the most recent recorded version replaces
    the previous ones, and the engine says so explicitly.

    A single version produces no R1 note.

    If the most recent version is itself the repeal of a repealed
    article, R1 stays silent: telling the LLM "use v2" would mean
    "use the repeal record". R3 gives the decisive instruction.
    """

    versions = get_versions(article_data)

    if len(versions) <= 1:
        return

    dated_versions = []

    for version in versions:

        parsed, date_type = version_date(version)

        if parsed is not None:
            dated_versions.append(
                (parsed, version, date_type)
            )

    if dated_versions:

        selected_date, selected, date_type = max(
            dated_versions,
            key=lambda item: item[0],
        )

    else:

        selected = versions[-1]
        selected_date = None
        date_type = "unknown"

    if (
        is_repeal_action(selected)
        and get_article_status(article_data) in REPEALED_STATUSES
    ):
        return

    selected_info = {
        "version": selected.get("version"),
        "date": selected.get("date"),
        "effective_date": selected.get("effective_date"),
        "source": selected.get("source"),
        "source_article": selected.get("source_article"),
        "action": selected.get("action"),
    }

    date_label = (
        selected_date.isoformat()
        if selected_date
        else "inconnue"
    )

    selected_label = version_label_of(selected)

    source_label = (
        selected.get("source")
        or "non précisée"
    )

    previous = [
        version
        for version in versions
        if version is not selected
    ]

    previous_label = ", ".join(
        version_label_of(version)
        for version in previous
        if version.get("version") is not None
    ) or "les versions précédentes"

    add_result(
        results,
        "R1",
        (
            f"Article {article_data.get('article')} "
            f"(loi {article_data.get('law')}) : "
            f"la version {selected_label} "
            f"(source : {source_label}, date : {date_label}) "
            f"remplace {previous_label}. "
            f"Utiliser uniquement la version {selected_label} "
            "pour répondre, sauf si la question vise une date antérieure."
        ),
        {
            "number_of_versions": len(versions),
            "selected_version": selected_info,
            "previous_versions": [
                {
                    "version": version.get("version"),
                    "date": version.get("date"),
                    "source": version.get("source"),
                }
                for version in previous
            ],
            "selection_basis": date_type,
        },
    )


def apply_r2(article_data, results):
    """
    R2: Lex specialis.

    Not implemented because verified legal hierarchy and
    sufficient relation data are not available.
    Retained for compatibility; not called in the main pipeline.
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
    """
    R3: Repeal status, while preserving historical questions.

    When the repealing source and date are recorded, the message is
    decisive: do not answer from the repealed text, apply the
    repealing source's regime.
    """

    status = get_article_status(article_data)

    if status not in REPEALED_STATUSES:
        return

    versions = get_versions(article_data)

    year = extract_year(question)

    repeal_records = [
        version
        for version in versions
        if is_repeal_action(version)
    ]

    # If the requested year is before the recorded repeal year,
    # do not issue a current-repeal warning for that historical question.
    if year and repeal_records:

        repeal_dates = [
            version_date(record)[0]
            for record in repeal_records
        ]

        repeal_dates = [
            value
            for value in repeal_dates
            if value is not None
        ]

        if repeal_dates:

            first_repeal_date = min(repeal_dates)

            if year < first_repeal_date.year:
                return

    latest = repeal_records[-1] if repeal_records else None

    if latest:

        src = latest.get("source") or "source non précisée"

        message = (
            f"Article {article_data.get('article')} "
            f"(loi {article_data.get('law')}) ABROGÉ par "
            f"{src} art. {latest.get('source_article')} "
            f"({latest.get('date')}). "
            f"Ne pas répondre à partir de son texte ; "
            f"appliquer le régime de {src}. "
            f"{latest.get('summary_fr') or ''}"
        ).strip()

    else:

        message = (
            "Le dataset indique que cet article est abrogé, mais "
            "la source de l'abrogation n'est pas enregistrée."
        )

    add_result(
        results,
        "R3",
        message,
        {
            "current_status_in_dataset": status,
            "repeal_records": repeal_records,
            "requested_year": year,
            "historical_status_confirmed": bool(
                latest and parse_date(latest.get("date"))
            ),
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
        law=law,
    )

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
    R5: Record relations affecting an article.

    Retained for compatibility. Not called in the main pipeline
    because R4 already records these relations.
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
    """R6: Find the structural parent article (N-x, Nbis, Nter, Nquater)."""

    law = article_data.get("law")

    parent = find_structural_parent(
        article_number,
        article_versions,
        law=law,
    )

    if not parent:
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
            "dependency_proven": False,
        },
    )


def apply_r7(article_data, results):
    """
    R7: Return recorded version history.

    Retained for compatibility. Not called in the main pipeline
    because R1 already summarizes version selection.
    """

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
    R9 (temporal scope): select the latest recorded version dated
    on or before the requested year, and name it explicitly.

    Returns True when a version was selected, False otherwise.
    """

    year = extract_year(question)

    if not year or not article_data:
        return False

    eligible = []
    unknown_dates = []

    for version in get_versions(article_data):

        parsed, date_type = version_date(version)

        if parsed is None:

            unknown_dates.append({
                "version": version.get("version"),
                "source": version.get("source"),
            })

            continue

        if parsed.year <= year:

            eligible.append(
                (parsed, version, date_type)
            )

    if not eligible:

        add_result(
            results,
            "R9",
            (
                f"Aucune version datée n'a été trouvée "
                f"pour l'année {year} ou une année antérieure. "
                "Le moteur ne peut pas sélectionner une version historique."
            ),
            {
                "requested_year": year,
                "selected_version": None,
                "versions_with_unknown_dates": unknown_dates,
            },
            status="warning",
        )

        return False

    selected_date, selected, date_type = max(
        eligible,
        key=lambda item: item[0],
    )

    selected_info = {
        "version": selected.get("version"),
        "date": selected.get("date"),
        "effective_date": selected.get("effective_date"),
        "source": selected.get("source"),
        "source_article": selected.get("source_article"),
        "action": selected.get("action"),
    }

    selected_label = version_label_of(selected)

    add_result(
        results,
        "R9",
        (
            f"Question sur l'année {year} : utiliser uniquement la "
            f"version {selected_label} de l'article "
            f"{article_data.get('article')} "
            f"(source : {selected.get('source') or 'non précisée'}, "
            f"date : {selected_date.isoformat()}). "
            "Ignorer les versions postérieures."
        ),
        {
            "requested_year": year,
            "selected_version": selected_info,
            "selected_publication_date": selected_date.isoformat(),
            "selection_basis": date_type,
            "versions_with_unknown_dates": unknown_dates,
            "precision": "year_only",
        },
    )

    return True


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
        law=law,
    )

    parent = find_structural_parent(
        article_number,
        article_versions,
        law=law,
    )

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
# 11. OVERTIME CALCULATION — CODE, NOT LLM
# ============================================================

LEGAL_WEEKLY_HOURS = 40
OVERTIME_MAX_RATIO = 0.20
OVERTIME_MIN_MAJORATION = 0.50


def overtime_pay(hours_worked, hourly_wage, legal_hours=LEGAL_WEEKLY_HOURS):
    """Calculate minimum overtime pay for one week."""

    if hours_worked < 0 or hourly_wage < 0:
        raise ValueError("hours_worked and hourly_wage must be >= 0")

    overtime_hours = max(0, hours_worked - legal_hours)
    base = overtime_hours * hourly_wage
    majoration = base * OVERTIME_MIN_MAJORATION

    return {
        "hours_worked": hours_worked,
        "legal_hours": legal_hours,
        "overtime_hours": overtime_hours,
        "base": base,
        "majoration_min": majoration,
        "total_min": base + majoration,
        "max_overtime_hours": legal_hours * OVERTIME_MAX_RATIO,
        "exceeds_legal_cap": (
            overtime_hours > legal_hours * OVERTIME_MAX_RATIO
        ),
    }


def _number(value):
    """Convert a French-formatted number to float."""
    return float(value.replace(" ", "").replace(",", "."))


HOURS_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(?:heures|h\b|ساعة)",
    re.IGNORECASE,
)

WAGE_RE = re.compile(
    r"(\d[\d\s]*(?:[.,]\d+)?)\s*(?:DA|DZD|دج)",
    re.IGNORECASE,
)


def parse_overtime_question(question):
    """Extract explicit hours and hourly wage; never guess missing values."""

    hours_match = HOURS_RE.search(question)
    wage_match = WAGE_RE.search(question)

    if not hours_match or not wage_match:
        return None

    return (
        _number(hours_match.group(1)),
        _number(wage_match.group(1)),
    )


def apply_r11(question, results):
    """Apply R11 only when both required numeric values are explicit."""

    parsed = parse_overtime_question(question)

    if parsed is None:
        return

    hours_worked, hourly_wage = parsed
    calculation = overtime_pay(hours_worked, hourly_wage)

    if calculation["overtime_hours"] == 0:
        message = (
            f"Calcul effectué par le moteur : {hours_worked:g} h "
            f"≤ durée légale de {calculation['legal_hours']} h ; "
            "aucune heure supplémentaire."
        )
    else:
        message = (
            "Calcul effectué par le moteur (ordonnance 97-03, art. 2 ; "
            "loi 90-11, art. 31-32) : "
            f"{hours_worked:g} h - {calculation['legal_hours']} h = "
            f"{calculation['overtime_hours']:g} heures supplémentaires ; "
            f"{calculation['overtime_hours']:g} × {hourly_wage:g} DA = "
            f"{calculation['base']:g} DA ; majoration minimale de 50 % = "
            f"{calculation['majoration_min']:g} DA ; "
            f"montant minimal dû = {calculation['total_min']:g} DA."
        )

        if calculation["exceeds_legal_cap"]:
            message += (
                f" Attention : dépassement du plafond ordinaire de "
                f"{calculation['max_overtime_hours']:g} heures."
            )

    add_result(
        results,
        "R11",
        message,
        details=calculation,
    )
def apply_r12(article_data, divergences, results):
    """Detect known divergences between official Arabic and French editions."""

    law = normalize_law(article_data.get("law"))
    article = normalize_article(article_data.get("article"))

    for entry in divergences:
        if (
            normalize_law(entry.get("law")) != law
            or normalize_article(entry.get("article")) != article
        ):
            continue

        reference_edition = entry.get("reference_edition", "ar")

        if reference_edition == "ar":
            preferred_edition = "l'édition arabe (langue officielle)"
        else:
            preferred_edition = (
                f"l'édition de référence « {reference_edition} »"
            )

        message = (
            "Écart constaté entre les éditions officielles pour "
            f"l'article {article} de la loi {law}, concernant "
            f"{entry.get('topic_fr')} : "
            f"édition arabe « {entry.get('value_ar')} » "
            f"({entry.get('ref_ar')}) / "
            f"édition française « {entry.get('value_fr')} » "
            f"({entry.get('ref_fr')}). "
            f"Répondre selon {preferred_edition}, citer les deux valeurs "
            "et indiquer une confiance réduite. Ne jamais choisir en silence."
        )

        add_result(
            results,
            "R12",
            message,
            details=entry,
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


def chunk_label(chunk, repealed=None):
    """
    Build a label such as ' — loi 90-11, art. 22 — ABROGÉ : ...'.

    Tags each chunk with its law and article so the LLM never reads
    chunks from different laws as a single text. Repealed articles
    and the laws that repeal them are flagged.
    """

    repealed = repealed or {}

    if not isinstance(chunk, dict):
        return ""

    found = extract_articles([chunk])

    if not found:
        return ""

    article = found[0]["article"]
    law = found[0]["law"]
    normalized_law = normalize_law(law)

    label = f" — loi {law or 'non identifiée'}, art. {article}"

    repealing_laws = {
        value for value in repealed.values() if value
    }

    if (normalized_law, article) in repealed:

        label += " — ABROGÉ : ne pas utiliser pour répondre"

    elif normalized_law and normalized_law in repealing_laws:

        label += (
            " — loi abrogeante : texte en vigueur à privilégier "
            "(vérifier le sujet)"
        )

    return label


def compact_details(details):
    """Keep only useful fields for the LLM context."""

    allowed_keys = (
        "number_of_versions",
        "selected_version",
        "previous_versions",
        "requested_year",
        "selected_publication_date",
        "selection_basis",
        "versions_with_unknown_dates",
        "parent_article",
        "child_article",
        "children",
        "law",
        "target_law",
        "dependency_proven",
        "complete_chain_confirmed",
        "current_status_in_dataset",
        "repeal_records",
        "historical_status_confirmed",
        "structural_children",
        "affecting_relations",
        "precision",
        "reason",
        "source_file",
    )

    return {
        key: details[key]
        for key in allowed_keys
        if key in details
    }


def build_enriched_context(
    question,
    top_chunks,
    notes,
    repealed=None,
):
    """
    Build a textual context to append to the LLM prompt.

    Original retrieved chunks are preserved; each one is labelled
    with its law and article (and flagged when repealed).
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
                f"\n[Chunk {index}{chunk_label(chunk, repealed)}]"
            )

            sections.append(text)

    sections.append(
        "\nLEGAL RULES ENGINE RESULTS:"
    )

    if not notes:

        sections.append(
            "Aucune note juridique supplémentaire."
        )

    # Identify structural information already reported by R4 and R6.
    seen_children = set()
    seen_parent_links = set()

    for existing_note in notes:
        existing_details = existing_note.get("details", {})
        law = normalize_law(existing_details.get("law"))

        if existing_note.get("rule") == "R4":
            for child in existing_details.get("structural_children", []):
                if isinstance(child, dict) and child.get("article"):
                    seen_children.add(
                        (law, normalize_article(child["article"]))
                    )

        elif existing_note.get("rule") == "R6":
            child = existing_details.get("child_article")
            parent = existing_details.get("parent_article")

            if child and parent:
                seen_parent_links.add(
                    (
                        law,
                        normalize_article(child),
                        normalize_article(parent),
                    )
                )

    for note in notes:

        sections.append(
            f"\n[{note['rule']} - {note['status']}] "
            f"{note['message']}"
        )

        details = note.get("details", {})

        if details:

            compact = compact_details(details)

            if note.get("rule") == "R10":
                law = normalize_law(details.get("law"))
                article = normalize_article(details.get("article", ""))

                # Remove only children already reported by R4.
                children = compact.get("children", [])
                unique_children = [
                    child for child in children
                    if (law, normalize_article(child)) not in seen_children
                ]

                if children:
                    if unique_children:
                        compact["children"] = unique_children
                    else:
                        compact.pop("children", None)

                # Remove the parent only if the same link exists in R6.
                parent = compact.get("parent")
                if parent and (
                    law,
                    article,
                    normalize_article(parent),
                ) in seen_parent_links:
                    compact.pop("parent", None)

            if compact:
                sections.append(
                    json.dumps(
                        compact,
                        ensure_ascii=False,
                        default=str,
                    )
                )

    sections.append(
        "\nIMPORTANT LEGAL LIMITATIONS:\n"
        "- Suivre les consignes de version des notes R1/R9 ; elles "
        "reposent sur les données enregistrées, à vérifier si un "
        "doute subsiste.\n"
        "- Ne pas répondre à partir d'un article marqué ABROGÉ ; "
        "utiliser le texte de la loi abrogeante indiquée par R3.\n"
        "- Ne pas confondre date de publication et date d'entrée en vigueur.\n"
        "- Ne pas déduire une dépendance ou une cascade d'abrogation "
        "sans preuve juridique.\n"
        "- Ne pas mélanger des articles provenant de lois différentes.\n"
        "- Vérifier les articles liés et les sources officielles."
    )

    return "\n".join(sections)

# ============================================================
# 12b. VERSIONS ET CONFLITS (semaine 5)
# ============================================================

def load_divergences(path=DIVERGENCES_PATH):
    """Load AR/FR divergences. Return an empty list if unavailable."""
    return load_json(path) if Path(path).exists() else []


def summarize_versions_conflicts(
    question,
    notes,
    article_versions,
    divergences=None,
):
    """
    Build a structured summary of versions and conflicts.
    Does not modify any rule.
    """
    divergences = divergences or []
    year = extract_year(question)

    # 1. Collect every article seen by the engine.
    seen = []
    for note in notes:
        d = note.get("details") or {}
        law = d.get("law")
        art = d.get("article") or d.get("parent_article")

        if law and art:
            key = (normalize_law(law), normalize_article(art))
            if key not in seen:
                seen.append(key)

    summary = []

    for law, art in seen:
        data = get_article_data(
            {"law": law, "article": art},
            article_versions,
        )
        versions = get_versions(data)

        entry = {
            "law": law,
            "article": art,
            "version": None,
            "date": None,
            "source": None,
            "status": "no_history",
            "rule": None,
            "conflict": None,
        }

        if versions:
            chosen = versions[-1]

            if year:
                dated = [
                    v for v in versions
                    if version_date(v)[0]
                    and version_date(v)[0].year <= year
                ]
                chosen = dated[-1] if dated else None

            entry["status"] = get_article_status(data) or "unknown"
            entry["rule"] = (
                "R9" if year
                else ("R1" if len(versions) > 1 else None)
            )

            if chosen:
                d, _ = version_date(chosen)
                entry.update(
                    version=version_label_of(chosen),
                    date=d.isoformat() if d else None,
                    source=chosen.get("source"),
                )

            if entry["status"] in REPEALED_STATUSES:
                entry["conflict"] = "repealed"
                entry["rule"] = "R3"

        # 2. AR/FR divergence (R12).
        for divergence in divergences:
            if (
                normalize_law(divergence.get("law")) == law
                and normalize_article(divergence.get("article")) == art
            ):
                entry["conflict"] = "divergence_ar_fr"
                entry["rule"] = "R12"
                entry["values"] = {
                    "ar": divergence.get("value_ar"),
                    "fr": divergence.get("value_fr"),
                }
                entry["reference_edition"] = divergence.get(
                    "reference_edition"
                )

        summary.append(entry)

    return summary


def collect_rule_refs(notes):
    """Collect unique (law, article) references from rule details."""
    refs = []

    for note in notes:
        d = note.get("details") or {}
        law = d.get("law")

        if not law:
            continue

        arts = [
            d.get("article"),
            d.get("parent_article"),
            d.get("parent"),
        ]

        arts += d.get("children") or []
        arts += [
            c.get("article")
            for c in d.get("structural_children") or []
            if isinstance(c, dict)
        ]

        for article in arts:
            if article:
                ref = [
                    normalize_law(law),
                    normalize_article(article),
                ]
                if ref not in refs:
                    refs.append(ref)

    return refs
# ============================================================
# 12. MAIN API
# ============================================================

def apply_rules(
    question,
    articles=None,
    article_versions=None,
    relations=None,
    rules_config=None,
    divergences=None,
   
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
        or divergences is None
    ):

        loaded = load_data()

    if article_versions is None:
        article_versions = loaded["article_versions"]

    if relations is None:
        relations = loaded["relations"]

    if rules_config is None:
        rules_config = loaded["rules"]

    if divergences is None:
       divergences = loaded["divergences"]

    if articles is None:
        articles = []

    top_chunks = as_list(articles)

    extracted = extract_articles(
        top_chunks
    )

    results = []
    processed_articles = []
    processed_laws_for_r8 = set()

    # (normalized law, article) -> normalized repealing law.
    repealed = {}

    for item in extracted:

        number = item["article"]
        law = item["law"]

        # Do not guess the law from the article number.
        if not law:

            add_result(
                results,
                "DATA_WARNING",
                (
                    f"Impossible d'identifier la loi de l'article {number}. "
                    "Aucune recherche par numéro seul n'est effectuée."
                ),
                {
                    "article": number,
                    "source_file": item.get("source_file"),
                    "reason": "unknown_law",
                },
                status="warning",
            )

            continue
        # R12: detect divergence even if article_versions has no entry.
        apply_r12(
            {
                "law": law,
                "article": number,
            },
            divergences,
            results,
        )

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
                (
                    f"Aucune entrée article_versions trouvée "
                    f"pour l'article {number} de la loi {law}."
                ),
                {
                    "article": number,
                    "law": law,
                    "source_file": item.get("source_file"),
                },
                status="warning",
            )

            # R8 can work with the known law identifier,
            # even when the article version record is missing.
            normalized_law = normalize_law(law)

            if normalized_law not in processed_laws_for_r8:

                apply_r8(
                    {"article": number, "law": law},
                    relations,
                    results,
                )

                processed_laws_for_r8.add(
                    normalized_law
                )

            continue

        processed_articles.append(
            f"{law}:{number}"
        )

        # Record repealed articles so their chunks can be labelled.
        if get_article_status(article_data) in REPEALED_STATUSES:

            repealing_source = next(
                (
                    version.get("source")
                    for version in reversed(get_versions(article_data))
                    if is_repeal_action(version)
                ),
                None,
            )

            repealed[(normalize_law(law), number)] = (
                normalize_law(repealing_source)
            )

        # R9 has priority when the question targets a specific year;
        # otherwise R1 designates the most recent version.
        # This avoids contradictory instructions to the LLM.
        r9_selected = apply_r9(
            article_data,
            question,
            results,
        )
        if not r9_selected:
            apply_r1(
                article_data,
                results,
            )

        # R2 is retained but not called:
        # its legal conditions are not sufficiently implemented.

        # R3: repeal status.
        apply_r3(
            article_data,
            question,
            results,
        )

        # R4: relations and structural children.
        apply_r4(
            article_data,
            article_versions,
            relations,
            results,
        )

        # R5 is not called because R4 already records
        # the relations affecting the exact article.

        # R6: structural parent (N-x, Nbis, Nter, Nquater).
        apply_r6(
            number,
            article_data,
            article_versions,
            results,
        )

        # R7 is not called because R1 already summarizes
        # the version selection.

        # R8: once per law, not once per article.
        normalized_law = normalize_law(law)

        if normalized_law not in processed_laws_for_r8:

            apply_r8(
                article_data,
                relations,
                results,
            )

            processed_laws_for_r8.add(
                normalized_law
            )

        # R10: structural completeness.
        apply_r10(
            number,
            article_data,
            article_versions,
            results,
        )

    # R11: overtime calculation (code, not LLM).
    apply_r11(question, results)
    enriched_context = build_enriched_context(
        question,
        top_chunks,
        results,
        repealed=repealed,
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
        "versions_conflicts": summarize_versions_conflicts(
            question, results, article_versions, load_divergences()
        ),
        "rule_refs": collect_rule_refs(results),
    }


# ============================================================
# 13. RAG COMPATIBILITY
# ============================================================

def apply_rules_to_chunks(question, top_chunks):
    """Apply legal rules to chunks retrieved by Hybrid Search."""

    return apply_rules(
        question=question,
        articles=top_chunks,
    )


# ============================================================
# 14. STANDALONE RULES ENGINE
# ============================================================

def main():
    """Run the Rules Engine independently."""

    if len(sys.argv) < 2:

        print(
            'Usage: python src/search/engine.py "question"'
        )

        sys.exit(1)

    question = " ".join(sys.argv[1:])

    # Temporary test input.
    # Replace with real Hybrid Search chunks during integration.
    test_chunks = [
        {
            "article": "73",
            "law": "90-11",
            "content": "Test chunk for article 73.",
        }
    ]

    try:

        print("\nQUESTION:")
        print(question)

        result = apply_rules(
            question=question,
            articles=test_chunks,
        )

        print("\nARTICLES PROCESSED:")
        print(result["articles_processed"])

        print("\nRULES APPLIED:")
        print(result["rules_applied"])

        print("\nNUMBER OF NOTES:")
        print(len(result["notes"]))

        print("\nRULES CONFIG LOADED:")
        print(result["rules_config_loaded"])

        print("\nENRICHED CONTEXT:")
        print(result["enriched_context"])

    except Exception as error:

        print(f"\nERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()