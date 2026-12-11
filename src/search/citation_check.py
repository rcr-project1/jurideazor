"""W2 — إيجاد الاستشهادات في إجابة، والتحقق من كل واحد مقابل ما أُعطي للنموذج."""
import re

# توحيد الشرطات والمسافات الخاصة التي قد يكتبها النموذج
DASHES = dict.fromkeys(map(ord, "‐‑‒–—−"), "-")
SPACES = dict.fromkeys(map(ord, "    "), " ")

LAW = r"(\d{2}-\d{2,3})"
ART = r"(\d+(?:-\d+)?(?:\s*(?:bis|ter|quater|مكرر)(?:\s+\d+)?)?)"
# أشكال الاستشهاد: الصيغ الجديدة، ثم الصيغ الأخرى
PATTERNS = [
    (
        "new_format",
        re.compile(
            r"\[(?:loi|ordonnance|décret législatif)\s+"
            + LAW
            + r"[^\]]*?,\s*art\.\s*"
            + ART
            + r"\s*,"
        ),
    ),
    (
        "new_format_ar",
        re.compile(
            r"\[(?:القانون|الأمر|المرسوم التشريعي)\s+"
            + LAW
            + r"[^\]]*?،\s*المادة\s*"
            + ART
            + r"\s*،"
        ),
    ),
    (
        "law_then_article",
        re.compile(
            r"(?:loi|ordonnance|décret)(?:\s+n°)?\s*"
            + LAW
            + r"\s*,?\s*(?:de\s+l')?art(?:icle|\.)\s*"
            + ART,
            re.I,
        ),
    ),
    (
        "article_then_law",
        re.compile(
            r"art(?:icle|\.)\s*"
            + ART
            # ")" or "[" ends the article's group: "(article 8) [loi 90-11" is not 90-11 art. 8,
            # but "article 41 (loi 90-11)" is.
            + r"[^.;\n\]\[)]{0,30}?(?:loi|ordonnance|décret)(?:\s+n°)?\s*"
            + LAW,
            re.I,
        ),
    ),
    (
        "ar_article_then_law",
        re.compile(
            r"المادة\s*"
            + ART
            + r"\s*من\s*(?:القانون|الأمر|المرسوم التشريعي)\s*(?:رقم\s*)?"
            + LAW
        ),
    ),
]

# في هذه الأنماط يأتي رقم القانون قبل رقم المادة
LAW_FIRST = {"new_format", "new_format_ar", "law_then_article"}

PASSAGE = re.compile(r"[【\[]\s*Passage\s*(\d+)\s*[】\]]", re.I)
# A bare "article 73" keeps its full number (73-1, 56 bis 2) but gets no law: guessing the law
# from the nearest law named in the answer was measured as unreliable (amending law named next
# to the article it modifies, Arabic citations where the law comes after the article).
BARE_ARTICLE = re.compile(r"(?:art(?:icle|\.)|المادة)\s*" + ART, re.I)

# سطر علاقة في سياق الغراف، مثل:
# Loi 91-29 art. 3 --completes--> loi 90-11 art. 73-1
ARROW = re.compile(r"\s*--[a-z_]+-->\s*", re.I)
GRAPH_SIDE = re.compile(
    r"(?:loi|ordonnance|décret)\s+(\d{2}-\d{2,3})\s+art\.\s*"
    r"([0-9][0-9a-z\-]*(?:\s*,\s*[0-9][0-9a-z\-]*)*)",
    re.I,
)


def normalize(text):
    """يوحّد الشرطات والمسافات الخاصة قبل البحث عن الاستشهادات."""
    return text.translate(DASHES).translate(SPACES)


def norm_article(article):
    """يوحّد كتابة رقم المادة للمقارنة."""
    return re.sub(
        r"\s+",
        " ",
        str(article).replace("مكرر", "bis"),
    ).strip().lower()


def graph_refs(graph_context):
    """يعيد أزواج (رقم القانون، رقم المادة) الواردة في علاقات الغراف."""
    refs = set()

    for line in normalize(graph_context or "").splitlines():
        if "-->" not in line:
            continue

        for side in ARROW.split(line):
            for law, articles in GRAPH_SIDE.findall(side):
                for article in articles.split(","):
                    refs.add((law, norm_article(article)))

    return refs


def extract_citations(answer):
    """يستخرج الاستشهادات المعروفة من نص الإجابة."""
    text = normalize(answer)
    found = []
    spans = []

    for style, pattern in PATTERNS:
        for match in pattern.finditer(text):
            # لا نحتسب الاستشهاد نفسه مرتين
            if any(start <= match.start() < end for start, end in spans):
                continue

            if style in LAW_FIRST:
                law, article = match.group(1), match.group(2)
            else:
                law, article = match.group(2), match.group(1)

            found.append(
                {
                    "style": style,
                    "law": law,
                    "article": norm_article(article),
                    "text": match.group(0),
                }
            )
            spans.append(match.span())

    for match in PASSAGE.finditer(text):
        found.append(
            {
                "style": "passage_number",
                "passage": int(match.group(1)),
                "text": match.group(0),
            }
        )
        spans.append(match.span())

    # Bracket citations: a prose mention right before one of them with the same article
    # ("(article 1) [loi 90-03 ..., art. 1, ...]") is the same citation, not a second one.
    brackets = [(c["text"], c["article"]) for c in found if c["style"] in ("new_format", "new_format_ar")]
    bracket_starts = [(m.start(), art) for m in re.finditer(r"\[", text)
                      for t, art in brackets if text.startswith(t, m.start())]

    for match in BARE_ARTICLE.finditer(text):
        if any(start <= match.start() < end for start, end in spans):
            continue
        article = norm_article(match.group(1))
        if any(0 <= pos - match.end() <= 60 and art == article for pos, art in bracket_starts):
            continue
        found.append(
            {
                "style": "article_without_law",
                "article": article,
                "text": match.group(0),
            }
        )

    return found


def check_citations(answer, allowed, passages=None):
    """
    allowed: قاموس {(law, article): origin}.
             origin يكون passage أو graph أو rule.
    passages: قائمة أزواج (law, article) بترتيب المقاطع المعطاة،
              لتفسير صيغة 【Passage n】.
    """
    allowed = {
        (law, norm_article(article)): origin
        for (law, article), origin in allowed.items()
    }

    result = {
        "citations": [],
        "valid": 0,
        "outside": 0,
        "unresolved": 0,
    }

    for citation in extract_citations(answer):
        if (
            citation["style"] == "passage_number"
            and passages
            and 1 <= citation["passage"] <= len(passages)
        ):
            law, article = passages[citation["passage"] - 1]
            citation["law"] = law
            citation["article"] = norm_article(article)

        if "law" not in citation:
            citation["status"] = "unresolved"
        elif (citation["law"], citation["article"]) in allowed:
            citation["status"] = "valid"
            citation["origin"] = allowed[
                (citation["law"], citation["article"])
            ]
        else:
            citation["status"] = "outside"

        result[citation["status"]] += 1
        result["citations"].append(citation)

    result["has_citation"] = result["valid"] + result["outside"] > 0
    return result