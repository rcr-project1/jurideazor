"""
Jurideazor - Executable Legal RAG Pipeline.

Pipeline:
    Question
      -> E5 search (semantic)
      -> Legal Rules Engine (engine.py)
      -> Groq LLM
      -> Final legal answer

Usage (from the project root):
    python src/search/pipeline.py "Quelles sont les causes de licenciement disciplinaire ?"
    python src/search/pipeline.py "question" --no-llm     # skip the LLM call
    python src/search/pipeline.py "question" --trace /tmp/t.json   # same run, plus the trace
    python src/search/pipeline.py                         # interactive mode

IMPORTANT:
    Uses src/search/engine.py ONLY.
    Does NOT use engine_v2.py.
"""

import importlib
import os
import sys
from pathlib import Path
from typing import Any

# Make "from src.search import ..." work when this file is run directly
# (python src/search/pipeline.py), not only from a notebook.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Accents and Arabic must not crash on a non-UTF-8 console.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

from src.search import search_compare
from src.search import graph_rag_compare
from src.search import engine as rules_engine
from src.search import answer_format
from src.search import llm_cache
from src.search.answer_trace import Trace
from src.search import get_version as version_lookup
from src.search.question_date import extract_question_date, articles_named_in_question

NO_PASSAGE_ANSWER = "Information non disponible dans les passages fournis."

VERIFICATION_WARNING = "Vérification : citations hors des sources fournies"

def expand_target_articles(value):
    """"73-1, 73-2" -> ["73-1", "73-2"]; "37, 38 et 39" -> 3 articles; "22 à 26" -> 22 to 26."""
    import re
    out = []
    for part in re.split(r",|\s+et\s+|\s+و\s*", str(value or "")):
        part = part.strip()
        span = re.fullmatch(r"(\d+)\s*(?:à|a|-|إلى)\s*(\d+)", part)
        if span and int(span.group(1)) < int(span.group(2)) <= int(span.group(1)) + 50 and "-" not in part:
            out += [str(n) for n in range(int(span.group(1)), int(span.group(2)) + 1)]
        elif span and "-" not in part.replace(" - ", "-"):
            out.append(part)
        elif part:
            out.append(part)
    return out


DATED_QUESTION_INSTRUCTION = (
    "Une date des faits est donnee (bloc « Date des faits demandee ») : reponds selon les versions "
    "en vigueur a cette date, pas selon le texte actuel. Cite ces versions en (c). Si un article a "
    "change pendant l'annee demandee, dis-le et demande la date exacte. Si un article n'existait pas "
    "encore a cette date, dis-le."
)

# Out-of-scope gate (week 6): below this best E5 score the question is refused
# before the LLM. Chosen on calibration questions only (eval/calibrate_scope.py).
SCOPE_THRESHOLD_FILE = Path(__file__).resolve().parent / "scope_threshold.json"


def load_scope_threshold(path=SCOPE_THRESHOLD_FILE):
    """The calibrated threshold, or None when no calibration file exists (no gate)."""
    try:
        import json
        return float(json.loads(Path(path).read_text(encoding="utf-8"))["threshold"])
    except (OSError, KeyError, TypeError, ValueError):
        return None


# Fixed citation format agreed with Hadil (W1): the model must copy one of these.
CITATION_INSTRUCTION = (
    "Pour chaque affirmation, cite la source avec la référence donnée "
    "dans « Références des passages »,\n"
    "exactement dans ce format :\n"
    "[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990]           (réponse en français)\n"
    "[القانون 90-11 المؤرخ في 21/04/1990، المادة 18، ج.ر عدد 17/1990]   (réponse en arabe)\n"
    "N'invente aucune référence qui n'est pas dans les passages, le graphe "
    "ou le moteur de règles."
)


def _optional_module(name: str):
    """Import a teammate's module only if it is merged (guide 5.3), else None.

    Both import styles are tried because pipeline.py runs as a script
    (python src/search/pipeline.py) and as a package module (src.search.pipeline).
    """
    for module_name in (f"src.search.{name}", name):
        try:
            return importlib.import_module(module_name)
        except Exception:
            continue
    return None


