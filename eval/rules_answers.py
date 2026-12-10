
"""Compare RAG answers with and without the Rules Engine (BEFORE)."""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search.pipeline import LegalRAGPipeline
from src.search import graph_rag_compare


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if not os.getenv("GROQ_API_KEY"):
        raise EnvironmentError(
            "GROQ_API_KEY is missing. Set it in this PowerShell window first."
        )

    questions = load_json(ROOT / "eval" / "test_questions.json")
    triggers = load_json(ROOT / "eval" / "rules_triggers_before.json")

    details = load_json(
        ROOT / "data" / "search" / "comparison_results.json"
    )["details"]

    chunks = {
        c["chunk_id"]: c
        for c in load_json(ROOT / "data" / "processed" / "chunks.json")
    }

    if len(details) != len(questions):
        raise ValueError("Question count mismatch in comparison_results.json")

    if not triggers:
        raise ValueError("No questions found in rules_triggers_before.json")

    pipeline = LegalRAGPipeline()
    results = []

    for number, trigger in enumerate(triggers, start=1):
        question_id = trigger["question_id"]

        if question_id < 0 or question_id >= len(questions):
            raise ValueError(f"Invalid question_id: {question_id}")

        question = questions[question_id]["question"]
        detail = details[question_id]

        if question != trigger["question"] or question != detail["question"]:
            raise ValueError(f"Question mismatch at index {question_id}")

        top_chunks = [
            chunks[h["chunk_id"]]
            for h in detail.get("e5_top_k", [])
            if h["chunk_id"] in chunks
        ]

        if not top_chunks:
            raise ValueError(
                f"No E5 chunks found for question {question_id}"
            )

        if len(top_chunks) != 5:
            raise ValueError(
                f"Expected 5 E5 chunks for question {question_id}, "
                f"but found {len(top_chunks)}"
            )

        print("\n" + "=" * 65)
        print(f"Question {number}/{len(triggers)} — ID {question_id}")
        print(question)
        print("Rules:", trigger["rules_applied"])

        # First answer: ordinary RAG, without Rules Engine context.
        print("\n[1/2] Generating answer WITHOUT rules...")
        messages_without_rules = graph_rag_compare.build_rag_messages(
            question,
            top_chunks,
        )

        answer_without, finish_without = graph_rag_compare.call_llm(
            messages=messages_without_rules,
            model=pipeline.model_name,
        )

        # Second answer: same chunks, with Rules Engine context.
        print("\n[2/2] Generating answer WITH rules...")
        rules_result = pipeline.apply_legal_rules(
            question,
            top_chunks,
        )

        answer_with, finish_with = pipeline.generate_answer(
            question,
            top_chunks,
            rules_result,
        )

        entry = {
            "question_id": question_id,
            "question": question,
            "retrieved_chunk_ids": [
                c["chunk_id"] for c in top_chunks
            ],
            "rules_applied": rules_result["rules_applied"],
            "answer_without_rules": answer_without,
            "finish_reason_without_rules": finish_without,
            "answer_with_rules": answer_with,
            "finish_reason_with_rules": finish_with,
            "judgment": "",
            "explanation": "",
        }

        results.append(entry)

        # Save after every completed question in case execution is interrupted.
        save_json(ROOT / args.out, results)

        print("Finish without rules:", finish_without)
        print("Finish with rules:", finish_with)
        print("Saved completed pairs:", len(results))

    print("\nEvaluation completed.")
    print("Questions compared:", len(results))
    print("Output:", ROOT / args.out)


if __name__ == "__main__":
    main()
