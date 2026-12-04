"""Re-read pages where a full-width banner separates two stacked two-column blocks.

ocr_columns.py orders a page as: left column, then right column. That is wrong
when a banner ("DECRETS", "LOIS ET ORDONNANCES") cuts the page in two: the end
of the text above the banner and the start of the text below it get mixed.

For the pages listed in PAGES, this script cuts the page at the banner and reads
the blocks from top to bottom with ocr_columns.ocr_page (same Tesseract settings),
then replaces that page in data/raw/joradp/text_v2/<lang>/<year>/<stem>.txt.
Only the order of the lines changes; no word is corrected by hand.

The cuts are fractions of the page height (top and bottom of the banner),
measured on the page image and checked by eye.

Run from the repository root:
    python src/collect/reread_banner_pages.py --check   # compare only, write nothing
    python src/collect/reread_banner_pages.py
"""

from __future__ import annotations

import argparse
import collections
import os
import re
from pathlib import Path

import pymupdf

import ocr_columns as oc

PAGE_SEP = "\n\f\n"

# (lang, year, pdf file, page number starting at 1, banner top, banner bottom)
PAGES = [
    ("fr", 1988, "F1988004.pdf", 2, 0.656, 0.750),   # contents above, Law 88-07 below
    ("fr", 1990, "F1990006.pdf", 18, 0.594, 0.667),  # end of Law 90-04 above, Decree 90-49 below
]


def read_in_blocks(lang: str, year: int, file: str, page_no: int, top: float, bottom: float) -> str:
    with pymupdf.open(oc.RAW / "pdf" / lang / str(year) / file) as doc:
        img = oc.render(doc, page_no - 1)
    cuts = [0, int(img.height * top), int(img.height * bottom), img.height]
    parts = []
    for y0, y1 in zip(cuts, cuts[1:]):
        text, _, _ = oc.ocr_page(img.crop((0, y0, img.width, y1)), oc.TESSERACT_LANG[lang])
        if text.strip():
            parts.append(text.strip())
    return "\n".join(parts)


def words(text: str) -> collections.Counter:
    return collections.Counter(re.findall(r"\w+", text))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare only, write nothing")
    parser.add_argument("--out-root", help="text directory to correct (default: data/raw/joradp/text_v2)")
    args = parser.parse_args()
    out_root = oc.ROOT / args.out_root if args.out_root else oc.OUT_ROOT

    for lang, year, file, page_no, top, bottom in PAGES:
        dst = oc.out_path(out_root, lang, year, file)
        pages = dst.read_text(encoding="utf-8").split(PAGE_SEP)
        if not 1 <= page_no <= len(pages):
            print(f"FAILED {file} page {page_no}: the text file has {len(pages)} pages")
            return 1

        old = pages[page_no - 1]
        new = read_in_blocks(lang, year, file, page_no, top, bottom)
        before, after = words(old), words(new)
        lost, gained = sum((before - after).values()), sum((after - before).values())
        status = "unchanged" if old.strip() == new.strip() else ("would change" if args.check else "replaced")
        print(f"{status:12} {file} page {page_no}: {sum(before.values())} -> {sum(after.values())} words, "
              f"{lost} only in old, {gained} only in new")

        if args.check or old.strip() == new.strip():
            continue
        pages[page_no - 1] = new
        tmp = dst.with_suffix(dst.suffix + ".part")
        tmp.write_text(PAGE_SEP.join(pages), encoding="utf-8")
        os.replace(tmp, dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