class LegalRAGPipeline:

    def __init__(
        self,
        top_k: int = 5,
        model_name: str | None = None,
        cache_mode: str = "use",
        cache_path=None,
    ):
        self.top_k = top_k

        self.model_name = (
            model_name or graph_rag_compare.DEFAULT_MODEL
        )

        # Week 6: responses are cached on disk; run_traced() goes through it.
        # cache_path is only overridden by tests, to keep the committed cache clean.
        self.llm_cache = llm_cache.LLMCache(path=cache_path, mode=cache_mode)

        print("Loading chunks...")
        self.chunks = search_compare.load_chunks()

        print("Loading FAISS index and E5 model...")
        self.index, self.e5_model = (
            search_compare.load_e5_index()
        )

        print("Checking chunk/index alignment...")
        self.faiss_ids = search_compare.load_ids()

        chunk_ids = [
            chunk.get("chunk_id")
            for chunk in self.chunks
        ]

        if chunk_ids != self.faiss_ids:
            raise ValueError(
                "Chunk/index mismatch: chunks.json and "
                "faiss_ids.json are not identically ordered."
            )

        if self.index.ntotal != len(self.chunks):
            raise ValueError(
                "FAISS index size does not match chunks count."
            )

        print("Loading legal data for engine.py...")
        self.legal_data = rules_engine.load_data()

        print("Pipeline initialized successfully.")

    def retrieve(self, question: str) -> list[dict]:

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        # E5 alone (week 5): best article-level Hit@5 and MRR on the test and
        # held-out questions; the hybrid with auto_alpha was the weakest (19/26).
        results = search_compare.search_e5(
            query=question,
            model=self.e5_model,
            index=self.index,
            k=self.top_k,
        )

        retrieved_chunks = []

        for rank, (idx, score) in enumerate(results, start=1):

            if idx < 0 or idx >= len(self.chunks):
                continue

            chunk = dict(self.chunks[idx])

            chunk["retrieval_score"] = float(score)
            chunk["retrieval_rank"] = rank

            retrieved_chunks.append(chunk)

        return retrieved_chunks

    def apply_legal_rules(
        self,
        question: str,
        retrieved_chunks: list[dict],
    ) -> dict[str, Any]:

        result = rules_engine.apply_rules(
            question=question,
            articles=retrieved_chunks,
            article_versions=self.legal_data["article_versions"],
            relations=self.legal_data["relations"],
            rules_config=self.legal_data["rules"],
        )

        return result

    def generate_answer(
        self,
        question: str,
        retrieved_chunks: list[dict],
        rules_result: dict,
    ) -> tuple[str, str | None]:

        if not os.getenv("GROQ_API_KEY"):
            raise EnvironmentError(
                "GROQ_API_KEY is missing. "
                "Configure it in your environment or Colab Secrets."
            )

        # Build the original RAG messages.
        messages = graph_rag_compare.build_rag_messages(
            question,
            retrieved_chunks,
        )

        # Add the legal Rules Engine context.
        rules_context = rules_result.get(
            "enriched_context", ""
        )

        messages[0]["content"] += (
            "\n\nConsignes supplémentaires :\n"
            "Utilise également le contexte enrichi fourni "
            "par le moteur juridique engine.py.\n"
            "Respecte les versions et relations juridiques "
            "indiquées par ce moteur.\n"
            "Si le moteur a effectué un calcul, utilise ce résultat "
            "tel quel et explique-le ; ne refais pas le calcul.\n"
            "Ne réponds jamais à partir d'un article marqué "
            "ABROGÉ ; appuie-toi sur le texte de la loi "
            "abrogeante indiquée par le moteur.\n"
            "Ne présente pas une information absente des "
            "sources comme un fait certain.\n"
            "Si les passages ne permettent pas de répondre, "
            "signale clairement cette limite."
        )

        messages[1]["content"] += (
            "\n\nContexte juridique enrichi "
            "(Rules Engine) :\n"
            + rules_context
        )

        answer, finish_reason = graph_rag_compare.call_llm(
            messages=messages,
            model=self.model_name,
        )

        return answer, finish_reason

    # ------------------------------------------------------------------
    # Week 5: one answer, one trace (answer_trace.Trace)
    # run() above is untouched: the teammates' scripts still call it.
    # ------------------------------------------------------------------

    def _trace_documents(self, question: str, retrieved_chunks: list[dict]):
        """Step 1 data: chunk id, score and the fixed citation of each passage."""
        sources = _optional_module("sources")
        lang = graph_rag_compare.detect_lang(question)
        index = sources.load_corpus_index() if sources is not None else None

        documents, references, unavailable = [], [], 0

        for rank, chunk in enumerate(retrieved_chunks, start=1):
            law = graph_rag_compare.extract_law_number(
                chunk.get("source_file") or chunk.get("source", "")
            ) or "?"
            article = str(chunk.get("article", "?")).strip()

            citation = None
            if sources is not None:
                ref = sources.source_ref(chunk, index)
                citation = sources.format_citation(ref, lang) if ref else None
            if citation is None:
                # Fallback (guide 5.3): no date/JO is invented, only what we know.
                unavailable += 1
                citation = f"[Passage {rank}] loi {law}, art. {article}"

            documents.append({
                "chunk_id": chunk.get("chunk_id"),
                "score": chunk.get("retrieval_score"),
                "citation": citation,
            })
            references.append(f"[Passage {rank}] {citation}")

        return documents, references, lang, sources is None, unavailable

    def _trace_graph(self, question: str, retrieved_chunks: list[dict], trace) -> tuple[str, list[dict]]:
        """Step 2: graph context, plus Malak's structured relations when merged."""
        relations = self.legal_data["relations"]
        versions = self.legal_data["article_versions"]

        builder = getattr(graph_rag_compare, "build_graph_context_with_trace", None)
        if builder is None:
            graph_text = graph_rag_compare.build_graph_context(
                question, retrieved_chunks, relations, versions
            )
            trace.step(
                "graph",
                status="unavailable",
                reason="build_graph_context_with_trace absent (Malak, W3)",
                chars=len(graph_text),
            )
            return graph_text, []

        graph = builder(question, retrieved_chunks, relations, versions)
        relations_used = graph.get("relations_used") or []
        trace.step("graph", relations=len(relations_used),
                   versions=len(graph.get("versions_used") or []))
        return graph["text"], relations_used

    def _trace_rules(self, question: str, rules_result: dict, trace) -> dict[str, Any]:
        """Step 3: read the ONE apply_rules result (never call the engine twice)."""
        applied = list(rules_result.get("rules_applied", []))
        versions_conflicts = rules_result.get("versions_conflicts")
        rule_refs = rules_result.get("rule_refs")

        if versions_conflicts is None or rule_refs is None:
            # The engine ran (rules_applied is there) but its week 5 fields are
            # not merged yet: the piece is partial, not absent.
            trace.step(
                "rules",
                status="partial",
                reason="versions_conflicts / rule_refs absent (Rania, W5)",
                applied=applied,
            )
            versions_conflicts, rule_refs = versions_conflicts or [], rule_refs or []
        else:
            trace.step("rules", applied=applied,
                       versions_conflicts=len(versions_conflicts),
                       rule_refs=len(rule_refs))

        # R11 (overtime) is a real tool: one trace entry per calculation note.
        parser = getattr(rules_engine, "parse_overtime_question", None)
        for note in rules_result.get("notes", []):
            if note.get("rule") != "R11":
                continue
            details = note.get("details") or {}
            arguments = {"hours_worked": details.get("hours_worked")}
            if parser is not None:
                # The note keeps base = overtime_hours x wage, so the wage is
                # never recomputed from it: the parser reads it from the question.
                try:
                    parsed = parser(question)
                except Exception:
                    parsed = None
                if parsed:
                    hours_worked, hourly_wage = parsed
                    arguments = {"hours_worked": hours_worked,
                                 "hourly_wage": hourly_wage}
            trace.tool("overtime_pay", arguments, result=details or note.get("message"))

        return {"applied": applied,
                "versions_conflicts": versions_conflicts,
                "rule_refs": rule_refs}

    def _build_traced_messages(
        self,
        question: str,
        retrieved_chunks: list[dict],
        graph_text: str,
        references: list[str],
        rules_result: dict,
    ) -> list[dict]:
        """Step 4: GraphRAG messages + citation references + versions + rules context."""
        messages = graph_rag_compare.build_graphrag_messages(
            question, retrieved_chunks, graph_text
        )

        lang = graph_rag_compare.detect_lang(question)

        messages[0]["content"] += "\n\n" + CITATION_INSTRUCTION
        messages[0]["content"] += "\n\n" + answer_format.format_instruction(lang)

        messages[1]["content"] += (
            "\n\nRéférences des passages :\n" + "\n".join(references)
        )

        # Safeguard: versions_conflicts is present since PR #70, .get keeps older
        # engine results (or a partial rules step) from breaking the run.
        versions_block = answer_format.format_versions_block(
            rules_result.get("versions_conflicts") or []
        )
        messages[1]["content"] += "\n\nVersions des articles :\n" + versions_block

        rules_context = (rules_result.get("enriched_context") or "").strip()
        if rules_context:
            messages[1]["content"] += (
                "\n\nContexte juridique enrichi (Rules Engine) :\n" + rules_context
            )

        return messages

    def _allowed_citations(
        self,
        retrieved_chunks: list[dict],
        relations_used: list[dict],
        rule_refs: list,
    ) -> tuple[dict, list]:
        """What the model was given: passages, graph relation sides and rule refs."""
        allowed: dict[tuple[str, str], str] = {}
        passages: list[tuple[str | None, str]] = []

        for chunk in retrieved_chunks:
            law = graph_rag_compare.extract_law_number(
                chunk.get("source_file") or chunk.get("source", "")
            )
            article = str(chunk.get("article", "")).strip()
            passages.append((law, article))
            if law:
                allowed.setdefault((law, article), "passage")

        for relation in relations_used:
            allowed.setdefault(
                (relation.get("source_law"), str(relation.get("source_article"))), "graph"
            )
            for target in str(relation.get("target_articles") or "").split(","):
                target = target.strip()
                if target:
                    allowed.setdefault((relation.get("target_law"), target), "graph")

        for ref in rule_refs:
            if isinstance(ref, (list, tuple)) and len(ref) == 2:
                allowed.setdefault((ref[0], str(ref[1])), "rule")

        # An article modified, completed or inserted by a passage: the passage contains its
        # text (e.g. loi 22-16 art. 2 inserts 90-11 art. 56 bis to 56 bis 6). Own origin, so
        # it is never mixed with the passages themselves.
        given = {(law, article) for law, article in passages if law}
        for relation in self.legal_data.get("relations") or []:
            source = (relation.get("source_law"), str(relation.get("source_article")))
            if source not in given:
                continue
            for target in expand_target_articles(relation.get("target_articles")):
                allowed.setdefault((relation.get("target_law"), target), "modified_by_passage")

        return allowed, passages

    def _run_citation_checker(
        self,
        answer: str | None,
        retrieved_chunks: list[dict],
        relations_used: list[dict],
        rule_refs: list,
        trace,
    ) -> dict:
        """Step 6: Hadil's checker as a real tool; a failure is recorded, not raised."""
        checker_module = _optional_module("citation_check")
        if checker_module is None:
            trace.step("checker", status="unavailable",
                       reason="citation_check.py absent (Hadil, W2)")
            return {}

        allowed, passages = self._allowed_citations(
            retrieved_chunks, relations_used, rule_refs
        )
        arguments = {"answer_chars": len(answer or ""),
                     "allowed_refs": len(allowed),
                     "passages": len(passages)}

        try:
            result = checker_module.check_citations(answer or "", allowed, passages)
        except Exception as error:
            trace.tool("check_citations", arguments,
                       error=f"{type(error).__name__}: {error}")
            trace.step("checker", status="error")
            return {}

        trace.tool("check_citations", arguments,
                   result={"valid": result.get("valid", 0),
                           "outside": result.get("outside", 0),
                           "unresolved": result.get("unresolved", 0)})
        trace.set("checker", result)
        trace.step("checker", valid=result.get("valid", 0),
                   outside=result.get("outside", 0),
                   unresolved=result.get("unresolved", 0))
        return result

    def run_traced(self, question: str, generate: bool = True) -> dict[str, Any]:
        """Week 5: run() plus one trace: documents, relations, rules, tools, model, checker.

        The seven steps are those of the guide (section 5.2). Every teammate
        piece that is not merged yet is recorded with status="unavailable".
        """
        trace = Trace(question)

        # STEP 1: E5 search (top_k).
        trace.step("search", top_k=self.top_k)
        retrieved_chunks = self.retrieve(question)

        documents, references, lang, sources_missing, unavailable_refs = (
            self._trace_documents(question, retrieved_chunks)
        )
        trace.set("documents", documents)

        if sources_missing:
            trace.step("citations", status="unavailable",
                       reason="sources.py absent (Hadil, W1); "
                              "references shown as [Passage n] loi X, art. Y")
        elif unavailable_refs:
            trace.step("citations", status="partial", missing=unavailable_refs,
                       documents=len(documents))
        else:
            trace.step("citations", documents=len(documents), lang=lang)

        if not retrieved_chunks:
            trace.step("act", status="skipped", reason="no passage retrieved")
            trace.set("answer", NO_PASSAGE_ANSWER)
            return {
                "question": question,
                "answer": NO_PASSAGE_ANSWER,
                "chunks_found": 0,
                "retrieved_chunks": [],
                "rules_applied": [],
                "articles_processed": [],
                "notes": [],
                "enriched_context": "",
                "versions_conflicts": [],
                "rule_refs": [],
                "relations_used": [],
                "finish_reason": None,
                "verification_warning": None,
                "sections": None,
                "trace": trace,
            }

        # STEP 1b: out-of-scope gate, before any LLM call.
        threshold = load_scope_threshold()
        best_score = max(float(c.get("retrieval_score") or 0.0) for c in retrieved_chunks)
        scores = {"best_score": round(best_score, 4), "threshold": threshold}
        if threshold is not None and best_score < threshold:
            trace.step("scope", status="refused", **scores,
                       reason="best E5 passage below the threshold: no LLM call")
            sentinel = graph_rag_compare.OUT_OF_SCOPE_SENTINEL
            sections = answer_format.parse_answer_sections(sentinel)
            trace.set("format", {"prompt_version": answer_format.PROMPT_VERSION,
                                 "complete": False, "missing": [], "confidence_level": None,
                                 "out_of_scope": True})
            trace.set("answer", sentinel)
            return {
                "question": question,
                "answer": sentinel,
                "chunks_found": len(retrieved_chunks),
                "retrieved_chunks": retrieved_chunks,
                "rules_applied": [],
                "articles_processed": [],
                "notes": [],
                "enriched_context": "",
                "versions_conflicts": [],
                "rule_refs": [],
                "relations_used": [],
                "finish_reason": None,
                "verification_warning": None,
                "sections": sections,
                "refused_before_llm": True,
                "trace": trace,
            }
        trace.step("scope", **scores)

        # STEP 2: graph context (+ relations_used when Malak's W3 is merged).
        graph_text, relations_used = self._trace_graph(
            question, retrieved_chunks, trace
        )
        trace.set("relations", relations_used)

        # STEP 3: rules engine, called ONCE; R11 notes become tool calls.
        rules_result = self.apply_legal_rules(question, retrieved_chunks)
        rules_part = self._trace_rules(question, rules_result, trace)
        trace.set("rules", rules_part)

        # STEP 3b: date of the facts. Without a date, nothing changes (same prompt, same cache key).
        question_date = extract_question_date(question)
        dated_versions = []
        if question_date:
            dated_versions = self._versions_at_date(
                question_date, rules_part["versions_conflicts"], articles_named_in_question(question))
            trace.set("question_date", {**question_date, "versions": dated_versions})
            trace.step("date", date=question_date["date"], precision=question_date["precision"],
                       articles=len(dated_versions),
                       changed_during_year=[f"{v['law']} art. {v['article']}" for v in dated_versions
                                            if v["changed_during_year"]])

        # STEP 4: prompt (GraphRAG messages + references + rules context).
        messages = self._build_traced_messages(
            question, retrieved_chunks, graph_text, references, rules_result
        )
        if question_date:
            messages[0]["content"] += "\n\n" + DATED_QUESTION_INSTRUCTION
            messages[1]["content"] += "\n\n" + self._dated_versions_block(question_date, dated_versions)
        trace.step("prompt", chars=sum(len(m["content"]) for m in messages),
                   messages=len(messages), lang=lang)

        # STEP 5: model, keeping finish_reason (proof no answer is cut off).
        # The cache counts calls and can replay them offline (--cache only).
        answer, finish_reason, cache_hit = None, None, None
        if generate:
            answer, finish_reason, cache_hit = self.llm_cache.call(
                messages, self.model_name, graph_rag_compare.call_llm
            )
            trace.set("model", {"name": self.model_name,
                                "finish_reason": finish_reason,
                                "cache": "hit" if cache_hit else "miss"})
            trace.step("llm", finish_reason=finish_reason,
                       cache="hit" if cache_hit else "miss")
        else:
            trace.step("llm", status="skipped")

        # STEP 5b: the answer format (a)-(d), parsed and traced.
        sections = None
        if generate:
            sections = answer_format.parse_answer_sections(answer)
            trace.set("format", {
                "prompt_version": answer_format.PROMPT_VERSION,
                "complete": sections.get("complete", False),
                "missing": sections.get("missing", []),
                "confidence_level": sections.get("confidence_level"),
                "out_of_scope": sections.get("out_of_scope", False),
            })
            trace.step("format", complete=sections.get("complete", False),
                       missing=sections.get("missing", []))

        # STEP 6: citation checker tool.
        if generate:
            checker = self._run_citation_checker(
                answer, retrieved_chunks, relations_used,
                rules_part["rule_refs"], trace,
            )
        else:
            checker = {}
            trace.step("checker", status="skipped")

        # STEP 7: act, with a visible warning instead of hiding a bad citation.
        # An out-of-scope answer has no citation by design: never warn on it.
        out_of_scope_answer = bool(sections and sections.get("out_of_scope"))
        verification_warning = None
        if checker and not out_of_scope_answer and (
            checker.get("valid", 0) == 0 or checker.get("outside", 0) > 0
        ):
            verification_warning = VERIFICATION_WARNING
            trace.step("act", status="warning",
                       valid=checker.get("valid", 0),
                       outside=checker.get("outside", 0))
        else:
            trace.step("act", status="ok" if generate else "skipped")

        trace.set("answer", answer)

        return {
            "question": question,
            "answer": answer,
            "chunks_found": len(retrieved_chunks),
            "retrieved_chunks": retrieved_chunks,
            "rules_applied": rules_result["rules_applied"],
            "articles_processed": rules_result["articles_processed"],
            "notes": rules_result["notes"],
            "enriched_context": rules_result["enriched_context"],
            "versions_conflicts": rules_part["versions_conflicts"],
            "rule_refs": rules_part["rule_refs"],
            "relations_used": relations_used,
            "finish_reason": finish_reason,
            "verification_warning": verification_warning,
            "sections": sections,
            "cache_stats": self.llm_cache.stats(),
            "question_date": question_date,
            "dated_versions": dated_versions,
            "trace": trace,
        }

    @staticmethod
    def _versions_at_date(question_date, versions_conflicts, named=()):
        """Version in force at the date of the facts, for each article the rules engine saw
        and each article named in the question (law 90-11 when the question names no law and
        that article has a history in loi 90-11; never a guessed law)."""
        history = {(str(e.get("law", "90-11")), str(e.get("article"))): e.get("versions", [])
                   for e in version_lookup.load_versions()}
        year = question_date["date"][:4]
        pairs = [(str(e.get("law")), str(e.get("article"))) for e in versions_conflicts or []]
        for law, article in named:
            law = law or ("90-11" if ("90-11", article) in history else None)
            if law and (law, article) not in pairs:
                pairs.append((law, article))
        out = []
        for law, article in pairs:
            version = version_lookup.get_version(article, question_date["date"], law=law)
            changed = [v["date"] for v in history.get((law, article), []) if str(v.get("date", ""))[:4] == year]
            out.append({
                "law": law, "article": article,
                "version": None if version is None else version.get("version"),
                "version_date": None if version is None else version.get("date"),
                "source": None if version is None else version.get("source"),
                "summary_fr": None if version is None else version.get("summary_fr"),
                "has_history": (law, article) in history,
                "changed_during_year": question_date["precision"] == "year" and bool(changed),
                "change_dates": changed,
            })
        return out

    @staticmethod
    def _dated_versions_block(question_date, dated_versions):
        """Prompt block: the version of each article at the date of the facts."""
        day = question_date["date"]
        when = (f"{day[8:10]}/{day[5:7]}/{day[:4]}" if question_date["precision"] == "day"
                else f"annee {day[:4]} : version en vigueur au 31/12/{day[:4]}")
        lines = [f"Date des faits demandee : {when} (« {question_date['raw']} »).", "Versions a cette date :"]
        for v in dated_versions:
            name = f"loi {v['law']}, art. {v['article']}"
            if not v["has_history"]:
                lines.append(f"{name} : historique non suivi dans le corpus ; seul le texte actuel est connu")
            elif v["version"] is None:
                lines.append(f"{name} : aucune version a cette date (article cree apres cette date)")
            else:
                lines.append(f"{name} : version du {v['version_date']} ({v['source']}) : {v['summary_fr'] or ''}".rstrip(" :"))
            if v["changed_during_year"]:
                lines.append(f"  Attention : {name} a change pendant cette annee ({', '.join(v['change_dates'])}) : "
                             "la reponse depend du jour exact ; le dire et demander la date precise.")
        if not dated_versions:
            lines.append("(aucun article suivi par le moteur pour cette question)")
        return "\n".join(lines)

    def run(
        self,
        question: str,
        generate: bool = True,
    ) -> dict[str, Any]:

        print("\n" + "=" * 60)
        print("QUESTION:", question)
        print("=" * 60)

        # STEP 1: E5 search
        print("\n[1/4] E5 search...")
        retrieved_chunks = self.retrieve(question)

        print(
            "Retrieved chunks:",
            len(retrieved_chunks),
        )

        if not retrieved_chunks:
            return {
                "question": question,
                "answer": (
                    "Information non disponible dans "
                    "les passages fournis."
                ),
                "finish_reason": None,
                "chunks_found": 0,
                "retrieved_chunks": [],
                "rules_applied": [],
                "articles_processed": [],
                "notes": [],
                "enriched_context": "",
            }

        # STEP 2: Legal Rules Engine
        print("\n[2/4] Applying engine.py...")
        rules_result = self.apply_legal_rules(
            question,
            retrieved_chunks,
        )

        print(
            "Rules applied:",
            rules_result["rules_applied"],
        )

        print(
            "Processed articles:",
            rules_result["articles_processed"],
        )

        # STEP 3: Groq LLM
        answer = None
        finish_reason = None

        if generate:
            print("\n[3/4] Generating answer with Groq...")

            answer, finish_reason = self.generate_answer(
                question,
                retrieved_chunks,
                rules_result,
            )
        else:
            print("\n[3/4] LLM generation skipped.")

        # STEP 4: Final result
        print("\n[4/4] Pipeline completed.")

        return {
            "question": question,
            "answer": answer,
            "finish_reason": finish_reason,
            "chunks_found": len(retrieved_chunks),
            "retrieved_chunks": retrieved_chunks,
            "rules_applied": rules_result["rules_applied"],
            "articles_processed": rules_result[
                "articles_processed"
            ],
            "notes": rules_result["notes"],
            "enriched_context": rules_result[
                "enriched_context"
            ],
        }


