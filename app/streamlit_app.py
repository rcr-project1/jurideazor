import html
import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# جذر المشروع = المجلد فوق app\ ؛ نضيفه حتى يعمل "from src.search import ..."
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

# قراءة GROQ_API_KEY من .env (المفتاح لا يُكتب أبداً في الكود)
load_dotenv(ROOT / ".env")

from src.search import graph_rag_compare  # noqa: E402
from src.search.pipeline import LegalRAGPipeline  # noqa: E402

# دوال مطابقة المواد المتوقعة (نفس المستعملة في eval\run_week5_traced.py)
sys.path.insert(0, str(ROOT / "eval"))
import expected_refs  # noqa: E402

# ---- الشكل: نفس بنية وألوان العرض التقديمي (HTML + CSS) ----
st.set_page_config(page_title="Jurideazor", page_icon="⚖️", layout="wide", initial_sidebar_state="collapsed")

STYLE = """
<style>
:root { --g:#0B5D3B; --g2:#4F8A6B; --line:#A9C9B5; --bg:#EDF4EF; --red:#C8102E; --mut:#6B7570; --ink:#1E2A24; }
.block-container { max-width: 1100px; padding-top: 1.5rem; }
h1,h2,h3,h4 { font-family: Cambria, Georgia, serif !important; color: var(--g) !important; }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display: none; }
div[role="radiogroup"][aria-label="Page"] { gap: .5rem; }
div[role="radiogroup"][aria-label="Page"] > label { background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: .35rem .9rem; }
button[kind="primary"] { background: var(--g); border: 0; }
button[kind="primary"]:hover { background: var(--g2); }
hr { border-color: var(--line); }
[data-testid="stAlert"], [data-testid="stExpander"] { background: var(--bg); border: 1px solid var(--line); border-radius: 6px; }

.jz-banner { background: var(--g); color: #fff; border-radius: 8px; padding: 1.6rem 2rem; margin-bottom: 1.4rem; }
.jz-banner .t { font-family: Cambria, Georgia, serif; font-size: 2.2rem; font-weight: 700; line-height: 1.1; }
.jz-banner .s { color: var(--line); margin-top: .4rem; font-size: 1rem; }

.jz-card { background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: .9rem 1.1rem; margin: .5rem 0; color: var(--ink); }
.jz-card .h { font-family: Cambria, Georgia, serif; color: var(--g); font-weight: 700; font-size: 1.05rem; margin-bottom: .3rem; }
.jz-card.warn { border-left: 5px solid var(--red); }
.jz-card.warn .h { color: var(--red); }
.jz-card .sub { color: var(--mut); font-size: .85rem; margin-top: .4rem; }

.jz-stats { display: flex; gap: 2rem; flex-wrap: wrap; margin: .8rem 0 1rem; }
.jz-stat .n { font-family: Cambria, Georgia, serif; font-size: 2.6rem; font-weight: 700; color: var(--g); line-height: 1; }
.jz-stat.red .n { color: var(--red); }
.jz-stat .l { color: var(--mut); font-size: .85rem; max-width: 16rem; margin-top: .3rem; }

.jz-flow { display: flex; gap: .4rem; flex-wrap: wrap; align-items: center; margin: .4rem 0 1rem; }
.jz-chip { background: var(--g); color: #fff; border-radius: 6px; padding: .45rem .8rem; font-size: .85rem; text-align: center; }
.jz-chip.bad { background: var(--red); }
.jz-chip.skip { background: #fff; color: var(--mut); border: 1px solid var(--line); }
.jz-arrow { color: var(--g2); font-weight: 700; }

.jz-table { width: 100%; border-collapse: collapse; font-size: .92rem; margin: .5rem 0; }
.jz-table th { background: var(--g); color: #fff; text-align: left; padding: .5rem .7rem; }
.jz-table td { padding: .45rem .7rem; border-bottom: 1px solid var(--line); color: var(--ink); }
.jz-table tr:nth-child(even) td { background: var(--bg); }
</style>
"""
st.markdown(STYLE, unsafe_allow_html=True)


