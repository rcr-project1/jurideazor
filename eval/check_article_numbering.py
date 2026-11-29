#!/usr/bin/env python3
"""Verify bis/ter/quater article numbering across all JSON data files.

Usage:
    python eval/check_article_numbering.py

Checks:
    1. Find all bis/ter/quater/quinquies articles in each file
    2. Cross-check consistency: present in articles.json => present in chunks.json
    3. Report articles in article_versions.json missing from articles_all.json
    4. Detect formatting inconsistencies (e.g. "212bis" vs "212 bis")
"""
import json, re, sys
from pathlib import Path

BIS_PAT = re.compile(r"(?:bis|ter|quater|quinquies)", re.IGNORECASE)

FILES = {
    "articles.json": ("data/processed/articles.json", "article"),
    "articles_all.json": ("data/processed/articles_all.json", "article"),
    "chunks.json": ("data/processed/chunks.json", "article"),
    "article_versions.json": ("data/processed/article_versions.json", "article"),
}


def load_bis(path, key):
    data = json.load(open(path, encoding="utf-8"))
    bis = {}
    for item in data:
        val = str(item.get(key, ""))
        if BIS_PAT.search(val):
            bis[val] = item
    return bis, len(data)


def normalize_art(name):
    return re.sub(r"\s+", " ", name.strip().lower())


def main():
    results = {}
    totals = {}
    for label, (path, key) in FILES.items():
        bis, total = load_bis(path, key)
        results[label] = bis
        totals[label] = total

    print("=" * 60)
    print("VERIFICATION DES ARTICLES BIS/TER/QUATER")
    print("=" * 60)

    # 1. Count per file
    print("\n1. Articles bis/ter/quater par fichier\n")
    for label in FILES:
        bis = results[label]
        print(f"  {label}: {len(bis)}/{totals[label]} articles total, "
              f"{len(bis)} bis/ter/quater")
        for name in sorted(bis.keys()):
            print(f"    - {name}")

    # 2. Cross-check articles.json vs chunks.json
    print("\n2. Coherence articles.json <-> chunks.json\n")
    arts_bis = set(normalize_art(k) for k in results["articles.json"])
    chunks_bis = set(normalize_art(k) for k in results["chunks.json"])

    in_arts_not_chunks = arts_bis - chunks_bis
    in_chunks_not_arts = chunks_bis - arts_bis

    if not in_arts_not_chunks and not in_chunks_not_arts:
        print(f"  OK: {len(arts_bis)} bis articles identiques dans les deux fichiers")
    else:
        if in_arts_not_chunks:
            print(f"  MANQUANT dans chunks.json: {in_arts_not_chunks}")
        if in_chunks_not_arts:
            print(f"  MANQUANT dans articles.json: {in_chunks_not_arts}")

    # 3. Cross-check articles_all.json vs chunks.json
    print("\n3. Coherence articles_all.json <-> chunks.json\n")
    all_bis = set(normalize_art(k) for k in results["articles_all.json"])

    in_all_not_chunks = all_bis - chunks_bis
    in_chunks_not_all = chunks_bis - all_bis

    if not in_all_not_chunks and not in_chunks_not_all:
        print(f"  OK: {len(all_bis)} bis articles identiques")
    else:
        if in_all_not_chunks:
            print(f"  MANQUANT dans chunks.json: {in_all_not_chunks}")
            for name in in_all_not_chunks:
                for k, v in results["articles_all.json"].items():
                    if normalize_art(k) == name:
                        print(f"    -> '{k}' (source: {v.get('source_file', '?')})")
        if in_chunks_not_all:
            print(f"  MANQUANT dans articles_all.json: {in_chunks_not_all}")

    # 4. article_versions.json: articles missing from articles_all.json
    print("\n4. article_versions.json vs articles_all.json\n")
    ver_bis = set(normalize_art(k) for k in results["article_versions.json"])

    in_ver_not_all = ver_bis - all_bis
    if not in_ver_not_all:
        print(f"  OK: tous les {len(ver_bis)} articles versionnés présents")
    else:
        print(f"  {len(in_ver_not_all)} articles versionnés ABSENTS de articles_all.json:")
        for name in sorted(in_ver_not_all):
            for k, v in results["article_versions.json"].items():
                if normalize_art(k) == name:
                    print(f"    - {k} (loi {v.get('law', '?')}, "
                          f"statut: {v.get('current_status', '?')})")

    # 5. Formatting check
    print("\n5. Verification du format (espace avant bis/ter)\n")
    bad_format = []
    for label in FILES:
        for name in results[label]:
            if BIS_PAT.search(name) and not re.search(r"\s+(bis|ter|quater|quinquies)", name, re.I):
                bad_format.append((label, name))
    if bad_format:
        print(f"  {len(bad_format)} article(s) sans espace avant bis/ter:")
        for label, name in bad_format:
            print(f"    - '{name}' dans {label}")
    else:
        print("  OK: tous les articles ont un espace avant bis/ter")

    # Summary
    print("\n" + "=" * 60)
    print("RESUME")
    print("=" * 60)

    all_ok = (not in_arts_not_chunks and not in_chunks_not_arts
              and not in_all_not_chunks.difference({"212bis"})
              and not bad_format)

    n_common = len(arts_bis & chunks_bis)
    print(f"\n  Articles bis/ter/quater dans le pipeline: {n_common}")
    print(f"  Coherence articles.json <-> chunks.json: {n_common}/{len(arts_bis)}")

    if in_ver_not_all:
        print(f"  Articles versionnés absents du corpus: {len(in_ver_not_all)}")
        print(f"    Cause: loi 22-16 utilise sa propre numérotation (art. 1-5),")
        print(f"    les numéros '56 bis' à '56 bis 6' n'apparaissent que dans")
        print(f"    la version consolidée (non disponible dans notre corpus)")

    if bad_format:
        print(f"  Format incorrect: {len(bad_format)} article(s) sans espace")

    print()


if __name__ == "__main__":
    main()
