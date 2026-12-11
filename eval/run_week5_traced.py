"""Week 5, part C: run the traced pipeline on the test questions and measure it.

For each question of eval/test_questions.json (30, out-of-scope ones included),
call LegalRAGPipeline.run_traced() and save every trace plus the summary in
eval/week5_traces.json. The summary contains only the metrics of the guide
(section 6), each with its denominator.

Usage (from the project root):
    python eval/run_week5_traced.py                    # the real run (30 Groq calls)
    python eval/run_week5_traced.py --no-llm --limit 3 --out /tmp/dry.json
    python eval/run_week5_traced.py --cache only       # offline replay, no API
    python eval/run_week5_traced.py --overwrite        # replace the existing output

A run with answers also writes <out>_judging.csv (utf-8-sig) for the human
judges: one row per question, verdict/cause/judge left empty. An existing
judging sheet is never overwritten, not even with --overwrite.
"""
import argparse
import contextlib
import csv
import io
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.search import answer_format                            # noqa: E402
from src.search.graph_rag_compare import OUT_OF_SCOPE_SENTINEL   # noqa: E402
from src.search.pipeline import LegalRAGPipeline                  # noqa: E402
import expected_refs                                              # noqa: E402

QUESTIONS_PATH = ROOT / "eval" / "test_questions.json"
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.json"
DEFAULT_OUT = ROOT / "eval" / "week5_traces.json"

FIXED_STYLES = ("new_format", "new_format_ar")
RETRIEVAL_PARTS = ("documents", "relations")

JUDGING_COLUMNS = (
    "question_index", "lang", "question", "expected_law", "expected_article",
    "expected_answer", "key_points", "system_answer", "expected_retrieved",
    "expected_cited", "verdict", "missing_key_points", "cause", "judge", "note",
)


def is_complete(entry: dict) -> bool:
    """A complete trace records every step it needed; a failed question is never complete.

    Two empty parts are results, not missing data:
    - the graph step ran ("ok") and found 0 relation: the articles are not linked to another text;
    - the scope gate refused the question before the LLM: the trace stops there on purpose.
    """
    if entry.get("error"):
        return False
    trace = entry.get("trace") or {}
    steps = {s.get("name"): s.get("status") for s in trace.get("steps") or []}
    if steps.get("scope") == "refused":
        return "search" in steps
    missing = set(trace.get("missing_parts") or [])
    if steps.get("graph") == "ok":
        missing.discard("relations")
    if entry.get("out_of_scope"):
        missing -= set(RETRIEVAL_PARTS)
    return not missing


def checker_of(entry: dict) -> dict:
    """An entry that failed has no checker: never let that raise after the API run."""
    return entry.get("checker") or {}


def load_chunks_by_id(path: Path = CHUNKS_PATH) -> dict:
    """data/processed/chunks.json as {chunk_id: chunk}, for the expected refs."""
    chunks = json.loads(Path(path).read_text(encoding="utf-8"))
    return {chunk["chunk_id"]: chunk for chunk in chunks if chunk.get("chunk_id")}


def expected_retrieval(entry: dict, question: dict,
                       chunks_by_id: dict, pairs_by_lang: dict) -> dict:
    """How many expected (law, article) pairs the top-k retrieval really returned.

    Only pairs that exist in the question's language can be retrieved: an
    Arabic question cannot return an article that only has a French chunk.
    Retrieval happens before the model, so this is measured with --no-llm too.
    Out-of-scope questions have no expected pair; a failed run measured nothing.
    """
    expected_all = expected_refs.expected_pairs(question)
    if entry.get("out_of_scope"):
        return {"found": 0, "expected": 0, "measured": False,
                "note": "hors périmètre"}

    expected = (expected_refs.retrievable_pairs(question, pairs_by_lang)
                & expected_all)

    documents = (entry.get("trace") or {}).get("documents")
    if documents is None:
        return {"found": 0, "expected": len(expected), "measured": False,
                "note": "run failed before retrieval"}

    retrieved = expected_refs.pairs_of_chunks(
        [document.get("chunk_id") for document in documents
         if document.get("chunk_id")],
        chunks_by_id,
    )
    metric = {"found": len(expected & retrieved), "expected": len(expected),
              "measured": True}
    if expected_all and not expected:
        metric["note"] = "no expected article in this language"
    return metric


