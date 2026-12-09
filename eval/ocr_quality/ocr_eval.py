#!/usr/bin/env python3
"""OCR vs transcription manuelle : WER, CER, digit error rate, erreurs numeriques.

Usage:
    python eval/ocr_quality/ocr_eval.py eval/ocr_quality/pages.csv [sortie.md] [--ar-ortho] [--ocr-label TEXT]

--ocr-label TEXT (optional): describes the OCR files in the report header.
Default: the week 4 Tesseract description.

--ar-ortho (optional, Arabic only): also folds spelling variants that the
1990 print and a modern OCR write differently (أ إ آ -> ا, ى -> ي, ة -> ه),
on both the gold and the OCR side. Off by default, so the default numbers
are unchanged. Digits are not affected.

pages.csv columns:
    doc,page,gold,ocr,lang
    lang = fr | ar (default: fr)
"""
import csv, re, sys, unicodedata, difflib
from pathlib import Path

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩",
                          "0123456789")
AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
AR_ORTHO = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})
AR_ORTHO_ON = False  # set by --ar-ortho
OCR_LABEL = "sortie de `text_v2/` (Tesseract avec détection colonne)."  # --ocr-label


def norm(t, lang="fr"):
    t = unicodedata.normalize("NFKC", t)
    t = t.translate(str.maketrans({"‘": "'", "’": "'",
                                   "“": '"', "”": '"',
                                   "—": "-", "–": "-",
                                   "−": "-"}))
    if lang == "ar":
        t = t.translate(AR_DIGITS)
        t = AR_DIACRITICS.sub("", t)
        t = t.replace("ـ", "")
        if AR_ORTHO_ON:
            t = t.translate(AR_ORTHO)
    # Hyphenation at line break: "indeter-\nminee" -> "indeterminee"
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)
    # Intra-word hyphenation on the same line: "indeter-minee" -> "indeterminee"
    # BUT preserve hyphens in numbers: "90-11", "22-16", "88-07"
    t = re.sub(r"(?<=[a-zA-ZÀ-ɏ])-(?=[a-zA-ZÀ-ɏ])", "", t)
    return re.sub(r"\s+", " ", t).strip()


HEADER_FR = re.compile(
    r"JOURNAL OFFICIEL|ALGERIENNE|DEMOCRATIQUE|POPULAIRE"
    r"|^\W*\d{3}\W*$"
    r"|^\W*\d{1,2}\s+\w+\s+\d{4}\W*$"
)
HEADER_AR = re.compile(
    r"الجريدة\s+الرسمية"
    r"|الجمهورية\s+الجزائرية"
    r"|الديمقراطية\s+الشعبية"
    r"|^\W*\d{3}\W*$"
)


def strip_headers(t, lang="fr"):
    pat = HEADER_AR if lang == "ar" else HEADER_FR
    return "\n".join(l for l in t.splitlines() if not pat.search(l.strip()))


def words(t, lang="fr"):
    if lang == "ar":
        return re.findall(r"[\w']+", norm(t, lang))
    return re.findall(r"[\w']+", norm(t, lang))


def nums(ws):
    return [w for w in ws if re.search(r"\d", w)]


def arts(t, lang="fr"):
    if lang == "ar":
        return re.findall(r"(?:الماد[ةهّْ]*)\s*(\d+)", norm(t, lang))
    return re.findall(r"[AÂ]rt\.?\s*(\d+)", norm(t, lang))


def mixed(w):
    scripts = set()
    for c in w:
        if c.isalpha():
            scripts.add(unicodedata.name(c, "?").split()[0])
    return len(scripts) > 1


def diff(g, o):
    sm = difflib.SequenceMatcher(None, g, o, autojunk=False)
    S = D = I = 0
    errs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        a, b = i2 - i1, j2 - j1
        S += min(a, b)
        D += max(a - b, 0)
        I += max(b - a, 0)
        errs.append((" ".join(g[max(0, i1 - 3):i1]),
                     " ".join(g[i1:i2]) or "∅",
                     " ".join(o[j1:j2]) or "∅", tag))
    return S, D, I, errs


def digit_error_rate(ref_text, hyp_text):
    """Character-level digit error rate.

    Extracts all digit characters from both texts, then computes
    edit distance on the digit sequences.
    Returns (errors, total_ref_digits).
    """
    ref_digits = re.sub(r"\D", "", ref_text)
    hyp_digits = re.sub(r"\D", "", hyp_text)
    if not ref_digits:
        return 0, 0
    s, d, i, _ = diff(list(ref_digits), list(hyp_digits))
    return s + d + i, len(ref_digits)


