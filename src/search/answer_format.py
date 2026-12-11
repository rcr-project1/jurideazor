"""Week 6, step 1: the imposed answer format (a)-(d) and the versions block.

The model must answer with four marked sections; this module writes the
instruction, writes the versions the engine knows about, and reads back the
sections of the answer. Parsing never raises: a malformed answer is reported
through "missing", never through an exception.

Nothing here imports a teammate's module: the sentinel and the repealed
statuses are copied, and a test checks they still match engine.py.
"""
import re
import unicodedata

PROMPT_VERSION = "w6-abcd-1"

SECTIONS = ("a", "b", "c", "d")

OUT_OF_SCOPE_SENTINEL = "__HORS_CONTEXTE__"

# Same values as engine.REPEALED_STATUSES (checked by a test, engine.py is read-only).
REPEALED_STATUSES = ("repealed", "abrogated", "abrogé", "abroge")

_EDITION_LABELS = {"ar": "arabe", "fr": "francais"}

# Line starts only: "(a)" ... "(d)", with the Markdown the model usually writes
# around them: "**(a)", "### (a)", "- (a)", "> (a)". The Arabic letters are
# accepted as aliases. A bare "a)" is NOT a marker: legal text uses "a) ... b)"
# as enumerations inside a sentence, and that must not create sections.
MARKER = re.compile(
    r"^[ \t]*(?:[#>_*\-]+[ \t]*)*\(([abcdأابجد])\)[ \t]*(?:\*\*|__)?",
    re.I | re.M,
)

# Arabic marker letters -> the Latin ones, so sections stay keyed a/b/c/d.
_MARKER_ALIASES = {"أ": "a", "ا": "a", "ب": "b", "ج": "c", "د": "d"}

FR_LIMITS = (
    "Règles : si un article a un écart entre l'édition arabe et l'édition "
    "française, la confiance ne peut pas être elevee et les deux valeurs sont "
    "données ; un article ABROGÉ n'est jamais présenté comme en vigueur ; si "
    "les passages ne permettent pas de répondre, dis-le en (a) et mets la "
    "confiance à faible."
)

FORMAT_INSTRUCTION = (
    "Réponds avec exactement quatre sections, chacune commençant sur sa propre "
    "ligne par le marqueur indiqué :\n"
    "(a) Réponse courte : la réponse en une ou deux phrases.\n"
    "(b) Explication : langage simple ; chaque phrase est suivie de sa citation, "
    "dans le format exact de « Références des passages ».\n"
    "(c) Articles cités et version : une ligne par article ; d'abord la citation "
    "au format exact, puis sa version copiée de « Versions des articles ».\n"
    "(d) Confiance et limites : le premier mot est exactement elevee, moyenne ou "
    "faible, puis les limites de la réponse.\n"
    + FR_LIMITS
)

FORMAT_INSTRUCTION_AR = (
    "أجب بأربعة أقسام بالضبط، كل قسم يبدأ في سطر مستقل بالعلامة المحددة:\n"
    "(a) الجواب المختصر: الجواب في جملة أو جملتين.\n"
    "(b) الشرح: بلغة بسيطة، وكل جملة تتبعها استشهادها بالشكل الدقيق المذكور في "
    "« Références des passages ».\n"
    "(c) المواد المستشهد بها ونسختها: سطر لكل مادة، أولا الاستشهاد بالشكل الدقيق، "
    "ثم نسختها منقولة من « Versions des articles ».\n"
    "(d) درجة الثقة والحدود: الكلمة الأولى بالضبط مرتفعة أو متوسطة أو ضعيفة، "
    "ثم حدود الجواب.\n"
    "قواعد: إذا كانت هناك فجوة بين النسخة العربية والنسخة الفرنسية لمادة ما، "
    "فلا يمكن أن تكون الثقة مرتفعة ويجب ذكر القيمتين ؛ المادة الملغاة لا تُعرض "
    "أبدا كأنها سارية ؛ إذا لم تسمح المقاطع بالإجابة فاذكر ذلك في (a) وضع "
    "الثقة ضعيفة."
)