def esc(x):
    # أي نص جاي من LLM أو من ملف يُهرَّب قبل وضعه في HTML
    return html.escape(str(x)).replace("\n", "<br>")


def banner(title, subtitle):
    st.markdown(f'<div class="jz-banner"><div class="t">{esc(title)}</div>'
                f'<div class="s">{esc(subtitle)}</div></div>', unsafe_allow_html=True)


def card(title, body, kind="", sub=""):
    sub_html = f'<div class="sub">{esc(sub)}</div>' if sub else ""
    st.markdown(f'<div class="jz-card {kind}"><div class="h">{esc(title)}</div>'
                f'<div>{esc(body)}</div>{sub_html}</div>', unsafe_allow_html=True)


def stats(items):
    # items = [(الرقم, الوصف, "red" أو "")]
    cells = "".join(f'<div class="jz-stat {c}"><div class="n">{esc(n)}</div>'
                    f'<div class="l">{esc(l)}</div></div>' for n, l, c in items)
    st.markdown(f'<div class="jz-stats">{cells}</div>', unsafe_allow_html=True)


def table(headers, rows):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    st.markdown(f'<table class="jz-table"><tr>{head}</tr>{body}</table>', unsafe_allow_html=True)

RESULTS_FILE = ROOT / "eval" / "week5_traces.json"
RULES_FILE = ROOT / "src" / "search" / "rules.json"

HELD_OUT_FILE = ROOT / "eval" / "held_out_questions.json"

# cache_resource: الـ pipeline يُحمّل مرة واحدة فقط، وليس مع كل نقرة
@st.cache_resource(show_spinner="Chargement du modèle E5 et des données (une seule fois)...")
def get_pipeline():
    return LegalRAGPipeline()


# أسماء القواعد من rules.json: "R3_repeal_priority" → {"R3": "Abrogation explicite prime"}
@st.cache_data
def rule_names():
    rules = json.loads(RULES_FILE.read_text(encoding="utf-8"))
    return {r["id"].split("_")[0]: r["name_fr"] for r in rules}


def show_answer(result):
    sections = result.get("sections") or {}

    # حالة 1: سؤال خارج المجال — نفرق بين رفض الفلتر ورفض الـ LLM
    if sections.get("out_of_scope"):
        scope = next((s for s in result["trace"].data["steps"] if s["name"] == "scope"), {})
        if result.get("refused_before_llm"):
            card("Abstention : question hors du droit du travail",
                 "Refusée avant tout appel au LLM.", "warn",
                 f"Meilleur score E5 : {scope.get('best_score')} < seuil {scope.get('threshold')}")
        else:
            card("Abstention : question hors du droit du travail",
                 "Le filtre E5 l'a laissée passer, puis le LLM a refusé de répondre.", "warn",
                 f"Meilleur score E5 : {scope.get('best_score')} ≥ seuil {scope.get('threshold')}")
        return

    # حالة 2: وضع "بدون LLM" → لا يوجد جواب مكتوب
    if result.get("answer") is None:
        card("Mode sans LLM",
             "Pas de réponse rédigée. La recherche, les règles et les calculs sont dans la trace ci-dessous.")
        return

    # حالة 3: استشهاد خارج المصادر → تحذير ظاهر (لا نخفيه)
    if result.get("verification_warning"):
        card("Attention : citation à vérifier", result["verification_warning"], "warn")

    # حالة 4: الجواب بالشكل (a)-(d)
    if sections.get("complete"):
        card("(a) Réponse courte", sections["short"])
        card("(b) Explication", sections["explanation"])
        card("(c) Articles cités et leur version", sections["citations"])
        card("(d) Confiance et limites", sections["confidence"])
    else:
        # الشكل غير كامل: نعرض النص كما هو
        card("Réponse", result["answer"])


