"""Apply the rules engine to 10 selected test questions."""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))

from engine import apply_rules, extract_articles

QUESTIONS_PATH = ROOT / "eval" / "test_questions.json"
SEARCH_RESULTS_PATH = ROOT / "data" / "search" / "comparison_results.json"
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.json"
OUTPUT_PATH = ROOT / "eval" / "rules_evaluation.json"
BEFORE_PATH = ROOT / "eval" / "rules_evaluation_before.json"

# 10 selected questions (0-based question_id)
SELECTED = [0, 1, 3, 8, 9, 16, 17, 18, 19, 23]

VALID_RATINGS = {"جيد", "جزئي", "غير كافٍ"}
VALID_HELPFUL = {"yes", "no"}

# Manual judgement, filled AFTER reading the generated contexts.
# It lives here (not in the output file) so re-running the script
# never erases it. Example:
#   0: {"rating": "جيد", "helpful": "yes", "explanation": "..."},
MANUAL = {
    0:  {"rating": "جيد", "helpful": "yes",
         "explanation": "Art. 22 marqué ABROGÉ, Art. 2 de 97-03 (40 h) signalé comme texte en vigueur."},
    1:  {"rating": "جيد", "helpful": "yes",
         "explanation": "Art. 31 (conditions, 20 %) et Art. 32 (majoration 50 %) présents."},
    3:  {"rating": "جزئي", "helpful": "no",
         "explanation": "Art. 14 de 90-03 présent, mais l'Art. 2 (missions) manque."},
    8:  {"rating": "جيد", "helpful": "yes",
         "explanation": "Art. 39, 40 et 41 présents (droit, 2,5 jours/mois, 30 jours max)."},
    9:  {"rating": "جيد", "helpful": "yes",
         "explanation": "Art. 63 présent (modification par volonté commune)."},
    16: {"rating": "غير كافٍ", "helpful": "no",
         "explanation": "Retrieval hors sujet ; la loi 90-11 n'est pas récupérée."},
    17: {"rating": "جزئي", "helpful": "yes",
         "explanation": "Art. 3 de 91-29 présent ; Art. 2 manque. Les étiquettes de loi évitent le mélange avec 91-30."},
    18: {"rating": "غير كافٍ", "helpful": "no",
         "explanation": "Ordonnance 97-03 non récupérée."},
    19: {"rating": "جزئي", "helpful": "no",
         "explanation": "Préambule et Art. 1 de 22-16 seulement ; l'article ajouté manque."},
    23: {"rating": "جيد", "helpful": "yes",
         "explanation": "Art. 2 de 97-03 (40 h sur 5 jours) en chunk 1."},
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    questions = load_json(QUESTIONS_PATH)
    chunks = load_json(CHUNKS_PATH)
    search_data = load_json(SEARCH_RESULTS_PATH)

    # Keep the "before" run for the before/after comparison.
    if OUTPUT_PATH.exists() and not BEFORE_PATH.exists():
        shutil.copy(OUTPUT_PATH, BEFORE_PATH)
        print(f"Saved previous results to {BEFORE_PATH.name}")

    # Map each chunk ID to its original chunk
    chunk_map = {c["chunk_id"]: c for c in chunks}

    # Search details must correspond to the same questions
    search_details = search_data.get("details", [])

    if len(search_details) != len(questions):
        raise ValueError(
            "Question count mismatch between test_questions.json "
            "and comparison_results.json"
        )

    results = []

    for idx in SELECTED:
        if idx >= len(questions):
            raise IndexError(f"Question index {idx} out of range.")

        q = questions[idx]
        search_q = search_details[idx]

        if q["question"] != search_q["question"]:
            raise ValueError(
                f"Question mismatch at index {idx}. "
                "Regenerate comparison_results.json using test_questions.json."
            )

        # Same numbering as question_id in the output file.
        print(f"\nQ{idx}: {q['question'][:80]}...")

        # Retrieve the E5 top-k chunks (same retrieval as the pipeline and GraphRAG)
        hybrid_hits = search_q.get("e5_top_k", [])
        top_chunks = []
        missing_ids = []

        for hit in hybrid_hits:
            chunk_id = hit.get("chunk_id")
            chunk = chunk_map.get(chunk_id)

            if chunk is not None:
                top_chunks.append(chunk)
            else:
                missing_ids.append(chunk_id)

        print(f"  Retrieved chunks: {len(top_chunks)}")

        if missing_ids:
            print(f"  WARNING: chunk_id not found in chunks.json: {missing_ids}")

        # Sanity check: the engine needs a law for every chunk
        # (from chunk fields or from the source filename).
        found = extract_articles(top_chunks)
        unknown_law = [a["article"] for a in found if not a["law"]]
        if unknown_law:
            print(f"  WARNING: law not identified for articles {unknown_law} "
                  "(check the source_file key in chunks.json)")

        # Apply rules to the retrieved chunks
        result = apply_rules(
            q["question"],
            articles=top_chunks
        )

        manual = MANUAL.get(idx, {})

        entry = {
            "question_id": idx,
            "question": q["question"],
            "expected_article": q.get("expected_article", ""),
            "retrieved_chunks": len(top_chunks),
            "articles_processed": result.get("articles_processed", []),
            "rules_applied": result.get("rules_applied", []),
            "notes_count": len(result.get("notes", [])),
            "context": result.get(
                "context",
                result.get("enriched_context", "")
            ),
            "rating": manual.get("rating", ""),
            "helpful": manual.get("helpful", ""),
            "explanation": manual.get("explanation", ""),
        }

        results.append(entry)

        print(f"  Rules: {entry['rules_applied']}")
        print(f"  Notes: {entry['notes_count']}")

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    total_rules = sum(len(r["rules_applied"]) for r in results)

    print("\n" + "=" * 50)
    print(f"Questions processed: {len(results)}")
    print(f"Total applied rules: {total_rules}")
    print(f"Output: {OUTPUT_PATH}")

    # Final score, only once every question has been judged.
    unrated = [
        r["question_id"] for r in results
        if r["rating"] not in VALID_RATINGS
        or r["helpful"] not in VALID_HELPFUL
    ]

    if unrated:
        print(f"\nNot yet judged (fill MANUAL): {unrated}")
    else:
        helpful = sum(r["helpful"] == "yes" for r in results)
        print(f"\n{helpful}/{len(results)} helpful")


if __name__ == "__main__":
    main()