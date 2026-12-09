"""Extract text from digitally-typeset PDFs (kind=text in pdf_report).

These PDFs have embedded text — no OCR needed. We call page.get_text()
and write to text_v2/ in the same layout as ocr_columns.py so the
cleaning and extraction pipeline picks them up automatically.

For Arabic PDFs, pymupdf extracts digits in descending x-order (RTL)
instead of ascending (LTR), reversing multi-digit numbers embedded in
Arabic text.  We detect this per digit-run using character x-positions
from rawdict mode, and reverse only the corrupted runs.

Outputs:
    data/raw/joradp/text_v2/<lang>/<year>/<stem>.txt

Run from the repository root:
    python src/collect/extract_text_pdfs.py
    python src/collect/extract_text_pdfs.py --force
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd
import pymupdf

from corpus_pages import wanted_pages

# Digital PDFs whose embedded Arabic text is scrambled (legacy font encodings): get_text()
# returns unusable text, so they are read from the page image by notebooks/batch_ocr_qwen_vl.ipynb.
UNUSABLE_TEXT = {"A2005001.pdf", "A2005002.pdf", "A2010001.pdf", "A2010002.pdf", "A2015040.pdf"}

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/joradp"
REPORT = ROOT / "data/processed/pdf_report.csv"
OUT_ROOT = RAW / "text_v2"
MIN_SKIP_BYTES = 2000


def _is_digit(ch: str) -> bool:
    return ch.isdigit() or "٠" <= ch <= "٩"


def _extract_ar_page(page) -> str:
    """Extract one Arabic page, reversing descending-x digit runs."""
    raw = page.get_text("rawdict")
    block_texts: list[str] = []

    for block in raw["blocks"]:
        if block["type"] != 0:
            continue

        chars: list[tuple[str, float]] = []
        for line in block["lines"]:
            for span in line["spans"]:
                for ch in span.get("chars", []):
                    chars.append((ch["c"], ch["bbox"][0]))

        if not chars:
            continue

        result: list[str] = []
        i = 0
        n = len(chars)

        while i < n:
            c, x = chars[i]
            if _is_digit(c):
                run: list[tuple[str, float]] = [(c, x)]
                i += 1
                while i < n and _is_digit(chars[i][0]):
                    run.append(chars[i])
                    i += 1
                if len(run) >= 2:
                    xs = [r[1] for r in run]
                    if all(xs[j] >= xs[j + 1] for j in range(len(xs) - 1)):
                        result.extend(c for c, _ in reversed(run))
                    else:
                        result.extend(c for c, _ in run)
                else:
                    result.append(c)
            else:
                result.append(c)
                i += 1

        text = "".join(result).strip()
        if text:
            block_texts.append(text)

    return "\n".join(block_texts)


def extract_file(lang: str, year: int, file: str, *,
                 out_root: Path = OUT_ROOT, force: bool = False,
                 only_pages: set[int] | None = None) -> tuple[int, int, str, float]:
    """Extract one PDF. With only_pages, the other pages are written empty (page numbers stay true)."""
    src = RAW / "pdf" / lang / str(year) / file
    dst = out_root / lang / str(year) / (Path(file).stem + ".txt")

    if not force and dst.exists() and dst.stat().st_size >= MIN_SKIP_BYTES:
        return 0, 0, "skipped", 0.0

    t0 = time.time()
    pages_text = []

    with pymupdf.open(src) as doc:
        for page in doc:
            if only_pages is not None and page.number + 1 not in only_pages:
                pages_text.append("")
                continue
            if lang == "ar":
                text = _extract_ar_page(page)
            else:
                text = page.get_text()
            pages_text.append(text)

    # same page separator as ocr_columns.py: cleaning and extraction split pages on it
    full_text = "\n\f\n".join(pages_text)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(full_text, encoding="utf-8")

    return len(pages_text), len(full_text), "extracted", round(time.time() - t0, 1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract text from text PDFs")
    parser.add_argument("--force", action="store_true", help="re-extract even if .txt exists")
    parser.add_argument("--lang", choices=["fr", "ar"], help="only this language")
    parser.add_argument("--all-pages", action="store_true",
                        help="extract every page (default: only the pages listed in corpus_index.csv)")
    args = parser.parse_args()

    if not REPORT.exists():
        print(f"missing: {REPORT} — run inspect_pdfs.py first")
        return 1

    df = pd.read_csv(REPORT)
    texts = df[df.kind == "text"]
    if args.lang:
        texts = texts[texts.lang == args.lang]
    if texts.empty:
        print("no text PDF to process")
        return 0

    counts: dict[str, int] = {}
    started = time.time()

    corpus = {} if args.all_pages else {lang: wanted_pages(lang) for lang in ("fr", "ar")}

    for row in texts.itertuples():
        label = f"{row.lang} {row.year}/{Path(row.file).stem}"
        if row.file in UNUSABLE_TEXT:
            print(f"{'unusable-text':16} {label:22}")   # read from the page image instead (Qwen notebook)
            continue
        only_pages = None if args.all_pages else corpus[row.lang].get(row.file)
        if not args.all_pages and not only_pages:
            print(f"{'no-corpus-page':16} {label:22}")   # this issue holds no text of corpus_index.csv
            continue
        try:
            pages, chars, status, seconds = extract_file(
                row.lang, row.year, row.file, force=args.force, only_pages=only_pages
            )
        except Exception as exc:
            pages, chars, status, seconds = 0, 0, f"failed: {type(exc).__name__}", 0.0
        counts[status] = counts.get(status, 0) + 1
        print(f"{status:16} {label:22} {pages:>3} pages {chars:>8} chars {seconds:>6.1f}s")

    elapsed = time.time() - started
    print(f"\n{counts}")
    print(f"total {elapsed:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