def print_result(result: dict[str, Any]) -> None:
    """Print chunks, applied rules and the final answer."""

    print("\n" + "=" * 60)
    print("Chunks:", result["chunks_found"])
    print("Rules:", result["rules_applied"])

    print("\nRetrieved sources:")
    for chunk in result["retrieved_chunks"]:
        print(
            f"  - {chunk.get('source_file', '?')} "
            f"| Art. {chunk.get('article', '?')}"
        )

    print("\n" + "=" * 60)
    print("FINAL LEGAL ANSWER")
    print("=" * 60)

    if result.get("verification_warning"):
        print(result["verification_warning"])
        print("-" * 60)

    stats = result.get("cache_stats")
    if stats:
        print(f"CACHE : mode {stats['mode']}, {stats['hits']} hit(s), "
              f"{stats['api_calls']} appel(s) API")
        print("-" * 60)

    print(result["answer"] or "(LLM generation skipped)")


def parse_cli(argv: list[str]) -> tuple[list[str], bool, str | None, str]:
    """Split argv into (question words, generate, trace path, cache mode).

    Unknown --flags are ignored, as before, so existing calls keep working.
    """
    positional: list[str] = []
    no_llm = False
    trace_path = None
    cache_mode = "use"

    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--no-llm":
            no_llm = True
        elif arg == "--trace":
            index += 1
            if index >= len(argv):
                raise SystemExit("--trace requires a path")
            trace_path = argv[index]
        elif arg.startswith("--trace="):
            trace_path = arg.split("=", 1)[1]
        elif arg == "--cache":
            index += 1
            if index >= len(argv):
                raise SystemExit("--cache requires a mode: use, refresh or only")
            cache_mode = argv[index]
        elif arg.startswith("--cache="):
            cache_mode = arg.split("=", 1)[1]
        elif not arg.startswith("--"):
            positional.append(arg)
        index += 1

    if cache_mode not in llm_cache.MODES:
        raise SystemExit(
            f"unknown cache mode {cache_mode!r}: expected use, refresh or only"
        )

    return positional, not no_llm, trace_path, cache_mode