def expected_citation(entry: dict, question: dict, generate: bool) -> dict:
    """How many expected pairs the answer cites, from the citation checker.

    Without an answer or without the checker (citation_check.py, Hadil W2),
    citations are not measured instead of being reported as zero.
    """
    expected = expected_refs.expected_pairs(question)
    if entry.get("out_of_scope"):
        return {"found": 0, "expected": 0, "measured": False,
                "note": "hors périmètre"}

    if not generate:
        return {"found": None, "expected": len(expected), "measured": False,
                "note": "no LLM answer (--no-llm)"}
    if not (entry.get("answer") or "").strip():
        return {"found": None, "expected": len(expected), "measured": False,
                "note": "no answer"}

    checker = checker_of(entry)
    if not checker:
        return {"found": None, "expected": len(expected), "measured": False,
                "note": "no citation checker (citation_check.py absent)"}

    cited = set()
    for citation in checker.get("citations") or []:
        if not citation.get("law") or not citation.get("article"):
            continue
        law = expected_refs.normalise_law(str(citation["law"]))
        article = expected_refs.normalise_article(str(citation["article"]))
        if law and article:
            cited.add((law, article))

    return {"found": len(expected & cited), "expected": len(expected),
            "measured": True}


def write_payload(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                    encoding="utf-8")


