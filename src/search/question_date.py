"""Read the date of the facts in a question, to answer with the version in force at that date.

Only a year written as a date counts: "le 12/03/1995", "en 1995", "au cours de l'année 1995",
"سنة 1995", "عام 1995". A year that is part of a text's name ("loi de finances pour 2018",
"loi n° 90-11 du 21 avril 1990") is not the date of the facts and is ignored.

A year alone means the version in force on 31 December of that year; the caller must say so,
and must warn when an article changed during that year (the answer then depends on the day).
"""
import re
from datetime import date

FULL_DATE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](19\d{2}|20\d{2})\b")
YEAR_FR = re.compile(r"\b(?:en|au cours de l'ann[ée]e|courant|pendant l'ann[ée]e|durant l'ann[ée]e)\s+(19\d{2}|20\d{2})\b",
                     re.IGNORECASE)
YEAR_AR = re.compile(r"(?:سنة|عام|خلال سنة|في سنة|في عام)\s*(19\d{2}|20\d{2})")


def extract_question_date(question):
    """Return {"date": "YYYY-MM-DD", "raw": text found, "precision": "day" | "year"} or None."""
    text = question or ""
    match = FULL_DATE.search(text)
    if match:
        day, month, year = (int(g) for g in match.groups())
        try:
            return {"date": date(year, month, day).isoformat(), "raw": match.group(0), "precision": "day"}
        except ValueError:
            pass
    for pattern in (YEAR_FR, YEAR_AR):
        for match in pattern.finditer(text):
            # "القانون 90-11 المؤرخ في 21 أبريل سنة 1990" is the date of a law, not of the facts.
            if "المؤرخ" in text[max(0, match.start() - 40):match.start()]:
                continue
            return {"date": f"{match.group(1)}-12-31", "raw": match.group(0), "precision": "year"}
    return None


ARTICLE_REF = re.compile(r"(?:\barticles?|\bart\.|المادة|المواد)\s*(\d+(?:\s*-\s*\d+)?(?:\s*(?:bis|ter|quater|مكرر)(?:\s*\d{1,2})?)?)",
                         re.IGNORECASE)
LAW_REF = re.compile(r"(?:\bloi|\bordonnance|القانون|الأمر)\s*(?:n[°o]\s*)?(?:رقم\s*)?(\d{2}-\d{2,3})", re.IGNORECASE)


def articles_named_in_question(question):
    """(law, article) pairs written in the question; law is None when the question names none."""
    text = question or ""
    laws = LAW_REF.findall(text)
    law = laws[0] if len(laws) == 1 else None
    out = []
    for raw in ARTICLE_REF.findall(text):
        article = re.sub(r"\s*-\s*", "-", raw.strip())
        article = re.sub(r"\s*مكرر", " bis", article)
        article = re.sub(r"\s+", " ", article)
        if (law, article) not in out:
            out.append((law, article))
    return out
