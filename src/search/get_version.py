from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
VERSIONS_PATH = ROOT / "data" / "processed" / "article_versions.json"
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LAW_PREFIX_RE = re.compile(
    r"^(?:loi|ordonnance|decret|décret)[\s_-]*"
    r"(?:n(?:°|o)\.?[\s_-]*)?",
    re.IGNORECASE,
)


def load_versions() -> list[dict[str, Any]]:
    """Load and validate the article version history."""
    if not VERSIONS_PATH.is_file():
        raise FileNotFoundError(
            f"Article version data is missing: {VERSIONS_PATH}"
        )

    try:
        data = json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in article version data {VERSIONS_PATH}: "
            f"{exc.msg} (line {exc.lineno}, column {exc.colno})"
        ) from exc

    if not isinstance(data, list):
        raise ValueError(
            f"Invalid article version data {VERSIONS_PATH}: expected a JSON array"
        )

    for entry_index, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError(
                f"Malformed article entry at index {entry_index}: expected a dictionary"
            )

        article = entry.get("article")
        if not isinstance(article, str) or not article.strip():
            raise ValueError(
                f"Malformed article entry at index {entry_index}: "
                "missing or invalid 'article'"
            )

        versions = entry.get("versions")
        if not isinstance(versions, list):
            raise ValueError(
                f"Malformed article entry for article {article}: "
                "'versions' must be a list"
            )

        seen_dates: set[str] = set()
        for version_index, version in enumerate(versions):
            if not isinstance(version, dict):
                raise ValueError(
                    f"Malformed version entry at index {version_index} "
                    f"for article {article}: expected a dictionary"
                )

            version_date = version.get("date")
            if not isinstance(version_date, str) or not ISO_DATE_RE.fullmatch(version_date):
                raise ValueError(
                    f"Invalid date in version entry at index {version_index} "
                    f"for article {article}: {version_date!r}"
                )
            try:
                date.fromisoformat(version_date)
            except ValueError as exc:
                raise ValueError(
                    f"Invalid date in version entry at index {version_index} "
                    f"for article {article}: {version_date!r}"
                ) from exc

            if version_date in seen_dates:
                raise ValueError(
                    f"Duplicate effective date {version_date} "
                    f"for article {article}"
                )
            seen_dates.add(version_date)

    return data


def _parse_iso_date(query_date: str) -> date:
    if not isinstance(query_date, str) or not ISO_DATE_RE.fullmatch(query_date):
        raise ValueError("query_date must be an ISO date string (YYYY-MM-DD)")
    try:
        return date.fromisoformat(query_date)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date: {query_date}") from exc

#توحّد كتابة اسم القانون
def _normalize_law_identifier(law: str) -> str:
    law_key = str(law).strip().casefold()
    if not law_key:
        return ""
    law_key = LAW_PREFIX_RE.sub("", law_key).strip(" -_")
    return law_key


def get_version(
    article: str | int,
    query_date: str | None = None,
    law: str = "90-11",
) -> dict[str, Any] | None:
    """Return the version effective on query_date for one law/article."""
    article_key = str(article).strip()
    if not article_key:
        return None

    law_key = _normalize_law_identifier(law)
    if not law_key:
        return None

    target_date = _parse_iso_date(query_date) if query_date is not None else date.max
    for entry in load_versions():
        if str(entry.get("article", "")).strip() != article_key:
            continue
        if _normalize_law_identifier(entry.get("law", "")) != law_key:
            continue

        eligible: list[dict[str, Any]] = []
        for version in entry.get("versions", []):
            effective_date = date.fromisoformat(version["date"])
            if effective_date <= target_date:
                eligible.append(version)

        if not eligible:
            return None
        return max(eligible, key=lambda item: date.fromisoformat(item["date"]))

    return None