def show_trace(result):
    data = result["trace"].data
    tabs = st.tabs(["Étapes", "Sources", "Graphe", "Règles et versions", "Citations vérifiées"])

    # المراحل بالترتيب + الأدوات المستدعاة (حساب الساعات الإضافية، مدقق الاستشهادات)
    with tabs[0]:
        chips = []
        for s in data["steps"]:
            status = str(s["status"]).lower()
            css = "bad" if ("error" in status or "fail" in status) else ("skip" if "skip" in status else "")
            chips.append(f'<div class="jz-chip {css}">{esc(s["name"])}<br><small>{esc(s["status"])}</small></div>')
        st.markdown('<div class="jz-flow">' + '<span class="jz-arrow">→</span>'.join(chips) + '</div>',
                    unsafe_allow_html=True)
        steps = [{"étape": s["step"], "nom": s["name"], "statut": s["status"],
                  "temps (s)": s["elapsed_s"]} for s in data["steps"]]
        st.dataframe(pd.DataFrame(steps), hide_index=True)
        for tool in data["tools"]:
            st.write(f"Outil **{tool['name']}** : {tool['arguments']} → {tool['result']}")

    # المقاطع المسترجعة مع مرجعها الرسمي ودرجة E5
    with tabs[1]:
        docs = [{"source": d.get("citation") or d["chunk_id"], "score E5": round(d["score"], 4)}
                for d in data["documents"]]
        st.dataframe(pd.DataFrame(docs), hide_index=True)

    # مسار الغراف: كل علاقة مع الجملة المصدر من الجريدة الرسمية
    with tabs[2]:
        if not data["relations"]:
            st.info("Aucune relation du graphe utilisée pour cette question.")
        for r in data["relations"]:
            st.write(f"loi {r['source_law']} art. {r['source_article']} "
                     f"**{r['relation']}** → loi {r['target_law']} art. {r['target_articles']} "
                     f"(saut {r.get('hop')})")
            st.caption(r.get("evidence", ""))

    # القواعد المطبقة (بأسمائها) + النسخ والتعارضات + نسخة كل مادة في تاريخ الوقائع
    with tabs[3]:
        rules = data["rules"] or {}
        names = rule_names()
        applied = rules.get("applied", [])
        if not applied:
            st.write("Règles appliquées : aucune")
        for rule_id in applied:
            st.write(f"Règle **{rule_id}** : {names.get(rule_id, '')}")
        versions = rules.get("versions_conflicts") or []
        if versions:
            st.dataframe(pd.DataFrame(versions), hide_index=True)
        if result.get("dated_versions"):
            st.write(f"Date des faits : {result['question_date']['date']}")
            st.dataframe(pd.DataFrame(result["dated_versions"]), hide_index=True)

    # نتيجة مدقق الاستشهادات: صالحة / خارج المصادر / غير محلولة
    with tabs[4]:
        checker = data["checker"] or {}
        if checker.get("citations"):
            st.write(f"Valides : {checker['valid']} — hors des sources : {checker['outside']} "
                     f"— non résolues : {checker['unresolved']}")
            st.dataframe(pd.DataFrame(checker["citations"]), hide_index=True)
        elif result.get("answer") is None:
            st.info("Pas de vérification : mode sans LLM.")
        else:
            st.info("Aucune citation à vérifier dans cette réponse.")
# أسئلة جاهزة للعرض: كل واحد يُظهر شيئاً يطلبه الأستاذ
EXAMPLES = {
    "(écrire ma propre question)": "",
    "Durée légale du travail": "Quelle est la durée légale hebdomadaire du travail ?",
    "Heures supplémentaires (calcul)": (
        "Un travailleur a travaillé 45 heures cette semaine avec un salaire horaire "
        "de 600 DA. Quel est le montant minimal de ses heures supplémentaires ?"
    ),
    "Période d'essai (écart AR/FR)": "Quelle est la durée maximale de la période d'essai ?",
    "Question datée (1990)": "En 1990, l'article 73-4 existait-il et pouvait-il être invoqué ?",
    "Question en arabe": "ما هي مدة العطلة السنوية المدفوعة الأجر؟",
    "Hors périmètre (refus)": "Quelle est la recette du couscous ?",
}

