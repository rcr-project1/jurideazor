"""GraphRAG comparison: RAG-only vs RAG + Knowledge Graph context.

Runs selected questions through two pipelines:
  1. RAG-only: hybrid search → top-k chunks → LLM
  2. GraphRAG: hybrid search → top-k chunks + graph context → LLM

Uses pre-computed search results from comparison_results.json (built by
search_compare.py) so this script does NOT need faiss, sentence_transformers,
or rank_bm25 installed. The graph context comes from relations.json and
article_versions.json.

Run from the repository root:
    python src/search/graph_rag_compare.py
    python src/search/graph_rag_compare.py --dry-run   # show prompts, skip API
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CHUNKS_PATH = DATA / "processed" / "chunks.json"
SEARCH_RESULTS_PATH = DATA / "search" / "comparison_results.json"
RELATIONS_PATH = DATA / "processed" / "relations.json"
VERSIONS_PATH = DATA / "processed" / "article_versions.json"
QUESTIONS_PATH = ROOT / "eval" / "test_questions.json"
OUTPUT_PATH = ROOT / "eval" / "graphrag_results_full.json"

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_COMPLETION_TOKENS = 2048
HTTP_TIMEOUT_SECONDS = 30.0
MAX_API_ATTEMPTS = 6
BASE_RETRY_DELAY_SECONDS = 1.0

SELECTED = list(range(30))
API_CALL_COUNT = 0

LAW_NUM_RE = re.compile(r"(\d{2,4})\s*[-–—]\s*(\d{1,3})")
ARABIC_RE = re.compile(r"[؀-ۿ]")


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_chunks() -> dict[str, dict]:
    """Load chunks keyed by chunk_id for fast lookup."""
    raw = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    return {c["chunk_id"]: c for c in raw}


def load_search_results() -> dict:
    return json.loads(SEARCH_RESULTS_PATH.read_text(encoding="utf-8"))


def load_relations() -> list[dict]:
    return json.loads(RELATIONS_PATH.read_text(encoding="utf-8"))


def load_versions() -> list[dict]:
    return json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))


def validate_alignment(
    questions: list[dict],
    search_results: dict,
) -> None:
    """Require exactly 30 aligned questions and baseline details."""
    if len(questions) != 30:
        raise ValueError(
            f"Attendu 30 questions dans {QUESTIONS_PATH}, "
            f"mais {len(questions)} trouvées."
        )

    details = search_results.get("details")
    if not isinstance(details, list):
        raise ValueError(
            f"Invalid baseline data: 'details' must be a list in "
            f"{SEARCH_RESULTS_PATH}"
        )
    if len(details) != 30:
        raise ValueError(
            f"Attendu 30 entrées dans 'details' de {SEARCH_RESULTS_PATH}, "
            f"mais {len(details)} trouvées."
        )

    for index, (question, detail) in enumerate(zip(questions, details)):
        question_text = question.get("question")
        detail_text = detail.get("question")
        if question_text != detail_text:
            raise ValueError(
                f"Désalignement à l'index {index} (question Q{index + 1}) : "
                "la question ne correspond pas au résultat de même position "
                "dans comparison_results.json."
            )


def detect_lang(text: str) -> str:
    arabic_chars = len(ARABIC_RE.findall(text))
    return "ar" if arabic_chars > len(text) * 0.3 else "fr"


# ---------------------------------------------------------------------------
# Graph context builder
# ---------------------------------------------------------------------------

def extract_law_number(source_file: str) -> str | None:
    """texts/1990/loi-90-11.txt → 90-11"""
    name = Path(source_file).stem
    m = LAW_NUM_RE.search(name)
    return f"{m.group(1)}-{m.group(2)}" if m else None


def extract_law_numbers_from_text(text: str) -> list[str]:
    return [f"{m.group(1)}-{m.group(2)}" for m in LAW_NUM_RE.finditer(text)]


def build_graph_context(
    question: str,
    top_chunks: list[dict],
    relations: list[dict],
    versions: list[dict],
) -> str:
    """Build structured graph context from 1-2 hops around the question entities.

    Hop 0: law numbers in the question + law numbers in retrieved chunks.
    Hop 1: relations and version history directly involving those laws.
    Hop 2: relations that connect discovered laws back to hop-0 laws.
    """
    q_laws = set(extract_law_numbers_from_text(question))
    chunk_laws = set()
    chunk_articles: dict[str, set[str]] = {}
    for c in top_chunks:
        law = extract_law_number(c.get("source_file", c.get("source", "")))
        if law:
            chunk_laws.add(law)
            chunk_articles.setdefault(law, set()).add(c.get("article", ""))

    all_laws = q_laws | chunk_laws

    # --- Hop 1: direct relations ---
    relevant_relations = []
    discovered_laws = set()
    for r in relations:
        sl, tl = r.get("source_law", ""), r.get("target_law", "")
        if sl in all_laws or tl in all_laws:
            relevant_relations.append(r)
            discovered_laws.update((sl, tl))

    # --- Hop 2: relations connecting discovered laws to hop-0 ---
    for r in relations:
        if r in relevant_relations:
            continue
        sl, tl = r.get("source_law", ""), r.get("target_law", "")
        hop2 = discovered_laws - all_laws
        if (sl in hop2 or tl in hop2) and (sl in all_laws or tl in all_laws):
            relevant_relations.append(r)

    # --- Version history: articles in chunks, or modified by a question law ---
    relevant_versions = []
    for v in versions:
        if v["law"] not in all_laws:
            continue
        in_chunks = v["article"] in chunk_articles.get(v["law"], set())
        modified_by_q_law = any(
            any(l in ver.get("source", "") for l in q_laws)
            for ver in v.get("versions", [])
            if ver.get("action") != "original"
        )
        if in_chunks or modified_by_q_law:
            relevant_versions.append(v)

    # --- Format ---
    lang = detect_lang(question)
    summary_key = "summary_ar" if lang == "ar" else "summary_fr"
    lines = []

    if relevant_versions:
        lines.append("=== Historique des versions (article_versions.json) ===")
        for v in relevant_versions:
            status = v.get("current_status", "unknown")
            replaced = v.get("replaced_by", "")
            header = f"Article {v['article']} (loi {v['law']}): statut = {status}"
            if replaced:
                header += f" — remplacé par {replaced}"
            lines.append(header)

            for ver in v.get("versions", []):
                action = ver.get("action", "")
                source = ver.get("source", "")
                src_art = ver.get("source_article", "")
                origin = f"{source} art. {src_art}" if src_art else source
                date = ver.get("date", "")
                summary = ver.get(summary_key, ver.get("summary_fr", ""))
                lines.append(
                    f"  v{ver['version']} ({date}, {action}, source: {origin}): "
                    f"{summary[:250]}"
                )
            lines.append("")

    if relevant_relations:
        lines.append("=== Relations inter-lois (relations.json) ===")
        seen = set()
        # Prioritize relations where source or target is a question law
        def rel_priority(r: dict) -> int:
            sl, tl = r.get("source_law", ""), r.get("target_law", "")
            if sl in q_laws or tl in q_laws:
                return 0
            return 1
        for r in sorted(relevant_relations, key=rel_priority):
            key = (r["source_law"], r["relation"], r["target_law"],
                   r["target_articles"])
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > 20:
                lines.append(f"  ... ({len(relevant_relations) - 20} relations supplémentaires)")
                break
            lines.append(
                f"Loi {r['source_law']} art. {r['source_article']} "
                f"--{r['relation']}--> "
                f"loi {r['target_law']} art. {r['target_articles']}"
            )

    if not lines:
        return "(aucun contexte de graphe trouvé pour cette question)"

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

CONSIGNE_RAG = """\
Tu es un assistant juridique spécialisé en droit du travail algérien.
Réponds à la question en utilisant UNIQUEMENT les passages fournis.
Cite le numéro de la loi et l'article pour chaque affirmation.
Si les passages ne contiennent pas la réponse, dis : \
« Information non disponible dans les passages fournis. »
Réponds dans la langue de la question."""

CONSIGNE_GRAPHRAG = """\
Tu es un assistant juridique spécialisé en droit du travail algérien.
Réponds à la question en utilisant les passages fournis ET le contexte \
du graphe de connaissances.
Le graphe de connaissances fournit :
- Quels articles ont été modifiés, complétés ou abrogés
- Le statut actuel des articles (en vigueur, abrogé, modifié)
- Les relations entre lois (quelle loi modifie/abroge/complète quelle autre)
IMPORTANT : si le graphe indique qu'un article a été abrogé ou remplacé, \
utilise la version en vigueur et signale l'abrogation.
Cite le numéro de la loi et l'article pour chaque affirmation.
Si les passages ne contiennent pas la réponse, dis : \
« Information non disponible dans les passages fournis. »
Réponds dans la langue de la question."""


def format_chunks_for_prompt(chunks: list[dict]) -> str:
    parts = []
    for i, c in enumerate(chunks, 1):
        law = extract_law_number(
            c.get("source_file", c.get("source", ""))
        ) or "?"
        art = c.get("article", "?")
        lang = c.get("lang", "?")
        content = c["content"][:800]
        parts.append(
            f"[Passage {i}] loi {law}, article {art} ({lang})\n{content}"
        )
    return "\n\n".join(parts)


def build_rag_messages(question: str, chunks: list[dict]) -> list[dict]:
    passages = format_chunks_for_prompt(chunks)
    return [
        {"role": "system", "content": CONSIGNE_RAG},
        {"role": "user", "content": f"Passages :\n{passages}\n\nQuestion : {question}"},
    ]


def build_graphrag_messages(
    question: str, chunks: list[dict], graph_context: str
) -> list[dict]:
    passages = format_chunks_for_prompt(chunks)
    return [
        {"role": "system", "content": CONSIGNE_GRAPHRAG},
        {
            "role": "user",
            "content": (
                f"Passages :\n{passages}\n\n"
                f"Contexte du graphe de connaissances :\n{graph_context}\n\n"
                f"Question : {question}"
            ),
        },
    ]


# ---------------------------------------------------------------------------
# LLM call
# ---------------------------------------------------------------------------

class GroqRequestError(RuntimeError):
    """Sanitized Groq failure that never includes request credentials."""

    def __init__(
        self,
        message: str,
        exception_type: str = "GroqRequestError",
        status_code: int | None = None,
    ) -> None:
        self.exception_type = exception_type
        self.status_code = status_code
        super().__init__(message)

    def as_dict(self) -> dict[str, str | int | None]:
        return {
            "exception_type": self.exception_type,
            "status_code": self.status_code,
            "message": str(self),
        }


def _safe_error_message(error: Exception, api_key: str) -> str:
    message = str(error)
    if api_key:
        message = message.replace(api_key, "[REDACTED]")
    message = re.sub(
        r"""(?i)(["']?(?:authorization|x-api-key|api-key)["']?\s*[:=]\s*["']?)(?:bearer\s+)?[^"'\s,;}]+["']?""",
        r"\1[REDACTED]",
        message,
    )
    message = re.sub(r"\bgsk_[A-Za-z0-9_-]+\b", "[REDACTED]", message)
    return message[:500] or "No additional error details."


