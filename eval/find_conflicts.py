"""استخراج التعارضات بين العلاقات.

Usage:
    python eval/find_conflicts.py
"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELATIONS_PATH = ROOT / "data" / "processed" / "relations.json"
OUTPUT_PATH = ROOT / "eval" / "relation_conflicts.json"


def main():
    relations = json.load(open(RELATIONS_PATH, encoding="utf-8"))

    # تجميع العلاقات حسب المصدر والهدف
    art_groups = defaultdict(list)
    for r in relations:
        key = (r["source_law"], r["source_article"],
               r["target_law"], r["target_articles"])
        art_groups[key].append(r)

    # استخراج التعارضات (أكثر من نوع علاقة لنفس الزوج)
    conflicts = []
    for key, group in art_groups.items():
        types = set(r["relation"] for r in group)
        if len(types) > 1:
            conflicts.append({
                "source_law": key[0],
                "source_article": key[1],
                "target_law": key[2],
                "target_articles": key[3],
                "relation_types": sorted(types),
                "evidences": [
                    {"relation": r["relation"], "evidence": r["evidence"][:300]}
                    for r in group
                ],
                "verdict": "",
                "correct_relation": "",
                "notes": ""
            })

    # حفظ النتائج
    json.dump(conflicts, open(OUTPUT_PATH, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    print(f"تعارضات مستخرجة: {len(conflicts)}")
    print(f"المخرج: {OUTPUT_PATH}")

    # عرض أمثلة
    for c in conflicts[:3]:
        print(f"\n  {c['source_law']} art.{c['source_article']} -> "
              f"{c['target_law']} art.{c['target_articles']}")
        for e in c["evidences"]:
            print(f"    [{e['relation']}] {e['evidence'][:100]}...")


if __name__ == "__main__":
    main()
