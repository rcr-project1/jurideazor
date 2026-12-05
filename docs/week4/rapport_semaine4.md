# Rapport de la semaine 4

**Date :** 04/12/2026. **Depot :** `rcr-project1/jurideazor`. **Branches :** `fix/corrections-c1-c4-c5` (PR #46), `feat/rules-engine` (PR #45), `feat/relations-verify-corpus` (PR #52), `feat/graphrag-eval-versions` (PR #53), `feat/legal-reasoning-engine` (PR #47).

**Issues GitHub de la semaine (une par membre) :**

| Issue | Membre | Sujet | Sections du rapport |
|-------|--------|-------|---------------------|
| #48 | Nouha HAROUDI | Corrections C1/C4/C5, regles juridiques, OCR arabe | C1, C4, C5 ; 3.1 a 3.8, 3.12 |
| #49 | Hadil BOUKHALFA | Verification des relations (C3), cas pratiques gold | C3 ; 3.9, 3.10 |
| #50 | Rania BENZERAFA | Moteur de regles, pipeline complet | 3.13 ; 4 (moteur de regles, cas pratiques) ; 6 |
| #51 | Malak ALIOUAT | Evaluation GraphRAG, versions des articles | 3.11 ; 4 (GraphRAG, versions) ; 6 |

## 1. Resume

| Fait | Chiffre | Issue |
|------|---------|-------|
| OCR francais evalue (5 pages gold) | WER 1.05%, CER 0.46%, DER 1/188 (0.5%) | #48 |
| OCR arabe evalue (3 pages gold) | WER 17.9%, CER 16.6%, DER 46/333 (13.8%) | #48 |
| Digit error rate ajoute au script | 521 chiffres compares (FR+AR) | #48 |
| Articles bis/ter verifies | 9/9 coherents entre fichiers, 1 bug corrige | #48 |
| Bug normalisation bis corrige | "212bis" → "212 bis", chunks regeneres (3908) | #48 |
| Dossiers eval/ consolides | src/eval/ fusionne dans eval/ | #48 |
| 10 questions held-out creees (C1) | 8 FR + 2 AR, 4 RAG + 3 GraphRAG + 3 Rules | #48 |
| Evaluation recherche held-out | Hit@5 law: 10/10, Hit@5 article: E5 9/10, Hybrid 8/10 | #48 |
| Index BM25 + E5/FAISS reconstruits | 3908 documents (apres correction bis/ter) | #48 |
| Post-processing arabe ameliore (Phase 2) | 1843 artefacts OCR corriges sur 18 fichiers | #48 |
| Benchmark EasyOCR vs Tesseract (arabe) | EasyOCR WER 115.1%, CER 105.1% → Tesseract conserve (WER 17.2%) | #48 |
| Relations verifiees a la main (C3) | 25/30 correctes (83.3%), 29/30 hors gold | #49 |
| Conflits de relations analyses (C3) | 62 conflits : 39 both_valid, 12 no_relation, 11 true_conflict (relation correcte fixee pour 11/11) | #49 |
| Cas pratiques gold | 5 cas : 3 calculs, 1 application de regle, 1 donnee manquante | #49 |
| Evaluation GraphRAG (30 questions) | 26 in-scope + 4 hors perimetre ; RAG 7 corrects, GraphRAG 8 corrects | #51 |
| Reponses non tronquees | 26/26 finish_reason=stop, 0 vide, 0 erreur technique (RAG et GraphRAG) | #51 |
| Tableau par question RAG vs GraphRAG | 30 lignes ; 4 questions ameliorees, 3 degradees, 19 identiques | #51 |
| Versions des articles | 76 articles / 132 versions (+3 articles, +3 versions) | #51 |
| get_version(article, date) | 5/5 scenarios temporels, 14/14 tests | #51 |
| Moteur de regles (engine.py) | 10 regles appliquees, 5/5 tests | #50 |
| Regles sur 10 questions | 6/10 contextes utiles ; au moins 1 regle appliquee sur 3/10 | #50 |
| Pipeline complet sur 5 cas pratiques gold | 1/5 correct, 2/5 partiels, 2/5 incorrects | #50 |
| Regles juridiques definies | 10 regles, 3 familles (3 priorite, 3 heritage, 4 chainage) ; 9 definies, 1 bloquee (R2) | #48 |

## 2. Corrections de la semaine 3

| # | Issue | Priorite | Remarque du professeur | Action realisee | Preuve | Statut |
|---|-------|----------|----------------------|-----------------|--------|--------|
| C1 | #48 | HAUTE | Separer tuning et evaluation : 10 questions held-out, table par question | 10 questions held-out creees avec ground truth verifie (articles, lois, versions). Evaluation sur indices reconstruits : Hit@5 law 10/10, Hit@5 article E5 9/10. Table par question dans section 4. | `eval/held_out_questions.json`, `python src/search/search_compare.py --questions eval/held_out_questions.json --k 5` | Done |
| C2 | — (fait S3) | HAUTE | Ajouter loi 22-16 au corpus, colonne "dans le perimetre" | Deja fait S3 : loi 22-16 presente dans corpus_index.csv (within_scope=yes). Non mentionne clairement dans le rapport S3. | `data/corpus_index.csv` : ligne L-22-16, within_scope=yes | Done |
| C3 | #49 | MOYENNE | Verifier 30 relations hors gold + 31 conflits MODIFIES/COMPLETES | 30 relations tirees au hasard (graine 42) dans les 297 de relations.json, 29/30 hors des 78 relations gold de corpus_index.csv, verifiees contre l'extrait source : 25/30 correctes. Tous les conflits article-level extraits (62 paires source/article/cible avec plusieurs types de relation) et juges un par un : 39 both_valid, 12 no_relation, 11 true_conflict. Details section 3.9. | `eval/relation_verification.json`, `eval/relation_conflicts.json` | Done |
| C4 | #48 | CONFORMITE | Ajouter digit error rate + page arabe a l'evaluation OCR | Script ameliore : digit error rate (caractere par caractere), support arabe, 3 pages gold AR transcrites manuellement. Resultats : FR DER 0.5%, AR DER 13.8% | `python eval/ocr_quality/ocr_eval.py eval/ocr_quality/pages.csv` → `eval/ocr_quality/ocr_quality_check.md` | Done |
| C5 | #48 | CONFORMITE | Verifier numerotation des articles bis/ter sur un echantillon | Script de verification cree. 9/9 articles bis coherents. Bug corrige : "212bis" manquait l'espace, perdait l'article au chunking. 56 bis 1-6 absents (version consolidee non disponible). | `python eval/check_article_numbering.py` | Done |

## 3. Travail realise

### 3.1 Evaluation OCR arabe (correction C4)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Le professeur demandait une evaluation OCR sur des pages arabes + un digit error rate caractere par caractere.
- **Methode :** Transcription manuelle de 3 pages arabes du PDF A1990017.pdf (loi 90-11 en arabe) : page 562 (preambule), page 564 (articles 9-19), page 565 (articles 20-33). Comparaison avec la sortie Tesseract via le script ocr_eval.py ameliore.
- **Resultat :**

| Page | Langue | WER | CER | Digit Error Rate | Art. faux |
|------|--------|-----|-----|-----------------|-----------|
| 490 | FR | 0.29% | 0.35% | 0/50 (0.0%) | 0/15 |
| 491 | FR | 1.35% | 0.95% | 0/50 (0.0%) | 0/17 |
| 492 | FR | 0.95% | 0.31% | 0/30 (0.0%) | 0/14 |
| 493 | FR | 2.02% | 0.43% | 0/27 (0.0%) | 0/11 |
| 494 | FR | 0.76% | 0.27% | 1/31 (3.2%) | 0/11 |
| 562 | AR | 17.04% | 19.92% | 25/260 (9.6%) | 0/2 |
| 564 | AR | 25.10% | 20.50% | 13/27 (48.1%) | 1/11 |
| 565 | AR | 11.58% | 9.39% | 8/46 (17.4%) | 2/15 |
| **FR total** | | **1.05%** | **0.46%** | **1/188 (0.5%)** | **0/68** |
| **AR total** | | **17.9%** | **16.6%** | **46/333 (13.8%)** | **3/28** |

- **Preuve :** `python eval/ocr_quality/ocr_eval.py eval/ocr_quality/pages.csv`
- **Ou :** `eval/ocr_quality/ocr_eval.py`, `eval/ocr_quality/pages.csv`, `eval/ocr_quality/ocr_quality_check.md`, `eval/ocr_quality/gold/ar/`

### 3.2 Amelioration du script OCR (correction C4)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Le script existant avait des bugs et ne supportait pas l'arabe.
- **Methode :** Audit du script de Rania, identification de 3 bugs, correction et ajout de fonctionnalites.
- **Bugs corriges :**
  1. Normalisation apostrophe U+2019 manquante (gonflait le WER a 7.15% au lieu de 1.05%)
  2. `digit_error_rate()` ne comptait que les substitutions (S), pas les deletions (D) ni insertions (I) — masquait les erreurs de chiffres arabes
  3. Suppression des tirets dans les numeros de lois (90-11 devenait 9011)
- **Ajouts :** support arabe (diacritiques, chiffres orientaux, en-tetes), section methodologie auto-generee, colonne `lang` dans pages.csv
- **Preuve :** `git diff main -- eval/ocr_quality/ocr_eval.py`
- **Ou :** `eval/ocr_quality/ocr_eval.py`

### 3.3 Verification numerotation bis/ter (correction C5)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Verifier que les articles bis/ter/quater sont correctement geres dans tout le pipeline.
- **Methode :** Script qui compare les articles bis entre articles.json, articles_all.json, chunks.json et article_versions.json.
- **Resultat :** 9/9 articles bis coherents entre fichiers. 1 bug trouve et corrige : `normalize_article_number()` dans split_articles.py supprimait tous les espaces, transformant "212 bis" en "212bis". L'article etait absent de chunks.json a cause de ce format incorrect. 7 articles versionnees (56 bis 1-6) absents du corpus — attendu, la version consolidee n'est pas disponible comme source.
- **Preuve :** `python eval/check_article_numbering.py`
- **Ou :** `eval/check_article_numbering.py`, `src/structure/split_articles.py`

### 3.4 Consolidation des dossiers eval

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Deux dossiers (`eval/` et `src/eval/`) faisaient un travail similaire sur l'OCR.
- **Methode :** Fusion de src/eval/ dans eval/, reorganisation des fichiers gold en gold/fr/ et gold/ar/.
- **Resultat :** Un seul dossier eval/ avec tous les outils. Tests passes (5/5).
- **Preuve :** `python -m pytest tests/test_split_articles.py -v` (5 passed)
- **Ou :** `eval/cer.py`, `eval/digit_check.py`, `eval/ocr_quality/gold/fr/`, `eval/ocr_quality/gold/ar/`

### 3.5 Questions held-out et evaluation recherche (correction C1)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Le professeur demandait de separer tuning et evaluation avec 10 questions held-out jamais utilisees pendant le reglage, et une table de resultats par question.
- **Methode :** 10 questions concues pour couvrir les 3 couches du pipeline (RAG, GraphRAG, Rules). Ground truth verifie pour chaque question : article attendu croise avec le texte OCR reel, versions arabes et francaises comparees, sources externes consultees (Gemini) comme second avis. Distribution : 8 FR + 2 AR, 4 RAG + 3 GraphRAG + 3 Rules.
- **Resultat :** Hit@5 law-level : 10/10 (100%) pour les 3 methodes. Hit@5 article-level : E5 9/10 (90%), Hybrid 8/10 (80%), BM25 6/10 (60%). MRR article : E5 0.733, Hybrid 0.553, BM25 0.467.
- **Preuve :** `python src/search/search_compare.py --questions eval/held_out_questions.json --k 5`
- **Ou :** `eval/held_out_questions.json`

### 3.6 Reconstruction des index de recherche

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Apres la correction bis/ter (C5), le nombre de chunks est passe de 3410 a 3908. Les index BM25 et E5/FAISS etaient obsoletes.
- **Methode :** BM25 reconstruit localement avec `build_index.py --skip-e5`. E5/FAISS reconstruit sur Kaggle (GPU T4).
- **Resultat :** 3908 documents dans les 3 index (BM25, FAISS, faiss_ids). Indices coherents avec chunks.json.
- **Preuve :** `python -I -c "import json; print(len(json.load(open('data/search/faiss_ids.json'))))"`  → 3908
- **Ou :** `data/search/bm25.json`, `data/search/faiss_e5.index`, `data/search/embeddings.npy`, `data/search/faiss_ids.json`

### 3.7 Post-processing arabe : suppression d'artefacts OCR (Phase 2)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Le script `clean_ar.py` ne corrigeait que le layout (en-tetes, sommaires, bidi). Des artefacts OCR au niveau caractere restaient dans le texte : hamza parasites, apostrophes isolees, lettres latines inserees.
- **Methode :** 4 patterns conservateurs ajoutes :
  1. Hamza parasite (ء) apres consonnes qui ne precedent jamais un hamza final en arabe standard (ر, ل, ه, ن, د...) — hamza apres ا, و, ي preserve (بناء, سوء, شيء)
  2. Double hamza (ءء → ء)
  3. Apostrophe apres lettre arabe
  4. 1-2 lettres latines isolees entourees de texte arabe (sauf adjacentes a des chiffres : references loi 90-11)
- **Resultat :**

| Type de correction | Nombre | Fichiers touches |
|-------------------|--------|-----------------|
| Hamza parasite | 660 | 18/18 |
| Apostrophe | 45 | 18/18 |
| Latin isole | 1138 | 18/18 |
| **Total** | **1843** | **18/18** |

- **Preuve :** `python src/structure/clean_ar.py` → `data/processed/clean_report_ar.csv`
- **Ou :** `src/structure/clean_ar.py`, `data/processed/clean_report_ar.csv`, `data/processed/text_clean/ar/`

### 3.8 Benchmark moteur OCR : EasyOCR vs Tesseract (arabe)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Evaluer si un autre moteur OCR (EasyOCR, Surya) pourrait remplacer Tesseract pour le texte arabe. Le professeur demande des chiffres mesures, pas des suppositions.
- **Methode :** 3 moteurs evalues sur les 3 memes pages gold arabes (p562, p564, p565 de la loi 90-11) :
  1. **Surya 2.5** : modele VLM (689M params), necessite un serveur llama.cpp. Teste sur Colab, abandonne : installation complexe (build C++), runtime GPU obligatoire, benchmark officiel arabe = 45.4% seulement.
  2. **PaddleOCR** : modele PP-OCRv3, benchmark KITAB-Bench arabe = 0.79 CER (source: recherche). Non teste.
  3. **EasyOCR** : modele CRNN, `pip install easyocr`. Teste sur Colab (GPU T4). Resultats catastrophiques — pas de detection de colonnes, les deux colonnes JORA sont melangees en une seule ligne.
- **Resultat :**

| Moteur | WER | CER | DER | Note |
|--------|-----|-----|-----|------|
| Tesseract (baseline) | 17.2% | 13.8% | 54/187 (28.9%) | Detection colonnes correcte |
| EasyOCR | 115.1% | 105.1% | 283/333 (85.0%) | Pas de detection colonnes |

- **Conclusion :** Tesseract reste le meilleur moteur OCR pour le texte juridique arabe. Aucun des 3 alternatifs n'est viable. L'amelioration passe par le post-processing (section 3.7), pas par un changement de moteur.
- **Preuve :** `notebooks/benchmark_easyocr.ipynb` (execute sur Colab), fichiers sortie `easyocr_p{562,564,565}.txt`
- **Ou :** `notebooks/benchmark_easyocr.ipynb`

### 3.9 Verification des relations et analyse des conflits (correction C3)

- **Issue :** #49 (Hadil BOUKHALFA)
- **Objectif :** Le professeur demandait de verifier 30 relations hors gold et d'analyser les conflits MODIFIES/COMPLETES de `relations.json`.
- **Methode :**
  1. `eval/verify_relations.py` tire 30 relations au hasard (graine 42) parmi les 297 de `data/processed/relations.json`. Chaque relation est verifiee contre son extrait source (`evidence`) : champs `verified`, `correct`, `notes`.
  2. `eval/find_conflicts.py` regroupe les relations par (loi source, article source, loi cible, articles cibles) et garde les groupes qui ont plus d'un type de relation. Chaque conflit est juge a la main : `verdict`, `correct_relation`, `notes`.
- **Resultat :**
  - Relations : 25/30 correctes (83.3%). 29 des 30 relations tirees sont hors des 78 relations gold de `corpus_index.csv` (colonne `target_articles`). Les 5 erreurs : 2 mauvais type (`modifies` au lieu de `completes`), 1 numero de loi cible inverse par l'OCR (27-2 au lieu du decret 82-217), 1 cible qui melange deux lois (code penal et loi 90-10), 1 relation sans fondement (l'article cite seulement l'article 117 pour un calcul).
  - Conflits : 62 extraits (59 completes/modifies, 3 modifies/repeals). 39 both_valid (les deux relations sont vraies : l'article est modifie et complete), 12 no_relation, 11 true_conflict. La relation correcte est fixee pour les 11 true_conflict (5 completes, 3 modifies, 3 repeals).
- **Preuve :**
  - `python -c "import json; d=json.load(open('eval/relation_verification.json',encoding='utf-8')); print(sum(x['correct'] for x in d),'/',len(d),'correctes')"` → `25 / 30 correctes`
  - `python -c "import json,collections; d=json.load(open('eval/relation_conflicts.json',encoding='utf-8')); print(len(d),'conflits',dict(collections.Counter(x['verdict'] for x in d)))"` → `62 conflits {'true_conflict': 11, 'both_valid': 39, 'no_relation': 12}`
- **Ou :** `eval/verify_relations.py`, `eval/find_conflicts.py`, `eval/relation_verification.json`, `eval/relation_conflicts.json`

### 3.10 Cas pratiques gold

- **Issue :** #49 (Hadil BOUKHALFA)
- **Objectif :** Disposer de cas pratiques resolus a la main pour evaluer plus tard le moteur de regles et le pipeline complet.
- **Methode :** 5 cas rediges avec, pour chacun : question, articles necessaires, etapes de raisonnement, reponse et source JORADP.
- **Resultat :** 5 cas : 3 calculs (heures supplementaires, conge annuel, indemnite de licenciement abusif), 1 application de regle (periode d'essai), 1 cas a donnee manquante (conge annuel sans nombre de mois travailles). Le cas 3 documente une divergence entre les deux versions officielles de l'article 18 de la loi 90-11 : la version francaise imprimee dit « dix (10) mois », la version arabe « ستة (06) أشهر ». Verifie sur l'image de la page 490 du JORADP n° 17 de 1990 : ce n'est pas une erreur OCR. La reponse attendue du cas est donc « indeterminee, signaler la divergence ».
- **Preuve :** `python -c "import json,collections; d=json.load(open('eval/cas_pratiques_gold.json',encoding='utf-8')); print(len(d),'cas',dict(collections.Counter(x['type'] for x in d)))"` → `5 cas {'calculation': 3, 'rule_application': 1, 'missing_data': 1}`
- **Ou :** `eval/cas_pratiques_gold.json`

### 3.11 Evaluation GraphRAG sur 30 questions et suivi des versions

- **Issue :** #51 (Malak ALIOUAT)
- **Objectif :** Le professeur demandait (1) une evaluation de GraphRAG sur les 30 questions avec un tableau par question et les cas ou il degrade, (2) le suivi des versions etendu a au moins 3 articles de plus, (3) une fonction `get_version(article, date)` qui retourne la version en vigueur avec les dates de debut et de fin et le texte modificatif source.
- **Methode :**
  1. Les 30 questions de `eval/test_questions.json` sont alignees par index avec `data/search/comparison_results.json` ; `validate_alignment` arrete le script en cas de desalignement.
  2. RAG et GraphRAG sont executes sur les memes questions et les memes passages ; GraphRAG ajoute la traversee 1-hop du graphe et l'historique des versions. Sorties brutes dans `eval/graphrag_results_groq_20261205.json`.
  3. Chaque reponse est jugee sur 4 criteres : correctness, citation, repeal awareness, completeness. Q27-Q30 sont hors perimetre : le refus est le resultat attendu et elles sont comptees separement.
  4. `get_version(article, date)` lit `article_versions.json`, valide le format ISO des dates et retourne la version dont la date d'effet est la plus recente inferieure ou egale a la date demandee.
- **Resultat :**
  - 30 questions : 26 in-scope + 4 hors perimetre. Aucune reponse vide, aucun `finish_reason=length`, aucune erreur technique : 26/26 `finish_reason=stop` pour RAG et pour GraphRAG.
  - Jugements sur les 26 in-scope : RAG 7 corrects / 13 partiels / 3 incorrects ; GraphRAG 8 corrects / 13 partiels / 2 incorrects. Les 4 refus hors perimetre sont corrects pour les deux pipelines.
  - GraphRAG ameliore 4 questions (Q17, Q18, Q19, Q20), degrade 3 questions (Q14, Q15, Q25) et donne le meme jugement sur 19 questions.
  - Reponses jugees completes (critere completeness, 26 in-scope) : RAG 9/26, GraphRAG 13/26.
  - Tableau etendu RAG / GraphRAG / Rules+GraphRAG : les deux premieres colonnes sont remplies ; la colonne Rules+GraphRAG reste a remplir : le moteur de regles est fusionne (PR #47) mais n'a pas encore ete execute sur les 30 questions.
  - Modele : `openai/gpt-oss-120b` ; 107 appels API enregistres dans le JSON de sortie.
  - Versions : +3 articles (articles 1, 2 et 3 de la loi 90-11, texte du 21/04/1990) ; `article_versions.json` passe de 73 a 76 articles et de 129 a 132 versions.
  - `get_version` : 5/5 scenarios temporels (`eval/temporal_cases.json`) et 14/14 tests (`tests/test_get_version.py`).
- **Preuve :**
  - `python -c "import json; s=json.load(open('eval/graphrag_evaluation.json',encoding='utf-8'))['summary']; print(s['rag']['in_scope_correct'], s['graphrag']['in_scope_correct'])"` → `7 8`
  - `python eval/run_temporal_eval.py` → `Results: 5/5 passed`
  - `python -m pytest tests/test_get_version.py -q` → `14 passed`
  - `python -c "import json; v=json.load(open('data/processed/article_versions.json',encoding='utf-8')); print(len(v), sum(len(e['versions']) for e in v))"` → `76 132`
- **Ou :** `src/search/get_version.py`, `tests/test_get_version.py`, `eval/temporal_cases.json`, `eval/run_temporal_eval.py`, `eval/graphrag_evaluation.json`, `eval/graphrag_results_groq_20261205.json`, `data/search/comparison_table.md`, `data/processed/article_versions.json`, `src/search/graph_rag_compare.py`. Analyse detaillee (13 sections) : `docs/week4/rapport_graphrag_malak.md`

### 3.12 Regles juridiques explicites (rules.json)

- **Issue :** #48 (Nouha HAROUDI)
- **Objectif :** Reponse du professeur (Q1) : les regles doivent etre un fichier structure lu par un moteur Python qui calcule ; chaque regle cite l'article et sa version ; le modele extrait les donnees et explique, sans calculer. Cette section couvre le fichier de regles ; le moteur Python est dans la PR #47.
- **Methode :**
  1. 10 regles ecrites dans `src/search/rules.json`, reparties en 3 familles : priorite (3), heritage (3), chainage (4).
  2. Chaque regle porte les champs `id`, `family`, `name_fr`, `description_fr`, `description_ar`, `logic`, `trigger`, `action`, `uses`, `example`. Le champ `uses` indique les fichiers de donnees dont le moteur a besoin.
  3. Les exemples sont pris dans le corpus reel : article 73, article 87 bis, articles 22-26, decret 91-519.
  4. Deux regles portent une annotation explicite : R2 `not_implemented` (raison dans `status_reason`) et R9 `limitation`.
- **Resultat :**
  - 10 regles, 0 identifiant en double : priorite 3 (R1-R3), heritage 3 (R4-R6), chainage 4 (R7-R10).
  - Les 10 regles couvrent le raisonnement juridique (priorite, heritage, chainage) ; les calculs arithmetiques (heures supplementaires, conges, indemnites) ne sont pas encore executes par le moteur Python : `engine.py` (PR #47) ne contient aucune fonction de calcul, et dans les cas pratiques c'est le LLM qui calcule (voir 3.13 et Limites).
  - 9 regles definies ; 1 non implementee : R2 (`lex specialis`), bloquee parce que `corpus_index.csv` donne le meme rang (rank=2) aux 12 textes, sans lien de hierarchie verifie.
  - 10/10 regles portent les 10 champs communs. 8/10 exemples citent un article precis ; 4/10 citent une date ou une version.
  - Rattachement aux donnees : 8/10 regles utilisent `article_versions.json`, 5/10 `relations.json`, 1/10 `corpus_index.csv`.
  - R9 (portee temporelle) documente sa limite : la date de `article_versions.json` est la date de publication au JORA, pas necessairement la date d'entree en vigueur.
- **Preuve :**
  - `python -m json.tool src/search/rules.json > /dev/null` → JSON valide (code de sortie 0)
  - `python -c "import json,collections; r=json.load(open('src/search/rules.json',encoding='utf-8')); print(len(r), dict(collections.Counter(x['family'] for x in r)))"` → `10 {'priority': 3, 'inheritance': 3, 'chaining': 4}`
  - `python -c "import json,collections; r=json.load(open('src/search/rules.json',encoding='utf-8')); print(dict(collections.Counter(x.get('status','defined') for x in r)))"` → `{'defined': 9, 'not_implemented': 1}`
  - `python -c "import json; r=json.load(open('src/search/rules.json',encoding='utf-8')); print(sum('article_versions.json' in x['uses'] for x in r), sum('relations.json' in x['uses'] for x in r), sum('corpus_index.csv' in x['uses'] for x in r))"` → `8 5 1`
- **Ou :** `src/search/rules.json`. Moteur d'execution : `src/search/engine.py` et `tests/test_engine.py` (PR #47, fusionnee le 05/12/2026).

### 3.13 Moteur de regles et pipeline complet

- **Issue :** #50 (Rania BENZERAFA)
- **Objectif :** Executer les regles de `src/search/rules.json` en Python sur les passages recuperes, pour que le moteur decide (par exemple quelle version d'un article s'applique) au lieu de laisser le choix au LLM, puis brancher ce moteur dans un pipeline complet question → reponse.
- **Methode :**
  1. `src/search/engine.py` : `apply_rules(question, chunks)` identifie la loi de chaque passage a partir de `source_file`, lit `article_versions.json` et `relations.json`, applique R1 a R10 et retourne un contexte enrichi pour le prompt.
  2. `src/search/pipeline.py` : recherche hybride (BM25 + E5) → `engine.py` → LLM Groq → reponse finale.
  3. `eval/test_rules_on_questions.py` : regles appliquees sur 10 des 30 questions de test ; chaque contexte est juge a la main (`helpful`).
  4. `eval/eval_cas_pratiques.py` : pipeline complet execute sur les 5 cas de `eval/cas_pratiques_gold.json` (#49) ; chaque reponse est jugee a la main contre la reponse gold.
- **Resultat :**
  - Tests : 5/5 (`tests/test_engine.py`).
  - Sur les donnees de la semaine 4 (3908 chunks) : 0 passage d'une autre loi ne recoit l'historique de la loi 90-11 ; R1 et R9 designent une seule version (article 73 : « utiliser uniquement la version v2, loi 91-29 ») ; contexte enrichi = 1.95 fois le texte recupere (mediane sur 30 questions, max 5.02).
  - 10 questions : contexte juge utile pour 6/10 ; au moins une regle appliquee sur 3/10 (Q1, Q2, Q9). Les 3 autres « utiles » (Q10, Q18, Q24) le sont grace aux passages recuperes, sans regle appliquee.
  - 5 cas pratiques : 1 correct (cas 2, conge 15 jours), 2 partiels (cas 4 et 5, bon raisonnement mais reponse coupee), 2 incorrects (cas 1, reponse vide ; cas 3, « 10 mois » donne sans signaler la divergence FR/AR de l'article 18).
  - Correctif apres fusion : depuis la PR #53, `graph_rag_compare.call_llm` retourne `(texte, finish_reason)` ; `pipeline.py` gardait le couple entier comme reponse. Corrige dans le commit `aff3db1` sur `main`.
- **Preuve :**
  - `python -m pytest tests/test_engine.py -q` → `5 passed`
  - `python -c "import json,collections; d=json.load(open('eval/rules_evaluation.json',encoding='utf-8')); print(dict(collections.Counter(x['helpful'] for x in d)), sum(1 for x in d if x['rules_applied']),'/',len(d))"` → `{'yes': 6, 'no': 4} 3 / 10`
  - `python -c "import json,collections; d=json.load(open('eval/cas_pratiques_eval.json',encoding='utf-8')); print(dict(collections.Counter(x['correct'] for x in d)))"` → `{'no': 2, 'yes': 1, 'partial': 2}`
  - `python src/search/pipeline.py "Quelle est la durée de la période d'essai ?" --no-llm` → `[4/4] Pipeline completed.`
- **Ou :** `src/search/engine.py`, `src/search/pipeline.py`, `tests/test_engine.py`, `eval/test_rules_on_questions.py`, `eval/rules_evaluation.json`, `eval/eval_cas_pratiques.py`, `eval/cas_pratiques_eval.json`

## 4. Resultats (mesures)

### OCR : comparaison francais vs arabe

| Metrique | Francais (5 pages) | Arabe (3 pages) | Source |
|----------|--------------------|-----------------|--------|
| WER | 1.05% (34/3231) | 17.9% (245/1338) | ocr_eval.py |
| CER | 0.46% | 16.6% | ocr_eval.py |
| Digit Error Rate | 1/188 (0.5%) | 46/333 (13.8%) | ocr_eval.py |
| Articles faux | 0/68 | 3/28 | ocr_eval.py |

### Recherche : held-out (10 questions, Hit@5)

| ID | Langue | Couche | Article attendu | E5 (rang) | BM25 (rang) | Hybrid (rang) |
|----|--------|--------|----------------|-----------|-------------|---------------|
| H1 | fr | rules | Art. 87 bis | YES (r1) | YES (r3) | YES (r4) |
| H2 | fr | rag | Art. 18 | YES (r1) | YES (r1) | YES (r1) |
| H3 | fr | rag | Art. 27, 28 | YES (r1) | YES (r1) | YES (r1) |
| H4 | fr | rag | Art. 33 | YES (r1) | YES (r1) | YES (r1) |
| H5 | fr | graphrag | Art. 91, 93, 93 bis | YES (r1) | YES (r3) | YES (r2) |
| H6 | fr | graphrag | Art. 64 | YES (r1) | YES (r1) | YES (r1) |
| H7 | ar | graphrag | Art. 12, 12 bis | YES (r1) | YES (r1) | YES (r1) |
| H8 | fr | rules | Art. 140 | YES (r1) | YES (r2) | YES (r1) |
| H9 | ar | rules | Art. 73 | YES (r3) | YES (r3) | YES (r5) |
| H10 | fr | rag | Art. 17 | YES (r1) | YES (r1) | YES (r2) |

Source : `python src/search/search_compare.py --questions eval/held_out_questions.json --k 5`

### Recherche : comparaison tuning vs held-out (Hit@5)

| Methode | Tuning (26 in-scope) law | Tuning article | Held-out (10) law | Held-out article |
|---------|--------------------------|----------------|-------------------|------------------|
| E5 | 24/26 (92%) | 20/26 (77%) | 10/10 (100%) | 9/10 (90%) |
| BM25 | 25/26 (96%) | 18/26 (69%) | 10/10 (100%) | 6/10 (60%) |
| Hybrid | 25/26 (96%) | 22/26 (85%) | 10/10 (100%) | 8/10 (80%) |

Source : `src/search/search_compare.py` avec `--questions eval/test_questions.json` et `--questions eval/held_out_questions.json`

### Benchmark moteur OCR (arabe, 3 pages gold)

| Moteur | WER | CER | Digit Error Rate |
|--------|-----|-----|-----------------|
| Tesseract (baseline) | 17.2% (245/1338) | 13.8% | 54/187 (28.9%) |
| EasyOCR | 115.1% (1540/1338) | 105.1% | 283/333 (85.0%) |

EasyOCR est 662% plus mauvais en CER relatif. Cause : pas de detection de colonnes (les 2 colonnes JORA sont fusionnees).

Source : `notebooks/benchmark_easyocr.ipynb`, evaluation locale avec les memes fonctions que `ocr_eval.py`

### Post-processing arabe (Phase 2)

| Type | Corrections | Fichiers |
|------|-------------|----------|
| Hamza parasite | 660 | 18/18 |
| Apostrophe isolee | 45 | 18/18 |
| Latin isole | 1138 | 18/18 |
| **Total** | **1843** | **18/18** |

Source : `python src/structure/clean_ar.py` → `data/processed/clean_report_ar.csv`

### Relations : verification de 30 relations (C3)

| Type de relation | Correctes | Source |
|------------------|-----------|--------|
| modifies | 13/16 | relation_verification.json |
| completes | 9/10 | relation_verification.json |
| repeals | 3/4 | relation_verification.json |
| **Total** | **25/30 (83.3%)** | relation_verification.json |

### Relations : analyse des 62 conflits (C3)

| Verdict | Nombre | Signification |
|---------|--------|---------------|
| both_valid | 39 | les deux types sont vrais (article modifie et complete) |
| no_relation | 12 | l'extrait ne porte pas de relation entre ces articles |
| true_conflict | 11 | un seul type est vrai ; relation correcte fixee (5 completes, 3 modifies, 3 repeals) |
| **Total** | **62** | |

Source : `eval/relation_conflicts.json`

### Articles bis/ter/quater

| Metrique | Valeur | Source |
|----------|--------|--------|
| Coherence articles.json ↔ chunks.json | 8/8 | check_article_numbering.py |
| Coherence articles_all.json ↔ chunks.json | 9/9 (apres correction) | check_article_numbering.py |
| Articles versionnees absents (56 bis) | 7 (attendu) | check_article_numbering.py |
| Format bis/ter correct | 9/9 (apres correction) | check_article_numbering.py |

### GraphRAG : comparaison RAG vs GraphRAG (30 questions)

| Jugement final (26 in-scope) | RAG | GraphRAG |
|---|---:|---:|
| Correct | 7 | 8 |
| Partiel | 13 | 13 |
| Incorrect | 3 | 2 |
| Revue manuelle requise | 1 | 2 |
| Abstention in-scope (source insuffisante) | 2 | 1 |
| Refus hors perimetre corrects (Q27-Q30) | 4/4 | 4/4 |
| Reponses completes (completeness) | 9/26 | 13/26 |

| Critere de citation (26 in-scope) | RAG | GraphRAG |
|---|---:|---:|
| Citation etayee | 6 | 8 |
| Citation partielle | 15 | 14 |
| Citation non etayee | 3 | 3 |
| Citation absente | 2 | 1 |

| Controle d'execution (30 questions) | RAG | GraphRAG |
|---|---:|---:|
| `finish_reason=stop` | 26/26 | 26/26 |
| Reponses vides | 0 | 0 |
| `finish_reason=length` | 0 | 0 |
| Erreurs techniques | 0 | 0 |
| Retrieval `hybrid_hit` (26 in-scope) | 23/26 | 23/26 |

Source : `eval/graphrag_evaluation.json`, `eval/graphrag_results_groq_20261205.json`.

### GraphRAG : tableau par question (30 questions)

| Question | Langue | Passages necessaires | RAG | GraphRAG | Complet ? (RAG / GraphRAG) |
|---|---|---|---|---|---|
| Q1 | fr | ordonnance-97-03 ; Art. 2 | partiel | partiel | partiel / complet |
| Q2 | fr | loi-90-11 ; Art. 31, Art. 32 | correct | correct | complet / complet |
| Q3 | fr | loi-88-07 ; Art. 4, Art. 6 | partiel | partiel | partiel / partiel |
| Q4 | fr | loi-90-03, loi-90-11 ; Art. 2 / Art. 138 | partiel | partiel | partiel / partiel |
| Q5 | fr | loi-90-11 ; Art. 73, Art. 73-1, Art. 73-2 | partiel | partiel | partiel / partiel |
| Q6 | fr | loi-90-04 ; Art. 4, Art. 5 | partiel | partiel | partiel / partiel |
| Q7 | fr | loi-90-11 ; Art. 8, Art. 11 | correct | correct | complet / complet |
| Q8 | fr | loi-90-11 ; Art. 12 | correct | correct | complet / complet |
| Q9 | fr | loi-90-11 ; Art. 39, Art. 40, Art. 41 | correct | correct | complet / complet |
| Q10 | fr | loi-90-11 ; Art. 63 | revue | revue | complet / complet |
| Q11 | fr | loi-90-02 ; Art. 24, Art. 27, Art. 28 | incorrect | incorrect | incomplet / incomplet |
| Q12 | fr | loi-90-02 ; Art. 37, Art. 38 | partiel | partiel | partiel / partiel |
| Q13 | fr | loi-88-07 ; Art. 13, Art. 14 | partiel | partiel | partiel / partiel |
| Q14 | fr | loi-90-11 ; Art. 66 | correct | partiel | complet / complet |
| Q15 | fr | loi-90-11 ; Art. 114 | partiel | revue | complet / complet |
| Q16 | fr | loi-22-15 ; Art. 2 | correct | correct | complet / complet |
| Q17 | ar | loi-90-11 ; المادة 1 | incorrect | partiel | incomplet / partiel |
| Q18 | ar | loi-91-29 ; المادة 2, المادة 3 | partiel | correct | partiel / complet |
| Q19 | ar | ordonnance-97-03 ; المادة 2, المادة 8 | partiel | correct | partiel / complet |
| Q20 | ar | loi-22-16 ; المادة 1, المادة 2 | abstention | correct | sans reponse / complet |
| Q21 | ar | loi-90-11, loi-91-29 ; المادة 73-3, المادة 73-4 | partiel | partiel | partiel / partiel |
| Q22 | ar | loi-90-02 ; المادة 24, المادة 27, المادة 28 | incorrect | incorrect | incomplet / incomplet |
| Q23 | ar | loi-90-11 ; المادة 5, المادة 6 | partiel | partiel | partiel / partiel |
| Q24 | ar | ordonnance-97-03 ; المادة 2 | abstention | abstention | sans reponse / sans reponse |
| Q25 | ar | loi-22-15 ; المادة 1 | correct | partiel | complet / complet |
| Q26 | ar | loi-90-03 ; المادة 1, المادة 2 | partiel | partiel | partiel / partiel |
| Q27 | fr | hors perimetre | refus | refus | refus / refus |
| Q28 | fr | hors perimetre | refus | refus | refus / refus |
| Q29 | ar | hors perimetre | refus | refus | refus / refus |
| Q30 | ar | hors perimetre | refus | refus | refus / refus |

Source : `eval/graphrag_evaluation.json`. Detail des reponses par question : `data/search/comparison_table.md`.

**Cas ou GraphRAG degrade (3) :**
- Q14 : RAG correct, GraphRAG partiel. GraphRAG ajoute une date fausse (23 juin au lieu du 21 avril 1990).
- Q15 : RAG partiel, GraphRAG en revue. GraphRAG ajoute des affirmations au-dela des references verifiees.
- Q25 : RAG correct, GraphRAG partiel. GraphRAG ajoute une relation de modification de la loi 90-30 que l'article 5 de la loi 22-15 ne formule pas.

**Cas ou GraphRAG ameliore (4) :**
- Q17 : incorrect → partiel (identification amelioree, reponse encore incomplete).
- Q18 : partiel → correct (modification de l'article 73 et articles 73-1 a 73-6).
- Q19 : partiel → correct (abrogation des articles 22-26 et regle des 40 h).
- Q20 : abstention → correct (RAG n'avait recupere aucun passage exploitable).

### Versions des articles : couverture et tests

| Metrique | Valeur | Source |
|----------|--------|--------|
| Articles versionnes | 76 (73 avant, +3) | `data/processed/article_versions.json` |
| Versions enregistrees | 132 (129 avant, +3) | `data/processed/article_versions.json` |
| Articles ajoutes | 1, 2, 3 (loi 90-11, 21/04/1990) | `data/processed/article_versions.json` |
| Scenarios temporels | 5/5 | `eval/run_temporal_eval.py` |
| Tests `get_version` | 14/14 | `tests/test_get_version.py` |
| Dates ISO invalides rejetees | 3/3 | `tests/test_get_version.py` |

### Moteur de regles : 10 questions (rules_evaluation.json)

| Question | Article attendu | Regles appliquees | Contexte utile ? |
|----------|----------------|-------------------|------------------|
| Q1 | Art. 2 (ord. 97-03) | R3, R4 | oui |
| Q2 | Art. 31, 32 | R1, R4 | oui |
| Q4 | Art. 2 / Art. 138 | aucune | non |
| Q9 | Art. 39, 40, 41 | R1 | oui |
| Q10 | Art. 63 | aucune | oui |
| Q17 | المادة 1 | aucune | non |
| Q18 | المادة 2، 3 | aucune | oui |
| Q19 | المادة 2، 8 | aucune | non |
| Q20 | المادة 1، 2 | aucune | non |
| Q24 | المادة 2 | aucune | oui |
| **Total** | | **3/10 avec regle** | **6/10** |

Source : `eval/rules_evaluation.json`

### Pipeline complet : 5 cas pratiques gold

| Cas | Type | Reponse gold | Jugement | Observation |
|-----|------|-------------|----------|-------------|
| 1 | calcul | 4 500 DA | incorrect | reponse vide |
| 2 | calcul | 15 jours | correct | 6 × 2,5 = 15 |
| 3 | application de regle | divergence FR 10 mois / AR 6 mois a signaler | incorrect | « 10 mois » sans signaler la divergence |
| 4 | calcul | 300 000 DA | partiel | calcul juste, reponse coupee avant la conclusion |
| 5 | donnee manquante | calcul impossible | partiel | bonne reponse, coupee |
| **Total** | | | **1/5 correct, 2/5 partiels** | |

Source : `eval/cas_pratiques_eval.json`

### Regles juridiques : couverture

| Famille | Regles | IDs | `article_versions.json` | `relations.json` | `corpus_index.csv` |
|---------|--------|-----|----------------------:|---------------:|-----------------:|
| Priorite | 3 | R1, R2, R3 | 2 | 1 | 1 |
| Heritage | 3 | R4, R5, R6 | 3 | 2 | 0 |
| Chainage | 4 | R7, R8, R9, R10 | 3 | 2 | 0 |
| **Total** | **10** | | **8** | **5** | **1** |

| Statut | Regles | Detail |
|--------|--------|--------|
| Defines | 9 | R1, R3-R10 |
| `not_implemented` | 1 | R2 (`lex specialis`) : pas de hierarchie dans `corpus_index.csv` |

Source : `src/search/rules.json`.

## 5. Limites

- **OCR arabe tres degrade, mais Tesseract reste le meilleur :** WER 17.9% contre 1.05% pour le francais. Alternatives testees : EasyOCR (WER 115.1%, pas de detection colonnes), Surya 2.5 (abandonne, benchmark officiel arabe 45.4%), PaddleOCR (CER 0.79 sur benchmark KITAB). Aucun alternatif ne bat Tesseract. L'amelioration passe par le post-processing (1843 artefacts corriges cette semaine).
- **56 bis 1-6 absents du corpus :** Ces articles n'existent que dans la version consolidee de la loi 90-11 (numerotation loi 22-16). La version consolidee n'est pas disponible comme source JORADP.
- **Article 18 de la loi 90-11 : versions officielles divergentes :** le francais dit 10 mois, l'arabe 6 mois. Le systeme doit signaler la divergence au lieu de choisir une version ; la question held-out H2 porte sur cet article.
- **Attribution juridique de l'abrogation :** Q1, GraphRAG identifie l'abrogation mais l'attribue a l'article 2 de l'ordonnance 97-03 au lieu de l'article 8.
- **`get_version` : format de retour incomplet :** la fonction retourne la date d'effet, le texte (`summary_fr` / `summary_ar`) et la source modificative (`source`, `source_article`), mais n'expose pas de champs `end_date` et `current_status` explicites ; la date de fin se deduit de la version suivante. Correctif : ajouter ces deux champs au dictionnaire retourne.
- **Evaluation qualitative :** les jugements par question (correct / partiel / incorrect) sont des labels, pas un score statistique. Q10 (RAG et GraphRAG) et Q15 (GraphRAG) sont marquees "revue manuelle requise".
- **R2 `lex specialis` non implementee :** `corpus_index.csv` donne le meme rang (rank=2) aux 12 textes et ne contient pas de lien verifie vers la loi-cadre ; la regle ne peut pas s'appliquer de facon fiable. Correctif : ajouter un rang et un lien texte-parent dans `corpus_index.csv`.
- **Cas pratiques executes avec une limite de 512 tokens :** les 5 cas ont ete executes avant la fusion avec la PR #53, quand la reponse etait limitee a 512 tokens. Les cas 4 et 5 sont coupes et le cas 1 est vide. La limite est maintenant de 3000 tokens sur `main` ; les 5 cas sont a reexecuter.
- **Regles peu declenchees :** au moins une regle est appliquee sur 3/10 questions seulement ; le jugement « utile » (6/10) depend surtout des passages recuperes. Les regles ne s'appliquent qu'aux articles presents dans `article_versions.json` (76 articles).

## 6. Contributions

| Membre | Issue | Livrable principal | Preuve | PR/Branche |
|--------|-------|-------------------|--------|------------|
| Hadil BOUKHALFA | #49 | 30 relations verifiees (25/30 correctes), 62 conflits juges (11 true_conflict corriges), 5 cas pratiques gold | `eval/relation_verification.json`, `eval/relation_conflicts.json`, `eval/cas_pratiques_gold.json` | `feat/relations-verify-corpus` (PR #52) |
| Nouha HAROUDI | #48 | OCR arabe evalue (WER 17.9%), bis/ter verifie (9/9), 10 regles juridiques (3 familles), 10 questions held-out (Hit@5 article E5 9/10), index reconstruits (3908 docs), post-processing Phase 2 (1843 artefacts), benchmark EasyOCR (WER 115% → Tesseract conserve) | `eval/held_out_questions.json`, `eval/ocr_quality/ocr_quality_check.md`, `notebooks/benchmark_easyocr.ipynb`, `src/structure/clean_ar.py`, `src/search/rules.json` | `fix/corrections-c1-c4-c5`, `feat/rules-engine` (PR #45) |
| Rania BENZERAFA | #50 | Moteur de regles `engine.py` (10 regles, 5/5 tests), pipeline complet `pipeline.py`, regles evaluees sur 10 questions (6/10 utiles), cas pratiques 1/5 correct et 2/5 partiels | `src/search/engine.py`, `tests/test_engine.py`, `eval/rules_evaluation.json`, `eval/cas_pratiques_eval.json` | `feat/legal-reasoning-engine` (PR #47) |
| Malak ALIOUAT | #51 | GraphRAG evalue sur 30 questions (8/26 corrects contre 7/26 pour RAG ; 7 questions different), 0 reponse tronquee (26/26 `stop`), versions +3 articles (76 articles, 132 versions), `get_version` 5/5 scenarios et 14/14 tests | `eval/graphrag_evaluation.json`, `data/search/comparison_table.md`, `eval/temporal_cases.json`, `tests/test_get_version.py` | `feat/graphrag-eval-versions` (PR #53) |

## 7. Pipeline complet (semaine 4)

```
JORADP PDFs (474 fichiers, FR+AR)
    |
    v
[Tesseract OCR] ── text_v2/ (FR: WER 1.05% | AR: WER 17.9%)
    |                  (EasyOCR/Surya testes, pires → Tesseract conserve)
    v
[clean_ar.py] ── text_clean/ar/ (1843 artefacts OCR corriges, 18 fichiers)
    |
    v
[split_articles.py] ── articles_all.json (3854 articles, bis/ter OK)
    |
    v
[chunk_texts.py] ── chunks.json (3908 chunks)
    |
    v
[build_graph.py] ── knowledge_graph.graphml (763 noeuds, 892 aretes)
    |
    v
[extract_relations.py] ── relations.json (297 relations ; echantillon 25/30 correctes, 62 conflits juges)
    |
    v
[get_version.py] ── version en vigueur a une date (76 articles, 132 versions, 5/5 scenarios)
    |
    v
[BM25 + E5/FAISS] ── recherche hybride (3908 docs, Hit@5 tuning: 25/26)
    |
    v
[Evaluation] ── held-out 10 questions (Hit@5 article: E5 9/10, Hybrid 8/10)
    |
    v
[GraphRAG] ── traversee 1-hop (30 questions : RAG 7/26 corrects vs GraphRAG 8/26)
    |
    v
[Regles] ── rules.json (10 regles) + engine.py (5/5 tests ; regle appliquee sur 3/10 questions)
    |
    v
[pipeline.py] ── recherche + regles + LLM (5 cas pratiques : 1/5 correct, 2/5 partiels)
```

## 8. Usage de l'IA

Scripts écrits avec un agent de code (open code), llm chatgpt et claude, relus et testés par l'équipe. Décisions juridiques et chiffres vérifiés manuellement.