def _api_error(error: Exception, api_key: str) -> GroqRequestError:
    status_code = getattr(error, "status_code", None)
    if not isinstance(status_code, int):
        status_code = None
    message = _safe_error_message(error, api_key)
    detail = f"{type(error).__name__}"
    if status_code is not None:
        detail += f" (HTTP {status_code})"
    return GroqRequestError(
        f"Groq API request failed: {detail}: {message}",
        exception_type=type(error).__name__,
        status_code=status_code,
    )


def _is_retryable_api_error(error: Exception) -> bool:
    retryable_names = {
        "APIConnectionError",
        "APITimeoutError",
        "ConnectError",
        "ConnectTimeout",
        "NetworkError",
        "PoolTimeout",
        "ReadTimeout",
        "TimeoutException",
        "WriteTimeout",
    }
    current: BaseException | None = error
    while current is not None:
        status_code = getattr(current, "status_code", None)
        if isinstance(status_code, int):
            return status_code in {408, 429, 500, 502, 503, 504}
        if isinstance(current, (ConnectionError, TimeoutError, OSError)):
            return True
        if type(current).__name__ in retryable_names:
            return True
        current = current.__cause__ or current.__context__
    return False


def _retry_after_seconds(error: Exception) -> float | None:
    current: BaseException | None = error
    while current is not None:
        response = getattr(current, "response", None)
        headers = getattr(response, "headers", None)
        if headers is None:
            headers = getattr(current, "headers", None)
        if headers is not None:
            retry_after = next(
                (
                    value
                    for key, value in headers.items()
                    if str(key).lower() == "retry-after"
                ),
                None,
            )
            if retry_after is not None:
                try:
                    delay = float(retry_after)
                    if math.isfinite(delay):
                        return max(0.0, delay)
                except (TypeError, ValueError):
                    try:
                        retry_date = parsedate_to_datetime(str(retry_after))
                        if retry_date.tzinfo is None:
                            retry_date = retry_date.replace(tzinfo=timezone.utc)
                        return max(
                            0.0,
                            (retry_date - datetime.now(timezone.utc)).total_seconds(),
                        )
                    except (TypeError, ValueError, OverflowError):
                        pass
        current = current.__cause__ or current.__context__
    return None


