
"""Count, for every in-scope test question, which rules the engine applies (no LLM)."""

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))

from engine import apply_rules  # noqa: E402

OUT_OF_SCOPE = "__HORS_CONTEXTE__"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    questions = load(ROOT / "eval" / "test_questions.json")
    details = load(
        ROOT / "data" / "search" / "comparison_results.json"
    )["details"]

    chunks = {
        c["chunk_id"]: c
        for c in load(ROOT / "data" / "processed" / "chunks.json")
    }

    if len(details) != len(questions):
        raise ValueError(
            "Run search_compare.py --questions eval/test_questions.json first."
        )

    results = []

    for i, (q, d) in enumerate(zip(questions, details)):
        if q["question"] != d["question"]:
            raise ValueError(f"Question mismatch at index {i}")

        if q.get("expected_law") == OUT_OF_SCOPE:
            continue

        top = [
            chunks[h["chunk_id"]]
            for h in d.get("e5_top_k", [])
            if h["chunk_id"] in chunks
        ]

        r = apply_rules(q["question"], articles=top)

        results.append({
            "question_id": i,
            "question": q["question"],
            "rules_applied": r["rules_applied"],
            "articles_processed": r["articles_processed"]
        })

    output_path = ROOT / args.out
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    per_rule = collections.Counter(
        rule
        for result in results
        for rule in result["rules_applied"]
    )

    print(f"in-scope questions: {len(results)}")
    print(
        "questions with at least one rule: "
        f"{sum(bool(r['rules_applied']) for r in results)}/{len(results)}"
    )

    for rule, count in sorted(per_rule.items()):
        print(f"  {rule}: {count} questions")


if __name__ == "__main__":
    main()
