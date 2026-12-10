"""Week 5, part C: run the traced pipeline on the test questions and measure it.

For each question of eval/test_questions.json (30, out-of-scope ones included),
call LegalRAGPipeline.run_traced() and save every trace plus the summary in
eval/week5_traces.json. The summary contains only the metrics of the guide
(section 6), each with its denominator.

Usage (from the project root):
    python eval/run_week5_traced.py                    # the real run (30 Groq calls)
    python eval/run_week5_traced.py --no-llm --limit 3 --out /tmp/dry.json
"""
import argparse
import contextlib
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

from src.search.graph_rag_compare import OUT_OF_SCOPE_SENTINEL   # noqa: E402
from src.search.pipeline import LegalRAGPipeline                  # noqa: E402

QUESTIONS_PATH = ROOT / "eval" / "test_questions.json"
DEFAULT_OUT = ROOT / "eval" / "week5_traces.json"

FIXED_STYLES = ("new_format", "new_format_ar")
RETRIEVAL_PARTS = ("documents", "relations")


def is_complete(entry: dict) -> bool:
    """A complete trace has no empty part; a failed question is never complete."""
    if entry.get("error"):
        return False
    missing = set((entry.get("trace") or {}).get("missing_parts") or [])
    if entry.get("out_of_scope"):
        missing -= set(RETRIEVAL_PARTS)
    return not missing


def checker_of(entry: dict) -> dict:
    """An entry that failed has no checker: never let that raise after the API run."""
    return entry.get("checker") or {}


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
            for origin in ("passage", "graph", "rule")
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
            for origin in ("passage", "graph", "rule")
        }

    refusals = sum(1 for e in out_of_scope
                   if (e.get("answer") or "").strip() == OUT_OF_SCOPE_SENTINEL)
    summary["out_of_scope_refusals"] = {"count": refusals,
                                        "denominator": len(out_of_scope),
                                        "measured": generate}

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
    parser.add_argument("--questions", type=Path, default=QUESTIONS_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    generate = not args.no_llm

    if args.out.exists():
        print(f"Refusing to overwrite {args.out}. "
              "Move it away or give another --out path.", file=sys.stderr)
        return 1

    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    if args.limit is not None:
        questions = questions[:args.limit]

    print(f"{len(questions)} questions | generate={generate} | out={args.out}",
          file=sys.stderr, flush=True)

    # LegalRAGPipeline prints its loading steps; keep stdout for the summary.
    loading = io.StringIO()
    try:
        with contextlib.redirect_stdout(loading):
            pipeline = LegalRAGPipeline()
    except Exception as error:
        print(loading.getvalue(), file=sys.stderr)
        print(f"Pipeline initialization failed: {error}", file=sys.stderr)
        return 1

    started = time.perf_counter()
    entries = []

    for index, question in enumerate(questions):
        text = question["question"]
        expected = question.get("expected_law")
        out_of_scope = expected == OUT_OF_SCOPE_SENTINEL

        print(f"[{index + 1}/{len(questions)}] {text[:70]}", file=sys.stderr, flush=True)

        try:
            result = pipeline.run_traced(text, generate=generate)
        except Exception as error:  # one failure must not lose the whole run
            entries.append({
                "question_index": index,
                "question": text,
                "expected_law": expected,
                "out_of_scope": out_of_scope,
                "answer": None,
                "finish_reason": None,
                "verification_warning": None,
                "error": f"{type(error).__name__}: {error}",
                "checker": {},
                "trace": {"question": text, "steps": [], "missing_parts": []},
            })
            print(f"    ERROR: {type(error).__name__}: {error}", file=sys.stderr)
            continue

        trace = result["trace"].to_dict()
        entries.append({
            "question_index": index,
            "question": text,
            "expected_law": expected,
            "out_of_scope": out_of_scope,
            "answer": result["answer"],
            "finish_reason": result["finish_reason"],
            "verification_warning": result["verification_warning"],
            "checker": trace.get("checker") or {},
            "trace": trace,
        })

    run_meta = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generate": generate,
        "model": pipeline.model_name,
        "questions_file": str(args.questions),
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

    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print(f"\nSaved {len(entries)} traces to {args.out}", file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