def call_llm(messages: list[dict], model: str = DEFAULT_MODEL) -> tuple[str, str]:
    global API_CALL_COUNT

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise GroqRequestError("GROQ_API_KEY is not set.")

    try:
        from groq import Groq
    except ImportError:
        raise GroqRequestError("The Groq SDK is not installed.") from None

    try:
        client = Groq(
            api_key=api_key,
            timeout=HTTP_TIMEOUT_SECONDS,
            max_retries=0,
        )
    except Exception as error:
        raise _api_error(error, api_key) from None

    for attempt in range(1, MAX_API_ATTEMPTS + 1):
        try:
            API_CALL_COUNT += 1
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.1,
                max_tokens=MAX_COMPLETION_TOKENS,
            )
        except Exception as error:
            if not _is_retryable_api_error(error):
                raise _api_error(error, api_key) from None
            if attempt == MAX_API_ATTEMPTS:
                final_error = _api_error(error, api_key)
                raise GroqRequestError(
                    f"{final_error} after {MAX_API_ATTEMPTS} attempts.",
                    exception_type=final_error.exception_type,
                    status_code=final_error.status_code,
                ) from None
            retry_after = _retry_after_seconds(error)
            delay = (
                retry_after
                if retry_after is not None
                else BASE_RETRY_DELAY_SECONDS * (2 ** (attempt - 1))
            )
            time.sleep(delay)
            continue

        try:
            choice = response.choices[0]
            content = choice.message.content
            finish_reason = choice.finish_reason
            if not isinstance(content, str) or not isinstance(finish_reason, str):
                raise TypeError("response content or finish_reason has an invalid type")
            return content.strip(), finish_reason
        except (AttributeError, IndexError, TypeError, KeyError) as error:
            raise GroqRequestError(
                f"Groq API returned a malformed response: {type(error).__name__}.",
                exception_type="MalformedResponse",
            ) from None

    raise GroqRequestError("Groq API request failed.")


