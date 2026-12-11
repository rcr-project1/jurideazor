"""Week 6, step 1: answer format (a)-(d), versions block, sections in the trace.

No API call: the model is a fake call_llm monkeypatched on the pipeline module.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src" / "search"))

import answer_format  # noqa: E402
import engine  # noqa: E402
from src.search import graph_rag_compare  # noqa: E402
from src.search import llm_cache  # noqa: E402
from src.search import pipeline as pipeline_module  # noqa: E402
from src.search.pipeline import LegalRAGPipeline  # noqa: E402

ESSAI_QUESTION = "Quelle est la durée maximale de la période d'essai ?"

FR_ANSWER = """(a) Réponse courte : la période d'essai est de six (06) mois.
(b) Explication : la loi fixe six mois [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
(c) Articles cités et version : [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990] — ecart AR/FR (six mois en arabe, dix mois en francais).
(d) Confiance et limites : moyenne, car les éditions arabe et française divergent."""

AR_ANSWER = """(a) الجواب المختصر : مدة فترة التجربة ستة (06) أشهر.
(b) الشرح : القانون يحدد ستة أشهر [القانون 90-11 المؤرخ في 21/04/1990، المادة 18، ج.ر عدد 17/1990].
(c) المواد المستشهد بها ونسختها : [القانون 90-11 المؤرخ في 21/04/1990، المادة 18، ج.ر عدد 17/1990].
(d) درجة الثقة والحدود : متوسطة، لاختلاف النسختين العربية والفرنسية."""

# The four Markdown styles the model really writes (all four sections present).
BOLD_ANSWER = """**(a) Réponse courte** : la période d'essai est de six (06) mois.
**(b) Explication** : la loi fixe six mois [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
**(c) Articles cités et version** : [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990] — ecart AR/FR.
**(d) Confiance et limites** : **Élevée** — sous réserve de l'écart AR/FR."""

HEADING_ANSWER = """### (a) Réponse courte
La période d'essai est de six (06) mois.
### (b) Explication
La loi fixe six mois [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
### (c) Articles cités et version
[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990] — ecart AR/FR.
### (d) Confiance et limites
Moyenne, car les éditions arabe et française divergent."""

LIST_ANSWER = """- (a) Réponse courte : la période d'essai est de six (06) mois.
- (b) Explication : la loi fixe six mois [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
- (c) Articles cités et version : [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
- (d) Confiance et limites : moyenne, car les éditions divergent."""

QUOTE_ANSWER = """> __(a) Réponse courte__ : la période d'essai est de six (06) mois.
> __(b) Explication__ : la loi fixe six mois [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
> __(c) Articles cités et version__ : [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].
> __(d) Confiance et limites__ : ÉLEVÉE, sous réserve de l'écart AR/FR."""

# A lettered list inside (b) looks exactly like the section markers.
LETTERED_LIST_ANSWER = """**(a) Réponse courte** : le CDD est autorisé dans 5 cas.
**(b) Explication** : l'article 12 prévoit les cas suivants :
- (a) exécution d'un contrat de travaux ;
- (b) remplacement d'un titulaire ;
- (c) travaux périodiques ;
**(c) Articles cités et version** : [loi 90-11, art. 12] — version v2.
**(d) Confiance et limites** : élevée — liste complète."""

AR_LETTERED_LIST_ANSWER = """**(أ) الجواب المختصر** : العقد محدد المدة مسموح في 5 حالات.
**(ب) الشرح** : المادة 12 تنص على الحالات التالية :
- (أ) تنفيذ عقد أشغال ؛
- (ب) استخلاف صاحب منصب ؛
- (ج) أشغال دورية ؛
**(ج) المواد المستشهد بها ونسختها** : [القانون 90-11، المادة 12].
**(د) درجة الثقة والحدود** : مرتفعة — قائمة كاملة."""

ARABIC_LETTERS_ANSWER = """(أ) الجواب المختصر : مدة فترة التجربة ستة (06) أشهر.
(ب) الشرح : القانون يحدد ستة أشهر [القانون 90-11 المؤرخ في 21/04/1990، المادة 18].
(ج) المواد المستشهد بها ونسختها : [القانون 90-11 المؤرخ في 21/04/1990، المادة 18].
(د) درجة الثقة والحدود : متوسطة، لاختلاف النسختين."""

VERSIONS = [
    {"law": "90-11", "article": "73", "version": "v2", "date": "1991-12-21",
     "source": "loi-91-29", "status": "modified", "rule": "R9", "conflict": None},
    {"law": "90-11", "article": "22", "version": "v2", "date": "1997-01-11",
     "source": "ordonnance-97-03", "status": "repealed", "rule": "R3",
     "conflict": "repealed"},
    {"law": "90-11", "article": "18", "version": None, "date": None, "source": None,
     "status": "no_history", "rule": "R12", "conflict": "divergence_ar_fr",
     "values": {"ar": "six (06) mois", "fr": "dix (10) mois"},
     "reference_edition": "ar"},
    {"law": "90-11", "article": "87", "version": None, "date": None, "source": None,
     "status": "no_history", "rule": None, "conflict": None},
]


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    # Temp cache: tests must never write into the committed data/llm_cache/.
    return LegalRAGPipeline(
        cache_path=tmp_path_factory.mktemp("cache") / "responses.jsonl"
    )


@pytest.fixture
def fresh_cache(pipeline, tmp_path):
    """A fake answer must reach the model: no hit from an earlier answer."""
    pipeline.llm_cache = llm_cache.LLMCache(
        tmp_path / "responses.jsonl", mode="refresh"
    )
    return pipeline


def fake_llm(answer):
    """Stand-in for graph_rag_compare.call_llm: (answer, finish_reason), no network."""
    def call(messages, model=None):
        call.messages = messages
        return answer, "stop"
    return call


# --- parse_answer_sections -------------------------------------------------

def test_well_formed_french_answer_is_complete():
    sections = answer_format.parse_answer_sections(FR_ANSWER)
    assert sections["complete"] is True
    assert sections["missing"] == []
    assert sections["confidence_level"] == "moyenne"
    assert sections["short"].startswith("la période d'essai est de six")
    assert "art. 18" in sections["citations"]


def test_well_formed_arabic_answer_is_complete():
    sections = answer_format.parse_answer_sections(AR_ANSWER)
    assert sections["complete"] is True
    assert sections["missing"] == []
    assert sections["confidence_level"] == "moyenne"
    assert sections["short"].startswith("مدة فترة التجربة")


def test_answer_missing_citation_section():
    answer = "\n".join(line for line in FR_ANSWER.splitlines()
                       if not line.startswith("(c)"))
    sections = answer_format.parse_answer_sections(answer)
    assert sections["complete"] is False
    assert sections["missing"] == ["c"]


def test_out_of_scope_answer_is_flagged():
    sections = answer_format.parse_answer_sections("__HORS_CONTEXTE__")
    assert sections["out_of_scope"] is True
    assert sections["complete"] is False
    assert sections["missing"] == []


def test_unknown_confidence_is_reported_as_none():
    answer = FR_ANSWER.replace("(d) Confiance et limites : moyenne",
                               "(d) Confiance et limites : peut-être")
    assert answer_format.parse_answer_sections(answer)["confidence_level"] is None


def test_duplicated_markers_do_not_erase_the_first_section():
    answer = FR_ANSWER + "\n(a) Réponse courte : doublon."
    assert answer_format.parse_answer_sections(answer)["short"].startswith(
        "la période d'essai"
    )


@pytest.mark.parametrize(
    "answer",
    [BOLD_ANSWER, HEADING_ANSWER, LIST_ANSWER, QUOTE_ANSWER, ARABIC_LETTERS_ANSWER],
    ids=["bold", "heading", "list", "quote", "arabic-letters"],
)
def test_the_markdown_marker_styles_are_parsed(answer):
    """Bold, heading, list item, quote and Arabic letters all mark a real section."""
    sections = answer_format.parse_answer_sections(answer)
    assert sections["complete"] is True, sections["missing"]
    assert sections["missing"] == []


def test_bold_accented_confidence_is_normalised():
    """(d) with "**Élevée**" must give "elevee", not None."""
    sections = answer_format.parse_answer_sections(BOLD_ANSWER)
    assert sections["confidence_level"] == "elevee"
    assert sections["confidence"].startswith("Élevée")


def test_plain_letters_in_parentheses_do_not_create_sections():
    """"a) ... b) ..." inside section (b) is text, not four new sections."""
    answer = FR_ANSWER.replace(
        "la loi fixe six mois [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990].",
        "deux cas sont prévus :\na) le contrat de travail\nb) la convention collective.",
    )
    sections = answer_format.parse_answer_sections(answer)

    assert sections["complete"] is True
    assert sections["missing"] == []
    assert "a) le contrat de travail" in sections["explanation"]
    assert "b) la convention collective" in sections["explanation"]

    bare = "a) le contrat\nb) la convention\nc) l'accord\nd) l'usage"
    assert answer_format.parse_answer_sections(bare)["missing"] == ["a", "b", "c", "d"]


def test_lettered_list_inside_explanation_does_not_split_sections():
    """(a)/(b)/(c) list items inside (b) stay inside the explanation."""
    sections = answer_format.parse_answer_sections(LETTERED_LIST_ANSWER)

    assert sections["complete"] is True
    assert sections["missing"] == []
    assert sections["explanation"].startswith("l'article 12 prévoit les cas suivants")
    for item in ("(a) exécution d'un contrat de travaux",
                 "(b) remplacement d'un titulaire",
                 "(c) travaux périodiques"):
        assert item in sections["explanation"]
    assert sections["citations"].startswith("[loi 90-11, art. 12]")
    assert sections["confidence_level"] == "elevee"


def test_arabic_lettered_list_inside_explanation_does_not_split_sections():
    sections = answer_format.parse_answer_sections(AR_LETTERED_LIST_ANSWER)

    assert sections["complete"] is True
    assert sections["missing"] == []
    for item in ("(أ) تنفيذ عقد أشغال", "(ب) استخلاف صاحب منصب", "(ج) أشغال دورية"):
        assert item in sections["explanation"]
    assert sections["citations"].startswith("[القانون 90-11")
    assert sections["confidence_level"] == "elevee"


@pytest.mark.parametrize(
    "answer",
    [
        "\n".join([LETTERED_LIST_ANSWER.splitlines()[1],
                   LETTERED_LIST_ANSWER.splitlines()[0]]
                  + LETTERED_LIST_ANSWER.splitlines()[2:]),
        "\n".join([AR_LETTERED_LIST_ANSWER.splitlines()[1],
                   AR_LETTERED_LIST_ANSWER.splitlines()[0]]
                  + AR_LETTERED_LIST_ANSWER.splitlines()[2:]),
    ],
    ids=["french", "arabic-letters"],
)
def test_sections_out_of_order_are_incomplete(answer):
    sections = answer_format.parse_answer_sections(answer)
    assert sections["complete"] is False
    assert "order" in sections["missing"]


# --- format_versions_block -------------------------------------------------

def test_versions_block_writes_the_four_shapes():
    block = answer_format.format_versions_block(VERSIONS)

    assert "loi 90-11, art. 73 : version v2 du 1991-12-21 (loi-91-29), statut modified" in block
    assert "loi 90-11, art. 22 : ABROGE (ordonnance-97-03) - ne pas presenter comme en vigueur" in block
    assert ("loi 90-11, art. 18 : ecart AR/FR : arabe « six (06) mois », "
            "francais « dix (10) mois », edition de reference : arabe") in block
    assert "loi 90-11, art. 87 : texte initial, aucune modification connue dans le corpus" in block


def test_versions_block_invents_nothing_when_fields_are_missing():
    block = answer_format.format_versions_block(
        [{"law": "90-11", "article": "5", "version": "v1", "date": None,
          "source": None, "status": None}]
    )
    assert "date inconnue" in block and "texte source inconnu" in block


def test_empty_versions_block():
    assert answer_format.format_versions_block([]).startswith("(aucune version")


def test_sentinel_and_repealed_statuses_still_match_the_engine():
    assert answer_format.OUT_OF_SCOPE_SENTINEL == graph_rag_compare.OUT_OF_SCOPE_SENTINEL
    assert set(answer_format.REPEALED_STATUSES) == set(engine.REPEALED_STATUSES)


# --- run_traced with a fake model -----------------------------------------

def test_run_traced_parses_sections_and_prompts_them(pipeline, monkeypatch):
    fake = fake_llm(FR_ANSWER)
    monkeypatch.setattr(pipeline_module.graph_rag_compare, "call_llm", fake)

    result = pipeline.run_traced(ESSAI_QUESTION, generate=True)

    assert result["sections"]["complete"] is True
    assert result["sections"]["confidence_level"] == "moyenne"

    system = fake.messages[0]["content"]
    user = fake.messages[1]["content"]
    assert answer_format.FORMAT_INSTRUCTION in system
    assert "Versions des articles :" in user
    assert "art. 18 : ecart AR/FR" in user
    assert "arabe « six (06) mois »" in user

    trace = result["trace"].to_dict()
    assert trace["format"]["prompt_version"] == answer_format.PROMPT_VERSION
    assert trace["format"]["complete"] is True
    assert trace["format"]["missing"] == []
    assert "format" not in trace["missing_parts"]


def test_out_of_scope_answer_gets_no_verification_warning(fresh_cache, monkeypatch):
    """Decision 2: valid=0 on __HORS_CONTEXTE__ must not produce a citation warning."""
    pipeline = fresh_cache
    class FakeChecker:
        @staticmethod
        def check_citations(answer, allowed, passages):
            return {"citations": [], "valid": 0, "outside": 0, "unresolved": 0,
                    "has_citation": False}

    monkeypatch.setattr(
        pipeline_module, "_optional_module",
        lambda name: FakeChecker() if name == "citation_check" else None,
    )
    monkeypatch.setattr(pipeline_module.graph_rag_compare, "call_llm",
                        fake_llm("__HORS_CONTEXTE__"))

    result = pipeline.run_traced(ESSAI_QUESTION, generate=True)

    assert result["sections"]["out_of_scope"] is True
    assert result["verification_warning"] is None
    assert result["trace"].to_dict()["checker"]["valid"] == 0


def test_a_normal_answer_with_zero_valid_citations_is_warned(fresh_cache, monkeypatch):
    """The other side of decision 2: the warning still fires for a real answer."""
    pipeline = fresh_cache
    class FakeChecker:
        @staticmethod
        def check_citations(answer, allowed, passages):
            return {"citations": [], "valid": 0, "outside": 3, "unresolved": 0,
                    "has_citation": True}

    monkeypatch.setattr(
        pipeline_module, "_optional_module",
        lambda name: FakeChecker() if name == "citation_check" else None,
    )
    monkeypatch.setattr(pipeline_module.graph_rag_compare, "call_llm",
                        fake_llm("(a) Une réponse sans citation vérifiable."))

    result = pipeline.run_traced(ESSAI_QUESTION, generate=True)

    assert result["sections"]["out_of_scope"] is False
    assert result["verification_warning"] == pipeline_module.VERIFICATION_WARNING
