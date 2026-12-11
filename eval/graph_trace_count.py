"""Generate W3 Graph Trace metrics for the 26 in-scope questions."""

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.search import graph_rag_compare as graph


OUTPUT_PATH = ROOT / "eval" / "graph_trace_count.json"


def main() -> None:
    chunks = graph.load_chunks()
    relations = graph.load_relations()
    versions = graph.load_versions()
    questions = graph.load_questions()
    search_results = graph.load_search_results()
    details = search_results["details"]

    question_records = []
    with_relation = 0
    relations_used_count = 0
    relations_sourced = 0
    hop1 = 0
    hop2 = 0
    with_versions = 0

    for index, question_data in enumerate(questions):
        if question_data.get("expected_law") == graph.OUT_OF_SCOPE_SENTINEL:
            continue

        top_chunks = [
            chunks[entry["chunk_id"]]
            for entry in details[index].get(
                f"{graph.RETRIEVAL}_top_k",
                [],
            )
            if entry["chunk_id"] in chunks
        ]
        trace = graph.build_graph_context_with_trace(
            question_data["question"],
            top_chunks,
            relations,
            versions,
        )

        relations_used = trace["relations_used"]
        versions_used = trace["versions_used"]

        if relations_used:
            with_relation += 1
        relations_used_count += len(relations_used)
        relations_sourced += sum(
            bool(relation.get("evidence", "").strip())
            for relation in relations_used
        )
        hop1 += sum(
            relation.get("hop") == 1
            for relation in relations_used
        )
        hop2 += sum(
            relation.get("hop") == 2
            for relation in relations_used
        )
        if versions_used:
            with_versions += 1

        question_records.append({
            "question_id": f"Q{index + 1}",
            "question": question_data["question"],
            "relations_used": relations_used,
            "versions_used": versions_used,
        })

    summary = {
        "in_scope_questions": len(question_records),
        "with_relation": with_relation,
        "relations_used": relations_used_count,
        "relations_sourced": relations_sourced,
        "hop1": hop1,
        "hop2": hop2,
        "with_versions": with_versions,
    }
    output = {
        "summary": summary,
        "questions": question_records,
    }

    OUTPUT_PATH.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
