"""Tests for eval/count_judgments.py on fake judging sheets (no real run)."""
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

import count_judgments  # noqa: E402

COLUMNS = (
    "question_index", "lang", "question", "expected_law", "expected_article",
    "expected_answer", "key_points", "system_answer", "expected_retrieved",
    "expected_cited", "verdict", "missing_key_points", "cause", "judge", "note",
)


def row(index, expected_law="loi-90-11", verdict="", cause="", judge="",
        question="q", system_answer="answer", lang="fr",
        missing_key_points="", note=""):
    return {
        "question_index": str(index),
        "lang": lang,
        "question": question,
        "expected_law": expected_law,
        "expected_article": "Art. 2",
        "expected_answer": "expected",
        "key_points": "a | b",
        "system_answer": system_answer,
        "expected_retrieved": "1/1",
        "expected_cited": "1/1",
        "verdict": verdict,
        "missing_key_points": missing_key_points,
        "cause": cause,
        "judge": judge,
        "note": note,
    }


def write_sheet(path: Path, rows: list[dict]) -> Path:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_counts_by_scope_verdict_cause_and_judge(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, verdict="correct", judge="Rania"),
        row(2, verdict="partiel", cause="recherche", judge="Rania"),
        row(3, verdict="faux", cause="generation", judge="Malak"),
        row(4, verdict="refus_a_tort", cause="regle", judge="Malak"),
        row(5, expected_law="__HORS_CONTEXTE__", verdict="refus_correct",
            judge="Rania"),
        row(6, expected_law="__HORS_CONTEXTE__"),
    ])

    result = count_judgments.count_judgments(sheet)

    assert result["total_rows"] == 6
    assert result["in_scope"] == {
        "denominator": 4, "correct": 1, "partiel": 1, "faux": 1,
        "refus_correct": 0, "refus_a_tort": 1, "unjudged": 0,
    }
    assert result["out_of_scope"] == {
        "denominator": 2, "correct": 0, "partiel": 0, "faux": 0,
        "refus_correct": 1, "refus_a_tort": 0, "unjudged": 1,
    }
    assert result["by_cause"] == {"recherche": 1, "regle": 1, "generation": 1}
    assert result["by_judge"] == {"Rania": 3, "Malak": 2}
    assert result["unjudged_rows"] == [7]


def test_counts_file_is_written_next_to_the_sheet(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, verdict="correct", judge="Rania"),
    ])

    result = count_judgments.count_judgments(sheet)

    counts_path = tmp_path / "judging_counts.json"
    assert counts_path.exists()
    saved = json.loads(counts_path.read_text(encoding="utf-8"))
    assert saved == result


def test_arabic_row_survives_the_utf8_sig_round_trip(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, lang="ar", question="ما هي مدة العمل القانونية ؟",
            system_answer="المدة القانونية هي 40 ساعة (المادة 2).",
            verdict="partiel", cause="generation",
            missing_key_points="المادة 8", judge="رانيا"),
    ])

    # The BOM is what makes Excel read the Arabic cells correctly.
    assert sheet.read_bytes().startswith(b"\xef\xbb\xbf")

    result = count_judgments.count_judgments(sheet)

    assert result["by_judge"] == {"رانيا": 1}
    saved = json.loads((tmp_path / "judging_counts.json").read_text(
        encoding="utf-8"))
    assert saved["by_judge"] == {"رانيا": 1}
    assert saved["by_cause"]["generation"] == 1


def test_invalid_verdict_stops_with_the_row_number(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, verdict="correct", judge="Rania"),
        row(2, verdict="bon", judge="Rania"),
    ])

    with pytest.raises(ValueError, match="ligne 3"):
        count_judgments.count_judgments(sheet)


def test_invalid_cause_stops_with_the_row_number(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, verdict="faux", cause="ocr"),
    ])

    with pytest.raises(ValueError, match="ligne 2"):
        count_judgments.count_judgments(sheet)


def test_a_failure_needs_a_cause(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, verdict="faux"),
    ])

    with pytest.raises(ValueError, match="cause obligatoire"):
        count_judgments.count_judgments(sheet)


def test_a_cause_without_a_verdict_is_rejected(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, cause="recherche"),
    ])

    with pytest.raises(ValueError, match="cause sans verdict"):
        count_judgments.count_judgments(sheet)


def test_missing_column_is_rejected(tmp_path):
    path = tmp_path / "judging.csv"
    path.write_text("question_index,expected_law\n1,loi-90-11\n",
                    encoding="utf-8-sig")

    with pytest.raises(ValueError, match="colonnes manquantes"):
        count_judgments.count_judgments(path)


def test_main_reports_an_invalid_sheet(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [row(1, verdict="bon")])
    assert count_judgments.main([str(sheet)]) == 1
    assert not (tmp_path / "judging_counts.json").exists()


def test_main_counts_a_valid_sheet(tmp_path):
    sheet = write_sheet(tmp_path / "judging.csv", [
        row(1, verdict="correct", judge="Rania"),
    ])
    assert count_judgments.main([str(sheet)]) == 0
    assert (tmp_path / "judging_counts.json").exists()
