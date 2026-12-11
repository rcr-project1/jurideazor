"""Count the human verdicts of a judging sheet (eval/*_judging.csv).

The judges fill `verdict`, `missing_key_points`, `cause`, `judge` and `note`
in the sheet written by eval/run_week5_traced.py. This script validates those
five columns and writes the counts the report needs next to the sheet:
    python eval/count_judgments.py eval/week5_traces_judging.csv

Allowed values:
    verdict: correct | partiel | faux | refus_correct | refus_a_tort (or empty)
    cause:   recherche | regle | generation (or empty for a successful verdict)

An invalid value stops the count and names the CSV row (the header is row 1).
The result is printed and saved to <sheet>_counts.json (utf-8).
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

VERDICTS = ("correct", "partiel", "faux", "refus_correct", "refus_a_tort")
CAUSES = ("recherche", "regle", "generation")
# A successful answer needs no error cause; every failure must name one.
NO_CAUSE_VERDICTS = ("correct", "refus_correct")
OUT_OF_SCOPE_PREFIX = "__"

REQUIRED_COLUMNS = ("question_index", "expected_law", "system_answer",
                    "verdict", "missing_key_points", "cause", "judge", "note")


def is_out_of_scope(row: dict) -> bool:
    return (row.get("expected_law") or "").strip().startswith(OUT_OF_SCOPE_PREFIX)


def read_rows(path: Path) -> list[tuple[int, dict]]:
    """CSV rows with their 1-based line number (the header is line 1)."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [column for column in REQUIRED_COLUMNS
                   if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"colonnes manquantes : {', '.join(missing)}")
        return list(enumerate(reader, start=2))


def validate(line: int, row: dict) -> tuple[str, str, str]:
    """Return (verdict, cause, judge), or raise with the CSV line number."""
    verdict = (row.get("verdict") or "").strip()
    cause = (row.get("cause") or "").strip()
    judge = (row.get("judge") or "").strip()

    if verdict and verdict not in VERDICTS:
        raise ValueError(
            f"ligne {line} : verdict invalide {verdict!r} "
            f"(attendu : {', '.join(VERDICTS)})"
        )
    if cause and cause not in CAUSES:
        raise ValueError(
            f"ligne {line} : cause invalide {cause!r} "
            f"(attendu : {', '.join(CAUSES)})"
        )
    if verdict and verdict not in NO_CAUSE_VERDICTS and not cause:
        raise ValueError(
            f"ligne {line} : cause obligatoire pour le verdict {verdict!r}"
        )
    if not verdict and cause:
        raise ValueError(f"ligne {line} : cause sans verdict")
    return verdict, cause, judge


def count_judgments(sheet_path: str | Path) -> dict:
    path = Path(sheet_path)
    rows = read_rows(path)

    in_scope = {"denominator": 0, **{verdict: 0 for verdict in VERDICTS},
                "unjudged": 0}
    out_of_scope = {"denominator": 0, **{verdict: 0 for verdict in VERDICTS},
                    "unjudged": 0}
    by_cause = Counter()
    by_judge = Counter()
    unjudged = []

    for line, row in rows:
        verdict, cause, judge = validate(line, row)
        bucket = out_of_scope if is_out_of_scope(row) else in_scope
        bucket["denominator"] += 1

        if not verdict:
            bucket["unjudged"] += 1
            unjudged.append(line)
            continue

        bucket[verdict] += 1
        if cause:
            by_cause[cause] += 1
        by_judge[judge or "—"] += 1

    result = {
        "sheet": str(path),
        "total_rows": len(rows),
        "in_scope": in_scope,
        "out_of_scope": out_of_scope,
        "by_cause": {cause: by_cause.get(cause, 0) for cause in CAUSES},
        "by_judge": dict(sorted(by_judge.items())),
        "unjudged_rows": unjudged,
    }

    out_path = path.with_name(path.stem + "_counts.json")
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"Comptes écrits dans {out_path}", file=sys.stderr)
    return result


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage : python eval/count_judgments.py <sheet.csv>",
              file=sys.stderr)
        return 2

    try:
        count_judgments(args[0])
    except (OSError, ValueError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
