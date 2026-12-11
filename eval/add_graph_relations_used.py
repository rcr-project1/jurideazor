"""Add graph_relations_used to eval/graphrag_results_s5.json without any API call.

The week 5 run (commit 876a69c) was made before the trace commit, so its results
file has no graph_relations_used. This script rebuilds the graph trace of each
question with the same inputs as run_comparison (same questions, chunks, E5 top-5,
relations, versions) and adds relations_used only if the rebuilt text is identical
to the graph_context saved by the run; otherwise it stops.

Run from the repository root:  python eval/add_graph_relations_used.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.search import graph_rag_compare as g  # noqa: E402

RESULTS = ROOT / "eval" / "graphrag_results_s5.json"


def main() -> int:
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    questions = g.load_questions()
    chunk_map = g.load_chunks()
    details = g.load_search_results()["details"]
    relations, versions = g.load_relations(), g.load_versions()
    added = 0
    for entry in results:
        qi = entry["question_index"]
        if questions[qi].get("expected_law") == g.OUT_OF_SCOPE_SENTINEL:
            entry["graph_relations_used"] = []
            continue
        top = [chunk_map[e["chunk_id"]] for e in details[qi][f"{g.RETRIEVAL}_top_k"]]
        trace = g.build_graph_context_with_trace(questions[qi]["question"], top, relations, versions)
        if trace["text"] != entry["graph_context"]:
            print(f"Q{qi + 1}: rebuilt graph context differs from the saved one; nothing written.")
            return 1
        entry["graph_relations_used"] = trace["relations_used"]
        added += 1
    RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"graph_relations_used added to {added} in-scope questions; all rebuilt texts identical.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