def initialize_live_output(path: Path) -> None:
    """Create the live result file exclusively so existing results are safe."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output_file:
        json.dump([], output_file, ensure_ascii=False)


def save_progress(path: Path, results: list[dict]) -> None:
    """Atomically persist completed question results."""
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as output_file:
            temporary_path = output_file.name
            json.dump(results, output_file, ensure_ascii=False, indent=2)
            output_file.flush()
            os.fsync(output_file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


def _has_answer(answer: object) -> bool:
    return isinstance(answer, str) and bool(answer.strip())


def _completion_status(answer: object, finish_reason: object) -> str:
    if not _has_answer(answer):
        return "error"
    if finish_reason == "length":
        return "truncated"
    if finish_reason == "stop":
        return "completed"
    return "error"


# ---------------------------------------------------------------------------
# Main comparison
# ---------------------------------------------------------------------------

def run_comparison(
    selected: list[int],
    dry_run: bool,
    progress_path: Path | None = None,
    model: str = DEFAULT_MODEL,
) -> list[dict]:
    global API_CALL_COUNT

    print("Loading data...")
    questions = load_questions()
    chunk_map = load_chunks()
    search_results = load_search_results()
    relations = load_relations()
    versions = load_versions()
    validate_alignment(questions, search_results)
    if any(qi < 0 or qi >= len(questions) for qi in selected):
        raise ValueError(
            "Indice de question invalide. Les indices valides vont de 0 à 29."
        )
    if progress_path is not None:
        initialize_live_output(progress_path)
    API_CALL_COUNT = 0
    print(
        f"  {len(chunk_map)} chunks, {len(relations)} relations, "
        f"{len(versions)} article histories"
    )

    results = []

    for qi in selected:
        q = questions[qi]
        detail = search_results["details"][qi]
        qnum = qi + 1
        question = q["question"]
        lang = q.get("lang", detect_lang(question))
        expected_law = q.get("expected_law", "")
        expected_article = q.get("expected_article", "")

        print(f"\n{'='*70}")
        print(f"Q{qnum} [{lang}]: {question}")
        print(f"  Expected: {expected_law}, {expected_article}")

        # Get top-k chunks from pre-computed hybrid results
        hybrid_top = detail.get("hybrid_top_k", [])
        top_chunks = []
        for entry in hybrid_top:
            cid = entry["chunk_id"]
            if cid in chunk_map:
                top_chunks.append(chunk_map[cid])
            else:
                top_chunks.append({
                    "chunk_id": cid,
                    "source_file": entry.get("source", ""),
                    "source": entry.get("source", ""),
                    "article": entry.get("article", ""),
                    "content": f"(chunk {cid} not found in chunks.json)",
                    "lang": lang,
                })

        print(f"  Retrieved {len(top_chunks)} chunks (from comparison_results.json):")
        for i, entry in enumerate(hybrid_top):
            print(
                f"    [{i+1}] {entry['chunk_id']}, art. {entry['article']} "
                f"(rrf={entry.get('rrf_score', 0):.4f})"
            )

        # Build graph context
        graph_context = build_graph_context(
            question, top_chunks, relations, versions
        )
        ctx_lines = graph_context.split("\n")
        print(f"\n  Graph context ({len(graph_context)} chars):")
        for line in ctx_lines[:20]:
            print(f"    {line}")
        if len(ctx_lines) > 20:
            print(f"    ... ({len(ctx_lines) - 20} more lines)")

        # Build prompts
        rag_msgs = build_rag_messages(question, top_chunks)
        graphrag_msgs = build_graphrag_messages(
            question, top_chunks, graph_context
        )

        question_api_calls_before = API_CALL_COUNT
        error_message = None
        if dry_run:
            print("\n  [DRY RUN] Skipping API calls")
            rag_answer = None
            graphrag_answer = None
            rag_finish_reason = None
            graphrag_finish_reason = None
            rag_status = "dry_run"
            graphrag_status = "dry_run"
            status = "dry_run"
            rag_error = None
            graphrag_error = None
        else:
            rag_answer = None
            graphrag_answer = None
            rag_finish_reason = None
            graphrag_finish_reason = None
            rag_status = "error"
            graphrag_status = "error"
            rag_error = None
            graphrag_error = None
            errors: list[str] = []
            for pipeline_name, messages in (
                ("RAG-only", rag_msgs),
                ("GraphRAG", graphrag_msgs),
            ):
                print(f"\n  Calling LLM ({pipeline_name})...")
                try:
                    answer, finish_reason = call_llm(messages, model)
                except GroqRequestError as error:
                    if pipeline_name == "RAG-only":
                        rag_error = error.as_dict()
                    else:
                        graphrag_error = error.as_dict()
                    errors.append(f"{pipeline_name}: {error}")
                    print(f"  {pipeline_name} failed: {error}")
                    continue

                if pipeline_name == "RAG-only":
                    rag_answer = answer
                    rag_finish_reason = finish_reason
                    rag_status = _completion_status(answer, finish_reason)
                    if rag_status == "error":
                        message = (
                            "Groq returned an empty answer."
                            if not _has_answer(answer)
                            else f"Unexpected finish_reason: {finish_reason}."
                        )
                        rag_error = {
                            "exception_type": "InvalidCompletion",
                            "status_code": None,
                            "message": message,
                        }
                        errors.append(f"RAG-only: {message}")
                else:
                    graphrag_answer = answer
                    graphrag_finish_reason = finish_reason
                    graphrag_status = _completion_status(answer, finish_reason)
                    if graphrag_status == "error":
                        message = (
                            "Groq returned an empty answer."
                            if not _has_answer(answer)
                            else f"Unexpected finish_reason: {finish_reason}."
                        )
                        graphrag_error = {
                            "exception_type": "InvalidCompletion",
                            "status_code": None,
                            "message": message,
                        }
                        errors.append(f"GraphRAG: {message}")
                print(f"  {pipeline_name} answer:\n    {answer[:300]}")

            pipeline_statuses = (rag_status, graphrag_status)
            if "error" in pipeline_statuses:
                status = "error"
            elif "truncated" in pipeline_statuses:
                status = "truncated"
            else:
                status = "completed"
            if errors:
                error_message = "; ".join(errors)
            else:
                error_message = None

        results.append({
            "question_index": qi,
            "question_number": qnum,
            "question": question,
            "status": status,
            "rag_status": rag_status,
            "graphrag_status": graphrag_status,
            "model": model,
            "rag_finish_reason": rag_finish_reason,
            "graphrag_finish_reason": graphrag_finish_reason,
            "rag_error": rag_error,
            "graphrag_error": graphrag_error,
            "error": error_message,
            "api_calls": API_CALL_COUNT - question_api_calls_before,
            "lang": lang,
            "expected_law": expected_law,
            "expected_article": expected_article,
            "retrieved_articles": [
                {
                    "chunk_id": entry["chunk_id"],
                    "article": entry.get("article", ""),
                }
                for entry in hybrid_top
            ],
            "hybrid_hit": detail.get("hybrid_hit", None),
            "hybrid_rank": detail.get("hybrid_rank", None),
            "retrieved_chunks": [
                {
                    "chunk_id": e["chunk_id"],
                    "source": e.get("source", ""),
                    "article": e.get("article", ""),
                    "rrf_score": e.get("rrf_score", 0),
                }
                for e in hybrid_top
            ],
            "graph_context": graph_context,
            "rag_prompt_prepared": True,
            "graphrag_prompt_prepared": True,
            "rag_answer": rag_answer,
            "graphrag_answer": graphrag_answer,
        })
        if progress_path is not None:
            save_progress(progress_path, results)

    return results


def print_summary(results: list[dict]) -> None:
    print(f"\n{'='*70}")
    print("RÉSUMÉ : RAG vs GraphRAG")
    print(f"{'='*70}\n")

    for r in results:
        qnum = f"Q{r['question_number']}"
        hit = "✓" if r["hybrid_hit"] else "✗"
        expected = f"{r['expected_law']}, {r['expected_article']}"

        print(f"{qnum} [{r['lang']}] — RAG Hit@3: {hit} (rank {r['hybrid_rank']})")
        print(
            f"  Status: {r.get('status', 'unknown')} "
            f"(RAG: {r.get('rag_status', 'unknown')}; "
            f"GraphRAG: {r.get('graphrag_status', 'unknown')})"
        )
        print(f"  Expected: {expected}")
        rag_answer = r["rag_answer"]
        graphrag_answer = r["graphrag_answer"]
        rag_missing = (
            "(aucune réponse; status error)"
            if r.get("rag_status") == "error"
            else "(prompts préparés, mode dry-run)"
        )
        graphrag_missing = (
            "(aucune réponse; status error)"
            if r.get("graphrag_status") == "error"
            else "(prompts préparés, mode dry-run)"
        )
        print(
            f"  RAG:      "
            f"{rag_answer[:150] if _has_answer(rag_answer) else rag_missing}"
        )
        print(
            f"  GraphRAG: "
            f"{graphrag_answer[:150] if _has_answer(graphrag_answer) else graphrag_missing}"
        )
        if r.get("error"):
            print(f"  Error: {r['error']}")
        print()


def print_run_summary(
    results: list[dict],
    output_path: Path,
    model: str = DEFAULT_MODEL,
) -> None:
    both_succeeded = sum(
        result.get("rag_status") == "completed"
        and result.get("graphrag_status") == "completed"
        for result in results
    )
    rag_only_succeeded = sum(
        result.get("rag_status") == "completed"
        and result.get("graphrag_status") != "completed"
        for result in results
    )
    graphrag_only_succeeded = sum(
        result.get("rag_status") != "completed"
        and result.get("graphrag_status") == "completed"
        for result in results
    )
    both_failed = sum(
        result.get("rag_status") != "completed"
        and result.get("graphrag_status") != "completed"
        for result in results
    )
    print("\nRésumé final GraphRAG Live")
    print(f"  RAG et GraphRAG réussis : {both_succeeded}")
    print(f"  RAG réussi / GraphRAG échoué : {rag_only_succeeded}")
    print(f"  GraphRAG réussi / RAG échoué : {graphrag_only_succeeded}")
    print(f"  RAG et GraphRAG échoués : {both_failed}")
    for pipeline, answer_key, status_key in (
        ("RAG", "rag_answer", "rag_status"),
        ("GraphRAG", "graphrag_answer", "graphrag_status"),
    ):
        completed = sum(
            result.get(status_key) == "completed" for result in results
        )
        truncated = sum(
            result.get(status_key) == "truncated" for result in results
        )
        empty = sum(
            not _has_answer(result.get(answer_key)) for result in results
        )
        print(
            f"  {pipeline} : completed={completed}, "
            f"truncated={truncated}, empty={empty}"
        )
    print(f"  Modèle : {model}")
    print(f"  Nombre d'appels API : {API_CALL_COUNT}")
    print(f"  Fichier JSON : {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="GraphRAG comparison")
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=(
            f"Model for the run (default: {DEFAULT_MODEL}); alternate models "
            "require --allow-diagnostic-model and are for controlled diagnostics only"
        ),
    )
    parser.add_argument(
        "--allow-diagnostic-model",
        action="store_true",
        help="Permit --model to select a non-default model for diagnostics.",
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Show prompts and graph context, skip API calls")
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_PATH,
        help=f"Live results output path (default: {OUTPUT_PATH})",
    )
    parser.add_argument(
        "--questions", type=int, nargs="*", default=None,
        help="0-indexed question positions (default: all 30 questions, 0 to 29)"
    )
    args = parser.parse_args()

    selected = args.questions if args.questions is not None else SELECTED
    output_path = args.output.expanduser().resolve()
    if args.model != DEFAULT_MODEL and not args.allow_diagnostic_model:
        parser.error(
            "a non-default model requires --allow-diagnostic-model; "
            "the project evaluation model remains the default"
        )
    if len(selected) == 0:
        print("Error: at least one question index must be selected.")
        sys.exit(1)

    if not args.dry_run:
        if output_path.exists():
            print(
                f"Error: output already exists; refusing to overwrite "
                f"{output_path}."
            )
            sys.exit(1)
        try:
            from dotenv import load_dotenv
            load_dotenv(ROOT / ".env")
        except ImportError:
            pass
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            print(
                "Error: GROQ_API_KEY is not set. Add it to the project-root "
                ".env file or export it as an environment variable."
            )
            sys.exit(1)

    try:
        results = run_comparison(
            selected,
            args.dry_run,
            progress_path=None if args.dry_run else output_path,
            model=args.model,
        )
    except FileExistsError:
        print(
            f"Error: output already exists; refusing to overwrite "
            f"{output_path}."
        )
        sys.exit(1)
    except GroqRequestError as error:
        print(f"Error: {error}")
        sys.exit(1)

    print_summary(results)

    if args.dry_run:
        print("Dry-run terminé : aucun appel API effectué et aucun fichier live écrasé.")
    else:
        print_run_summary(results, output_path, args.model)


if __name__ == "__main__":
    main()
