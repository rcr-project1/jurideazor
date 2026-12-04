"""اختيار 30 علاقة عشوائية للتحقق اليدوي.

Usage:
    python eval/verify_relations.py
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELATIONS_PATH = ROOT / "data" / "processed" / "relations.json"
OUTPUT_PATH = ROOT / "eval" / "relation_verification.json"

random.seed(42)


def main():
    relations = json.load(open(RELATIONS_PATH, encoding="utf-8"))

    # اختيار 30 علاقة عشوائية
    sample = random.sample(relations, min(30, len(relations)))

    # تحضير قالب التحقق
    verification = []
    for i, r in enumerate(sample, 1):
        verification.append({
            "id": i,
            "source_law": r["source_law"],
            "source_article": r["source_article"],
            "relation": r["relation"],
            "target_law": r["target_law"],
            "target_articles": r["target_articles"],
            "evidence": r["evidence"][:500],
            "verified": "",
            "correct": "",
            "notes": ""
        })

    json.dump(verification, open(OUTPUT_PATH, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    print(f"علاقات مختارة: {len(verification)}")
    print(f"المخرج: {OUTPUT_PATH}")

    # توزيع الأنواع
    types = {}
    for v in verification:
        types[v["relation"]] = types.get(v["relation"], 0) + 1
    print(f"التوزيع: {types}")


if __name__ == "__main__":
    main()