# Keys are normalised (no accent, no case): _normalise_token turns "ÉLEVÉE",
# "Élevée" and "elevee" into "elevee" before the lookup.
_CONFIDENCE_LABELS = {
    "elevee": "elevee",
    "moyenne": "moyenne",
    "faible": "faible",
    "مرتفعة": "elevee",
    "متوسطة": "moyenne",
    "ضعيفة": "faible",
}

# Section labels the model is asked to write; removed before reading the content
# so that "(d) Confiance et limites : moyenne ..." gives the word "moyenne".
_LABELS = {
    "a": ("réponse courte", "reponse courte", "الجواب المختصر"),
    "b": ("explication", "الشرح"),
    "c": ("articles cités et version", "articles cités et versions",
          "articles cites et version", "articles cites et versions",
          "articles cités", "articles cites",
          "المواد المستشهد بها ونسختها", "المواد المستشهد"),
    "d": ("confiance et limites", "درجة الثقة والحدود"),
}


def format_versions_block(versions_conflicts) -> str:
    """One model-readable line per article, using only fields the entry really has."""
    lines = []

    for entry in versions_conflicts or []:
        law = entry.get("law") or "?"
        article = entry.get("article") or "?"
        head = f"loi {law}, art. {article}"
        conflict = entry.get("conflict")
        status = entry.get("status")

        if conflict == "repealed":
            source = entry.get("source") or "texte abrogeant inconnu"
            lines.append(f"{head} : ABROGE ({source}) - "
                         "ne pas presenter comme en vigueur")
            continue

        if conflict == "divergence_ar_fr":
            values = entry.get("values") or {}
            edition = _EDITION_LABELS.get(
                entry.get("reference_edition"), entry.get("reference_edition")
            ) or "inconnue"
            prefix = ""
            if status in REPEALED_STATUSES:
                prefix = "ABROGE - ne pas presenter comme en vigueur ; "
            lines.append(
                f"{head} : {prefix}ecart AR/FR : "
                f"arabe « {values.get('ar') or 'valeur inconnue'} », "
                f"francais « {values.get('fr') or 'valeur inconnue'} », "
                f"edition de reference : {edition}"
            )
            continue

        version = entry.get("version")
        if version:
            date = entry.get("date") or "date inconnue"
            source = entry.get("source") or "texte source inconnu"
            lines.append(f"{head} : version {version} du {date} ({source}), "
                         f"statut {status or 'inconnu'}")
            continue

        if status in (None, "no_history"):
            lines.append(f"{head} : texte initial, "
                         "aucune modification connue dans le corpus")
        else:
            lines.append(f"{head} : statut {status}, version inconnue")

    if not lines:
        return "(aucune version connue du moteur pour cette question)"
    return "\n".join(lines)


def format_instruction(lang: str = "fr") -> str:
    """The instruction for the answer language (Arabic only when lang == "ar")."""
    return FORMAT_INSTRUCTION_AR if lang == "ar" else FORMAT_INSTRUCTION


def _clean(text: str) -> str:
    """Drop the Markdown decoration the model wraps sections in (* _ `) + spaces."""
    return (text or "").strip().strip("*_`").strip()


def _normalise_token(token: str) -> str:
    """Lower-case, accent-free, punctuation-free form of one word."""
    token = (token or "").strip().strip("*_`\"'«»()[].,;:—–-")
    # Arabic diacritics (harakat) and tatweel carry no meaning for the lookup.
    token = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", token)
    token = unicodedata.normalize("NFKD", token)
    token = "".join(ch for ch in token if not unicodedata.combining(ch))
    return token.casefold().strip()


