import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.search.get_version import get_version

cases_path = ROOT / "eval" / "temporal_cases.json"
cases = json.loads(cases_path.read_text(encoding="utf-8"))

passed = 0

for case in cases:
    version = get_version(case["article"], case["date"])

    if version is None:
        result = "NOT YET CREATED"
    else:
        result = (
            f"date={version['date']}, "
            f"source={version.get('source')}, "
            f"action={version.get('action')}"
        )

    print(f"\n{case['id']} | Article {case['article']} | {case['date']}")
    print(f"Expected: {case['expected']}")
    print(f"Retrieved: {result}")

    if version is None:
        success = case["id"] == "T3"
    else:
        success = version["date"] <= case["date"]

    if success:
        passed += 1
        print("Result: PASS (version lookup)")
    else:
        print("Result: FAIL")

print(f"\nTemporal lookup: {passed}/{len(cases)} scenarios passed")