def main(csv_path, out=None):
    if out is None:
        out = "eval/ocr_quality/ocr_quality_check.md"
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    T = dict(w=0, we=0, c=0, ce=0, n=0, ne=0, a=0, ae=0, d=0, de=0)
    summary, details = [], []

    for r in rows:
        lang = r.get("lang", "fr").strip()
        gold_raw = Path(r["gold"]).read_text(encoding="utf-8")
        ocr_raw = Path(r["ocr"]).read_text(encoding="utf-8").strip("\f\n ")
        if "\f" in ocr_raw:
            ocr_raw = ocr_raw.split("\f")[int(r["page"]) - 1]
        gold_clean = strip_headers(gold_raw, lang)
        ocr_clean = strip_headers(ocr_raw, lang)

        g = words(gold_clean, lang)
        o = words(ocr_clean, lang)
        S, D, I, errs = diff(g, o)

        gc = list(norm(gold_clean, lang))
        oc = list(norm(ocr_clean, lang))
        cS, cD, cI, _ = diff(gc, oc)

        nS, nD, nI, nerrs = diff(nums(g), nums(o))
        aS, aD, aI, _ = diff(arts(gold_clean, lang), arts(ocr_clean, lang))

        gold_normed = norm(gold_clean, lang)
        ocr_normed = norm(ocr_clean, lang)
        d_err, d_total = digit_error_rate(gold_normed, ocr_normed)

        we = S + D + I
        ce = cS + cD + cI
        ne = nS + nD + nI
        ae = aS + aD + aI

        T["w"] += len(g)
        T["we"] += we
        T["c"] += len(gc)
        T["ce"] += ce
        T["n"] += len(nums(g))
        T["ne"] += ne
        T["a"] += len(arts(gold_clean, lang))
        T["ae"] += ae
        T["d"] += d_total
        T["de"] += d_err

        der_str = f"{d_err}/{d_total}" if d_total else "—"
        der_pct = f" ({d_err/d_total:.1%})" if d_total else ""

        summary.append(
            f"| {r['doc']} | {r['page']} | {lang.upper()} | {len(g)} | {we} "
            f"| {we/len(g):.2%} | {ce/len(gc):.2%} "
            f"| {der_str}{der_pct} | {ne}/{len(nums(g))} | {ae}/{len(arts(gold_clean, lang))} |"
        )

        bad = [w for w in o if mixed(w)]
        details.append(
            f"\n## {r['doc']} — page {r['page']} ({lang.upper()})\n"
            f"**Erreurs mots** (contexte | gold → OCR)\n" +
            "\n".join(f"- `{c}` | **{a}** → **{b}** ({t})" for c, a, b, t in errs) +
            f"\n\n**Erreurs numériques (tokens)** : " +
            (", ".join(f"{a}→{b}" for _, a, b, _ in nerrs) or "aucune") +
            f"\n\n**Digit error rate** : {der_str}{der_pct}" +
            f"\n\n**Mots à scripts mélangés (homoglyphes)** : {bad or 'aucun'}\n"
        )

    # Build totals
    t_der = f"{T['de']}/{T['d']}" if T["d"] else "—"
    t_der_pct = f" ({T['de']/T['d']:.1%})" if T["d"] else ""

    md = [
        "# OCR quality check — JORADP",
        "",
        "## Méthodologie",
        "",
        "- **Échantillon :** pages extraites du JORADP (Journal Officiel), "
        "scannées (PDF images).",
        "- **Référence (gold) :** transcription manuelle à partir "
        "de l'image du PDF, fautes d'origine conservées.",
        "- **OCR comparé :** " + OCR_LABEL,
        "- **Normalisation (identique des deux côtés) :** apostrophes et "
        "tirets unifiés, césures de fin de ligne recollées, "
        "espaces normalisées. Les tirets dans les numéros (90-11, 22-16) "
        "sont **préservés**.",
        "- **Normalisation arabe :** chiffres arabes (٠-٩) "
        "convertis en 0-9, diacritiques retirés, tatweel retiré."
        + (" **Option `--ar-ortho` active :** أ إ آ → ا, ى → ي, ة → ه "
           "(des deux côtés)." if AR_ORTHO_ON else ""),
        "- **Métriques :**",
        "  - **WER** (Word Error Rate) : mots erronés / mots gold "
        "(tokens `[\\w']+`, erreurs = S+D+I via difflib)",
        "  - **CER** (Character Error Rate) : caractères erronés / "
        "caractères gold",
        "  - **Digit Error Rate** : edit distance sur la séquence de "
        "chiffres seuls (caractère par caractère, indépendant "
        "de la position dans le mot)",
        "  - **Chiffres faux** : tokens contenant un chiffre erroné "
        "(niveau mot, complément du digit error rate)",
        "  - **N° d'articles faux** : numéros d'articles mal lus "
        "(Art. N pour FR, المادة N pour AR)",
        "- **Fichiers gold :** `eval/ocr_quality/gold/`",
        "- **Fichiers OCR :** `eval/ocr_quality/ocr_pages/`",
        "",
        "## Résultats",
        "",
        "| Fichier | Page | Langue | Mots gold | Mots faux | WER | CER "
        "| Digit Error Rate | Chiffres faux | N° art. faux |",
        "|---|---|---|---|---|---|---|---|---|---|",
        *summary,
        f"| **TOTAL** | | | {T['w']} | {T['we']} | **{T['we']/T['w']:.2%}** "
        f"| **{T['ce']/T['c']:.2%}** | **{t_der}{t_der_pct}** "
        f"| **{T['ne']}/{T['n']}** | **{T['ae']}/{T['a']}** |",
        "",
        *details,
    ]

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("\n".join(md), encoding="utf-8")
    print(f"écrit : {out}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--ar-ortho" in args:
        args.remove("--ar-ortho")
        AR_ORTHO_ON = True
    if "--ocr-label" in args:
        i = args.index("--ocr-label")
        OCR_LABEL = args[i + 1]
        del args[i:i + 2]
    main(*args)
