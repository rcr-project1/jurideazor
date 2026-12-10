"""Count named versions and reported conflicts across the evaluation questions."""

import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))

from engine import apply_rules  # noqa: E402

OUT = ROOT / (
    sys.argv[1]
    if len(sys.argv) > 1
    else "eval/versions_conflicts_count.json"
)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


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

rows = []

for i, (q, d) in enumerate(zip(questions, details)):
    if q["question"] != d["question"]:
        raise ValueError(f"Question mismatch at index {i}")

    if q.get("expected_law") == "__HORS_CONTEXTE__":
        continue

    top = [
        chunks[h["chunk_id"]]
        for h in d.get("e5_top_k", [])
        if h["chunk_id"] in chunks
    ]

    vc = apply_rules(q["question"], articles=top)["versions_conflicts"]

    rows.append({
        "question_id": i,
        "question": q["question"],
        "versions_conflicts": vc,
    })

named = [
    r for r in rows
    if any(e["version"] for e in r["versions_conflicts"])
]

conflict = [
    r for r in rows
    if any(e["conflict"] for e in r["versions_conflicts"])
]

kinds = collections.Counter(
    e["conflict"]
    for r in rows
    for e in r["versions_conflicts"]
    if e["conflict"]
)

summary = {
    "in_scope_questions": len(rows),
    "with_named_version": len(named),
    "with_reported_conflict": len(conflict),
    "conflicts_by_kind": dict(kinds),
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(
    json.dumps(
        {"summary": summary, "questions": rows},
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)

print(json.dumps(summary, ensure_ascii=False, indent=2))
