"""W1 — ربط كل مقطع (chunk) بمرجعه الرسمي: النص، المادة، تاريخ النص، رقم الجريدة."""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_INDEX = ROOT / "data" / "corpus_index.csv"

# اسم نوع النص كما يُكتب في الاستشهاد الفرنسي ثم العربي
TYPE_LABELS = {"law": "loi", "ordinance": "ordonnance", "legislative_decree": "décret législatif"}
TYPE_LABELS_AR = {"loi": "القانون", "ordonnance": "الأمر", "décret législatif": "المرسوم التشريعي"}

# رقم النص في مسار الملف، مثال: texts/1990/loi-90-11.txt -> 90-11
LAW_NUMBER = re.compile(r"(\d{2,4}-\d{1,3})")


def load_corpus_index(path=CORPUS_INDEX):
    """يقرأ corpus_index.csv ويعيد قاموساً: رقم النص -> سطره."""
    with open(path, encoding="utf-8") as f:
        return {row["number"]: row for row in csv.DictReader(f)}


def law_from_path(path):
    m = LAW_NUMBER.search(str(path))
    return m.group(1) if m else None


def source_ref(chunk, index):
    """يعيد مرجع المقطع، أو None إذا لم نجد نصه في corpus_index.csv."""
    law = law_from_path(chunk.get("source_file") or chunk.get("source", ""))
    row = index.get(law)
    if row is None:
        return None
    return {
        "chunk_id": chunk.get("chunk_id"),
        "type": TYPE_LABELS.get(row["type"], row["type"]),
        "law": law,
        "article": str(chunk.get("article", "")).strip(),
        "date": row["date"],          # تاريخ النص بصيغة YYYY-MM-DD
        "jo_issue": row["jo_issue"],
        "jo_year": row["jo_year"],
        "lang": chunk.get("lang"),
    }


def format_citation(ref, lang="fr"):
    """يكتب الاستشهاد بالشكل المتفق عليه، بالفرنسية أو بالعربية."""
    y, m, d = ref["date"].split("-")
    if lang == "ar":
        t = TYPE_LABELS_AR[ref["type"]]
        return (f"[{t} {ref['law']} المؤرخ في {d}/{m}/{y}، المادة {ref['article']}، "
                f"ج.ر عدد {ref['jo_issue']}/{ref['jo_year']}]")
    return (f"[{ref['type']} {ref['law']} du {d}/{m}/{y}, art. {ref['article']}, "
            f"JO n° {ref['jo_issue']}/{ref['jo_year']}]")
