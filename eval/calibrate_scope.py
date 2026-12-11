"""Choose the out-of-scope threshold (best E5 score) on calibration questions only.

Questions: eval/scope_calibration_questions.json (none of them is in the test or held-out set).
Each question is searched with the pipeline's own retrieval (LegalRAGPipeline.retrieve, E5, top 5);
its score is the best passage score. Rule, fixed before looking at the test set:
  1. never refuse a labour-law question: the threshold is below the lowest in-scope score;
  2. refuse as many out-of-scope questions as possible: the threshold is the midpoint between
     the lowest in-scope score and the highest out-of-scope score below it.
A BM25 second opinion (one threshold per language, same rule) was tested and is recorded under
"bm25_tested_not_used": it refused 15/18 out-of-scope calibration questions instead of 11/18, but it
also refused real labour-law questions typed without accents or very short (BM25 counts exact
words, accents included), so the gate uses E5 only.
Output: src/search/scope_threshold.json (read by run_traced) with every score, for review.

Run from the repository root:  python eval/calibrate_scope.py
"""
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.search.pipeline import LegalRAGPipeline  # noqa: E402
from src.search import search_compare                 # noqa: E402
from src.search.graph_rag_compare import detect_lang  # noqa: E402

QUESTIONS = ROOT / "eval" / "scope_calibration_questions.json"
OUT = ROOT / "src" / "search" / "scope_threshold.json"


def best_score(pipeline, question: str) -> float:
    chunks = pipeline.retrieve(question)
    return max(float(c["retrieval_score"]) for c in chunks)


def midpoint_threshold(in_scores, out_scores):
    """Midpoint between the lowest in-scope score and the highest out-of-scope score below it."""
    low_in = min(in_scores)
    below = [s for s in out_scores if s < low_in]
    return round((low_in + max(below)) / 2, 4) if below else None


def main() -> int:
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    with contextlib.redirect_stdout(io.StringIO()):
        pipeline = LegalRAGPipeline()
    scored = {k: [dict(q, score=round(best_score(pipeline, q["question"]), 4)) for q in data[k]]
              for k in ("in_scope", "out_of_scope")}
    low_in = min(q["score"] for q in scored["in_scope"])
    below = [q["score"] for q in scored["out_of_scope"] if q["score"] < low_in]
    if not below:
        print("No out-of-scope question scores below every in-scope question: no threshold.")
        return 1
    threshold = round((low_in + max(below)) / 2, 4)
    e5_refused = sum(q["score"] < threshold for q in scored["out_of_scope"])
    e5_wrong = sum(q["score"] < threshold for q in scored["in_scope"])
    # BM25 second opinion, one threshold per language (the language the pipeline detects).
    bm25 = search_compare.load_bm25_index()
    for kind in ("in_scope", "out_of_scope"):
        for q in scored[kind]:
            q["detected_lang"] = detect_lang(q["question"])
            q["bm25"] = round(search_compare.search_bm25(q["question"], bm25, 1)[0][1], 4)
    bm25_thresholds = {}
    for lang in ("fr", "ar"):
        ins = [q["bm25"] for q in scored["in_scope"] if q["detected_lang"] == lang]
        outs = [q["bm25"] for q in scored["out_of_scope"] if q["detected_lang"] == lang]
        t = midpoint_threshold(ins, outs)
        if t is not None:
            bm25_thresholds[lang] = t

    def refused(q):
        t = bm25_thresholds.get(q["detected_lang"])
        return q["score"] < threshold or (t is not None and q["bm25"] < t)

    result = {
        "threshold": threshold,
        "gate": "refuse if the best E5 score < threshold (E5 only)",
        "bm25_tested_not_used": {"thresholds": bm25_thresholds,
                                 "reason": "refuses real questions typed without accents or very short"},
        "score": "best E5 passage score (LegalRAGPipeline.retrieve, top 5)",
        "rule": "midpoint between the lowest in-scope score and the highest out-of-scope score below it",
        "calibration": {
            "in_scope": len(scored["in_scope"]), "out_of_scope": len(scored["out_of_scope"]),
            "lowest_in_scope": low_in, "out_of_scope_refused": e5_refused, "in_scope_refused": e5_wrong,
            "with_bm25": {
                "out_of_scope_refused": sum(refused(q) for q in scored["out_of_scope"]),
                "in_scope_refused": sum(refused(q) for q in scored["in_scope"]),
            },
        },
        "questions": scored,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["calibration"], ensure_ascii=False))
    print("E5 threshold", threshold, "| BM25 tested, not used:", bm25_thresholds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
