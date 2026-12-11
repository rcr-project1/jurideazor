# Rapport de la semaine 5

**Date :** 11/12/2026. **Depot :** `rcr-project1/jurideazor`. **Branches :** `feat/corpus-pages-qwen-ocr` (PR #55, merge `8ef2c05`), `eval/ocr-qwen-before-after` (PR #56, merge `13c1fc9`), `feat/search-e5-only` (PR #57, merge `f395691`), commits `4262084` et `48eb6ab` sur `main`, `fix/hadil-week5-case18-versions` (PR #63, merge `2cc9ca3`), `feat/rania-week5-cases-calc-rules` (PR #62, merge `489e97f`), `feat/rania-week5-evaluation-only` (PR #68, merge `a01af36` ; PR #70, merge `0b585c5`), `feat/malak-graph-rules-trace` (PR #71, merge `6fbee47`), `feat/citations-sources` (PR #72, merge `c0e6c4f`), `feat/week5-trace-pipeline` (Nouha HAROUDI, PR #73, ouverte).

## 1. Resume

| Fait | Chiffre |
|------|---------|
| **C1** 5 cas pratiques relances sans la limite de 512 tokens | semaine 4 : 1 correct, 2 partiels, 2 faux (1 reponse vide) → semaine 5 : **5/5 juges corrects** dans chaque execution (cas 3 du run 2 discutable, voir 5) ; 10/10 reponses completes (`finish_reason = stop`) ; cas 3 : ecart AR/FR signale (6 mois AR, 10 mois FR), confiance reduite |
| **C2** Alignement du corpus | loi 22-16 dans `corpus_index.csv` depuis le 18/11, colonne `within_scope` depuis le 22/11 ; 12 textes, 12/12 avec source JORADP, 9 dans le perimetre, 3 textes d'appui |
| **C3** Articles reellement modifies ajoutes | 76 → 79 articles avec historique (loi 88-07 art. 37, 38, 39), 132 → 138 versions ; regles R1 et R4 appliquees aux 3 articles (0 avant) |
| **C3** Calcul execute par le code (R11, heures supplementaires) | 45 h a 600 DA → 5 h supplementaires, 3 000 + 1 500 DA = **4 500 DA** ; 3 tests du calcul |
| **C3** Regles avant / apres (26 questions de test) | au moins une regle : 12/26 → 12/26 ; reponse amelioree quand une regle s'applique : 6/12 → 6/12 |
| **C6, C7** OCR arabe avant / apres (3 pages gold) | DER 46/333 (13.8%) avec Tesseract → **3/333 (0.9%)** avec Qwen2.5-VL ; WER 18.31% → 11.21% ; CER 16.93% → 3.87% |
| **C8** Colonne Regles + GraphRAG sur les 30 questions | 26 questions dans le perimetre, reponses jugees : correctes RAG 16, GraphRAG 20, Regles + GraphRAG 20 ; abstentions 2 / 1 / 0 ; refus hors perimetre non mesure (refus ecrit a partir de l'etiquette du jeu de test, voir 4.6) |
| Corpus limite aux pages des 12 textes | FR : 42 pages dans 10 numeros ; AR : 48 pages dans 10 numeros, dont 43 pages lues par Qwen2.5-VL-3B (8 numeros sans texte utilisable) |
| Corpus decoupe | 12 FR + 12 AR textes ; 733 articles, 733 chunks (FR 349, AR 384) ; texte de loi supprime a tort par le nettoyage : 22 lignes FR + 15 lignes AR avant, 0 apres |
| Reproductibilite de `main` (PR #57) | clone neuf sans PDF (`f395691`) : 733 articles, `chunks.json` identique octet par octet, 61 relations, index E5 `b214abc4cc92e3ef` (16 premiers caracteres du SHA-256 de `data/search/embeddings.npy`), tests 80 passes / 1 echec connu (voir 5) |
| Recherche du pipeline et de GraphRAG | E5 seul (avant : hybride) ; Hit@5 article sur le jeu de test 25/26 contre 19/26 (pipeline) et 22/26 (GraphRAG) |
| Relations entre textes (733 chunks) | 297 → 61 relations, 0 dont la source est hors corpus ; precision 96.2 % (100/104 relations notees) et rappel 96.2 % (100/104 references) |
| Jugements des reponses verifies par une 2e personne | 3/3 verdicts confirmes (Q1, Q15, Q16) ; 1 justification corrigee (Q16) |
| Versions et conflits dans la sortie du moteur | sur 26 questions : 12 avec une version nommee, 3 avec un conflit (4 lignes `repealed` : art. 22 et 24 de la loi 90-11) ; 4/26 avec les ecarts ajoutes par la PR #73 (3.14) ; 16 tests passes |
| Graphe et trace du graphe | 559 noeuds, 689 aretes ; ecart AR/FR marque sur l'article `L-90-11:18` (4 articles avec la PR #73, 3.14) ; 16/26 questions utilisent au moins une relation (34 relations, 34/34 avec leur phrase source) |
| Questions datees (PR #73) | version de chaque article a la date des faits (`get_version`) : bonne version de l'article demande 5/5 sur les cas dates de `eval/temporal_cases.json` |
| Trace de chaque reponse et outil branche | 9 etapes enregistrees sans appel au LLM (recherche, citations, filtre hors perimetre, graphe, regles, prompt, LLM, verificateur, action), plus « format » quand le LLM repond et « date » pour une question datee ; une question refusee par le filtre s'arrete apres 3 etapes (PR #73) ; outil de calcul des heures supplementaires appele par le pipeline : 45 h a 600 DA → 4 500 DA |
| Format impose (a)-(d) et cache des reponses du LLM (PR #73) | 25/26 reponses dans le format (a)-(d) ; 29 reponses en cache ; relance sans cle API : 0 appel, 27 reponses lues dans le cache, resultats identiques a `eval/week5_traces.json` ; 32 tests |
| Jeu de test de 30 questions avec le LLM (PR #73) | 30/30 reponses attendues et points cles ; 29/30 reponses (Q17 : requete trop grande pour le quota gratuit) ; article attendu retrouve 25/26 et cite 24/25 ; citations : 232, dont 172 valides, 4 hors des sources donnees (Q20), 56 mentions d'article sans loi ; 0 reponse coupee |
| Refus des questions hors perimetre avant le LLM (PR #73) | seuil E5 choisi sur 34 questions de calibration (hors jeu de test) : 11/18 refusees, 0/16 refusee a tort ; sur le jeu de test : 2/4 refusees avant le LLM, 0/26 a tort ; 3/4 reponses avec le mot de refus ; second avis BM25 teste puis retire (refusait de vraies questions ecrites sans accents) |
| Ecarts AR/FR de la loi 90-11 verifies sur le JO (PR #73) | 4 ecarts dans le fichier des ecarts (art. 18, 99, 101, 157), chacun lu sur les pages des deux editions ; 4 articles marques dans le graphe ; 6 tests |
| Source officielle de chaque passage | 733/733 chunks avec une reference complete (loi, article, date, numero du JO) |
| Verificateur de citations | 52 reponses de la semaine 4 : 144 citations valides, 16 hors des sources, 134 non resolues ; verification manuelle de 10 reponses : precision 80.5 % (66/82), rappel 46.5 % (66/142) |

## 2. Corrections de la semaine 4

| # | Priorite | Remarque du professeur | Action realisee | Preuve | Statut |
|---|----------|----------------------|-----------------|--------|--------|
| C1 | HAUTE | Refaire les 5 cas pratiques sans la limite de 512 tokens ; pour l'article 18, signaler l'ecart avec les deux valeurs ; tableau par cas avec la cause (recherche, regle ou generation) et le total en k sur 5 | **Reference du cas 3 corrigee** (Hadil BOUKHALFA) : la reponse attendue suit l'edition arabe (six (06) mois), signale l'ecart avec l'edition francaise (dix (10) mois), cite les deux pages (p. 564 AR, p. 490 FR) et indique une confiance reduite ; elle ne choisit pas en silence (3.5). **5 cas relances deux fois sans la limite de 512 tokens** (Rania Halima BENZERAFA) : 5/5 juges corrects dans chaque execution (cas 3 du run 2 discutable, voir 5), 10/10 reponses completes ; cause notee pour chaque cas (3.6, tableau en 4.3) | `eval/cas_pratiques_gold.json` (commit `4f5b6ab`, PR #63) ; `eval/cas_pratiques_eval.json`, `eval/cas_pratiques_eval_s5_run1.json`, `eval/cas_pratiques_eval_s5_run2.json`, `eval/cas_pratiques_table.md` (commit `bbca2e4`, PR #68) | Done |
| C2 | HAUTE | Fermer l'alignement du corpus : loi 22-16 et colonne « dans le perimetre » dans `corpus_index.csv` ; liste des 12 textes retenus | **Deja fait depuis les semaines 2 et 3 (18/11 et 22/11).** La ligne de la loi 22-16 existe depuis le 18/11/2026 et la colonne `within_scope` depuis le 22/11/2026 (PR #30). Cette correction etait deja marquee « Done » dans le rapport de la semaine 4 (C2). Cette fois la preuve est montree en entier en 2.1 : la colonne, la ligne de la loi 22-16 avec sa source JORADP et la liste des 12 textes. | `data/corpus_index.csv` ; commits `b26afee` et `02ee03b` ; section 2.1 | Done |
| C3 | MOYENNE | Faire travailler les regles sur plus de questions : au moins 3 articles reellement modifies ajoutes avec leurs versions ; un calcul execute par le code (heures supplementaires ou conge acquis) ; tableau avant / apres | **3 articles reellement modifies ajoutes** (Hadil BOUKHALFA) : loi 88-07 art. 37, 38 et 39, chacun avec sa version de 1988 et sa version modifiee par la loi 17-11 art. 98 (27/12/2017) ; 76 → 79 entrees, 132 → 138 versions (3.5). **Calcul par le code** (Rania Halima BENZERAFA) : regle R11, heures supplementaires, 45 h a 600 DA → 4 500 DA, teste. **Tableau avant / apres** sur les 26 questions de test : 12/26 questions declenchent au moins une regle avant et apres ; 6/12 reponses ameliorees avant et apres (3.6, tableau en 4.4). Resultat defavorable : les 3 articles de la loi 88-07 n'ajoutent aucune regle sur ces 26 questions (voir 5) | `data/processed/article_versions.json` (commit `0e36613`, PR #63) ; `src/search/engine.py`, `tests/test_engine.py` (commit `077a839`, PR #62) ; `eval/rules_before_after.md` (commit `bbca2e4`, PR #68) | Partiel : les 3 elements demandes sont faits, mais les regles ne se declenchent pas sur plus de questions (12/26 avant et apres) |
| C4 | CONFORMITE | Rapport depose apres l'echeance alors que declare « dans les temps » | Nous reconnaissons le retard de la semaine 4 : rapport fusionne sur `main` le 05/12/2026 a 08:27 UTC (PR #54). Semaine 5 : rapport depose le 11/12/2026, avant l'echeance du 12/12 a 12:00 | PR #54 (date de fusion) ; PR #74 (rapport de la semaine 5) | Done |
| C5 | CONFORMITE | Pour chaque membre, donner le fichier ou le commit de la semaine 4, pas seulement le ticket | Semaine 4 : fichiers et commits de chaque membre en 2.2 (18 commits, tous sur `main`). Semaine 5 : section 6 | Section 2.2 ; section 6 | Done |
| C6 | CONFORMITE | Pour l'OCR arabe, le DER n'est pas donne, seulement le WER de 17.9% | Le DER arabe etait mesure en semaine 4 (section 1 et 4 du rapport S4) mais absent du texte de la plateforme : **46/333 chiffres faux (13.8%)** sur les 3 pages gold (p562 : 25/260, p564 : 13/27, p565 : 8/46) | `python eval/ocr_quality/ocr_eval.py eval/ocr_quality/pages.csv` → `eval/ocr_quality/ocr_quality_check.md` | Done |
| C7 | DEMANDE S5 | Mesure avant/apres du remplacement de l'OCR arabe (Qwen2.5-VL) sur les 3 pages de reference, avec le taux d'erreur sur les chiffres | Meme script, memes 3 pages gold, totaux cumules : DER 46/333 (13.8%) → **3/333 (0.9%)**, voir 3.2 | `python eval/ocr_quality/run_ar_before_after.py` → `eval/ocr_quality/ocr_ar_tesseract.md`, `ocr_ar_qwen.md` ; commit `9a7372a` (PR #56) | Done |
| C8 | DEMANDE S5 | Puis la colonne Regles + GraphRAG sur les 30 questions | Les 30 questions sont executees avec RAG, GraphRAG et Regles + GraphRAG (Malak ALIOUAT) ; les 78 reponses dans le perimetre sont jugees a la main avec les points cles ajoutes a `eval/test_questions.json` par le commit `ef5944b` (PR #73, ouverte) ; correctes 16 / 20 / 20 (3.10, tableau en 4.6) | `eval/graphrag_results_s5.json`, `eval/graphrag_evaluation_s5.json`, `data/search/comparison_table_s5.md` (commits `876a69c`, `87ff64f`, `9345ab4`, PR #71, merge `6fbee47`) | Done |

### 2.1 Preuve : alignement du corpus et loi 22-16 (C2)

Cette demande est traitee depuis les semaines 2 et 3. Historique des modifications de `data/corpus_index.csv` :

| Date | Commit | Auteur | Changement |
|------|--------|--------|------------|
| 18/11/2026 | `b26afee` | Hadil BOUKHALFA | Ajout de la ligne `L-22-16` |
| 22/11/2026 | `02ee03b` (PR #30, fusionnee le 22/11) | Hadil BOUKHALFA | Ajout de la colonne `within_scope` (« dans le perimetre ») |

Preuve : `git log --format="%h %ad %s" --date=short -S"L-22-16" -- data/corpus_index.csv` et `git log --format="%h %ad %s" --date=short -S"within_scope" -- data/corpus_index.csv`.

**La colonne** (en-tete de `data/corpus_index.csv`) :

```
text_id,type,number,date,jo_year,jo_issue,url_fr,url_ar,relation,target_articles,language,rank,status,source,within_scope,checked_on,notes,pages_fr,pages_ar
```

**La ligne de la loi 22-16** (ligne 9 de `data/corpus_index.csv`) :

```
L-22-16,law,22-16,2022-07-20,2022,49,https://www.joradp.dz/FTP/jo-francais/2022/F2022049.pdf,https://www.joradp.dz/FTP/JO-arabe/2022/A2022049.pdf?znjo=49,completes,90-11:56 bis;90-11:56 bis 1;90-11:56 bis 2;90-11:56 bis 3;90-11:56 bis 4;90-11:56 bis 5;90-11:56 bis 6,fr;ar,2,verified,JORADP,yes,2026-11-17,Adds provisions about leave or part-time work to create a business,10-11,10-11
```

- Source : JORADP n° 49 du 20/07/2022, versions francaise (`F2022049.pdf`) et arabe (`A2022049.pdf`).
- `within_scope = yes`, `status = verified`.
- Relation : la loi 22-16 complete la loi 90-11 par les articles 56 bis a 56 bis 6.
- Texte present dans le pipeline : `data/processed/texts/2022/loi-22-16.txt` (FR) et `data/processed/texts_ar/2022/loi-22-16.txt` (AR) ; 13 articles extraits (6 FR, 7 AR).

**Les 12 textes retenus pour la restriction du corpus :**

| text_id | Type | Date | JORADP | Pages FR | Pages AR | Dans le perimetre | Role |
|---------|------|------|--------|----------|----------|-------------------|------|
| L-90-11 | loi | 21/04/1990 | 1990 n° 17 | 2-15 | 2-16 | oui | Loi de base sur les relations de travail |
| L-91-29 | loi | 21/12/1991 | 1991 n° 68 | 7-8 | 8-10 | oui | Modifie l'art. 73, ajoute les art. 73-1 a 73-6 |
| D-94-03 | decret legislatif | 11/04/1994 | 1994 n° 20 | 5 | 5 | oui | Ajoute l'art. 87 bis |
| O-96-21 | ordonnance | 09/07/1996 | 1996 n° 43 | 6-8 | 7-10 | oui | Modifie et complete ; ajoute 12 bis, 93 bis, 143 bis, 146 bis |
| O-97-02 | ordonnance | 11/01/1997 | 1997 n° 3 | 5-7 | 6-8 | oui | Ajoute les art. 52 bis a 52 quater |
| O-97-03 | ordonnance | 11/01/1997 | 1997 n° 3 | 5-7 | 6-8 | oui | Duree legale 40 h ; abroge les art. 22-26 |
| O-15-01 | ordonnance | 23/07/2015 | 2015 n° 40 | 16 | 17 | oui | Art. 54 : modifie les art. 140 et 149 |
| L-22-16 | loi | 20/07/2022 | 2022 n° 49 | 10-11 | 10-11 | oui | Ajoute les art. 56 bis a 56 bis 6 |
| L-17-11 | loi | 27/12/2017 | 2017 n° 76 | 44-46 | 42-44 | oui | Loi de finances 2018 ; art. 98 et 99 |
| L-88-07 | loi | 26/01/1988 | 1988 n° 4 | 2-7 | 3-10 | non | Texte d'appui (hygiene et securite) pour les cas pratiques |
| L-90-03 | loi | 06/02/1990 | 1990 n° 6 | 12-18 | 13-20 | non | Texte d'appui (inspection du travail) pour les cas pratiques |
| L-90-04 | loi | 06/02/1990 | 1990 n° 6 | 12-18 | 13-20 | non | Texte d'appui (conflits individuels) pour les cas pratiques |

- 12/12 textes ont `source = JORADP` et `status = verified`.
- 9 textes sont dans le perimetre (la loi 90-11 et ses textes modificatifs). Les 3 textes `within_scope = no` ne modifient pas la loi 90-11 ; ils sont gardes comme textes d'appui pour les cas pratiques (colonne `notes`).
- Les colonnes `pages_fr` et `pages_ar` donnent les pages lues dans chaque journal : la collecte, l'OCR et l'extraction ne lisent plus que ces pages (PR #55).
- Preuve : `python -c "import csv; r=list(csv.DictReader(open('data/corpus_index.csv',encoding='utf-8'))); print(len(r), sum(x['within_scope']=='yes' for x in r), sum(x['source']=='JORADP' for x in r))"` → `12 9 12`

### 2.2 Preuve : fichiers et commits de la semaine 4 par membre (C5)

Les tickets #48 a #51 ne sont pas des preuves. Voici, pour chaque membre, les commits de la semaine 4 et leurs fichiers. Les 18 commits sont dans `main` (verifie avec `git merge-base --is-ancestor <commit> origin/main`).

| Membre | Commits (semaine 4) | Fichiers produits |
|--------|---------------------|-------------------|
| Nouha HAROUDI | `c429900`, `44e9b32`, `fae0452`, `546d92d`, `6cdedb9`, `646093b` (PR #46, #45) | `eval/held_out_questions.json`, `eval/ocr_quality/ocr_eval.py` et les 3 pages gold arabes, `eval/check_article_numbering.py`, `src/structure/clean_ar.py`, `notebooks/benchmark_easyocr.ipynb`, `src/search/rules.json` |
| Hadil BOUKHALFA | `8883d9c`, `6c0506b`, `1b8ce8f` (PR #52) | `eval/relation_verification.json`, `eval/relation_conflicts.json`, `eval/find_conflicts.py`, `eval/cas_pratiques_gold.json` |
| Rania Halima BENZERAFA | `dac0b16`, `8a9c064`, `6f27880`, `8db7ba0` (PR #47) | `src/search/engine.py`, `tests/test_engine.py`, `src/search/pipeline.py`, `eval/test_rules_on_questions.py`, `eval/rules_evaluation.json`, `eval/eval_cas_pratiques.py`, `eval/cas_pratiques_eval.json` |
| Malak ALIOUAT | `55a2498`, `bfc014f`, `51d0a50`, `f4fa348`, `d2ae010` (PR #53) | `data/processed/article_versions.json`, `src/search/get_version.py`, `eval/run_temporal_eval.py`, `eval/temporal_cases.json`, `src/search/graph_rag_compare.py`, `eval/graphrag_evaluation.json`, `data/search/comparison_table.md` |

### 2.3 Suite donnee a la reponse sur l'article 18

Decision prise d'apres la reponse du professeur : le systeme repond selon l'edition arabe (langue officielle du JORADP), cite les deux valeurs (« six (06) mois » p. 564 en arabe, « dix (10) mois » p. 490 en francais, JO n° 17 du 25 avril 1990, pages verifiees sur les PDF) et indique une confiance reduite ; il ne choisit jamais en silence.

| Element | Ou | Statut |
|---------|----|--------|
| Reponse attendue du cas pratique 3 (les deux valeurs, pas de choix) | `eval/cas_pratiques_gold.json` (commit `4f5b6ab`, PR #63) | Done (Hadil BOUKHALFA) |
| Note du moteur de regles quand un article a un ecart AR/FR (regle R12, `reference_edition = ar`) | `src/search/engine.py`, `data/processed/divergences_ar_fr.json` (commit `077a839`, PR #62) | Done (Rania Halima BENZERAFA) |
| Indicateur « divergence arabe/francais » sur l'article `L-90-11:18` du graphe et dans le contexte GraphRAG | `src/structure/build_graph.py`, `src/search/graph_rag_compare.py`, `data/processed/divergences_ar_fr.json` (fichier : commit `077a839`, PR #62 ; graphe : commit `876a69c`, PR #71) | Done (Malak ALIOUAT) |
| Autres ecarts de la loi 90-11 (art. 99, 101, 157) traites de la meme facon : les deux valeurs, edition arabe de reference | `data/processed/divergences_ar_fr.json` (commit `b4603f8`, PR #73, ouverte) ; voir 3.14 | Done (Nouha HAROUDI) |

## 3. Travail realise

Les questions sont numerotees de Q1 a Q30 comme dans `eval/test_questions.json`. 3.1 a 3.7 : corrections de la semaine 4 et mise a jour des donnees. 3.8 et suivantes : travail de la semaine 5 (versions et conflits, sources et citations, graphe et Regles + GraphRAG, trace et outils, format et cache, jeu de test, ecarts AR/FR, refus hors perimetre, questions datees).

### 3.1 Corpus limite aux 12 textes et OCR arabe avec Qwen2.5-VL

**Membre :** Nouha HAROUDI. **PR :** #55 (fusionnee le 09/12/2026, merge `8ef2c05`).

**Probleme / Objectif :** Le pipeline lisait toutes les pages de chaque numero du Journal officiel : il gardait des textes hors corpus (lois voisines, nominations, sommaires). L'OCR arabe Tesseract etait faible (WER 17.9%, DER 13.8% en semaine 4).

**Methode (un commit par etape) :**

| Commit | Etape | Ce qui change |
|--------|-------|---------------|
| `15d35d1` | Pages du corpus | Colonnes `pages_fr` / `pages_ar` dans `data/corpus_index.csv` (pages verifiees a la main) ; `src/collect/corpus_pages.py` ; l'OCR et l'extraction PDF ne lisent que ces pages ; les autres pages restent vides pour garder la numerotation du PDF |
| `cdbc7c2` | OCR arabe Qwen2.5-VL-3B | `notebooks/batch_ocr_qwen_vl.ipynb` (Kaggle T4, float16) ; sorties brutes page par page dans `data/raw/joradp/qwen_runs/` ; `src/collect/assemble_qwen_ar.py` construit le texte ; le texte Tesseract est garde comme temoin dans `data/raw/joradp/text_tesseract_baseline/ar/` |
| `c89d47c` | Nettoyage et extraction | Une ligne de points n'est supprimee que si elle finit par un numero de page (sommaire) ; titres d'article arabes remis en debut de ligne ; seuls les textes de `corpus_index.csv` sont gardes |
| `c36c0f9` | Evaluation | 5 questions de test portaient sur des lois absentes de `corpus_index.csv` (Q11, Q12, Q22 : loi 90-02 ; Q16, Q25 : loi 22-15) : remplacees par des questions sur les textes du corpus ; notebook Kaggle pour l'index E5 |
| `7d742cc` | Correction OCR | Le titre du decret 94-04 etait lu « مذنوم » au lieu de « مرسوم » (verifie sur la page 5 de `A1994020.pdf`) : le decret 94-03 arabe contenait le debut du 94-04. Correction explicite et verifiee dans `assemble_qwen_ar.py` (`FIX_TEXT`) |
| `485c04b` | Reproductibilite | Les 20 fichiers OCR des 12 textes sont dans git (10 manquaient car le dossier `text_v2` est ignore) |

**Resultat :**
- Pages lues : FR 42 pages dans 10 numeros (36 scannees, 6 numeriques) ; AR 48 pages dans 10 numeros (43 lues par Qwen dans 8 numeros sans texte utilisable, 5 extraites des PDF numeriques de 2017 et 2022).
- Qwen : 2 lignes ecrites par le modele sur sa propre tache retirees (listees dans `DROP_LINES`) ; 1 mot mal lu corrige (`FIX_TEXT` ; 2 autres en 3.4) ; 5 pages relues avec une autre decoupe (2 bandeaux, 2 pages ou le modele sautait du texte, 1 page ou il inventait du texte).
- Nettoyage : 22 lignes FR et 15 lignes AR de texte de loi etaient supprimees par l'ancienne regle des points, 0 maintenant ; 9 titres d'article arabes remis en debut de ligne.
- 12 textes FR + 12 textes AR extraits, exactement les 12 textes de `corpus_index.csv` ; 733 articles et 733 chunks (FR 349, AR 384).
- Reproductibilite : depuis un clone neuf, sans PDF, les 6 scripts du pipeline donnent les memes 733 articles et 733 chunks, et les memes rapports.

**Preuve :**
- `python -c "import json,collections; c=json.load(open('data/processed/chunks.json',encoding='utf-8')); print(len(c), dict(collections.Counter(x['lang'] for x in c)))"` → `733 {'fr': 349, 'ar': 384}`
- `python -c "import csv; r=list(csv.DictReader(open('data/processed/clean_report_ar.csv',encoding='utf-8'))); print(sum(int(x['headings_moved']) for x in r))"` → `9`
- `python -c "import csv; print(len(list(csv.DictReader(open('data/raw/joradp/qwen_runs/2026-12-04_middle/qwen_ocr_pages_middle.csv',encoding='utf-8')))))"` → `43`

**Ou :** `data/corpus_index.csv`, `src/collect/corpus_pages.py`, `src/collect/assemble_qwen_ar.py`, `notebooks/batch_ocr_qwen_vl.ipynb`, `data/raw/joradp/qwen_runs/`, `data/raw/joradp/text_v2/`, `src/structure/clean_text.py`, `src/structure/clean_ar.py`, `src/structure/extract_texts.py`, `src/structure/extract_texts_ar.py`, `eval/test_questions.json`, `notebooks/kaggle_build_e5.ipynb`

### 3.2 Mesure avant / apres de l'OCR arabe sur les 3 pages de reference

**Membre :** Nouha HAROUDI. **PR :** #56 (commit `9a7372a`).

**Probleme / Objectif :** Mesurer ce que le remplacement de Tesseract par Qwen2.5-VL change sur les 3 pages gold arabes de la loi 90-11 (p562, p564, p565), avec le taux d'erreur sur les chiffres (DER).

**Methode :**
- Meme script que la semaine 4 (`eval/ocr_quality/ocr_eval.py`), memes pages gold (`eval/ocr_quality/gold/ar/`).
- Avant : le texte Tesseract de la semaine 4 (`ocr_pages/loi_90_11_ar_p56X.txt`). Apres : les pages 2, 4 et 5 de `data/raw/joradp/text_v2/ar/1990/A1990017.txt`, le texte Qwen utilise par le pipeline (`ocr_pages/loi_90_11_ar_p56X_qwen.txt`).
- Totaux cumules sur les 3 pages (1338 mots gold, 333 chiffres gold). En semaine 4, le WER (17.9%) et le CER (16.6%) etaient des moyennes par page ; cumules, ils valent 18.31% et 16.93%. Le DER (46/333) ne change pas.
- Deux lectures du WER et du CER : stricte, et avec l'option `--ar-ortho` qui confond أ إ آ → ا, ى → ي, ة → ه des deux cotes. Raison : le Journal de 1990 ecrit sans hamza (الاول, ان), Qwen ecrit avec (الأول, أن). 42 des 116 mots remplaces par Qwen ne different que par ces lettres. Le DER n'est pas touche par cette option. Sans option, le script donne exactement le fichier de la semaine 4.

**Resultat :** voir le tableau en 4.1. Le DER passe de 46/333 (13.8%) a 3/333 (0.9%) ; plus aucun numero d'article faux (3/28 → 0/28).

Les chiffres de reference sont ceux produits par `eval/ocr_quality/run_ar_before_after.py`. Le message du commit `cdbc7c2` cite d'autres chiffres pour Tesseract (8.71 % de chiffres faux, WER 15.40 %) : ils viennent d'une mesure faite avant cette evaluation (PR #56) et ne sont pas repris dans ce rapport.

**Preuve :**
- `python eval/ocr_quality/run_ar_before_after.py` → affiche les 4 lignes TOTAL et ecrit `eval/ocr_quality/ocr_ar_tesseract.md`, `ocr_ar_tesseract_ortho.md`, `ocr_ar_qwen.md`, `ocr_ar_qwen_ortho.md` (liste mot par mot de chaque erreur)
- `python eval/ocr_quality/ocr_eval.py eval/ocr_quality/pages.csv check.md` → identique a `eval/ocr_quality/ocr_quality_check.md` (semaine 4)

**Ou :** `eval/ocr_quality/ocr_eval.py`, `eval/ocr_quality/run_ar_before_after.py`, `eval/ocr_quality/pages_ar_tesseract.csv`, `eval/ocr_quality/pages_ar_qwen.csv`, `eval/ocr_quality/ocr_pages/`

### 3.3 Choix de la recherche : E5 seul pour le pipeline et GraphRAG

**Membre :** Nouha HAROUDI. **Branche :** `feat/search-e5-only` (commit `ce8e093`, PR #57, merge `f395691`).

**Probleme / Objectif :** Le projet a trois methodes de recherche (E5 semantique, BM25 par mots-cles, hybride qui melange les deux par RRF). Les deux parties qui donnent des passages au LLM utilisaient l'hybride, chacune avec un reglage different :
- GraphRAG (`src/search/graph_rag_compare.py`) lisait les resultats `hybrid_top_k` de `data/search/comparison_results.json`, calcules avec un poids de 0.5 ;
- le pipeline avec le moteur de regles (`src/search/pipeline.py`) appelait l'hybride avec `auto_alpha=True` (poids BM25 0.7 pour le francais et 0.8 pour l'arabe, soit E5 0.3 et 0.2, plus un bonus pour les numeros d'article cites dans la question). Ce reglage n'avait jamais ete mesure.
- Pourquoi c'est important : Le moteur de regles et le LLM travaillent sur le bon **article**, pas seulement sur la bonne loi. Si le bon article n'est pas dans les 5 passages, ni les regles ni le LLM ne peuvent le retrouver. Le professeur demande aussi, pour chaque cas pratique, si l'erreur vient de la recherche, de la regle ou de la generation : la recherche doit d'abord etre la meilleure que nous ayons.

**Methode :** Les trois reglages ont ete mesures sur les memes 733 chunks avec `src/search/search_compare.py`. Hit@5 = le bon element est dans les 5 premiers passages. MRR = moyenne de 1 / rang du premier bon passage (1.0 s'il est toujours premier).

| Jeu | Recherche | Utilisee par (avant) | Hit@5 loi | Hit@5 article | MRR loi | MRR article |
|-----|-----------|----------------------|-----------|---------------|---------|-------------|
| Test (26) | **E5 seul** | — | **26/26** | **25/26** | 0.8910 | **0.7526** |
| Test (26) | Hybride, poids 0.5 | GraphRAG | 25/26 | 22/26 | 0.9231 | 0.6955 |
| Test (26) | Hybride `auto_alpha` | pipeline + regles | 25/26 | **19/26** | 0.9167 | **0.5769** |
| Test (26) | BM25 seul | — | 24/26 | 16/26 | 0.7949 | 0.4487 |
| Held-out (10) | **E5 seul** | — | **10/10** | **9/10** | **0.8833** | **0.7333** |
| Held-out (10) | Hybride, poids 0.5 | GraphRAG | 9/10 | 9/10 | 0.8000 | 0.6417 |
| Held-out (10) | Hybride `auto_alpha` | pipeline + regles | 9/10 | 9/10 | 0.8000 | 0.5950 |
| Held-out (10) | BM25 seul | — | 9/10 | 6/10 | 0.7500 | 0.5000 |

**Resultat : pourquoi E5 seul**
1. Au niveau article, E5 seul est le meilleur sur les deux jeux, en Hit@5 et en MRR. Il n'est jamais moins bon qu'un des deux hybrides au niveau article.
2. Le reglage du pipeline (`auto_alpha`) est le plus faible au niveau article sur le jeu de test (19/26) : pour 6 questions de plus qu'avec E5, le bon article n'etait pas dans les passages donnes au moteur de regles.
3. L'hybride melange E5 avec BM25, qui est faible au niveau article (16/26) : le melange fait descendre de bons resultats de E5.
4. Une seule methode pour tout le projet : GraphRAG, le pipeline et l'evaluation des regles recoivent les memes passages, donc leurs resultats sont comparables.
5. Plus simple : la recherche et le filtre hors perimetre du pipeline n'utilisent que E5 ; l'index BM25 n'est plus charge par le pipeline (un second avis BM25 pour le filtre a ete teste puis retire, 3.15).

**Ce que E5 fait moins bien :** sur le jeu de test, le MRR au niveau loi de l'hybride est un peu meilleur (0.9231 contre 0.8910) : l'hybride met plus souvent un passage de la bonne loi en premier. Nous gardons E5 parce que les regles ont besoin du bon article.

**Pas de fuite de donnees :** aucun parametre n'a ete regle. Nous avons mesure les reglages qui existaient deja et choisi sur le jeu de test ; le jeu held-out, jamais utilise pour regler, confirme le meme classement (meilleur MRR article pour E5).

**Consequence :** les resultats de la semaine 4 (GraphRAG, regles sur 10 questions, 5 cas pratiques) ont ete obtenus avec l'hybride. Les 5 cas, les regles (3.6) et GraphRAG (3.10) sont relances avec E5 sur 733 chunks.

**Ou :** (branche `feat/search-e5-only`)
- `src/search/pipeline.py` : `search_compare.search_e5` remplace `search_hybrid` ; l'index BM25 n'est plus charge.
- `src/search/graph_rag_compare.py` : une constante `RETRIEVAL = "e5"` choisit les resultats `e5_top_k`. Les champs du fichier de sortie s'appellent maintenant `retrieval`, `retrieval_hit`, `retrieval_rank` et `score` (avant : `hybrid_hit`, `hybrid_rank`, `rrf_score`) ; les anciens fichiers de resultats restent lisibles.
- `eval/test_rules_on_questions.py` : lit les resultats E5, comme GraphRAG.
- `src/search/search_compare.py` : seulement le texte d'aide de `--auto-alpha`, qui annoncait `ar=0.3` alors que le code utilise 0.8. L'outil de comparaison ne change pas.

**Preuve :**
- Tests : 80 passent ; 1 echoue (`test_question_specific_articles_filter_graph_context_and_versions`), et il echoue deja sur `main` sans ce changement (il depend des donnees de la semaine 4).
- `python src/search/graph_rag_compare.py --dry-run --questions 0` : les 5 passages de Q1 sont exactement les 5 premiers resultats E5 (`fr_loi-90-11_22`, `fr_ordonnance-97-03_2`, `fr_loi-90-04_12`, `fr_loi-90-11_42`, `fr_loi-90-11_24`).
- `python src/search/pipeline.py "Quelle est la durée légale normale du travail en Algérie ?" --no-llm` : le moteur de regles traite les articles 90-11:22, 42 et 24, les passages de la loi 90-11 du top 5 E5.
- `python src/search/search_compare.py --questions eval/test_questions.json --k 5` (test : E5, BM25, hybride poids 0.5)
- `python src/search/search_compare.py --questions eval/test_questions.json --k 5 --auto-alpha` (test : hybride du pipeline)
- Sans `--questions`, le script utilise 8 questions integrees et non le jeu de test ; il reecrit `data/search/comparison_results.json`.
- `python src/search/search_compare.py --questions eval/held_out_questions.json --k 5`, puis la meme commande avec `--auto-alpha` (held-out)

### 3.4 Relations entre textes reconstruites sur les 733 chunks

**Membre :** Nouha HAROUDI. **Branche :** `feat/search-e5-only` (commit `ca7359b`, PR #57) ; commit `4262084` directement sur `main` (retour de l'evaluation avec `eval/relation_gold.csv`).

**Probleme / Objectif :** `data/processed/relations.json` (297 relations) avait ete extrait en semaine 3 sur l'ancien corpus (numeros entiers du Journal officiel). GraphRAG et le moteur de regles lisent ce fichier : il doit correspondre au corpus actuel.

**Methode :**
1. Le script `src/structure/extract_relations.py` (expressions regulieres, sans LLM) est relance sans changement sur les 733 articles : 59 relations.
2. Comparaison relation par relation avec l'ancien fichier, puis verification des relations perdues entre deux textes du corpus.
3. Deux relations arabes manquaient ; chaque cause a ete verifiee et corrigee :
   - **15-01 art. 54 → 90-11 art. 140 et 149** : le texte est correct (« تعدل أحكام المادتين 140 و 149 »), mais le script ne reconnaissait pas le duel « المادتين » (« les deux articles »). Ajout de ce mot aux deux motifs arabes.
   - **91-29 art. 3 → 90-11 art. 73-1 a 73-6** : erreur de lecture de Qwen. La page 9 de `A1991068.pdf` imprime « تتمم … بالمواد » ; Qwen a lu « تتضمن … بالموارد ». Les deux mots sont corriges dans la liste explicite `FIX_TEXT` de `src/collect/assemble_qwen_ar.py` (chaque correction doit apparaitre une seule fois sur sa page et est affichee a l'execution). Un seul chunk change : `ar_loi-91-29_3`. L'edition arabe officielle omet elle-meme 73-3 dans cette liste : la relation garde exactement ce qui est imprime.

**Resultat :**

| | Semaine 3 (ancien corpus) | Semaine 5 (733 chunks) |
|---|---|---|
| Relations | 297 | **61** |
| Relations dont le texte source est hors corpus | 85 | 0 |
| Relations vers un texte du corpus | 43 | 50 |

- Les relations perdues viennent surtout des deux lois de finances (17-11 : 159 → 11 ; 15-01 : 25 → 8) : elles visaient des codes fiscaux et financiers dont les pages ne sont plus lues. Certaines etaient de faux liens : « 17-11 art. 129 → 97-02 art. 87 » vise la **loi** de finances 97-02 de 1998, pas notre **ordonnance** 97-02.
- Les deux corrections ajoutent 2 relations (59 → 61). Le texte arabe de 96-21 donne maintenant 13 relations (0 en semaine 4 avec Tesseract).

**Qualite de l'extraction :** comparaison avec `eval/relation_gold.csv` (Hadil BOUKHALFA, commit `48eb6ab` : 14 paires de lois, 104 relations au niveau article).

| | Semaine 3 (ancien corpus, 297 relations) | Semaine 5 (733 chunks, 61 relations) |
|---|---|---|
| Relations de reference | 104 | 104 |
| Correctes | 93 | **100** |
| Precision | 96.9 % (93/96) | **96.2 %** (100/104) |
| Rappel | 89.4 % (93/104) | **96.2 %** (100/104) |

**Erreurs :** les 8 erreurs concernent toutes l'ordonnance 96-21. Cause de chacune, verifiee dans le texte :

| Erreur | Cause | Type |
|---|---|---|
| « → art. 3 » en trop (art. 8 : « L'article 54, 3eme paragraphe ») | le script lit « 54, 3 » comme deux articles | extraction |
| « → art. 143 » et « → art. 146 » en trop (arabe) | « مكرر » (bis en arabe) n'est pas reconnu : 143 مكرر devient 143 | extraction |
| art. 44 manque (modifies et completes) | l'OCR francais lit « de **Ia** loi » (I majuscule) : le motif « de la loi » ne correspond pas | OCR |
| art. 13 manque | texte arabe avec chadda (« تتمّ المادّة 13 ») : les motifs ne connaissent que « تتمم » et « المادة » | extraction |
| art. 97 manque | l'OCR arabe lit « تتعم » au lieu de « تتمم » | OCR |

Pour les articles 13 et 97, seul le texte arabe a ete verifie.

**Preuve :** `python src/structure/extract_relations.py` → `Articles read: 733`, `Relations found: 61`

**Ou :** `src/structure/extract_relations.py`, `src/collect/assemble_qwen_ar.py`, `data/processed/relations.json`, `data/raw/joradp/text_v2/ar/1991/A1991068.txt`

### 3.5 Cas pratique 3 et versions de la loi 88-07 (C1, C3)

**Membre :** Hadil BOUKHALFA. **PR :** #63 (merge `2cc9ca3`).

**Probleme / Objectif :** deux demandes du professeur. (1) Pour le cas pratique 3 (article 18 de la loi 90-11), la reponse attendue doit signaler l'ecart entre les deux editions avec les deux valeurs, pas en choisir une (C1). (2) Les regles ne se declenchaient que sur peu de questions car seuls 76 articles, tous de la loi 90-11, avaient un historique de versions ; il fallait ajouter au moins 3 articles reellement modifies (C3). Exemple : la question de test sur les amendes de la loi 17-11 retrouve l'article 37 de la loi 88-07, mais le moteur l'ignorait faute d'historique.

**Methode :**
- Cas 3 : nouvelle reponse attendue conforme a la reponse du professeur : edition arabe (langue officielle du JORADP) comme reference, les deux valeurs citees avec leurs pages, confiance reduite. Seuls les champs `steps`, `answer` et `source` du cas 3 sont modifies.
- Loi 88-07 art. 37, 38, 39 : deux versions chacun, l'originale (loi 88-07, 26/01/1988, JO n° 4 de 1988) et la version modifiee par la loi 17-11 art. 98 (27/12/2017, JO n° 76 de 2017), avec les references de page des deux editions (`source_ref`).
- Les montants de 1988 sont pris dans le PDF et l'edition arabe, pas dans notre texte francais issu de l'OCR, qui les lit mal (tableau ci-dessous).

| Article | Notre texte FR (OCR) | Valeur retenue (PDF, edition arabe) | Version 2017 (loi 17-11 art. 98) |
|---------|----------------------|-------------------------------------|----------------------------------|
| 88-07 art. 37 | recidive « 4000 a 6.090 DA » | 4.000 a 6.000 DA | 10.000-20.000 DA ; recidive 40.000-50.000 DA |
| 88-07 art. 38 | recidive « 2.009 a 4.000 DA » | 2.000 a 4.000 DA | 10.000-20.000 DA ; articles 3 et 24 retires de la liste ; recidive 3 a 6 mois et 40.000-50.000 DA |
| 88-07 art. 39 | « 590 a 1.590 DA » | 500 a 1.500 DA | 10.000-20.000 DA ; recidive 40.000-50.000 DA |

**Resultat :**
- `article_versions.json` : 76 → 79 entrees, 132 → 138 versions (78 lignes ajoutees, 0 supprimee).
- Sur `main` (`2cc9ca3`), `apply_rules` applique R1 et R4 aux articles 37, 38 et 39 de la loi 88-07 ; avant, ces articles n'avaient aucune entree et aucune regle ne s'appliquait.
- Tests : `tests/test_get_version.py` mis a jour (79 entrees, 138 versions) ; `tests/test_get_version.py` + `tests/test_engine.py` : 19 passes (sur `2cc9ca3`).

**Preuve :** commits `4f5b6ab` (cas 3) et `0e36613` (versions 88-07), PR #63 fusionnee (merge `2cc9ca3`) ; `python -m pytest tests/test_get_version.py tests/test_engine.py -q`.

**Ou :** `eval/cas_pratiques_gold.json`, `data/processed/article_versions.json`, `tests/test_get_version.py`.

### 3.6 Calcul par le code, ecart AR/FR, 5 cas relances et regles avant / apres (C1, C3)

**Membre :** Rania Halima BENZERAFA. **PR :** #62 (commit `077a839`, merge `489e97f`) et #68 (commit `bbca2e4`, merge `a01af36`).

**Probleme / Objectif :** (1) les montants des cas pratiques etaient calcules par le LLM ; le professeur demande qu'un calcul soit fait par le code. (2) Le moteur ne savait rien de l'ecart AR/FR de l'article 18. (3) Les 5 cas de la semaine 4 avaient ete executes avec une limite de 512 tokens (2 reponses coupees, 1 vide). (4) Il fallait un tableau avant / apres des regles.

**Methode :**
- **R11 (heures supplementaires) :** `overtime_pay(heures, salaire_horaire)` dans `src/search/engine.py` calcule les heures au-dela de 40 h, la majoration minimale de 50 % et signale un depassement du plafond de 20 % (art. 31 de la loi 90-11). `parse_overtime_question` lit les heures et le salaire dans la question et renvoie `None` s'ils manquent (le code n'invente pas de chiffre). Le resultat est ajoute au contexte du LLM, qui le recopie.
- **R12 (ecart AR/FR) :** `data/processed/divergences_ar_fr.json` decrit l'ecart de l'article 18 (6 mois AR, 10 mois FR, pages des deux editions, `reference_edition = ar`). Quand l'article est dans les passages, le moteur ajoute une note : repondre selon l'edition arabe, citer les deux valeurs, confiance reduite.
- **5 cas pratiques :** `eval/eval_cas_pratiques.py` relance avec la nouvelle limite du pipeline (3000 tokens) ; deux executions completes (run 1, run 2), chacune jugee a la main avec la cause d'erreur (recherche, regle ou generation).
- **Avant / apres :** `eval/rules_triggers.py` (regles declenchees) et `eval/rules_answers.py` (reponse sans regles contre reponse avec regles, jugee amelioree / identique / degradee) sur les 26 questions de test ; « avant » mesure avant R11 et R12, « apres » mesure ensuite avec le meme script.

**Resultat :**
- Calcul R11 : 45 h a 600 DA → 5 h supplementaires, base 3 000 DA, majoration 1 500 DA, **4 500 DA** ; 38 h → 0 ; 50 h → 10 h, plafond depasse.
- Cas pratiques : 5/5 juges corrects dans chaque execution, cas 3 du run 2 discutable (voir 5) (semaine 4 : 1 correct, 2 partiels, 2 faux) ; 10/10 reponses completes ; R11 s'applique au cas 1 et R12 au cas 3 dans les deux executions (detail en 4.3).
- Regles : 12/26 questions declenchent au moins une regle, avant et apres ; parmi elles, 6/12 reponses ameliorees, avant et apres. R11 et R12 ne se declenchent sur aucune des 26 questions de test : elles ne portent ni sur un calcul d'heures ni sur l'article 18.
- Tests (sur `a01af36`) : `tests/test_engine.py` + `tests/test_get_version.py` : 25 passes (dont 3 tests du calcul, 1 test de R11 dans le contexte, 1 test de R12).

**Preuve :** `python -m pytest tests/test_engine.py tests/test_get_version.py -q` → `25 passed` (sur `a01af36` ; 27 sur `main` apres la PR #71) ; `eval/cas_pratiques_table.md` ; `eval/rules_before_after.md`.

**Ou :** `src/search/engine.py`, `src/search/rules.json`, `data/processed/divergences_ar_fr.json`, `tests/test_engine.py`, `eval/rules_triggers.py`, `eval/rules_answers.py`, `eval/rules_triggers_before.json`, `eval/rules_triggers_after.json`, `eval/rules_answers_before.json`, `eval/rules_answers_after.json`, `eval/cas_pratiques_eval_s5_run1.json`, `eval/cas_pratiques_eval_s5_run2.json`, `eval/cas_pratiques_eval.json`.

### 3.7 Verification des jugements par une 2e personne

**Membre :** Nouha HAROUDI (verification) ; justification de Q16 corrigee par Rania Halima BENZERAFA (commit `bbca2e4`).

**Probleme / Objectif :** les verdicts « amelioree / identique / degradee » de `eval/rules_answers_before.json` sont des jugements manuels (Rania Halima BENZERAFA). Une 2e personne en verifie un echantillon pour controler leur fiabilite.

**Methode :** 3 questions ou au moins une regle s'est declenchee, une par verdict. Pour chacune, les deux reponses (sans et avec regles) sont relues et comparees aux passages fournis au modele (`retrieved_chunk_ids`), aux textes (`data/processed/chunks.json`) et a l'historique des versions (`data/processed/article_versions.json`).

| Q | Question | Regles | Verdict | Verification | Accord |
|---|----------|--------|---------|--------------|--------|
| Q1 | Duree legale normale du travail | R3, R4, R1 | amelioree | Sans regles : 44 h et 40 h donnees comme toutes deux applicables. Avec regles : 40 h reparties sur 5 jours ouvrables (ordonnance 97-03 art. 2), conforme au texte. Petite erreur restante : la reponse attribue l'abrogation de l'art. 22 de la loi 90-11 a l'art. 2 de 97-03, alors qu'elle figure a l'art. 8 (« abrogees notamment les articles 22 a 26 »). | Oui |
| Q15 | Convention collective et son role | R1, R4 | degradee | La reponse sans regles cite l'art. 121 de la loi 90-11 (convention d'entreprise ou de rang superieur, passage 4) ; la reponse avec regles l'omet. | Oui |
| Q16 | Amendes de la loi de finances 2018 (hygiene, securite) | R9, R4 | identique | Les deux reponses disent que les passages ne contiennent pas les montants, alors que le passage 1 (loi 17-11 art. 98) les donne (10.000 a 20.000 DA ; 40.000 a 50.000 DA en cas de recidive). Les deux reponses sont fausses de la meme facon. Justification corrigee dans le fichier ; verdict inchange. | Oui |

**Resultat :** 3/3 verdicts confirmes ; 1 justification corrigee (Q16). Q16 montre un echec de generation et non de recherche : le bon passage est classe 1er, mais le modele ne relie pas « loi de finances pour 2018 » a la loi 17-11 (voir 5).

**Preuve :** `eval/judgment_check.csv` (les 3 verifications, commit `406ffed`, PR #73, ouverte) ; `eval/rules_answers_before.json` (`question_id` 0, 14 et 15, la numerotation de ce fichier commencant a 0) ; `data/processed/chunks.json` (`fr_ordonnance-97-03_2`, `fr_ordonnance-97-03_8`, `fr_loi-90-11_121`, `fr_loi-17-11_98`).

**Ou :** `eval/rules_answers_before.json`, `eval/judgment_check.csv`.

### 3.8 Versions et conflits dans la sortie du moteur de regles (W5)

**Membre :** Rania Halima BENZERAFA. **PR :** #70 (commit `ab12e48`, merge `0b585c5`).

**Probleme / Objectif :** la semaine 5 demande de gerer les versions et les conflits et de montrer la trace de la reponse. Le moteur ecrivait ses resultats seulement en texte (notes pour le LLM) : ni la trace ni le verificateur de citations ne pouvaient savoir quelle version d'un article a ete utilisee, ni si l'article est abroge ou a un ecart AR/FR.

**Methode :** ajout dans `src/search/engine.py`, sans modifier les regles R1-R12 ni les champs existants :
- `versions_conflicts` : une ligne par article vu par le moteur : version utilisee, date, texte qui l'a introduite, statut (`modified`, `completed`, `repealed`, `no_history`), regle qui l'a traite, conflit (`repealed` ou `divergence_ar_fr`, avec les deux valeurs et `reference_edition = ar`).
- `rule_refs` : la liste (loi, article) de chaque article cite par les regles, pour le verificateur de citations.
- `eval/versions_conflicts_count.py` : mesure sur les 26 questions de test (top 5 E5, sans LLM).

**Resultat :**
- 26 questions : 129 lignes d'articles, dont 24 avec une version nommee ; 12/26 questions ont au moins une version nommee.
- Conflits : 3/26 questions, 4 lignes, toutes `repealed` (loi 90-11 art. 22 dans Q1, Q19, Q24 ; art. 24 dans Q1 ; abroges par l'ordonnance 97-03). 0 ecart AR/FR : aucune des 26 questions ne retrouve l'article 18.
- Apres l'ajout des ecarts des articles 99, 101 et 157 (3.14, PR #73), le meme script donne 4/26 questions avec un conflit : Q17 retrouve l'article 157 et le moteur signale l'ecart « 16 / 8 novembre 1971 ».
- Sur la question « duree maximale de la periode d'essai », l'article 18 sort avec `conflict = divergence_ar_fr`, `values = {ar : six (06) mois, fr : dix (10) mois}`, `reference_edition = ar`, regle R12.
- Integration : les champs sont lus tels quels par la trace de la reponse (`run_traced`, branche `feat/week5-trace-pipeline`, pas encore dans `main`) ; verifie sur une fusion de test des deux branches : l'etape « regles » de la trace passe de `partial` a `ok`.
- Tests : `tests/test_engine.py` + `tests/test_versions_conflicts.py` : 16 passes.

**Preuve :** `python -m pytest tests/test_engine.py tests/test_versions_conflicts.py -q` → `16 passed` ; `python eval/versions_conflicts_count.py` → `eval/versions_conflicts_count.json` (`summary` : 26, 12, 4 ; `repealed` 4, `divergence_ar_fr` 1 ; 3/26 avant l'ajout de l'article 157, commit `b4603f8`).

**Ou :** `src/search/engine.py`, `tests/test_versions_conflicts.py`, `eval/versions_conflicts_count.py`, `eval/versions_conflicts_count.json`.

### 3.9 Source officielle de chaque passage et verificateur de citations (W1, W2)

**Membre :** Hadil BOUKHALFA. **PR :** #72 (commits `96b824b` et `87f9a0f`, merge `c0e6c4f`).

**Probleme / Objectif :** la semaine 5 demande de citer les sources dans chaque reponse. Les passages donnes au modele n'avaient qu'une etiquette « loi X, art. Y », sans date ni numero du Journal officiel, et aucun outil ne verifiait que les articles cites par le modele sont bien dans les textes qu'on lui a donnes.

**Methode :**
- **W1, `src/search/sources.py` :** pour chaque chunk, la reference officielle (loi, article, date, numero et annee du JO) est lue dans `data/corpus_index.csv` et ecrite dans le format convenu : `[loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990]` en francais, `[القانون 90-11 المؤرخ في 21/04/1990، المادة 18، ج.ر عدد 17/1990]` en arabe.
- **W2, `src/search/citation_check.py` :** nettoie les tirets et espaces speciaux ecrits par le modele (U+2011, U+202F), trouve les citations (le nouveau format et les 4 styles libres des reponses de la semaine 4), puis classe chacune : `valid` (article donne au modele), `outside` (article hors des sources donnees) ou `unresolved` (loi ou article non identifie), avec son origine (`passage`, `graph` ou `rule`).
- **Mesure sans appel API :** `eval/citation_baseline.py` sur les 52 reponses enregistrees de la semaine 4 (26 RAG + 26 GraphRAG) ; verification manuelle de 10 reponses (`eval/citation_manual_check.csv`).

**Resultat :**
- 733/733 chunks ont une reference complete.
- 52 reponses : 39 avec au moins une citation ; 144 citations valides, 16 hors des sources, 134 non resolues ; citations valides par origine : passage 131, graphe 13, regle 0 (detail en 4.5).
- Verification manuelle de 10 reponses : 142 citations comptees a la main, 82 trouvees par l'outil, 66 correctes : **precision 66/82 = 80.5 %, rappel 66/142 = 46.5 %**. Causes notees : suffixes coupes (73-1 → 73, 56 bis → 56), listes « articles 22 a 26 », « 73-1 » lu comme l'article 1, un article rattache a la mauvaise loi. Ces erreurs viennent des styles libres de la semaine 4.
- Le nouveau format est lu correctement pour 18, 73-1, 87 bis, 143 مكرر (lu 143 bis) et, apres la correction de relecture (commit `87f9a0f`), 56 bis 2 et 56 مكرر 2 (lus 56 bis 2 avec leur loi ; avant : article 56 sans loi). La reference des 52 reponses donne les memes chiffres avant et apres cette correction.
- Corrections apres l'execution des 30 questions (commit `c4579cd`, Hadil BOUKHALFA et Nouha HAROUDI) : « (article 8) [loi 90-11 … » n'est plus lu comme l'article 8 de la loi 90-11 (une parenthese fermante ou un crochet termine le groupe de l'article ; « article 41 (loi 90-11) » reste lu) ; une mention seule garde son numero complet (« article 73-1 », « 56 bis 2 ») ; une mention suivie de sa propre citation entre crochets (« (article 1) [loi 90-03 …, art. 1, …] ») n'est comptee qu'une fois ; le suffixe « quater » est lu (« 52 quater » etait lu « 52 », commit `a209409`). La reference des 52 reponses donne le meme resume apres ces corrections.
- Integration : verifie sur une fusion de test avec la branche `feat/week5-trace-pipeline` : l'etape « citations » de la trace passe de `unavailable` a `ok` et chaque passage porte sa reference complete.
- Tests : `tests/test_sources.py` + `tests/test_citation_check.py` : 15 passes (9 avant `c4579cd`).

**Preuve :** `python -m pytest tests/test_sources.py tests/test_citation_check.py -q` → `15 passed` ; `python eval/citation_baseline.py` → `eval/citation_baseline_w4.json` (resume identique ; detail par citation regenere avec le verificateur corrige, commit `39daace`) ; `eval/citation_manual_check.csv`.

**Ou :** `src/search/sources.py`, `src/search/citation_check.py`, `tests/test_sources.py`, `tests/test_citation_check.py`, `eval/citation_baseline.py`, `eval/citation_baseline_w4.json`, `eval/citation_manual_check.csv`.

### 3.10 Graphe, ecart AR/FR et Regles + GraphRAG sur les 30 questions (C8, W3)

**Membre :** Malak ALIOUAT. **PR :** #71 (commits `876a69c`, `f4937d2`, `53696d8` ; corrections de relecture `87ff64f`, `9345ab4` par Nouha HAROUDI ; merge `6fbee47`).

**Probleme / Objectif :** (1) le professeur demande la colonne Regles + GraphRAG sur les 30 questions (C8) et un indicateur « divergence arabe/francais » sur l'article 18 dans le graphe ; (2) la semaine 5 demande de montrer, dans la trace, les relations du graphe utilisees pour repondre (W3) ; (3) le graphe et GraphRAG etaient encore mesures sur les anciennes donnees (3908 chunks, recherche hybride).

**Methode :**
- Graphe reconstruit sur les 61 relations actuelles ; l'article `L-90-11:18` porte les valeurs de l'ecart lues dans `data/processed/divergences_ar_fr.json`, et le contexte GraphRAG ajoute un bloc « Ecart constate » quand cet article est utilise.
- `get_version(article, date, law)` filtre par loi : les articles de lois differentes ne sont plus melanges.
- Regles + GraphRAG : le contexte du graphe et la sortie du moteur de regles sont donnes ensemble au modele. Les 30 questions sont executees avec les trois systemes (recherche E5, 733 chunks, `openai/gpt-oss-120b`).
- Chaque reponse est jugee a la main (correcte, partielle, fausse, abstention) avec les points cles de `eval/test_questions.json` (commit `ef5944b`, PR #73, ouverte ; voir 3.13) : une reponse a laquelle il manque un point cle est partielle.
- Trace du graphe : `build_graph_context_with_trace()` rend le texte du contexte et les relations utilisees, chacune avec sa phrase source et son saut ; `build_graph_context()` garde exactement le meme texte.
- Relecture independante de la PR avant fusion : 2 commits de correction (notes, tableau, trace). Voir « Relecture » ci-dessous.

**Resultat :**
- 78 reponses dans le perimetre (26 × 3), 78/78 completes (`finish_reason = stop`) ; recherche E5 et modele identiques pour les 30 questions.
- Correctes : RAG 16/26, GraphRAG 20/26, Regles + GraphRAG 20/26 ; abstentions malgre un passage disponible : 2 / 1 / 0 ; 0 reponse fausse ; refus hors perimetre non mesure (refus ecrit a partir de l'etiquette du jeu de test, voir 4.6).
- Par rapport au RAG : GraphRAG meilleur sur 4 questions, Regles + GraphRAG sur 5 ; 0 question moins bonne.
- Graphe : 559 noeuds, 689 aretes ; seul `L-90-11:18` porte l'indicateur d'ecart AR/FR (`divergence_ar_fr`, valeurs AR et FR, references). Avec les 3 ecarts ajoutes en 3.14, le meme script marque 4 articles (18, 99, 101, 157), sans changer le nombre de noeuds ni d'aretes.
- Trace : 16/26 questions utilisent au moins une relation ; 34 relations, 34/34 avec leur phrase source (31 au saut 1, 3 au saut 2) ; 15/26 questions utilisent des versions d'articles.

**Relecture (avant fusion) :** une relecture independante et une verification avec les points cles ont corrige :
- les notes : Q1 GraphRAG correcte ; Q3 et Q6 partielles pour les trois systemes (loi 88-07 art. 4 et loi 90-04 art. 4 absents) ; Q9 partielle pour GraphRAG et Regles + GraphRAG (periode de reference de l'art. 40 absente) ; Q16 Regles + GraphRAG partielle (recidive ecrite « 40 000 DA a 50 DA ») ; Q24 GraphRAG partielle (5 jours ouvrables absents) ; Q25 Regles + GraphRAG partielle (numerotation arabe decalee). Avant relecture, le tableau donnait 18 / 23 / 25 correctes ;
- le tableau : ligne des abstentions ajoutee (chaque colonne fait 26) et en-tete corrige ;
- la trace : elle enregistre les articles montres au modele (10 relations sur 34 changent d'etiquette, par exemple « 22, 24 » au lieu de « 22 a 26 ») ;
- `graph_relations_used` ajoute au fichier de resultats sans appel API, apres verification que chaque contexte recalcule est identique a celui enregistre.

**Preuve :** `python -m pytest -q --ignore=tests/test_splitting_quick.py` sur la branche : 99 passes ; sur `main` apres fusion (`6fbee47`) : 104 passes, 0 echec ; `main` apres la PR #72 (`c0e6c4f`) + PR #73 : 242 passes, 3 ignores ; `python src/structure/build_graph.py` → 559 noeuds, 689 aretes ; `python eval/graph_trace_count.py` reproduit `eval/graph_trace_count.json`.

**Ou :** `src/search/graph_rag_compare.py`, `src/search/get_version.py`, `src/structure/build_graph.py`, `tests/test_graph_rag_compare.py`, `tests/test_graph_trace.py`, `tests/test_get_version.py`, `eval/graph_trace_count.py`, `eval/graph_trace_count.json`, `eval/add_graph_relations_used.py`, `eval/graphrag_results_s5.json`, `eval/graphrag_evaluation_s5.json`, `data/search/comparison_table_s5.md`.

### 3.11 Trace de chaque reponse et outils branches dans le pipeline

**Membre :** Nouha HAROUDI. **Branche :** `feat/week5-trace-pipeline` (commits `ce504f6`, `62e0d05` ; PR #73, ouverte).

**Probleme / Objectif :** la semaine 5 demande d'afficher la trace de chaque reponse (documents, relations et etapes utilises) et de brancher au moins un outil reel. Le pipeline ne rendait que la reponse : on ne pouvait pas savoir quels passages, quelles relations, quelles regles et quel calcul l'avaient produite.

**Methode :**
- `src/search/answer_trace.py` : un objet trace par reponse, avec les documents, les relations du graphe, les regles, les appels d'outils, le modele et le verificateur de citations ; chaque etape est enregistree avec son statut et son temps ; sauvegarde en JSON et affichage lisible.
- `run_traced()` dans `src/search/pipeline.py` enchaine les etapes : recherche, citations, filtre hors perimetre (3.15), graphe, regles, prompt, LLM, format, verificateur, action (l'etape format n'existe que si le LLM repond : 9 etapes avec `--no-llm` ; l'etape date n'existe que pour une question datee, 3.16 ; une question refusee par le filtre s'arrete apres 3 etapes). Il utilise les pieces des autres membres : `sources.py` (Hadil BOUKHALFA), `build_graph_context_with_trace()` (Malak ALIOUAT), `versions_conflicts` et `rule_refs` (Rania Halima BENZERAFA). Si une piece n'est pas encore fusionnee, l'etape est marquee `unavailable` ou `partial` au lieu d'arreter la reponse. `run()`, utilise par les scripts des autres membres, n'est pas modifie.
- Outils : le calcul des heures supplementaires (R11) est enregistre comme un appel d'outil, avec les arguments lus dans la question par le moteur (`parse_overtime_question`) et le resultat ; le verificateur de citations est appele comme un outil. Un outil qui echoue est enregistre comme une erreur, sans arreter la reponse. Si des citations sortent des sources donnees au modele, un avertissement est affiche avec la reponse.
- Commande : `python src/search/pipeline.py --trace trace.json "question"` (`--no-llm` pour ne pas appeler le LLM).

**Resultat** (mesure sans appel API, sur la branche apres fusion de `main`) :
- Question « Quelle est la durée maximale de la période d'essai ? » : recherche `ok`, citations `ok` (premier passage : « [loi 90-11 du 21/04/1990, art. 18, JO n° 17/1990] »), graphe `ok` (1 relation), regles `ok` (R12, R1, R3, R4) ; conflits enregistres : article 18 `divergence_ar_fr`, article 22 `repealed`.
- Question « Un salarié a travaillé 45 heures dans la semaine, payé 600 DA de l'heure. Combien lui doit-on au minimum pour les heures supplémentaires ? » : outil `overtime_pay` appele avec `hours_worked = 45`, `hourly_wage = 600` → 4 500 DA ; 5 relations du graphe ; regles R1, R4, R10, R6, R11.
- Avant la fusion de la PR #72, l'etape citations etait `unavailable` et les passages etaient etiquetes « [Passage n] loi X, art. Y ».
- Tests : `tests/test_answer_trace.py` 5 passes ; `tests/test_pipeline_traced.py` 16 passes et 3 ignores (les tests du cas « piece absente », sans objet quand la piece est fusionnee).

**Preuve :** `python src/search/pipeline.py --no-llm --trace trace.json "<question>"` avec chacune des deux questions ci-dessus (les regles appliquees dependent de la formulation) ; `python -m pytest tests/test_answer_trace.py tests/test_pipeline_traced.py -q`.

**Ou :** `src/search/answer_trace.py`, `src/search/pipeline.py`, `tests/test_answer_trace.py`, `tests/test_pipeline_traced.py`.

### 3.12 Format impose (a)-(d) et cache des reponses du LLM

**Membre :** Nouha HAROUDI. **Branche :** `feat/week5-trace-pipeline` (commits `f01375a`, `1709e1c`).

**Probleme / Objectif :** le cahier des charges impose un format de reponse : (a) reponse courte, (b) explication en langage simple, (c) articles cites avec leur version, (d) niveau de confiance et limites. Il impose aussi de garder les reponses du modele en cache, de compter les appels et de pouvoir rejouer le jeu de test depuis ce cache. Aucun des deux n'existait.

**Methode :**
- `src/search/answer_format.py` : consigne du prompt en francais et en arabe pour les 4 parties ; bloc « Versions des articles » construit a partir de `versions_conflicts` (version, date et texte source ; article abroge marque ABROGE ; ecart AR/FR avec les deux valeurs et l'edition de reference). Regles de la consigne : en cas d'ecart AR/FR la confiance ne peut pas etre elevee ; un article abroge n'est jamais presente comme en vigueur ; le refus hors perimetre ne change pas. Un lecteur retrouve les 4 parties dans la reponse (Markdown, lettres arabes, listes a l'interieur d'une partie). La version du prompt (`w6-abcd-1`) est enregistree dans chaque execution.
- `src/search/llm_cache.py` : la cle est l'empreinte SHA-256 du modele, des messages, de la temperature et du nombre maximal de tokens, donc tout changement de passages, de regles ou de prompt donne une nouvelle cle. Modes `use` (cache puis API), `refresh` (toujours l'API) et `only` (jamais l'API : rejouer). Un appel qui echoue n'est pas mis en cache. Le fichier `data/llm_cache/responses.jsonl` est versionne : il contient des textes publics et des reponses, jamais la cle API.

**Resultat :**
- Prompt reel de la question sur la periode d'essai : le bloc « Versions des articles » contient l'ecart AR/FR de l'article 18 (« six (06) mois » / « dix (10) mois », edition de reference arabe) et l'article 22 marque ABROGE.
- Tests : `tests/test_answer_format.py` 24 passes ; `tests/test_llm_cache.py` 8 passes (dont : un appel echoue n'ecrit rien ; le mode `only` n'appelle jamais l'API ; le fichier ne contient jamais la cle).
- Apres l'execution reelle des 30 questions (3.13), le cache contient 29 reponses. La relance du jeu de test en mode `only` fait 0 appel API : 27 reponses sont lues dans le cache (Q27 et Q30 sont refusees par le filtre avant le LLM, Q17 n'a pas de reponse) et les resultats sont identiques a `eval/week5_traces.json`.

**Preuve :** `python -m pytest tests/test_answer_format.py tests/test_llm_cache.py -q`.

**Ou :** `src/search/answer_format.py`, `src/search/llm_cache.py`, `src/search/pipeline.py`, `data/llm_cache/responses.jsonl`, `tests/test_answer_format.py`, `tests/test_llm_cache.py`.

### 3.13 Jeu de test de 30 questions : reponses attendues et commande unique

**Membre :** Nouha HAROUDI (reponses attendues relues par l'equipe ; relecture orale, non consignee dans le depot). **Branche :** `feat/week5-trace-pipeline` (commits `1f0d7ed`, `8516e46`, `ef5944b`, `024c67a`, `d43ac39`).

**Probleme / Objectif :** le cahier des charges demande un jeu d'au moins 30 questions avec la reponse attendue et l'article de reference, relancable en une commande apres chaque modification. `eval/test_questions.json` donnait l'article attendu mais pas la reponse attendue, et les mesures etaient dans plusieurs scripts separes.

**Methode :**
- Pour les 26 questions dans le perimetre : une reponse attendue et des points cles, rediges a partir du texte des articles attendus dans le corpus (avec leur version), puis relus par l'equipe (relecture orale) ; une reponse a laquelle il manque un point cle est partielle. Pour les 4 questions hors perimetre : le refus exact `__HORS_CONTEXTE__`.
- `eval/run_week5_traced.py` execute les 30 questions avec `run_traced` et mesure, avec leur denominateur : format (a)-(d), citations (valides, hors des sources, non resolues), article attendu retrouve et cite, refus, traces completes, appels d'outils, reponses coupees, appels API et reponses servies par le cache. Il ecrit une feuille de notation (CSV) pour l'equipe ; `eval/count_judgments.py` compte ensuite les notes.
- L'article attendu est compte dans la langue de la question (Q21, en arabe : 2 articles attendus existent en arabe, pas 4 ; pour l'article cite, les 4 sont comptes).

**Resultat :**
- 30/30 questions avec une reponse attendue et des points cles.
- Sans appel API : article attendu parmi les 5 passages pour 25/26 questions, tous les articles attendus pour 16/26 ; le 25/26 est le meme resultat que E5 dans `search_compare.py` (3.3) ; 0 erreur sur 30. Seule question manquee : Q17 (en arabe, « la loi de base des relations de travail et sa date ») : les 5 passages sont l'article 157 et 4 preambules, pas l'article 1.
- Execution avec le LLM (`openai/gpt-oss-120b`) : 30 appels, puis 1 nouvel essai pour Q17. Q17 echoue : la requete (9 320 tokens, dont 3 000 reserves a la reponse) depasse la limite du quota gratuit (8 000 tokens par minute ; chiffres de l'erreur Groq, notes dans le message du commit `d43ac39`, l'erreur elle-meme n'est pas enregistree dans le depot) ; ses 5 passages sont surtout de longs preambules arabes. Les resultats ci-dessous sont une relance depuis le cache avec le filtre de 3.15 (0 appel API) : 29/30 reponses, dont 27 du LLM et 2 refus avant le LLM. Detail en 4.7.
  - 29/30 reponses ; 0 reponse coupee (`finish_reason = stop`) ; format (a)-(d) complet : 25/26 ; reference au format fixe : 23/26 (Q20 et Q25 citent autrement).
  - Article attendu retrouve parmi les 5 passages : 25/26 (mesure avec `--no-llm` ; dans le fichier du run avec le LLM, la ligne affiche « non mesure » car Q17 a echoue) ; article attendu cite dans la reponse : 24/25 questions mesurees (Q20 n'en cite aucun).
  - Citations des 25 reponses : 232, dont 172 valides (150 venant des passages, 2 d'articles modifies ou inseres par un passage donne, 20 du graphe), 4 hors des sources donnees (Q20 cite deux fois la loi 90-11 art. 56 bis 5 et 56 bis 6 sans le passage qui les insere), 56 mentions d'article sans loi (« l'article 73 ») ; verificateur appele 27 fois, 0 echec. Chiffres apres les corrections du verificateur (3.9, commits `c4579cd` et `a209409`) et l'ajout des articles modifies par un passage (commit `57b269b`) ; avant : 239 citations, 173 valides, 9 hors des sources, 57 non resolues (7 citations comptees deux fois). Une loi deduite du contexte pour les mentions sans loi a ete essayee puis abandonnee : sur les 20 mentions qu'elle classait hors des sources, presque toutes avaient la mauvaise loi (loi modificative au lieu de la loi modifiee, loi citee apres l'article en arabe).
  - Confiance : elevee 21, moyenne 4, faible 0, absente 1 (Q17).
  - Traces completes : 29/30 (regle : chaque etape a ete executee ; une etape graphe sans relation ou un arret au filtre est un resultat). Avec l'ancienne regle (aucune partie vide) : 17/30. Seule trace incomplete : Q17.
- Justesse des reponses : non mesuree. La feuille de notation `eval/week5_traces_judging.csv` (30 lignes : reponse du systeme, reponse attendue, points cles, colonnes de note vides) et `eval/count_judgments.py` sont prets, mais la notation n'a pas ete faite faute de temps.
- Tests : `tests/test_run_week5_traced.py` 28 passes ; `tests/test_expected_refs.py` 36 passes ; `tests/test_count_judgments.py` 10 passes.

**Preuve :** `python eval/run_week5_traced.py --no-llm --out run.json` (resume `expected_article_retrieved` : 25, tous 16, sur 26) ; `eval/test_questions.json`.

**Ou :** `eval/test_questions.json`, `eval/run_week5_traced.py`, `eval/expected_refs.py`, `eval/count_judgments.py`, `tests/test_run_week5_traced.py`, `tests/test_expected_refs.py`, `tests/test_count_judgments.py`.

### 3.14 Ecarts entre les editions arabe et francaise de la loi 90-11

**Membre :** Nouha HAROUDI. **Branche :** `feat/week5-trace-pipeline` (commit `b4603f8`, PR #73, ouverte).

**Probleme / Objectif :** le systeme ne connaissait qu'un ecart entre les deux editions de la loi 90-11 (article 18, periode d'essai). Les notes publiques d'une autre equipe du module (depot `selssabilchikh-oss/Jurideazor`, fichier `docs/ecarts_ar_fr.md`) signalaient 4 autres articles (99, 101, 150, 157) ; chaque valeur ci-dessous a ete relue par nous sur les PDF. Un ecart non connu fait repondre le systeme avec la valeur d'une seule edition, sans le dire, ce que la reponse du professeur exclut (« il ne choisit jamais en silence »).

**Methode :**
- Pour chaque article : lecture de notre texte arabe et francais (`data/processed/chunks.json`), puis lecture des pages des deux PDF du JO n° 17 du 25/04/1990 (`A1990017.pdf`, `F1990017.pdf`), car notre texte vient de l'OCR.
- Verification de l'historique des versions : un ecart n'est retenu que dans le texte en vigueur.
- Les ecarts retenus sont ajoutes a `data/processed/divergences_ar_fr.json`, avec les deux valeurs, les deux pages et l'edition arabe comme reference. Le moteur de regles (R12) et le graphe lisent ce fichier : aucun code n'a change.

**Resultat :**

| Article | Edition arabe (page) | Edition francaise (page) | Decision |
|---|---|---|---|
| 18 (periode d'essai) | « ستة (06) اشهر » (564) | « dix (10) mois » (490) | deja dans le fichier |
| 99 (delegues du personnel) | « من 161 الى 400 عامل » (571) | « de 151 a 400 travailleurs » (496) | ajoute ; en arabe, l'effectif de 151 a 160 n'est dans aucune tranche |
| 101 (duree du mandat) | « ثلاث (30) سنوات » (571) | « trois (3) ans » (496) | ajoute ; notre OCR arabe avait omis « (30) » |
| 150 (retard de paiement, recidive) | « من ثلاثة (3) أشهر » (575) | « d'un (1) mois a trois (3) mois » (500) | non ajoute : la loi 17-11 (27/12/2017) a reecrit l'article de la meme facon dans les deux editions (« 3 a 6 mois ») ; l'ecart ne concerne que la version de 1990 |
| 157 (ordonnance 71-74 abrogee) | « 16 نوفمبر سنة 1971 » (576) | « 8 novembre 1971 » (501) | ajoute |

- 4 ecarts dans le fichier ; le graphe marque 4 articles (18, 99, 101, 157).
- Sur les 26 questions de test, Q17 signale maintenant l'ecart de l'article 157 (4/26 questions avec un conflit au lieu de 3/26, voir 3.8).
- Tests : `tests/test_divergences_ar_fr.py` 6 passes (le moteur signale les articles 99, 101 et 157 avec les deux valeurs ; l'article 150 n'est pas signale ; le contexte GraphRAG de l'article 99 contient les deux valeurs) ; suite complete sur la branche (commit `b4603f8`) : 234 passes, 2 ignores, 0 echec.

**Preuve :** pages 4, 11, 15 et 16 de `A1990017.pdf` et pages 4, 10, 14 et 15 de `F1990017.pdf` ; `python -m pytest tests/test_divergences_ar_fr.py -q` ; `python eval/versions_conflicts_count.py`.

**Ou :** `data/processed/divergences_ar_fr.json`, `tests/test_divergences_ar_fr.py`, `eval/versions_conflicts_count.json`.

### 3.15 Refus des questions hors perimetre avant le LLM

**Membre :** Nouha HAROUDI. **Branche :** `feat/week5-trace-pipeline` (commits `8cddfdb` et `6d53c4d`, PR #73, ouverte).

**Probleme / Objectif :** la recherche rend toujours 5 passages, meme pour une question sans rapport avec le droit du travail, et le systeme envoyait tout au LLM en esperant un refus. Lors de l'execution reelle, aucune des 4 questions hors perimetre n'a ete refusee avec le mot de refus : 3 ont repondu « les sources ne contiennent pas l'information » dans le format (a)-(d), 1 a ecrit « HORS_CONTEXTE » sans les tirets bas. Le cours demande de refuser une question hors corpus au lieu d'inventer une regle ; refuser avant le LLM garantit le refus et evite un appel.

**Methode :**
- Filtre dans `run_traced`, juste apres la recherche : la question est refusee sans appel au LLM si le meilleur score E5 des 5 passages est sous un seuil. La trace enregistre le score, le seuil et la raison du refus.
- Seuils choisis sur 34 questions de calibration (16 dans le perimetre, 18 hors perimetre, en francais et en arabe), absentes du jeu de test et du held-out (`eval/scope_calibration_questions.json`). Regle fixee avant la mesure : ne refuser aucune question de droit du travail, et refuser le plus de questions hors perimetre possible (seuil au milieu entre le score le plus bas d'une question du perimetre et le score hors perimetre le plus haut en dessous). `eval/calibrate_scope.py` ecrit le seuil et tous les scores dans `src/search/scope_threshold.json`.
- Second avis BM25 teste puis retire : un seuil BM25 par langue (meme regle : 12.1322 en francais, 8.7199 en arabe) refusait 15/18 questions hors perimetre de calibration au lieu de 11/18, sans erreur sur la calibration. Mais il refusait de vraies questions de droit du travail ecrites sans accents ou tres courtes : « Quelle est la duree legale du travail ? » (BM25 8.84 < 12.13), « Combien de jours de conge annuel ? » (9.71), alors que E5 les laisse passer (0.8507 et 0.8408). BM25 compte les mots exacts, accents compris. Le filtre utilise donc E5 seul (commit `6d53c4d`) ; les scores BM25 restent dans `scope_threshold.json` comme « teste, non utilise ».
- Les 34 questions ont ete redigees avec l'assistant IA ; les 16 questions du perimetre ont ete verifiees une a une par Nouha HAROUDI (article du corpus qui y repond, retrouve par la recherche ; verification non consignee dans le depot). Elles ont ete ecrites apres avoir vu les scores E5 du jeu de test.
- Le mot de refus est reconnu meme quand le Markdown a retire ses tirets bas (« HORS_CONTEXTE »).

**Resultat :**
- Seuil : E5 0.8194.
- Calibration : 11/18 questions hors perimetre refusees, 0/16 question du perimetre refusee.
- Jeu de test (mesure une fois, apres le choix du seuil) : 2/4 questions hors perimetre refusees avant le LLM (Q27, E5 0.7935, et Q30, 0.8063), 0/26 question du perimetre refusee a tort. Q28 (age du mariage, E5 0.8322) et Q29 (nationalite, 0.8484) passent le seuil : Q29 est refusee par le LLM avec le mot de refus ; Q28 repond dans le format (a)-(d) que les sources ne contiennent pas l'information (non comptee comme refus). Mot de refus : 3/4. Le second avis BM25 ne changeait pas ce resultat.
- Trois vraies questions ecrites sans accents ou courtes passent le filtre E5 (test de non-regression).
- Tests : `tests/test_scope_gate.py` 16 passes (refus sans appel au LLM, passage au-dessus du seuil, vraies questions sans accents acceptees, seuil conforme a sa regle, BM25 enregistre mais non utilise) ; suite complete : 262 passes, 3 ignores, 0 echec (`python -m pytest -q --ignore=tests/test_splitting_quick.py`).

**Preuve :** `python eval/calibrate_scope.py` ; `python eval/run_week5_traced.py --cache only --out run.json` (lignes « Refus avant le LLM » de `eval/week5_traces.md`) ; `python -m pytest tests/test_scope_gate.py -q`.

**Ou :** `src/search/pipeline.py`, `src/search/answer_format.py`, `src/search/scope_threshold.json`, `eval/calibrate_scope.py`, `eval/scope_calibration_questions.json`, `eval/run_week5_traced.py`, `tests/test_scope_gate.py`.

### 3.16 Questions datees : version de chaque article a la date des faits

**Membre :** Nouha HAROUDI. **Branche :** `feat/week5-trace-pipeline` (commit `57b269b`, PR #73, ouverte).

**Probleme / Objectif :** le cahier des charges demande de repondre selon la version en vigueur a la date de la question (« que disait la loi en 1993 ? »). `get_version(article, date, law)` existait (Malak ALIOUAT, 5/5 sur ses cas dates), mais la chaine de reponse ne l'utilisait pas : une question datee etait repondue avec le texte actuel.

**Methode :**
- `src/search/question_date.py` lit la date des faits dans la question : « le 12/03/1995 », « en 1995 », « سنة 1995 ». Une annee qui fait partie du nom d'un texte (« loi de finances pour 2018 », « القانون 90-11 المؤرخ في … سنة 1990 ») est ignoree. Une annee seule vaut le 31/12 de cette annee.
- Dans `run_traced`, si une date est trouvee : pour chaque article vu par le moteur de regles et chaque article nomme dans la question (loi 90-11 quand la question ne nomme pas de loi et que l'article a un historique), la version a cette date (`get_version`) est ajoutee au prompt avec la consigne de repondre selon cette version, et a la trace (etape « date »). Si l'article a change pendant l'annee demandee, la reponse doit le dire et demander la date exacte. Sans date, rien ne change (meme prompt, meme cle de cache).

**Resultat :**
- 5 cas dates de `eval/temporal_cases.json` : date trouvee 5/5 ; bonne version de l'article demande, a la date du cas, 5/5 (T3 : l'article 73-4 n'existait pas en 1990, signale comme tel).
- Aucune des 30 questions de test n'a de date : leurs resultats sont identiques (relance depuis le cache, 0 appel API).
- Tests : `tests/test_question_date.py` 13 passes ; suite complete : 287 passes, 3 ignores, 0 echec (`python -m pytest -q --ignore=tests/test_splitting_quick.py`, commit `a742fed`).

**Preuve :** `python -m pytest tests/test_question_date.py -q` ; `python src/search/pipeline.py --no-llm --trace trace.json "En 1990, l'article 73-4 existait-il et pouvait-il être invoqué ?"` (etape « date », version absente pour 73-4).

**Ou :** `src/search/question_date.py`, `src/search/pipeline.py`, `src/search/answer_trace.py`, `tests/test_question_date.py`.

## 4. Resultats (mesures)

### 4.1 OCR arabe avant / apres (3 pages gold de la loi 90-11, totaux cumules)

| Mesure | Tesseract (avant) | Qwen2.5-VL (apres) |
|--------|-------------------|--------------------|
| **DER (chiffres)** | 46/333 (13.8%) | **3/333 (0.9%)** |
| Nombres faux (tokens) | 29/137 | 2/137 |
| Numeros d'article faux | 3/28 | 0/28 |
| CER strict | 16.93% | 3.87% |
| CER `--ar-ortho` | 14.01% | 3.13% |
| WER strict | 18.31% (245/1338) | 11.21% (150/1338) |
| WER `--ar-ortho` | 16.74% (224/1338) | 7.62% (102/1338) |

| Page | DER Tesseract → Qwen | WER strict Tesseract → Qwen | WER `--ar-ortho` Tesseract → Qwen |
|------|----------------------|-----------------------------|-----------------------------------|
| p562 | 25/260 → 1/260 | 17.04% → 7.40% | 14.57% → 5.38% |
| p564 | 13/27 → 0/27 | 25.10% → 13.58% | 23.87% → 9.88% |
| p565 | 8/46 → 2/46 | 11.58% → **12.56%** | 10.59% → 7.39% |

- **Resultat defavorable :** sur p565, le WER strict est moins bon avec Qwen (12.56% contre 11.58%). Avec `--ar-ortho` il est meilleur (7.39% contre 10.59%) : l'ecart vient de l'orthographe (hamza), pas de mots mal lus.
- **Erreurs Qwen qui changent le sens** (liste complete dans `eval/ocr_quality/ocr_ar_qwen.md`) : لاتقل → نقل (article sur les heures supplementaires : « pas moins de 50% » perd sa negation), يخول → يخلو, و53 → و33 (numero d'article cite dans les visas).

Source : `python eval/ocr_quality/run_ar_before_after.py`

### 4.2 Recherche avant / apres la restriction du corpus (Hit@5)

| Jeu | Methode | Semaine 4 : 3908 chunks, loi / article | Semaine 5 : 733 chunks, loi / article |
|-----|---------|----------------------------------------|---------------------------------------|
| Held-out (10, inchange) | E5 | 10/10 / 9/10 | 10/10 / 9/10 |
| Held-out (10, inchange) | BM25 | 10/10 / 6/10 | 9/10 / 6/10 |
| Held-out (10, inchange) | Hybride | 10/10 / 8/10 | 9/10 / 9/10 |
| Test (26 dans le perimetre) | E5 | 24/26 / 20/26 | 26/26 / 25/26 |
| Test (26 dans le perimetre) | BM25 | 25/26 / 18/26 | 24/26 / 16/26 |
| Test (26 dans le perimetre) | Hybride | 25/26 / 22/26 | 25/26 / 22/26 |

- Le held-out n'a pas change : la comparaison est directe. Le jeu de test a change (5 questions remplacees) : la comparaison n'est qu'indicative.
- Les mesures de la semaine 5 portent sur 733 chunks, apres les deux corrections OCR (decret 94-03, `7d742cc` ; loi 91-29 art. 3 en arabe, section 3.4) : index E5 reconstruit sur Kaggle le 09/12/2026 (`notebooks/kaggle_build_e5.ipynb`, 733 identifiants dans le meme ordre que `chunks.json` ; par rapport a l'index precedent, seul le vecteur de `ar_loi-91-29_3` change), BM25 reconstruit localement. Les Hit@5 et les MRR sont identiques a ceux mesures avant ces corrections.
- MRR de chaque methode : tableau de la section 3.3.

Source : `python src/search/search_compare.py --questions eval/test_questions.json --k 5` et `python src/search/search_compare.py --questions eval/held_out_questions.json --k 5`

### 4.3 5 cas pratiques : semaine 4 → semaine 5 (C1)

| Cas | Reponse attendue | S4 (512 tokens) | S5 run 1 | S5 run 2 | Regle de calcul / ecart | Cause d'erreur S5 |
|-----|------------------|-----------------|----------|----------|-------------------------|-------------------|
| 1 Heures supplementaires | 5 h ; 4 500 DA minimum | faux (reponse vide) | correct | correct | R11 (calcul par le code) | — |
| 2 Conge annuel | 2,5 j × 6 mois = 15 jours | correct | correct | correct | — | — |
| 3 Periode d'essai (art. 18) | 6 mois (AR), ecart avec 10 mois (FR), confiance reduite | faux | correct | correct | R12 | — |
| 4 Compensation (art. 73-4) | 6 × 50 000 = 300 000 DA minimum | partiel | correct | correct | — | — |
| 5 Duree de travail inconnue | calcul impossible sans le nombre de mois | partiel | correct | correct | — | — |
| **Total** | | **1/5** correct, 2/5 partiels | **5/5** | **5/5** | | |

Reponses completes : S5 10/10 `finish_reason = stop`. Source : `eval/cas_pratiques_eval_s5_run1.json`, `eval/cas_pratiques_eval_s5_run2.json`, `eval/cas_pratiques_table.md` ; semaine 4 : `eval/cas_pratiques_eval.json` avant le commit `bbca2e4`.

### 4.4 Regles avant / apres sur les 26 questions de test (C3)

Dans `eval/rules_before_after.md`, les questions sont numerotees a partir de 0 : sa « Q16 » est la Q17 de `eval/test_questions.json` (numerotation du present rapport).

| Regle | Questions declenchees avant | apres | Reponse amelioree avant (k/n) | apres (k/n) |
|-------|-----------------------------|-------|-------------------------------|-------------|
| R1 | 9 | 9 | 5/9 | 5/9 |
| R3 | 3 | 3 | 2/3 | 2/3 |
| R4 | 12 | 12 | 6/12 | 6/12 |
| R6 | 2 | 2 | 2/2 | 1/2 |
| R9 | 1 | 1 | 0/1 | 0/1 |
| R10 | 3 | 3 | 3/3 | 2/3 |
| R11 | 0 | 0 | — | — |
| R12 | 0 | 0 | — | — |
| **Au moins une regle** | **12** | **12** | **6/12** | **6/12** |

- Sur toutes les questions (26) : avant 12 ameliorees, 12 identiques, 2 degradees ; apres 9, 15, 2 ; aucune reponse coupee.
- Les passages fournis au modele sont identiques avant et apres pour 26/26 questions, et les regles appliquees aussi. Seule difference du moteur : pour Q16, il traite en plus l'article 37 de la loi 88-07 (historique ajoute en 3.5), sans nouvelle regle (R9, R4 dans les deux cas).

Source : `eval/rules_triggers_before.json`, `eval/rules_triggers_after.json`, `eval/rules_answers_before.json`, `eval/rules_answers_after.json`, `eval/rules_before_after.md`.

### 4.5 Citations dans les 52 reponses de la semaine 4 (verificateur, sans appel API)

| Systeme | Reponses | Avec au moins une citation | Valides | Hors des sources |
|---------|----------|----------------------------|---------|------------------|
| RAG | 26 | 19/26 | 61 | 5 |
| GraphRAG | 26 | 20/26 | 83 | 11 |
| **Total** | **52** | **39/52** | **144** | **16** |

- Citations non resolues : 134. Citations valides par origine : passage 131, graphe 13, regle 0.
- Verification manuelle (10 reponses) : precision 66/82 = 80.5 %, rappel 66/142 = 46.5 %.

Source : `python eval/citation_baseline.py` → `eval/citation_baseline_w4.json` ; `eval/citation_manual_check.csv`.

### 4.6 RAG, GraphRAG et Regles + GraphRAG sur les 30 questions (C8)

| | RAG | GraphRAG | Regles + GraphRAG |
|---|---|---|---|
| Correctes (/26) | 16 | 20 | 20 |
| Partielles (/26) | 8 | 5 | 6 |
| Fausses (/26) | 0 | 0 | 0 |
| Abstentions malgre un passage disponible (/26) | 2 | 1 | 0 |
| Meilleures que RAG | — | 4 | 5 |
| Moins bonnes que RAG | — | 0 | 0 |
| Refus hors perimetre (/4) | non mesure | non mesure | non mesure |

- Recherche E5, 733 chunks, `openai/gpt-oss-120b` ; 78/78 reponses dans le perimetre completes.
- Refus : les 4 questions hors perimetre ne sont pas envoyees au systeme ; le script ecrit le refus a partir de l'etiquette `__HORS_CONTEXTE__` du jeu de test (`graph_rag_compare.py`, 0 appel API). Ce n'est donc pas une mesure. La mesure du refus par le systeme est en 3.15 et 4.7.
- Tableau par question (3 notes et une observation par question) : `data/search/comparison_table_s5.md` ; motif de chaque note : `eval/graphrag_evaluation_s5.json`.
- Les chiffres de la semaine 4 (8/26 correctes pour GraphRAG, 7/26 pour RAG) ne sont pas comparables : autre recherche (hybride), autre corpus (3908 chunks) et notes sans points cles.

Source : `eval/graphrag_results_s5.json`, `eval/graphrag_evaluation_s5.json`, `data/search/comparison_table_s5.md`.

### 4.7 Jeu de test de 30 questions avec le LLM (`run_traced`, PR #73)

| Mesure | Valeur |
|---|---|
| Reponses (dans le perimetre / hors perimetre) | 25/26 et 4/4, dont 2 refus avant le LLM ; 1 erreur (Q17, requete trop grande). Le fichier affiche 26/26 : il compte les questions executees |
| Format (a)-(d) complet | 25/26 |
| Reference au format fixe | 23/26 |
| Article attendu retrouve (5 passages) / cite | 25/26 (mesure `--no-llm`) / 24/25 questions mesurees (le fichier du run avec le LLM affiche « non mesure » : Q17 a echoue) |
| Citations valides / hors des sources / mentions sans loi | 172 / 4 / 56 (sur 232) |
| Refus hors perimetre avant le LLM | 2/4 (0/26 a tort) |
| Reponses avec le mot de refus | 3/4 (0/26 a tort) |
| Reponses coupees | 0/30 |
| Confiance elevee / moyenne / faible / absente | 21 / 4 / 0 / 1 |
| Traces completes | 29/30 |
| Appels API (execution reelle / relance depuis le cache) | 30 + 1 nouvel essai / 0 |
| Reponses correctes | non mesure (feuille de notation prete, notation non faite faute de temps) |

Source : `eval/week5_traces.json`, `eval/week5_traces.md`, `eval/week5_traces_judging.csv`.

## 5. Limites

**Donnees et OCR**
- **Erreurs OCR restantes reperees (non corrigees) :** loi 88-07 en francais : montants des articles 37 a 39 mal lus (« 6.090 », « 2.009 », « 590 a 1.590 » au lieu de 6.000, 2.000, 500 a 1.500) ; l'historique des versions (3.5) donne les bons montants, mais le chunk francais cherche par le systeme garde l'erreur ; article 18 de la loi 90-11 en arabe : « لاتعتد » au lieu de « لاتتعدى » (le chiffre (06) est juste) ; ordonnance 96-21 : « de Ia loi » (francais) et « تتعم » au lieu de « تتمم » (arabe), qui font manquer 3 relations de reference (3.4).

**Relations et graphe**
- **Limites de l'extraction des relations :** « مكرر » (bis) non reconnu, chadda (« تتمّ المادّة ») non reconnue, « article 54, 3eme paragraphe » lu comme deux articles : 5 des 8 erreurs de la mesure 3.4. Le score de 3.4 porte sur les 14 paires de lois de la reference (104 relations au niveau article) ; les autres relations extraites ne sont pas notees.
- **Ecarts AR/FR peu couverts par les 30 questions :** seule Q17 retrouve un article avec un ecart (article 157) ; les articles 18, 99 et 101 ne sont couverts que par des tests unitaires.
- **Ecart historique de l'article 150 non represente :** `divergences_ar_fr.json` n'a pas de notion de version ; l'ecart de la version de 1990 (« 3 mois » contre « 1 a 3 mois ») n'y est donc pas, pour ne pas signaler a tort la version de 2017, identique dans les deux editions. Une question datee d'avant le 27/12/2017 ne recoit pas d'avertissement.
- **Ecarts recherches seulement dans la loi 90-11 :** les textes modificatifs n'ont pas ete compares edition par edition.
- **Trace du graphe ajoutee apres l'execution :** les reponses ont ete produites par le commit `876a69c`, avant le code de la trace ; `graph_relations_used` a ete ajoute ensuite a partir des contextes recalcules (identiques aux contextes enregistres).

**Recherche et generation**
- **Notes manuelles :** les 78 notes de 4.6 sont des jugements humains, verifies avec les points cles. La relecture de la PR #71 (commits `87ff64f` et `9345ab4`) a change 12 notes sur 7 questions (Q1, Q3, Q6, Q9, Q16, Q24, Q25 ; voir 3.10) ; les notes des autres questions n'ont pas ete relues par une 2e personne.
- **Choix de la recherche sur peu de questions :** 26 questions de test et 10 held-out ; au niveau article, une question vaut 3.8 points sur le test (1/26) et 10 points sur le held-out. Sur le held-out, E5 et les deux reglages hybrides ont le meme Hit@5 article (9/10) : seul le MRR les separe.
- **Titre du texte absent des passages :** chaque passage est etiquete par son numero (« loi 17-11, art. 98 ») sans le titre du texte ; le modele ne sait donc pas que la loi 17-11 est la loi de finances pour 2018 et repond que l'information manque (Q16 en 3.7). Correction possible : ajouter le titre du texte, deja present dans `data/corpus_index.csv`, a l'etiquette de chaque passage.

**Regles et cas pratiques**
- **Ecarts avant / apres des regles dus au LLM, pas au systeme :** les passages et les regles sont les memes avant et apres pour les 26 questions ; les changements de verdict (12 → 9 ameliorees) viennent donc de la reformulation du LLM entre deux executions, pas d'une modification du moteur. Les 3 articles de la loi 88-07 n'ajoutent aucune regle sur ces 26 questions : la demande « faire travailler les regles sur plus de questions » n'est pas atteinte sur ce jeu (12/26 avant et apres).
- **R11 et R12 ne sont mesurees que sur les cas pratiques :** 0 declenchement sur les 26 questions de test ; leur effet repose sur 1 cas chacune (cas 1 et cas 3), dans 2 executions.
- **Cas 3, run 2 :** juge correct ; la reponse donne les deux valeurs et la confiance reduite, mais commence par « ne peut exceder dix (10) mois » et ne dit pas que l'edition arabe fait foi (le run 1 le dit). Avec la reponse attendue du professeur, ce cas serait plutot partiel.

**Trace, format et jeu de test**
- **Questions datees :** une annee seule vaut le 31/12 (les cas de `eval/temporal_cases.json` utilisent tantot le 30/06, tantot le 31/12 ; la version obtenue est la meme pour les 5 cas) ; la reponse du LLM a une question datee n'est pas mesuree (aucune question datee dans le jeu de test, cas dates mesures sans LLM).
- **Justesse des reponses non mesuree :** la feuille de notation et le script de comptage sont prets, mais les 30 reponses de `run_traced` n'ont pas ete notees faute de temps ; seuls la forme, les citations, l'article attendu et les refus sont mesures.
- **Q17 trop grande pour le quota gratuit :** 9 320 tokens demandes pour 8 000 autorises par minute, a cause de longs preambules arabes dans les 5 passages ; correction possible : limiter la longueur des preambules envoyes au modele.
- **Refus du LLM dans le format (a)-(d) :** quand une question hors perimetre passe le filtre, le modele refuse souvent en prose dans les 4 parties au lieu d'ecrire le mot de refus (Q28) ; la consigne de format et celle du refus doivent etre reprises ensemble.
- **Filtre hors perimetre limite :** 2/4 sur le jeu de test ; Q28 et Q29 sont proches du corpus par le sens (« age legal », « Algerie », « شروط ») et passent le seuil E5. Un second avis BM25 ne les attrapait pas et refusait de vraies questions ecrites sans accents : il a ete retire. Les questions de calibration ont ete redigees avec l'assistant IA apres avoir vu les scores du jeu de test.
- **Recherche sur une question arabe generale :** Q17 (« la loi de base des relations de travail et sa date ») ne retrouve pas l'article 1 de la loi 90-11 parmi les 5 passages (article 157 et 4 preambules).

**Citations**
- **Mentions d'article sans loi non verifiees :** 56 mentions comme « l'article 73 » n'ont pas de loi ; deduire la loi du contexte a ete essaye et donnait presque toujours la mauvaise loi, donc ces mentions restent non resolues.
- **4 citations hors des sources donnees :** Q20 cite deux fois la loi 90-11 art. 56 bis 5 et 56 bis 6, sans le passage qui les insere ; seul un avertissement est affiche, la reponse n'est pas bloquee.
- **Numero apres « bis » accepte sans limite :** depuis la correction de « 56 bis 2 » (commit `87f9a0f`), le verificateur accepte n'importe quel nombre apres « bis » (« 87 bis 1996 » serait lu comme un seul article). Dans le corpus, ces numeros vont de 1 a 6, et dans le format fixe l'article est suivi de « , JO ». Sans loi (« المادة 56 مكرر 2 » seul), la citation reste non resolue et est lue comme l'article 56.
- **Rappel du verificateur faible sur les styles libres :** 46.5 % (66/142) sur 10 reponses de la semaine 4 ; les listes (« articles 22 a 26 ») et les suffixes ne sont pas tous reconnus. Sur les 30 questions de la semaine 5 (format fixe) : 23/26 reponses citent au format fixe ; les 56 mentions d'article sans loi restent non verifiees (voir plus haut).
- **Preambules :** 21 chunks sont des preambules (`article = preambule`) ; leur reference s'ecrit « art. preambule », que le verificateur ne lit pas comme un article.

**Tests**
- **Test dependant des donnees remplace :** `test_question_specific_articles_filter_graph_context_and_versions` echouait depuis la reconstruction des donnees ; la PR #71 le remplace par des tests a entrees fixes (suite complete sur `main` apres fusion, `6fbee47` : 104 passes, 0 echec). Ces tests ne couvrent plus le doublon FR/AR reel de Q18 dans le contexte du graphe.

## 6. Contributions

Chaque ligne donne les commits du membre (correction C5) ; les fichiers sont dans les sections citees : tous sont dans `main`, sauf ceux des PR encore ouvertes, indiquees « ouverte » dans la derniere colonne. Les tickets #58 a #61 (mise a jour des donnees et corrections) et #64 a #67 (semaine 5) servent seulement a organiser le travail ; ils ne sont pas cites comme preuve.

| Membre | Livrable principal | Preuve (fichier ou commit) | PR/Branche |
|--------|-------------------|----------------------------|------------|
| Nouha HAROUDI | Corpus limite aux 12 textes et OCR arabe Qwen2.5-VL (DER 46/333 → 3/333) ; recherche E5 seule (25/26) ; trace, format (a)-(d), cache et jeu de test (30/30 reponses attendues ; 29/30 reponses, dont 27 du LLM) ; refus hors perimetre avant le LLM (2/4, 0 a tort) ; 3 ecarts AR/FR verifies sur le JO ; questions datees (5/5) | commits principaux `cdbc7c2`, `9a7372a`, `ce8e093`, `ce504f6`, `f01375a`, `1709e1c`, `ef5944b`, `b4603f8`, `8cddfdb`, `d43ac39`, `6d53c4d`, `57b269b`, `c4579cd` (tous en 3.1 a 3.4, 3.7, 3.9, 3.10 a 3.16) | PR #55, #56, #57, #71 (relecture), #73 (ouverte), `main` (`4262084`) |
| Hadil BOUKHALFA | Reference des relations (104) ; cas pratique 3 et versions de la loi 88-07 (76 → 79 articles) ; source de chaque passage (733/733) et verificateur de citations (precision 80.5 %, rappel 46.5 %) | commits `48eb6ab`, `4f5b6ab`, `0e36613`, `96b824b`, `87f9a0f` ; co-auteure de `c4579cd` et `a209409` | `main` (`48eb6ab`), PR #63, #72 |
| Rania Halima BENZERAFA | Calcul R11 par le code (4 500 DA) et ecart AR/FR R12 ; 5 cas relances (5/5, semaine 4 : 1/5) ; regles avant / apres (12/26, 6/12) ; versions et conflits dans le moteur (12/26, 4/26) | commits `077a839`, `bbca2e4`, `ab12e48` | PR #62, #68, #70 |
| Malak ALIOUAT | Graphe (559 noeuds, ecart AR/FR sur l'article 18) ; Regles + GraphRAG sur les 30 questions (correctes 16 / 20 / 20 apres relecture) ; trace du graphe (16/26 questions, 34 relations) | commits `876a69c`, `f4937d2`, `53696d8` | PR #71 |

## 7. Pipeline complet (semaine 5)

Les fichiers generes (`data/processed/chunks.json`, `data/processed/texts*/`, `data/search/*`, `knowledge_graph.graphml`) sont ignores par Git ; ils se reconstruisent avec les commandes du `README.md`. Suite complete des tests sur la version finale (commit `39daace`, PR #73) : 288 passes, 3 ignores, 0 echec (`python -m pytest -q --ignore=tests/test_splitting_quick.py`).

| Etape | Script | Sortie | Mesure | Preuve |
|-------|--------|--------|--------|--------|
| Collecte (pages des 12 textes) | `src/collect/` | PDF JORADP | FR 42 pages / 10 numeros ; AR 48 pages / 10 numeros | `data/corpus_index.csv` (`pages_fr`, `pages_ar`) |
| OCR arabe | Qwen2.5-VL-3B (`notebooks/batch_ocr_qwen_vl.ipynb`) puis `src/collect/assemble_qwen_ar.py` | `data/raw/joradp/text_v2/ar/` | 43 pages (8 numeros sans texte utilisable) ; DER 3/333 sur les 3 pages gold | 3.2 |
| Nettoyage et extraction | `clean_text.py`, `clean_ar.py`, `extract_texts.py`, `extract_texts_ar.py` | `data/processed/texts/`, `texts_ar/` | 12 + 12 textes ; 0 ligne de loi supprimee | 3.1 |
| Decoupage | `split_articles.py`, `chunk_texts.py` | `articles_all.json`, `chunks.json` | 733 articles, 733 chunks (FR 349, AR 384) | 3.1 |
| Index | `src/search/build_index.py` + `notebooks/kaggle_build_e5.ipynb` | BM25 + FAISS E5 | 733 documents ; empreinte E5 `b214abc4cc92e3ef` | 1, 4.2 |
| Recherche | `src/search/search_compare.py` (E5 seul) | `comparison_results.json` | Hit@5 article 25/26 (test), 9/10 (held-out) | 3.3 |
| Relations | `src/structure/extract_relations.py` | `relations.json` | 61 relations ; precision 96.2 %, rappel 96.2 % | 3.4 |
| Sources et citations | `src/search/sources.py`, `src/search/citation_check.py` | reference officielle par passage ; verification des citations | 733/733 passages ; 52 reponses S4 : 144 valides, 16 hors des sources ; precision 80.5 %, rappel 46.5 % | 3.9, 4.5 |
| Graphe | `src/structure/build_graph.py` | `knowledge_graph.graphml` | 559 noeuds, 689 aretes ; ecart AR/FR sur 4 articles (18, 99, 101, 157) avec la PR #73 | 3.10, 3.14 |
| Trace et outils | `src/search/pipeline.py` (`run_traced`), `src/search/answer_trace.py` | trace JSON par reponse | 9 etapes sans LLM, + format avec le LLM, + date pour une question datee ; outil heures supplementaires 45 h a 600 DA → 4 500 DA | 3.11 |
| Questions datees | `src/search/question_date.py`, `src/search/get_version.py` | version a la date des faits dans le prompt et la trace | 5/5 cas dates | 3.16 |
| Format et cache | `src/search/answer_format.py`, `src/search/llm_cache.py` | reponse (a)-(d) ; `data/llm_cache/responses.jsonl` | format complet 25/26 ; 29 reponses en cache, relance sans appel API | 3.12, 4.7 |
| Filtre hors perimetre | `src/search/pipeline.py`, `src/search/scope_threshold.json` | refus avant le LLM | seuil E5 0.8194 ; jeu de test 2/4 refusees, 0/26 a tort | 3.15 |
| Jeu de test | `eval/run_week5_traced.py`, `eval/test_questions.json` | resultats JSON + tableau + feuille de notation | 29/30 reponses ; article attendu retrouve 25/26, cite 24/25 | 3.13, 4.7 |
| GraphRAG et Regles + GraphRAG | `src/search/graph_rag_compare.py` | reponse + relations utilisees | correctes 20/26 et 20/26 (RAG 16/26) ; 16/26 questions avec une relation | 3.10, 4.6 |
| Moteur de regles + LLM | `src/search/engine.py` (R1-R12, calcul R11 par le code), `src/search/pipeline.py` (Groq `openai/gpt-oss-120b`, 3000 tokens max) | reponse | 5 cas : 5/5 (2 executions) ; regles : 12/26 questions, 6/12 ameliorees ; versions / conflits : 12/26 et 4/26 | 3.6, 3.8, 4.3, 4.4 |

## 8. Usage de l'IA

Assistants de code (OpenCode, GitHub Copilot) et LLM (ChatGPT, Claude) pour ecrire et relire les scripts et les guides de l'equipe ; Qwen2.5-VL-3B pour l'OCR arabe ; Groq (`openai/gpt-oss-120b`) pour generer les reponses RAG, GraphRAG et du pipeline. Les chiffres du rapport viennent de scripts relances ; les corrections OCR et les pages citees ont ete verifiees sur les PDF ; les jugements juridiques sont faits par l'equipe. Les 34 questions de calibration du filtre hors perimetre ont ete redigees avec Claude et les 16 questions du perimetre verifiees par Nouha HAROUDI.
