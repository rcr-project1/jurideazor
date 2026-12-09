"""Build the Arabic source text of the scanned issues from the Qwen OCR runs.

Qwen2.5-VL runs on a Kaggle GPU (notebooks/batch_ocr_qwen_vl.ipynb), so its
output cannot be regenerated locally. The downloaded page files are kept in
data/raw/joradp/qwen_runs/ and this script assembles them into one file per
issue, in the layout the cleaning step expects:

    data/raw/joradp/text_v2/ar/<year>/<stem>.txt   (pages separated by a form feed)

Runs are applied in order: a later run replaces the pages it contains.

    2026-12-04_middle          43 pages, page cut at its middle
    2026-12-04_reread_layout   4 pages read again with the layout cut
                               (banner in the middle of the page, or text skipped)
    2026-12-04_reread_p10      A1988004 page 10: in the first run the model invented an
                               essay in place of the left column. The page file is
                               composed of the right column of the first run and the
                               left column of the "halves" re-read (the two halves
                               overlap inside Article 46; the running header line is
                               left out). The Kaggle files are in kaggle_output/.

Pages that no run contains are written empty, so page numbers stay those of the PDF.

DROP_LINES lists lines the model wrote about its own task (not page text). They were
found by comparing each line with the Tesseract reading of the same page, and are
removed here so the removal is explicit.

FIX_TEXT lists words the model misread, each checked by eye against the PDF page. Only
these listed strings are replaced, and each must occur exactly once on its page.

Run from the repository root:
    python src/collect/assemble_qwen_ar.py
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/joradp"
RUNS = RAW / "qwen_runs"
OUT_ROOT = RAW / "text_v2"
PAGE_SEP = "\n\f\n"

RUN_ORDER = ["2026-12-04_middle", "2026-12-04_reread_layout", "2026-12-04_reread_p10"]

# (stem, page) -> lines written by the model about its task, removed from the page
DROP_LINES = {
    ("A1988004", 3): ["هذا هو النص المكتوب بشكل حرفي وبدون أي تأثيرات مثل التنسيق أو التعليقات."],
    ("A1988004", 8): ["الحروف العربية المكتوبة في هذا العمود هي:"],
}
# (stem, page) -> (misread text, text printed on the PDF page)
# A1994020 p5: the heading of decree 94-04 was read "مذنوم"; the page prints "مرسوم".
# Without the fix the extractor does not see decree 94-04 start and adds it to 94-03.
FIX_TEXT = {
    ("A1994020", 5): [("مذنوم تشريعي رقم 94 - 04", "مرسوم تشريعي رقم 94 - 04")],
    # loi 91-29, art. 3: the print reads "تتمم ... بالمواد" (checked on the page image)
    ("A1991068", 9): [("المادة 3: تتضمن المادة 73", "المادة 3: تتمم المادة 73"),
                      ("أعلاه بالموارد 73 - 1", "أعلاه بالمواد 73 - 1")],
}
# pages_qwen_middle/A1988004/p003.txt  or  A1988004_p003.txt
PAGE_FILE = re.compile(r"(A\d{7})[/_]p(\d{3})\.txt$")


def collect_pages() -> dict[str, dict[int, tuple[str, str]]]:
    """{stem: {page number: (text, run name)}}, later runs winning."""
    pages: dict[str, dict[int, tuple[str, str]]] = {}
    for run in RUN_ORDER:
        for path in sorted((RUNS / run).rglob("*.txt")):
            match = PAGE_FILE.search(path.as_posix())
            if match:
                stem, page_no = match.group(1), int(match.group(2))
                pages.setdefault(stem, {})[page_no] = (path.read_text(encoding="utf-8"), run)

    for (stem, page_no), unwanted in DROP_LINES.items():
        text, run = pages[stem][page_no]
        lines = text.split("\n")
        for line in unwanted:
            if lines.count(line) != 1:
                raise ValueError(f"{stem} page {page_no}: expected exactly one line {line[:30]!r}")
            lines.remove(line)
        pages[stem][page_no] = ("\n".join(lines), run)

    for (stem, page_no), fixes in FIX_TEXT.items():
        text, run = pages[stem][page_no]
        for misread, printed in fixes:
            if text.count(misread) != 1:
                raise ValueError(f"{stem} page {page_no}: expected exactly one {misread!r}")
            text = text.replace(misread, printed)
            print(f"{stem} page {page_no}: {misread!r} -> {printed!r}")
        pages[stem][page_no] = (text, run)
    return pages


def main() -> int:
    for stem, by_page in sorted(collect_pages().items()):
        year = stem[1:5]
        with pymupdf.open(RAW / "pdf" / "ar" / year / f"{stem}.pdf") as doc:
            n_pages = doc.page_count
        if max(by_page) > n_pages:
            print(f"FAILED {stem}: page {max(by_page)} but the PDF has {n_pages} pages")
            return 1
        text = PAGE_SEP.join(by_page[p][0] if p in by_page else "" for p in range(1, n_pages + 1))
        dst = OUT_ROOT / "ar" / year / f"{stem}.txt"
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + ".part")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, dst)
        reread = sorted(p for p, (_, run) in by_page.items() if run != RUN_ORDER[0])
        print(f"{stem}: {n_pages} pages, {len(by_page)} with text {min(by_page)}-{max(by_page)}, "
              f"{len(text)} chars, re-read pages {reread}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