def summarize(entries: list[dict], generate: bool) -> dict:
    """The eight metrics of the guide, section 6, as counts with denominators."""
    in_scope = [e for e in entries if not e["out_of_scope"]]
    out_of_scope = [e for e in entries if e["out_of_scope"]]

    summary = {
        "in_scope_answers": {"count": len(in_scope), "denominator": len(in_scope)},
        "out_of_scope_answers": {"count": len(out_of_scope),
                                 "denominator": len(out_of_scope)},
        "errors": {"count": sum(1 for e in entries if e.get("error")),
                   "denominator": len(entries)},
    }

    if generate:
        with_citation = sum(
            1 for e in in_scope if checker_of(e).get("has_citation")
        )
        fixed_format = sum(
            1 for e in in_scope
            if any(c.get("style") in FIXED_STYLES
                   for c in checker_of(e).get("citations", []))
        )
        valid = sum(checker_of(e).get("valid", 0) for e in in_scope)
        outside = sum(checker_of(e).get("outside", 0) for e in in_scope)
        unresolved = sum(checker_of(e).get("unresolved", 0) for e in in_scope)

        summary["answers_with_citation"] = {"count": with_citation,
                                            "denominator": len(in_scope)}
        summary["answers_with_fixed_format"] = {"count": fixed_format,
                                                "denominator": len(in_scope)}
        summary["citations"] = {"valid": valid, "outside": outside,
                                "unresolved": unresolved,
                                "denominator": valid + outside + unresolved}
        summary["valid_citations_by_origin"] = {
            origin: {"count": sum(
                1 for e in in_scope for c in checker_of(e).get("citations", [])
                if c.get("status") == "valid" and c.get("origin") == origin
            ), "denominator": valid}
            for origin in ("passage", "modified_by_passage", "graph", "rule")
        }
    else:
        # No LLM: no answer, so nothing can be checked. Report it as not measured
        # instead of printing zeros that would look like a result.
        note = "no LLM answer: nothing to check (--no-llm)"
        summary["answers_with_citation"] = {"count": None,
                                            "denominator": len(in_scope),
                                            "measured": False, "note": note}
        summary["answers_with_fixed_format"] = {"count": None,
                                                "denominator": len(in_scope),
                                                "measured": False, "note": note}
        summary["citations"] = {"valid": None, "outside": None, "unresolved": None,
                                "denominator": None,
                                "measured": False, "note": note}
        summary["valid_citations_by_origin"] = {
            origin: {"count": None, "denominator": None}
            for origin in ("passage", "modified_by_passage", "graph", "rule")
        }

    refusals = sum(1 for e in out_of_scope if answer_format.is_refusal(e.get("answer")))
    summary["out_of_scope_refusals"] = {"count": refusals,
                                        "denominator": len(out_of_scope),
                                        "measured": generate}

    # A wrongly refused in-scope question is a failure: keep it in the
    # denominator instead of letting it shrink and flatter the format metrics.
    wrong_refusals = sum(1 for e in in_scope if answer_format.is_refusal(e.get("answer")))
    summary["in_scope_wrong_refusals"] = {"count": wrong_refusals,
                                          "denominator": len(in_scope),
                                          "measured": generate}

    # Refusals decided by the scope gate, before any LLM call (measured even without LLM).
    def gated(entry):
        steps = (entry.get("trace") or {}).get("steps") or []
        return any(s.get("name") == "scope" and s.get("status") == "refused" for s in steps)
    summary["out_of_scope_refused_before_llm"] = {
        "count": sum(gated(e) for e in out_of_scope), "denominator": len(out_of_scope)}
    summary["in_scope_refused_before_llm"] = {
        "count": sum(gated(e) for e in in_scope), "denominator": len(in_scope)}

    # Week 6: the imposed (a)-(d) format, on every in-scope question
    # (26 of the 30 test questions in the normal case).
    denominator = len(in_scope)

    if generate:
        in_abcd = sum(1 for e in in_scope
                      if (e.get("sections") or {}).get("complete") is True)
        levels = Counter((e.get("sections") or {}).get("confidence_level")
                         for e in in_scope)
        with_citation_in_c = sum(
            1 for e in in_scope
            if ((e.get("sections") or {}).get("citations") or "").strip()
        )

        summary["answers_in_abcd_format"] = {"count": in_abcd,
                                             "denominator": denominator}
        summary["confidence_levels"] = {
            level: levels.get(level, 0)
            for level in ("elevee", "moyenne", "faible")
        }
        summary["confidence_levels"]["missing"] = sum(
            1 for e in in_scope
            if (e.get("sections") or {}).get("confidence_level")
            not in ("elevee", "moyenne", "faible")
        )
        summary["confidence_levels"]["denominator"] = denominator
        summary["answers_with_citation_in_c"] = {
            "count": with_citation_in_c,
            "denominator": denominator,
        }
    else:
        note = "no LLM answer: nothing to check (--no-llm)"
        summary["answers_in_abcd_format"] = {"count": None,
                                             "denominator": denominator,
                                             "measured": False, "note": note}
        summary["confidence_levels"] = {"elevee": None, "moyenne": None,
                                        "faible": None, "missing": None,
                                        "denominator": denominator,
                                        "measured": False, "note": note}
        summary["answers_with_citation_in_c"] = {"count": None,
                                                 "denominator": denominator,
                                                 "measured": False, "note": note}

    # Week 6: expected (law, article) references, retrieved and cited.
    # count = at least one expected article found; all_found = every one found.
    in_scope_retrieved = [
        e for e in in_scope
        if (e.get("expected_retrieved") or {}).get("measured")
    ]
    summary["expected_article_retrieved"] = {
        "count": sum(
            1 for e in in_scope_retrieved
            if (e["expected_retrieved"].get("found") or 0) >= 1
        ),
        "all_found": sum(
            1 for e in in_scope_retrieved
            if e["expected_retrieved"].get("expected")
            and e["expected_retrieved"].get("found")
            == e["expected_retrieved"].get("expected")
        ),
        "denominator": len(in_scope),
        "measured": len(in_scope_retrieved) == len(in_scope),
    }
    if len(in_scope_retrieved) != len(in_scope):
        summary["expected_article_retrieved"]["note"] = (
            f"{len(in_scope) - len(in_scope_retrieved)} in-scope question(s) "
            "not measured"
        )

    in_scope_cited = [
        e for e in in_scope
        if (e.get("expected_cited") or {}).get("measured")
    ]
    if not generate:
        summary["expected_article_cited"] = {
            "count": None, "all_found": None, "denominator": len(in_scope),
            "measured": False, "note": "no LLM answer (--no-llm)",
        }
    elif not in_scope_cited:
        note = ("no citation checker (citation_check.py absent)"
                if not any(checker_of(e) for e in in_scope)
                else "no citation measured")
        summary["expected_article_cited"] = {
            "count": None, "all_found": None, "denominator": len(in_scope),
            "measured": False, "note": note,
        }
    else:
        summary["expected_article_cited"] = {
            "count": sum(
                1 for e in in_scope_cited
                if (e["expected_cited"].get("found") or 0) >= 1
            ),
            "all_found": sum(
                1 for e in in_scope_cited
                if e["expected_cited"].get("expected")
                and e["expected_cited"].get("found")
                == e["expected_cited"].get("expected")
            ),
            "denominator": len(in_scope),
            "measured": len(in_scope_cited) == len(in_scope),
        }
        if len(in_scope_cited) != len(in_scope):
            summary["expected_article_cited"]["note"] = (
                f"{len(in_scope) - len(in_scope_cited)} in-scope question(s) "
                "not measured"
            )

    complete = sum(1 for e in entries if is_complete(e))
    summary["complete_traces"] = {
        "count": complete,
        "denominator": len(entries),
        "measured": generate,
        "note": "out-of-scope: documents/relations may be empty"
                if not generate else None,
    }

    calls = Counter()
    failed = Counter()
    for entry in entries:
        for tool in entry["trace"].get("tools", []):
            calls[tool["name"]] += 1
            if tool.get("status") == "error":
                failed[tool["name"]] += 1
    summary["tool_calls"] = {
        "by_tool": {name: {"calls": calls[name], "failed": failed[name]}
                    for name in sorted(calls)},
        "total_calls": sum(calls.values()),
        "total_failed": sum(failed.values()),
        "denominator": len(entries),
    }

    cut_off = sum(1 for e in entries if e.get("finish_reason") == "length")
    summary["answers_cut_off"] = {"count": cut_off,
                                  "denominator": len(entries),
                                  "measured": generate}

    return summary


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-llm", action="store_true",
                        help="run_traced(generate=False): no Groq call, no answer")
    parser.add_argument("--limit", type=int, default=None,
                        help="only the first N questions (dry checks)")
    parser.add_argument("--cache", choices=("use", "refresh", "only"),
                        default="use",
                        help="LLM cache mode: use (default), refresh or only "
                             "(offline replay, no API)")
    parser.add_argument("--overwrite", action="store_true",
                        help="replace an existing --out file (default: refuse)")
    parser.add_argument("--questions", type=Path, default=QUESTIONS_PATH)
    parser.add_argument("--chunks", type=Path, default=CHUNKS_PATH,
                        help="chunk index used for the expected (law, article) pairs")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args(argv)


