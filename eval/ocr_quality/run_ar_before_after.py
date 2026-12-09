#!/usr/bin/env python3
"""Arabic OCR before/after: Tesseract (week 4) vs Qwen2.5-VL (week 5).

Runs ocr_eval.py on the 3 Arabic gold pages of loi 90-11 (p562, p564, p565)
for both engines, strict and with --ar-ortho, and writes 4 reports:

    eval/ocr_quality/ocr_ar_tesseract.md        eval/ocr_quality/ocr_ar_qwen.md
    eval/ocr_quality/ocr_ar_tesseract_ortho.md  eval/ocr_quality/ocr_ar_qwen_ortho.md

Usage (from the repository root, any OS, standard library only):
    python eval/ocr_quality/run_ar_before_after.py
"""
import subprocess, sys
from pathlib import Path

HERE = Path("eval/ocr_quality")
ENGINES = {
    "tesseract": "Tesseract, texte de la semaine 4 (`ocr_pages/loi_90_11_ar_p56X.txt`, "
                 "identique à `text_tesseract_baseline/ar/1990/A1990017.txt` pages 2, 4, 5).",
    "qwen": "Qwen2.5-VL-3B, pages 2, 4, 5 de `text_v2/ar/1990/A1990017.txt` "
            "(`ocr_pages/loi_90_11_ar_p56X_qwen.txt`).",
}

for engine, label in ENGINES.items():
    for suffix, flags in (("", []), ("_ortho", ["--ar-ortho"])):
        out = HERE / f"ocr_ar_{engine}{suffix}.md"
        subprocess.run([sys.executable, str(HERE / "ocr_eval.py"),
                        str(HERE / f"pages_ar_{engine}.csv"), str(out),
                        *flags, "--ocr-label", label], check=True)
        total = next(l for l in out.read_text(encoding="utf-8").splitlines() if "TOTAL" in l)
        print(f"{engine}{suffix or ' (strict)'}: {total}")
