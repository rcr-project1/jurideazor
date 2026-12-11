"""قياس الاستشهادات في 52 إجابة محفوظة من الأسبوع 4، بدون أي استدعاء لـ Groq."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "search"))
from citation_check import check_citations, graph_refs   # noqa: E402
from sources import law_from_path                         # noqa: E402

IN = ROOT / "eval" / "graphrag_results_groq_20261205.json"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "eval" / "citation_baseline_w4.json"

results = json.load(open(IN, encoding="utf-8"))
rows = []
for q in results:
    if q.get("expected_law") == "__HORS_CONTEXTE__":
        continue  # الأسئلة خارج النطاق لا تحتوي على استشهادات
    passages = [(law_from_path(c["source"]), str(c["article"])) for c in q["retrieved_chunks"]]
    for system in ("rag", "graphrag"):
        answer = q.get(f"{system}_answer")
        if not isinstance(answer, str) or not answer:
            continue
        allowed = {p: "passage" for p in passages}
        if system == "graphrag":
            for ref in graph_refs(q.get("graph_context")):
                allowed.setdefault(ref, "graph")
        r = check_citations(answer, allowed, passages)
        rows.append({"question_index": q["question_index"], "system": system, **r})

summary = {
    "answers": len(rows),
    "with_citation": sum(r["has_citation"] for r in rows),
    "valid": sum(r["valid"] for r in rows),
    "outside": sum(r["outside"] for r in rows),
    "unresolved": sum(r["unresolved"] for r in rows),
    "valid_by_origin": {o: sum(c.get("origin") == o for r in rows for c in r["citations"]) for o in ("passage", "graph", "rule")},
}
for system in ("rag", "graphrag"):
    s = [r for r in rows if r["system"] == system]
    summary[system] = {"answers": len(s), "with_citation": sum(r["has_citation"] for r in s),
                       "valid": sum(r["valid"] for r in s), "outside": sum(r["outside"] for r in s)}
json.dump({"summary": summary, "answers": rows}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps(summary, ensure_ascii=False, indent=2))
