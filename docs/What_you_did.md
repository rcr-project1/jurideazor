# Team Contributions & Weekly Log

**Purpose:** This file tracks exactly what each member does every week.
**Rule:** Every member is responsible for writing their own contribution. Be specific (e.g., "Wrote the Python script to collect PDFs" instead of "Helped with collection"). Do not leave your line empty.

---

## Week 1 (13/11/2026) - Setup, Corpus & LLM Baseline
**Focus:** GitHub setup, Law 90-11 collection, Splitting script, Mission & Test Cases, LLM Baseline.

- **Nouha HAROUDI:** Created the GitHub organization and repository. Configured `.gitignore` and `requirements.txt`. Developed `test.py` to test the Groq API keys for the team. Helped clean the text data and found a text truncation bug in the splitting script.
- **Hadil BOUKHALFA:**
- **Rania Halima BENZERAFA:**
- **Malak BOUGOFFA:**
- **Malak ALIOUAT:**

---

## Week 2 (20/11/2026) - Semantic Search & Corpus Extension
**Focus:** Fix OCR errors, Collect amending texts, Test 10 questions on LLM, BM25 vs Embeddings.

- **Nouha HAROUDI:** Built the automated collection pipeline (download.py, inspect_pdfs.py, verify_downloads.py) — 36 PDFs collected (18 scanned + 18 digital). Built column-aware OCR v2 (ocr_columns.py) — 529 pages processed. Wrote cleaning scripts (clean_text.py, clean_ar.py) and extraction scripts (extract_texts.py, extract_texts_ar.py) — 126 FR texts + 57 AR texts extracted. Wrote extract_text_pdfs.py for digital PDFs. Built BM25 vs E5 search comparison pipeline (build_index.py, search_compare.py) — Hit@3: E5 69%, BM25 75% on 16 questions. Managed branch merges, .gitignore cleanup, and weekly reports.
- **Hadil BOUKHALFA:** Completed and corrected the corpus plan, source register, corpus index, and relevance sample, including legal-text metadata, relationships, and target articles. Checked source links, verified legal-text details. Added rapport_hadil.
- **Rania Halima BENZERAFA:** Added 10 new questions to reach 16 total (4 independent FR, 4 AR from Hadil's corpus, 2 hors-contexte). Added expected answers with sources/references in CSV format. Ran LLM without RAG (temperature=0, fixed seed) on all 16 questions. Analysed hallucinations: invented articles, law confusion, missing provisions. Documented in `docs/week1/evaluation/` (question-test.md, CSV, analysis MD, notebooks). Updated README.
- **Malak ALIOUAT:** Généralisation du découpage des textes juridiques en français et en arabe (split_articles.py) — 2 894 articles. Chunking (chunk_texts.py) — 2 903 chunks. Gestion des métadonnées et des identifiants uniques. Tests et vérification des résultats (test_split.py, ocr_fix_map.csv). Rapport : rapport_malak.md.

---

## Week 3 (27/11/2026) - Knowledge Graph & Versions
**Focus:** Define minimal ontology, extract entities and relations, track article versions.

- **Nouha HAROUDI:** Fixed Arabic digit reversal in extract_text_pdfs.py (18 AR files re-extracted). Fixed diacritics regex in extract_texts_ar.py (+3 AR texts). Built link_ar_to_fr.py for AR↔FR linking by gazette position. Implemented hybrid search RRF in search_compare.py with auto-alpha (FR=0.7, AR=0.8) calibrated by sweep. Added alef normalization (query-time only; corpus normalization caused E5 regression). Extended test set from 16 to 30 questions. Corrected ground truth for 20/30 questions. Fixed shadda regex in split_articles.py (+178 AR articles, 3238→3410 chunks). Added article-level Hit@3 and MRR scoring to search_compare.py. Injected metadata prefix [loi-XX-YY] into BM25 and E5 chunks in build_index.py — Hybrid law-level 96%, article-level 77%. Built Kaggle E5 notebook (kaggle_build_e5.py). Defined Knowledge Graph ontology (527 nodes, 787 edges, 6 relation types) in docs/week3/ontology.md. Built GraphRAG prototype comparison (graph_rag_compare.py) — tested 5 questions, GraphRAG improves 3/5 including Q24 corrected from 44h to 40h using article_versions.json. Wrote rapport semaine 3.
- **Hadil BOUKHALFA:** Implemented legal-relation extraction in `src/structure/extract_relations.py` and generated 297 candidate relations in `data/processed/relations.json`; evaluation against 104 mapped reference relations scored 96 predictions, with 96.9% precision and 89.4% recall. The scores apply only to relations covered by the reference set.
- **Rania Halima BENZERAFA:** Fixed question 12. Evaluated OCR quality on 5 scanned pages of Law 90-11 (JORADP No. 17, pp. 490–494; 3,231 words) against a manual reference transcription, Results: WER 1.05%, CER 0.46%, Documented OCR errors and evaluation results. Created data/processed/article_versions.json to track the version history of 73 articles of Law 90-11 (129 dated versions), identifying which articles were original, added, modified, supplemented, or repealed, Each version includes its date, source text, and summaries in French and Arabic.
- **Malak ALIOUAT:** Wrote `src/structure/build_graph.py`, which builds the knowledge graph with NetworkX (12 Law, 629 Article, 129 Version nodes; 6 relation types) and saves it as GraphML (770 nodes, 899 edges). Merged FR/AR texts into one node per article (law_id + article number), expanded grouped references ("140 et 149", "22 à 26"), cleaned illegal XML characters (`\x0c`) so the file opens correctly, and resolved 31 MODIFIES/COMPLETES conflicts (version history wins). Added 10 validation rules (all pass). Applied review fixes (ROOT paths, `build_graph()` with `__main__` guard). Documented known issues (no Arabic text for 88-07, 15-01 and 94-03; 9 articles without text). Wrote `rapport_malak.md` for week 3.

---

## Week 4 (04/12/2026) - Reasoning & Rules
**Focus:** Write explicit rules, combine with LLM reasoning, practical case calculations.

- **Nouha HAROUDI:** Fixed the week 3 corrections C1, C4 and C5 (PR #46). C1: wrote 10 held-out questions (`eval/held_out_questions.json`), never used for tuning — Hit@5 article E5 9/10, Hybrid 8/10, BM25 6/10. C4: fixed 3 bugs in `eval/ocr_quality/ocr_eval.py`, added the digit error rate and Arabic support, transcribed 3 Arabic gold pages — FR WER 1.05% / DER 1/188, AR WER 17.9% / DER 46/333. C5: wrote `eval/check_article_numbering.py` (9/9 bis articles consistent) and fixed the "212bis" bug in `split_articles.py`; rebuilt BM25 and E5/FAISS indexes (3908 chunks). Added Arabic post-processing phase 2 in `clean_ar.py` (1843 OCR artifacts removed in 18 files). Benchmarked EasyOCR against Tesseract on the 3 Arabic gold pages (EasyOCR WER 115.1%, Tesseract kept). Defined the 10 legal reasoning rules in 3 families in `src/search/rules.json` (PR #45). Reviewed the week 4 pull requests (#47, #52, #53) and fixed the pipeline after merging #47 with #53 (`aff3db1`). Wrote the week 4 report `docs/week4/rapport_semaine4.md`.
- **Hadil BOUKHALFA:** Created `eval/find_conflicts.py` and `eval/verify_relations.py`; generated `eval/relation_conflicts.json` and `eval/relation_verification.json`; reviewed 30 sampled relations (25/30 correct, 83.3%); and prepared `eval/cas_pratiques_gold.json` with five practical cases, including one case documenting the unresolved discrepancy between the official French and Arabic versions of Article 18 of Law 90-11.
- **Rania Halima BENZERAFA:**
Developed the legal reasoning engine (`src/search/engine.py`) and integrated it into the RAG pipeline (`src/search/pipeline.py`); implemented unit tests in `tests/test_engine.py`, achieving **5/5 passing tests**; created `eval/test_rules_on_questions.py` to evaluate legal rules on 10 questions and generated `eval/rules_evaluation.json`, with **6/10 answers rated as helpful**; developed `eval/eval_cas_pratiques.py` to evaluate the complete pipeline on five practical legal cases and generated `eval/cas_pratiques_eval.json`, obtaining **1 correct, 2 partially correct, and 2 incorrect answers**; and prepared the experimental notebook `juridazor2.ipynb` to test the legal RAG pipeline, analyze its outputs, and conduct further experiments.
- **Malak ALIOUAT:** Extended the RAG vs. GraphRAG evaluation to the 30-question benchmark,. Reworked `src/search/graph_rag_compare.py`, improving graph-context construction and question-scope handling, and updated its unit tests. Ran both RAG and GraphRAG on the 26 in-scope questions; the remaining four out-of-scope questions were annotated by the script without API calls. Manually evaluated the in-scope answer pairs using four evaluation criteria and prepared the comparison table. Also implemented the `get_version(article, date)` function with unit tests and prepared five temporal evaluation cases.

**Main files:** `src/search/graph_rag_compare.py`, `tests/test_graph_rag_compare.py`, `src/search/get_version.py`, `tests/test_get_version.py`, `eval/temporal_cases.json`, `eval/graphrag_results_groq_20261205.json`, `eval/graphrag_evaluation.json`, `data/search/comparison_table.md`, `docs/week4/rapport_semaine4.md`.

---

## Week 5 (11/12/2026) - Updates, Sources & Explainability
**Focus:** Handle versions/conflicts, show the trace, build the web interface (Streamlit).

- **Nouha HAROUDI:** Limited the corpus to the 12 in-scope texts and replaced the Arabic OCR with Qwen2.5-VL (digit errors 46/333 → 3/333 on the 3 gold pages); measured search on the new corpus and kept E5 alone (Hit@5 25/26). Built the answer trace (`answer_trace.py`, `run_traced()`), the imposed answer format (a)-(d), the LLM response cache and the 30-question test set with expected answers and key points (29/30 answers, format 25/26, expected article cited 24/25). Added the out-of-scope refusal before the LLM (E5 threshold 0.8194 on 34 calibration questions; 2/4 refused before the LLM, 0/26 real questions refused), dated questions with `get_version` (5/5 dated cases), 3 AR/FR gaps checked on the JO (art. 99, 101, 157), and the citation checker fixes with Hadil BOUKHALFA (172 valid, 4 outside on 232 citations). Reviewed and merged the team's PRs; wrote the week 5 report, README and AI usage log. PRs #55–57, #73, #74.
- **Hadil BOUKHALFA:** corrected gold case 3 (art. 18: AR 6 months p. 564 vs FR 10 months p. 490, gap signalled, reduced confidence); added loi 88-07 art. 37–39 with their 1988 and 2017 (loi 17-11 art. 98) versions to article_versions.json (76 → 79 entries, checked against the JO PDFs) »,`sources.py`: complete references for 733/733 chunks; `citation_check.py`: detects 5 citation formats and classifies citations as `valid/outside/unresolved`; baseline on 52 answers: 39 with citations, 144 `valid`, 16 `outside`, and 134 `unresolved` references; manual review of 10 answers: 80.5% precision and 46.5% recall.
- **Rania Halima BENZERAFA:** T2 : réexécution des 5 cas pratiques sur deux runs, avec 5/5 réponses correctes au run 1 et 4/5 correctes + 1 partielle au run 2 (cas 3) et 10/10 réponses terminées (`finish_reason=stop`) ; T4 : implémentation de R11 pour calculer automatiquement les heures supplémentaires par le moteur (45 h à 600 DA : 5 h supplémentaires, 3 000 DA + 1 500 DA de majoration = 4 500 DA), sans déléguer le calcul au LLM ; T5 : réalisation du tableau comparatif Before/After des règles sur 26 questions (12/26 questions avec au moins une règle déclenchée avant et après, 6/12 réponses améliorées dans les deux mesures) ; T7 : implémentation de R12 pour détecter et signaler la divergence AR/FR de l’article 18 de la loi 90-11 (6 mois en arabe contre 10 mois en français), avec confiance réduite ; correction de l’explication de la question 15 dans `rules_answers_before.json` ; ajout des résultats et tableaux d’évaluation dans `eval/` ; amélioration de `apply_rules` pour retourner `versions_conflicts` (version, date, source, status, conflit) et `rule_refs` ; ajout de 5 tests dédiés (16/16 tests réussis avec `test_engine.py`) ; évaluation sur 26 questions : 12/26 avec une version nommée, 3/26 avec un conflit signalé (4 abrogations et aucun écart AR/FR détecté dans le top-5 E5). PR #62 et PR #68 fusionnées dans `main` ; commit `ab12e48` pour la gestion des conflits de versions.
- **Malak ALIOUAT:** Rebuilt the knowledge graph on the 61 current relations (559 nodes, 689 edges) with the AR/FR gap flag on article 18 of law 90-11; filtered `get_version(article, date, law)` by law; ran RAG, GraphRAG and Rules + GraphRAG on the 30 questions (correct after review: 16/26, 20/26, 20/26; 0 wrong answers); added the graph trace `build_graph_context_with_trace()` (16/26 questions use a relation, 34 relations, 34/34 with their source sentence). Commits `876a69c`, `f4937d2`, `53696d8`, PR #71.

---

## Week 6 (18/12/2026) - Agent, Platform & Defense
**Focus:** Autonomous step chaining, final platform preparation, report, defense prep.

- **Nouha HAROUDI:**
- **Hadil BOUKHALFA:**
- **Rania Halima BENZERAFA:**
- **Malak ALIOUAT:**