LLM_ALONE_SYSTEM = (
    "Tu es un assistant juridique. Réponds à la question sur le droit du travail "
    "algérien en citant les articles de loi que tu connais."
)


def llm_alone(pipeline, question):
    # نفس النموذج، بدون مقاطع ولا قواعد ولا غراف
    messages = [
        {"role": "system", "content": LLM_ALONE_SYSTEM},
        {"role": "user", "content": question},
    ]
    # llm_cache.call: يقرأ من الـ cache إن وُجد، وإلا يستدعي Groq ويحفظ الجواب
    answer, _finish, hit = pipeline.llm_cache.call(
        messages, pipeline.model_name, graph_rag_compare.call_llm
    )
    return answer, hit


def page_question():
    banner("Jurideazor", "Droit du travail algérien : réponses à partir des textes officiels, citations vérifiées")
    choice = st.selectbox("Exemple", list(EXAMPLES))
    question = st.text_area("Votre question", value=EXAMPLES[choice], height=90)
    compare = st.checkbox("Comparer avec le LLM seul (sans nos textes)")
    # بدون LLM: البحث والقواعد والحسابات فقط → 0 استدعاء لـ Groq
    no_llm = st.checkbox("Sans appel au LLM (recherche, règles et calculs seulement)")

    # لا شيء يحدث قبل النقر على الزر
    if not st.button("Répondre", type="primary") or not question.strip():
        return

    pipeline = get_pipeline()
    try:
        with st.spinner("Recherche, règles, graphe et réponse..."):
            result = pipeline.run_traced(question, generate=not no_llm)
    except Exception as error:
        # مثلاً: مفتاح غير صالح أو طلب أكبر من الحصة (413) → رسالة واضحة
        st.error(f"Erreur : {error}")
        return

    if compare and no_llm:
        st.caption("Comparaison impossible en mode sans LLM.")
    if compare and not no_llm:
        left, right = st.columns(2)
        with left:
            st.subheader("Notre système")
            show_answer(result)
        with right:
            st.subheader("LLM seul")
            try:
                answer, hit = llm_alone(pipeline, question)
                st.write(answer)
                st.caption("Sans aucun texte de loi fourni." + (" (réponse en cache)" if hit else ""))
            except Exception as error:
                st.error(f"Erreur : {error}")
    else:
        show_answer(result)

    st.divider()
    st.subheader("Trace du raisonnement")
    show_trace(result)