def _ratio(metric: dict) -> str:
    """count/denominator, or "non mesuré" when the run could not measure it."""
    if metric.get("measured") is False or metric.get("count") is None:
        return "non mesuré"
    return f"{metric['count']}/{metric['denominator']}"


def _article_ratio(metric: dict) -> str:
    """count/denominator (at least one article) with the "all found" count."""
    if metric.get("measured") is False or metric.get("count") is None:
        return "non mesuré"
    return (f"{metric['count']}/{metric['denominator']} "
            f"(tous : {metric.get('all_found', 0)})")


def markdown_table(summary: dict, run_meta: dict) -> str:
    """Short Markdown version of the summary: one line per metric, count/denominator."""
    lines = [
        f"# Résultats — {run_meta['date']}",
        "",
        f"{run_meta['questions']} questions, cache `{run_meta['cache_mode']}`, "
        f"prompt `{run_meta['prompt_version']}`.",
        "",
        "| Métrique | Valeur |",
        "|---|---|",
    ]

    rows = (
        ("Réponses dans le périmètre", "in_scope_answers"),
        ("Réponses hors périmètre", "out_of_scope_answers"),
        ("Erreurs", "errors"),
        ("Réponses avec citation", "answers_with_citation"),
        ("Références au format fixe", "answers_with_fixed_format"),
        ("Format (a)-(d) complet", "answers_in_abcd_format"),
        ("Citation en (c)", "answers_with_citation_in_c"),
        ("Article attendu retrouvé", "expected_article_retrieved"),
        ("Article attendu cité", "expected_article_cited"),
        ("Refus hors périmètre", "out_of_scope_refusals"),
        ("Refus à tort (dans le périmètre)", "in_scope_wrong_refusals"),
        ("Refus avant le LLM (hors périmètre)", "out_of_scope_refused_before_llm"),
        ("Refus avant le LLM (dans le périmètre, à tort)", "in_scope_refused_before_llm"),
        ("Traces complètes", "complete_traces"),
        ("Réponses coupées", "answers_cut_off"),
    )
    for label, key in rows:
        metric = summary.get(key)
        if isinstance(metric, dict):
            formatter = (_article_ratio if key.startswith("expected_article_")
                         else _ratio)
            lines.append(f"| {label} | {formatter(metric)} |")

    confidence = summary.get("confidence_levels") or {}
    if confidence.get("measured") is False:
        lines.append("| Confiance (élevée/moyenne/faible/absente) | non mesuré |")
    else:
        denominator = confidence.get("denominator", 0)
        for label, key in (("élevée", "elevee"), ("moyenne", "moyenne"),
                           ("faible", "faible"), ("absente", "missing")):
            lines.append(f"| Confiance {label} | "
                         f"{confidence.get(key, 0)}/{denominator} |")

    lines.append(f"| Appels API | {run_meta['api_calls']} |")
    lines.append(f"| Hits de cache | {run_meta['cache_hits']} |")
    return "\n".join(lines) + "\n"