def run_question(pipeline, question, generate, trace_path):
    """One question: run() as before, or run_traced() when --trace is given."""

    if trace_path is None:
        result = pipeline.run(question, generate=generate)
    else:
        result = pipeline.run_traced(question, generate=generate)

    print_result(result)

    if trace_path is not None and result.get("trace") is not None:
        result["trace"].save(trace_path)
        print("\n" + result["trace"].to_text())
        print(f"\nTrace saved to: {trace_path}")

    return result


def main():

    positional, generate, trace_path, cache_mode = parse_cli(sys.argv[1:])

    if cache_mode != "use" and trace_path is None:
        print("Note: --cache applies to run_traced only; add --trace to use it.")

    pipeline = LegalRAGPipeline(cache_mode=cache_mode)

    # One-shot mode: python src/search/pipeline.py "question"
    if positional:
        try:
            run_question(pipeline, " ".join(positional), generate, trace_path)
        except Exception as error:
            print("\nPipeline error:", str(error))
            sys.exit(1)

        return

    # Interactive mode.
    print("\nJurideazor Legal RAG Pipeline")
    print("Type 'exit' to stop.")

    while True:

        question = input("\nEnter your legal question: ").strip()

        if question.lower() in ("exit", "quit"):
            print("Pipeline stopped.")
            break

        if not question:
            continue

        try:
            run_question(pipeline, question, generate, trace_path)

        except Exception as error:
            print("\nPipeline error:", str(error))


if __name__ == "__main__":
    main()