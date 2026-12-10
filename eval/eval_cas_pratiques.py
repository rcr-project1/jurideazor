
"""Évaluation du pipeline sur les cas pratiques (gold standard)."""

import json
import sys
from pathlib import Path

# Project root
ROOT = Path(__file__).resolve().parents[1]

# Add project root to Python import path
sys.path.insert(0, str(ROOT))

# Import the real legal RAG pipeline
from src.search.pipeline import LegalRAGPipeline


GOLD_PATH = ROOT / "eval" / "cas_pratiques_gold.json"
OUTPUT_PATH = ROOT / "eval" / "cas_pratiques_eval.json"


def main():
    # Check whether the Gold file exists
    if not GOLD_PATH.exists():
        print(f"Fichier introuvable : {GOLD_PATH}")
        print("Attends que le fichier Gold soit disponible.")
        return

    # Load practical cases
    with open(GOLD_PATH, "r", encoding="utf-8") as f:
        gold_cases = json.load(f)

    if not gold_cases:
        print("Le fichier Gold ne contient aucun cas.")
        return

    print(f"Nombre de cas à évaluer : {len(gold_cases)}")

    # Initialize the pipeline only once
    pipeline = LegalRAGPipeline()

    results = []

    # Evaluate each case
    for case in gold_cases:
        case_id = case.get("id", case.get("case_id"))
        question = case["question"]

        print(f"\nÉvaluation du cas {case_id}...")

        # Run the pipeline with Groq generation
        result = pipeline.run(question, generate=True)

        entry = {
            "case_id": case_id,
            "question": question,
            "gold_answer": case["answer"],
            "articles_needed": case.get("articles_needed", []),
            "retrieved_chunk_ids": [
                c["chunk_id"] for c in result["retrieved_chunks"]
            ],
            "system_answer": result["answer"],
            "finish_reason": result.get("finish_reason"),
            "rules_applied": result["rules_applied"],
            "correct": "",
            "cause": "",
            "explanation": ""
        }
        results.append(entry)

        print("Rules applied:", result["rules_applied"])
        print("Finish reason:", result.get("finish_reason"))
    # Save evaluation results
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(
            results,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\nÉvaluation terminée.")
    print(f"Fichier généré : {OUTPUT_PATH}")
    print(f"Nombre de cas évalués : {len(results)}")
    print("Remplis ensuite 'correct', 'cause' et 'explanation' manuellement.")


if __name__ == "__main__":
    main()
