"""Clean the Arabic OCR output.

Phase 1 — layout cleaning (never letters, never numbers):
  * banner/header lines are dropped only in the FIRST 3 non-empty lines of a
    page (the Arabic running header is often glued with other junk, and a body
    line can legitimately start with "الموافق 11 يناير سنة 1997");
  * table-of-contents lines (dot leaders ending on a page number) and cover
    vocabulary are dropped everywhere;
  * Arabic-Indic digits are converted to ASCII (safe, reversible), invisible
    bidi marks removed;
  * digit-only lines are kept (a bare year is content, not a page number);
  * words are NOT joined across lines: Arabic is broken by spaces, not hyphens,
    so joining would invent words;
  * an article heading written in the middle of a line ("... المقررة المادة 13: ...")
    is moved to the start of a new line. The OCR model sometimes writes a passage
    as one paragraph, and the article splitter only sees headings at line start.
    Only "المادة <number>:" with its colon is moved; a reference such as
    "في المادة 12 أعلاه" has no colon and is left alone.

Phase 2 — OCR artifact removal (conservative letter-level fixes):
  * spurious trailing hamza (ء) after consonants that never precede a final
    hamza in standard Arabic (ر, ل, ه, ن, د, etc.); hamza after ا, و, ي is
    kept because those are legitimate Arabic word endings (بناء, سوء, شيء);
  * double hamza (ءء → ء);
  * trailing apostrophes after Arabic letters;
  * isolated 1-2 letter Latin tokens surrounded by Arabic text.

Usage:
    python src/structure/clean_ar.py
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path

PAGE_SEP = "\n\f\n"

HEADER = re.compile(r"الجريدة الرسمي[ةّ]|الجريدة الرسمر|الجريدة الرس:")
BODY_WORDS = re.compile(r"المادة|ينشر|نشر هذا|نشر في|في الجريدة الرسمية")
ISSUE_BANNER = re.compile(r"^\s*العدد\b")
YEAR_BANNER = re.compile(r"^\s*السنة\s+(?:ال(?:أولى|اولى|ثانية|ثالثة|رابعة|خامسة|سادسة|سابعة|ثامنة|تاسعة|عاشرة|حادية|عشرون|ثلاثون|عشرين|ثلاثين))")
DATE_BANNER = re.compile(r"^\s*الموافق\b")
# Table-of-contents line: dot leaders that end on a page number. Dots alone are not
# enough: amending laws use them for unchanged text ("...... (بدون تغيير حتى)").
TOC = re.compile(r"(?:\.{4,}|…{2,})\W*\d{1,4}\W*$")
COVER = re.compile(
    r"^\s*(?:الادارة والتحرير|الأمانة العامة للحكومة|الطبع والاشتراكات|المطبعة الرسمية|الهاتف|بلدان خارج دول|النسخة الاصلية)\b"
)
ORPHAN = re.compile(r"^[^\w\u0600-\u06FF]*$")
DIGITS_ONLY = re.compile(r"^[\d\s.,\-/]+$")

# "المادة 12:" preceded by other text on the same line
MID_LINE_HEADING = re.compile(r"[ \t]+((?:المادة|المادّة)[ \t]*\d+(?:[ \t]*-[ \t]*\d+)?[ \t]*:)")
QUOTES_AND_SPACES = " \t\"'”“»«"


def move_headings_to_line_start(page_text: str) -> tuple[str, int]:
    """Start a new line before each article heading found in the middle of a line.

    A heading preceded only by an opening quote ('" المادة 73-1: ...', a quoted new
    article) already starts its line and is left as it is.
    """
    out, moved = [], 0
    for line in page_text.split("\n"):
        start = 0
        for m in MID_LINE_HEADING.finditer(line):
            if line[start:m.start()].strip(QUOTES_AND_SPACES):
                out.append(line[start:m.start()])
                start = m.start(1)
                moved += 1
        out.append(line[start:])
    return "\n".join(out), moved

ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
EXTENDED_INDIC = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")
INVISIBLE = re.compile("[\u200b-\u200f\u061c\u202a-\u202e\ufeff]")

# --- Phase 2: OCR artifact patterns ---

# Hamza after \u0627 \u0648 \u064a is legitimate (\u0628\u0646\u0627\u0621, \u0633\u0648\u0621, \u0634\u064a\u0621). After any other Arabic
# letter it is an OCR artifact (\u0627\u0644\u062f\u0633\u062a\u0648\u0631\u0621, \u0627\u0644\u0639\u0645\u0644\u0621, \u0623\u0639\u0644\u0627\u0647\u0621).
HAMZA_SAFE_PREDECESSORS = set("\u0627\u0648\u064a")
SPURIOUS_HAMZA = re.compile(
    r"([\u0600-\u06ff])\u0621(?=[\s.,\u061b;:!\u061f\n]|$)"
)

DOUBLE_HAMZA = re.compile(r"\u0621\u0621")

TRAILING_APOSTROPHE = re.compile(r"([\u0600-\u06ff])'(?=\s|$)")
MID_APOSTROPHE = re.compile(r"([\u0600-\u06ff])'(?=[\u0600-\u06ff])")

# 1-2 Latin letters surrounded by whitespace, not adjacent to digits (which
# would be part of a law reference like "90-11").
ISOLATED_LATIN = re.compile(r"(?:(?<=\s)|(?<=^))([A-Za-z]{1,2})(?=\s|$)", re.MULTILINE)


def fix_ocr_artifacts(text: str) -> tuple[str, dict[str, int]]:
    """Remove OCR artifacts from Arabic text (phase 2)."""
    counts = {"hamza_fixed": 0, "apostrophe_fixed": 0, "latin_removed": 0}

    hamza_count = [0]

    def _fix_spurious_hamza(match: re.Match) -> str:
        if match.group(1) in HAMZA_SAFE_PREDECESSORS:
            return match.group(0)
        hamza_count[0] += 1
        return match.group(1)

    text = SPURIOUS_HAMZA.sub(_fix_spurious_hamza, text)
    text, dbl = DOUBLE_HAMZA.subn("\u0621", text)
    counts["hamza_fixed"] = hamza_count[0] + dbl

    text, n1 = TRAILING_APOSTROPHE.subn(r"\1", text)
    text, n2 = MID_APOSTROPHE.subn(r"\1 ", text)
    counts["apostrophe_fixed"] = n1 + n2

    latin_count = [0]
    frozen = text

    def _remove_latin(match: re.Match) -> str:
        start, end = match.start(), match.end()
        before = frozen[max(0, start - 2):start]
        after = frozen[end:end + 2]
        if re.search(r"\d", before + after):
            return match.group(0)
        latin_count[0] += 1
        return " "

    text = ISOLATED_LATIN.sub(_remove_latin, text)
    counts["latin_removed"] = latin_count[0]

    text = re.sub(r"  +", " ", text)

    return text, counts


def normalize(text: str) -> tuple[str, int]:
    text, n = INVISIBLE.subn("", text)
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(ARABIC_INDIC).translate(EXTENDED_INDIC)
    return text, n


def clean_ar(text: str) -> tuple[str, dict[str, int]]:
    counters = {
        "header_dropped": 0,
        "banner_dropped": 0,
        "toc_dropped": 0,
        "cover_dropped": 0,
        "orphan_dropped": 0,
        "digit_lines_kept": 0,
        "invisible_removed": 0,
        "headings_moved": 0,
    }
    text, counters["invisible_removed"] = normalize(text)
    before = len(text)

    out_pages = []
    for page in text.split(PAGE_SEP):
        kept, position = [], 0
        for line in page.splitlines():
            stripped = " ".join(line.split())
            if not stripped:
                kept.append("")
                continue
            position += 1
            if TOC.search(stripped):
                counters["toc_dropped"] += 1
                continue
            if COVER.match(stripped):
                counters["cover_dropped"] += 1
                continue
            looks_like_header = (
                HEADER.search(stripped)
                and not BODY_WORDS.search(stripped)
                and len(stripped) <= 120
            )
            if position <= 3 and (looks_like_header or ISSUE_BANNER.match(stripped)
                                  or YEAR_BANNER.match(stripped) or DATE_BANNER.match(stripped)):
                counters["header_dropped" if HEADER.search(stripped) else "banner_dropped"] += 1
                continue
            if ORPHAN.match(stripped) and not DIGITS_ONLY.match(stripped):
                counters["orphan_dropped"] += 1
                continue
            if DIGITS_ONLY.match(stripped):
                counters["digit_lines_kept"] += 1
            kept.append(stripped)
        page_text = "\n".join(kept)
        page_text, n_moved = move_headings_to_line_start(page_text)
        counters["headings_moved"] += n_moved
        page_text = re.sub(r"\n{3,}", "\n\n", page_text).strip("\n")
        out_pages.append(page_text)

    # empty pages are kept so that page numbers stay those of the PDF
    cleaned = PAGE_SEP.join(out_pages)

    cleaned, artifact_counts = fix_ocr_artifacts(cleaned)
    counters.update(artifact_counts)

    counters["pages_kept"] = sum(1 for p in out_pages if p)
    counters["chars_before"] = before
    counters["chars_after"] = len(cleaned)
    return cleaned, counters


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", default="data/raw/joradp/text_v2/ar")
    ap.add_argument("--out", default="data/processed/text_clean/ar")
    ap.add_argument("--report", default="data/processed/clean_report_ar.csv")
    args = ap.parse_args()

    src, out = Path(args.src), Path(args.out)
    files = sorted(src.glob("*/*.txt"))
    if not files:
        print(f"no .txt under {src}")
        return 1

    rows = []
    for f in files:
        cleaned, c = clean_ar(f.read_text(encoding="utf-8"))
        target = out / f.parent.name / f.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(cleaned, encoding="utf-8")
        rows.append({"file": f.name, **c})
        ratio = c["chars_after"] / max(1, c["chars_before"])
        print(
            f"{f.name}: {c['pages_kept']} pages, {c['chars_before']} -> {c['chars_after']} "
            f"({ratio:.3f}) | têtes {c['header_dropped']}, bandeaux {c['banner_dropped']}, "
            f"sommaire {c['toc_dropped']}, couverture {c['cover_dropped']}, "
            f"ponctuation {c['orphan_dropped']}, lignes chiffres gardées {c['digit_lines_kept']} "
            f"| hamza {c['hamza_fixed']}, apo {c['apostrophe_fixed']}, latin {c['latin_removed']}, "
            f"titres d'article remis en début de ligne {c['headings_moved']}"
        )

    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\n-> {out} ({len(rows)} fichiers)\n-> {report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