def _confidence_level(section: str) -> str | None:
    """First word of section (d), normalised, or None if it is not one of the three."""
    text = _clean(section)
    if not text:
        return None
    first = re.split(r"[\s,;:.()«»،؛—–\[\]]+", text, maxsplit=1)[0]
    return _CONFIDENCE_LABELS.get(_normalise_token(first))


def _strip_label(letter: str, content: str) -> str:
    """Drop "Réponse courte :" / "الجواب المختصر :" when the model writes it."""
    content = _clean(content)
    labels = {label.casefold() for label in _LABELS.get(letter, ())}

    head, separator, rest = content.partition(":")
    if separator and _clean(head).casefold() in labels:
        return _clean(rest)

    # Heading style: the label is the whole first line ("### (a) Réponse courte").
    first, separator, rest = content.partition("\n")
    if separator and _clean(first).casefold() in labels:
        return _clean(rest)

    return content


def _label_key(text: str) -> str:
    """Accent- and case-free key of a label, or of the start of a section text."""
    text = _clean(text)
    text = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^\w\s]", " ", text)  # drops "**", ":", "،", "[", ...
    return re.sub(r"\s+", " ", text).casefold().strip()


def _starts_with_label(letter: str, content: str) -> bool:
    """True when the text right after the marker begins with this section's label."""
    key = _label_key(content)
    return any(key.startswith(_label_key(label)) for label in _LABELS.get(letter, ()))


def _marker_candidates(text: str):
    """(start, end, letter, content) for every "(a)"-shaped marker, in order."""
    matches = list(MARKER.finditer(text))
    candidates = []

    for index, marker in enumerate(matches):
        raw = marker.group(1)
        letter = _MARKER_ALIASES.get(raw, raw.lower())
        stop = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        candidates.append(
            (marker.start(), marker.end(), letter, text[marker.end():stop])
        )

    return candidates


def _choose_markers(candidates):
    """One marker per section: the first one carrying the section's label, else the
    first plain one. Also reports whether the four chosen markers are in order."""
    chosen = {}

    for letter in SECTIONS:
        same = [item for item in candidates if item[2] == letter]
        labelled = [item for item in same if _starts_with_label(letter, item[3])]
        pick = (labelled or same)[:1]
        if pick:
            chosen[letter] = pick[0]

    in_order = True
    previous = -1
    for letter in SECTIONS:
        item = chosen.get(letter)
        if not item:
            continue
        if item[0] <= previous:
            in_order = False
        previous = item[0]

    return chosen, in_order


def is_refusal(answer) -> bool:
    """The out-of-scope refusal word, also when Markdown removed its underscores.

    "__HORS_CONTEXTE__" is bold in Markdown, so a model can write "HORS_CONTEXTE".
    """
    text = (answer or "").strip().strip("\"'`*«» _").strip()
    return text.upper() == OUT_OF_SCOPE_SENTINEL.strip("_")


def parse_answer_sections(answer: str) -> dict:
    """Read the four sections of an answer; report what is missing, never raise."""
    text = (answer or "").strip()

    if is_refusal(text):
        return {"out_of_scope": True, "complete": False, "missing": []}

    chosen, in_order = _choose_markers(_marker_candidates(text))

    # Only the chosen markers delimit sections: a "(a)" from a lettered list stays
    # inside the text of the section it belongs to.
    ordered = sorted(chosen.values())
    found: dict[str, str] = {}

    for index, (_, end, letter, _) in enumerate(ordered):
        stop = ordered[index + 1][0] if index + 1 < len(ordered) else len(text)
        found[letter] = _strip_label(letter, text[end:stop])

    missing = [letter for letter in SECTIONS if not found.get(letter)]
    if not in_order:
        missing.append("order")

    confidence = found.get("d", "")

    return {
        "out_of_scope": False,
        "short": found.get("a", ""),
        "explanation": found.get("b", ""),
        "citations": found.get("c", ""),
        "confidence": confidence,
        "confidence_level": _confidence_level(confidence),
        "missing": missing,
        "complete": not missing,
    }
