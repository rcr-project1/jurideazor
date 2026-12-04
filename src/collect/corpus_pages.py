"""Pages of each Journal Officiel PDF that hold the texts of data/corpus_index.csv.

corpus_index.csv has one row per wanted text, with the columns pages_fr and
pages_ar: the PDF pages of that text (first page of the PDF = 1), written as
"7-8" or "5". The pages were located and checked by hand.

ocr_columns.py and extract_text_pdfs.py use wanted_pages() to read only those
pages; every other page is written as an empty page so page numbers stay true.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_INDEX = ROOT / "data/corpus_index.csv"
LANG_PREFIX = {"fr": "F", "ar": "A"}


def parse_range(value: str) -> set[int]:
    """'7-8' -> {7, 8}; '5' -> {5}."""
    first, _, last = value.strip().partition("-")
    start, end = int(first), int(last or first)
    if not 1 <= start <= end:
        raise ValueError(f"bad page range: {value!r}")
    return set(range(start, end + 1))


def wanted_pages(lang: str, index: Path = CORPUS_INDEX) -> dict[str, set[int]]:
    """{'F1991068.pdf': {7, 8}, ...} for one language. Texts of the same issue are merged."""
    pages: dict[str, set[int]] = {}
    with index.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            value = (row.get(f"pages_{lang}") or "").strip()
            if not value:
                raise ValueError(f"{index.name}: {row['text_id']} has no pages_{lang}")
            file = f"{LANG_PREFIX[lang]}{row['jo_year']}{int(row['jo_issue']):03d}.pdf"
            pages.setdefault(file, set()).update(parse_range(value))
    return pages