def judging_rows(entries: list[dict]) -> list[dict]:
    """One CSV row per question; the five human columns stay empty."""
    rows = []
    for entry in entries:
        retrieved = entry.get("expected_retrieved") or {}
        cited = entry.get("expected_cited") or {}

        if entry.get("out_of_scope"):
            retrieved_text = "—"
            cited_text = "—"
        else:
            retrieved_text = (
                "non mesuré" if retrieved.get("measured") is False
                else f"{retrieved.get('found', 0)}/{retrieved.get('expected', 0)}"
            )
            cited_text = (
                "non mesuré"
                if cited.get("measured") is False or cited.get("found") is None
                else f"{cited.get('found', 0)}/{cited.get('expected', 0)}"
            )

        rows.append({
            # 1-based: the questions file calls them Q1..Q30.
            "question_index": entry["question_index"] + 1,
            "lang": entry.get("lang") or "",
            "question": entry.get("question") or "",
            "expected_law": entry.get("expected_law") or "",
            "expected_article": entry.get("expected_article") or "",
            "expected_answer": entry.get("expected_answer") or "",
            "key_points": " | ".join(entry.get("key_points") or []),
            "system_answer": entry.get("answer") or "",
            "expected_retrieved": retrieved_text,
            "expected_cited": cited_text,
            "verdict": "",
            "missing_key_points": "",
            "cause": "",
            "judge": "",
            "note": "",
        })
    return rows