def page_results():
    banner("Résultats mesurés", "30 questions de test : chiffres et limites")
    summary = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))["summary"]

    # كل مقياس في الملف له count و denominator
    def ratio(key):
        part = summary[key]
        return f"{part['count']}/{part['denominator']}"

    # بعض المقاييس لها ملاحظة (مثلاً سؤال غير مقاس): نعرضها ولا نخفيها
    def note(key):
        return summary[key].get("note") or ""

    cit = summary["citations"]

    stats([
        (ratio("expected_article_retrieved"), "article attendu retrouvé", ""),
        (ratio("answers_in_abcd_format"), "réponses au format (a)-(d)", ""),
        (ratio("out_of_scope_refusals"), "hors périmètre refusées (total)", ""),
        (ratio("in_scope_wrong_refusals"), "vraies questions refusées à tort", "red"),
    ])
    stats([
        (cit["valid"], "citations valides", ""),
        (cit["outside"], "citations hors des sources", "red"),
        (cit["unresolved"], "mentions d'article sans loi (non vérifiées)", "red"),
    ])

    rows = [
        ("Questions sans réponse (erreur)", ratio("errors"), ""),
        ("Réponses au format (a)-(d)", ratio("answers_in_abcd_format"), ""),
        ("Article attendu retrouvé", ratio("expected_article_retrieved"), note("expected_article_retrieved")),
        ("Hors périmètre refusées (total)", ratio("out_of_scope_refusals"), ""),
        ("Hors périmètre refusées avant le LLM", ratio("out_of_scope_refused_before_llm"), ""),
        ("Vraies questions refusées à tort", ratio("in_scope_wrong_refusals"), ""),
        ("Traces complètes", ratio("complete_traces"), note("complete_traces")),
        ("Citations valides / hors des sources / sans loi",
         f"{cit['valid']} / {cit['outside']} / {cit['unresolved']} (sur {cit['denominator']})", ""),
    ]
    table(["Mesure", "Résultat", "Note"], rows)
    st.caption(f"Source : {RESULTS_FILE.relative_to(ROOT)}")

    st.subheader("Limites")
    left, right = st.columns(2)
    with left:
        card("Ce qui n'est pas mesuré ou pas résolu",
             "La justesse des réponses du système final n'est pas notée à la main.\n"
             f"{cit['unresolved']} mentions d'article sans loi ne sont pas vérifiées.")
    with right:
        card("Contraintes",
             f"{ratio('errors')} question sans réponse : requête trop grande pour le quota gratuit de Groq.\n"
             f"Hors périmètre : {ratio('out_of_scope_refused_before_llm')} refusées avant le LLM, "
             f"{ratio('out_of_scope_refusals')} refusées au total.\n"
             "Le système informe : il ne remplace pas un avocat.",
             sub="Détail : section 5 de docs/week5/rapport_semaine5.md")


def page_new_questions():
    banner("Questions neuves", "10 questions held-out, jamais utilisées pour régler le système")
    card("Méthode", "Recherche E5 seule, sans LLM : aucun appel à Groq.")
    questions = json.loads(HELD_OUT_FILE.read_text(encoding="utf-8"))

    if not st.button("Lancer les 10 questions", type="primary"):
        return

    pipeline = get_pipeline()
    chunks_by_id = {c["chunk_id"]: c for c in pipeline.chunks}
    rows, law_hits, art_hits, rr_sum = [], 0, 0, 0.0

    for q in questions:
        expected = expected_refs.expected_pairs(q)
        chunks = pipeline.retrieve(q["question"])
        # (loi, article) de chaque passage, dans l'ordre du classement
        ranked = [expected_refs.chunk_pair(c.get("chunk_id"), chunks_by_id) for c in chunks]

        law_ok = any(p and p[0] in {e[0] for e in expected} for p in ranked)
        rank = next((i for i, p in enumerate(ranked, 1) if p in expected), None)
        law_hits += law_ok
        art_hits += rank is not None
        rr_sum += (1 / rank) if rank else 0.0

        rows.append({
            "id": q["id"],
            "question": q["question"][:70],
            "article attendu": q["expected_article"],
            "loi trouvée": "oui" if law_ok else "non",
            "article trouvé (rang)": rank if rank else "non",
        })

    n = len(questions)
    stats([
        (f"{law_hits}/{n}", "Hit@5 loi", ""),
        (f"{art_hits}/{n}", "Hit@5 article", ""),
        (f"{rr_sum / n:.4f}", "MRR article", ""),
    ])
    table(["id", "question", "article attendu", "loi trouvée", "article trouvé (rang)"],
          [[r["id"], r["question"], r["article attendu"], r["loi trouvée"], r["article trouvé (rang)"]]
           for r in rows])
    st.caption("Calculé en direct avec eval/expected_refs.py. "
               "À comparer avec docs/week5/rapport_semaine5.md (jeu held-out).")
# القائمة الجانبية: اختيار الصفحة
page = st.radio("Page", ["Poser une question", "Questions neuves", "Résultats et limites"], horizontal=True)
if page == "Poser une question":
    page_question()
elif page == "Questions neuves":
    page_new_questions()
else:
    page_results()