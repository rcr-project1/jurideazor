import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search.get_version import get_version

CASES_PATH = ROOT / "eval" / "temporal_cases.json"

EXPECTED_DATES = {
    "T1": "1990-04-21",
    "T2": "1991-12-21",
    "T3": None,
    "T4": "1996-07-09",
    "T5": "1991-12-21",
}


def main():
    with CASES_PATH.open("r", encoding="utf-8-sig") as file:
        cases = json.load(file)

    passed = 0
    failed = 0

    print("\nTEMPORAL EVALUATION")
    print("=" * 55)

    for case in cases:
        case_id = case["id"]
        article = case["article"]
        query_date = case["date"]
        expected_date = EXPECTED_DATES.get(case_id)

        version = get_version(article, query_date)
        actual_date = version.get("date") if version else None

        success = actual_date == expected_date

        if success:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        print(f"\n{case_id}: {status}")
        print(f"Article: {article}")
        print(f"Query date: {query_date}")
        print(f"Expected version: {expected_date}")
        print(f"Actual version:   {actual_date}")

    total = passed + failed

    print("\n" + "=" * 55)
    print(f"Results: {passed}/{total} passed")
    print(f"Failed:  {failed}")

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