def write_judging_sheet(path: Path, entries: list[dict]) -> bool:
    """Write the sheet for the team; never replace an existing one."""
    if path.exists():
        print(f"Judging sheet already exists, refusing to overwrite: {path}",
              file=sys.stderr, flush=True)
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=JUDGING_COLUMNS)
        writer.writeheader()
        writer.writerows(judging_rows(entries))
    print(f"Judging sheet saved to {path}", file=sys.stderr, flush=True)
    return True


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    generate = not args.no_llm

    if args.out.exists() and not args.overwrite:
        print(f"Refusing to overwrite {args.out}. "
              "Move it away, give another --out path, or pass --overwrite.",
              file=sys.stderr)
        return 1

    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    if args.limit is not None:
        questions = questions[:args.limit]

    print(f"{len(questions)} questions | generate={generate} | "
          f"cache={args.cache} | out={args.out}",
          file=sys.stderr, flush=True)

    # LegalRAGPipeline prints its loading steps; keep stdout for the summary.
    loading = io.StringIO()
    try:
        with contextlib.redirect_stdout(loading):
            pipeline = LegalRAGPipeline(cache_mode=args.cache)
    except Exception as error:
        print(loading.getvalue(), file=sys.stderr)
        print(f"Pipeline initialization failed: {error}", file=sys.stderr)
        return 1

    chunks_by_id = load_chunks_by_id(args.chunks)
    pairs_by_lang = expected_refs.pairs_by_language(chunks_by_id)

    started = time.perf_counter()
    entries = []

    for index, question in enumerate(questions):
        text = question["question"]
        expected = question.get("expected_law")
        out_of_scope = expected == OUT_OF_SCOPE_SENTINEL

        print(f"[{index + 1}/{len(questions)}] {text[:70]}", file=sys.stderr, flush=True)

        # Everything the judging sheet needs, kept on the entry so --limit
        # runs never index the wrong question.
        base = {
            "question_index": index,
            "question": text,
            "lang": question.get("lang"),
            "expected_law": expected,
            "expected_article": question.get("expected_article") or "",
            "expected_answer": question.get("expected_answer") or "",
            "key_points": question.get("key_points") or [],
            "out_of_scope": out_of_scope,
        }

        try:
            result = pipeline.run_traced(text, generate=generate)
        except Exception as error:  # one failure must not lose the whole run
            entry = {
                **base,
                "answer": None,
                "finish_reason": None,
                "verification_warning": None,
                "error": f"{type(error).__name__}: {error}".replace(str(ROOT), "."),
                "checker": {},
                "trace": {"question": text, "steps": [], "missing_parts": []},
            }
            entry["expected_retrieved"] = expected_retrieval(
                entry, question, chunks_by_id, pairs_by_lang
            )
            entry["expected_cited"] = expected_citation(entry, question, generate)
            entries.append(entry)
            print(f"    ERROR: {type(error).__name__}: {error}", file=sys.stderr)
            continue

        trace = result["trace"].to_dict()
        entry = {
            **base,
            "answer": result["answer"],
            "finish_reason": result["finish_reason"],
            "verification_warning": result["verification_warning"],
            "sections": result.get("sections"),
            "checker": trace.get("checker") or {},
            "trace": trace,
        }
        entry["expected_retrieved"] = expected_retrieval(
            entry, question, chunks_by_id, pairs_by_lang
        )
        entry["expected_cited"] = expected_citation(entry, question, generate)
        entries.append(entry)

    cache_stats = {}
    stats = getattr(getattr(pipeline, "llm_cache", None), "stats", None)
    if callable(stats):
        cache_stats = stats()

    run_meta = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generate": generate,
        "model": pipeline.model_name,
        "prompt_version": answer_format.PROMPT_VERSION,
        "cache_mode": args.cache,
        "api_calls": cache_stats.get("api_calls", 0),
        "cache_hits": cache_stats.get("hits", 0),
        "questions_file": str(args.questions).replace(str(ROOT), "."),
        "questions": len(entries),
        "limit": args.limit,
        "elapsed_s": round(time.perf_counter() - started, 1),
    }

    # Traces first: a bug in the summary must never lose the API answers.
    write_payload(args.out, {"run": run_meta, "traces": entries})

    try:
        summary = summarize(entries, generate)
    except Exception:
        print(f"Summary failed; the {len(entries)} traces are saved in "
              f"{args.out} without a summary.", file=sys.stderr, flush=True)
        raise

    write_payload(args.out, {"run": run_meta, "summary": summary,
                             "traces": entries})

    md_path = args.out.with_suffix(".md")
    md_path.write_text(markdown_table(summary, run_meta), encoding="utf-8")

    has_answers = any((entry.get("answer") or "").strip() for entry in entries)
    if generate and has_answers:
        sheet_path = args.out.with_name(args.out.stem + "_judging.csv")
        try:
            write_judging_sheet(sheet_path, entries)
        except OSError as error:
            print(f"Judging sheet not written: {error}", file=sys.stderr,
                  flush=True)
    elif generate:
        print("Judging sheet not written: no answer in this run.",
              file=sys.stderr, flush=True)
    else:
        print("Judging sheet not written: --no-llm (no answer to judge).",
              file=sys.stderr, flush=True)

    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print(f"\nSaved {len(entries)} traces to {args.out} "
          f"and the table to {md_path}", file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
