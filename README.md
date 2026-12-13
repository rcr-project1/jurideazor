# Jurideazor

Base de connaissances juridiques et assistant de raisonnement sur le **droit du travail algérien**.

> Projet 1 du module RCR | M1-IA | Université Constantine 2 – Abdelhamid Mehri | Prof. BOURAMOUL

## Objectif

Construire un assistant qui répond à des questions sur le droit du travail algérien (loi n° 90-11 du 21 avril 1990) en citant **l'article exact et sa version en vigueur**. Si les textes ne suffisent pas, le système le dit au lieu d'inventer.

## Étapes du projet

1. **Collecte** : récupérer les textes du Journal officiel (PDF) et garder ceux qui concernent le travail.
2. **Structuration** : découper les textes en articles et enregistrer les liens entre textes.
3. **Versions** : suivre les modifications d'un article dans le temps.
4. **Recherche** : retrouver les articles pertinents (BM25 et embeddings, comparés).
5. **Réponse** : générer une réponse avec citations à partir des articles trouvés.
6. **Interface et évaluation** : interface web et jeu de test d'au moins 30 questions.

## Format des réponses

- (a) Réponse courte
- (b) Explication en langage simple
- (c) Articles cités avec leur version
- (d) Niveau de confiance et limites

## Règles

- Le système informe, il ne remplace pas un conseil juridique.
- Aucun article, numéro ou date absent du corpus n'apparaît dans une réponse.
- En cas de contradiction entre deux textes, celui de rang supérieur l'emporte.

## Installation

```bash
git clone https://github.com/rcr-project1/jurideazor.git
cd jurideazor
python -m venv .venv
# Linux/macOS : source .venv/bin/activate   —   Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Les PDF du Journal officiel (`data/raw/`), l'index du corpus (`data/corpus_index.csv`), les relations, les versions des articles et les écarts AR/FR (`data/processed/`) sont dans le dépôt. Les fichiers générés (`chunks.json`, index de recherche) se reconstruisent :

```bash
python src/structure/clean_text.py
python src/structure/clean_ar.py
python src/structure/extract_texts.py
python src/structure/extract_texts_ar.py
python src/structure/split_articles.py
python src/structure/chunk_texts.py        # data/processed/chunks.json (733 passages FR + AR)
python src/search/build_index.py           # index BM25 et E5 (FAISS) dans data/search/
```

## Modèle de langage et clé API

Selon la consigne mise à jour par l'enseignant, le modèle imposé est
`openai/gpt-oss-120b`, accessible via l'API Groq. Le nom contient `openai/`,
mais les requêtes passent par Groq, pas par l'API OpenAI.

Chaque membre crée sa propre clé gratuite sur
[Groq Console](https://console.groq.com/keys). Ne partagez pas votre clé et
n'ajoutez aucun moyen de paiement.

Pour un développement local, définissez la variable d'environnement
`GROQ_API_KEY`. Si vous utilisez un fichier `.env`, gardez-le uniquement sur
votre machine et ne le poussez jamais sur Git :

```
GROQ_API_KEY=votre_cle_ici
```

Le cahier des charges initial mentionne Gemini ; cette consigne est remplacée
par l'annonce plus récente de l'enseignant. Le modèle de secours
`openai/gpt-oss-20b` ne doit être utilisé que si l'enseignant l'annonce.

## Utilisation

Une question, avec la trace complète du raisonnement (passages, relations du graphe, règles, versions et conflits, date des faits, citations vérifiées) :

```bash
python src/search/pipeline.py "Quelle est la durée légale du travail ?" --trace trace.json
python src/search/pipeline.py "Quelle est la durée légale du travail ?" --no-llm --trace trace.json   # sans appel au LLM
```

Une question hors du droit du travail est refusée avant l'appel au LLM (seuil E5 dans `src/search/scope_threshold.json`, recalculé par `python eval/calibrate_scope.py`).

## Interface web

Interface Streamlit (`app/streamlit_app.py`) construite sur le même pipeline (`run_traced`). Depuis la racine du dépôt :

```bash
streamlit run app/streamlit_app.py
```

- **Poser une question** : réponse au format (a)-(d) et trace en 5 onglets (Étapes, Sources, Graphe, Règles et versions, Citations vérifiées) ; option « Comparer avec le LLM seul » ; option « Sans appel au LLM » (recherche, règles et calculs seulement, sans clé).
- **Questions neuves** : les 10 questions jamais utilisées pour régler le système (`eval/held_out_questions.json`), recherche E5 sans appel au LLM.
- **Résultats et limites** : chiffres lus dans `eval/week5_traces.json`.

Les questions déjà posées sont servies par le cache (`data/llm_cache/responses.jsonl`) ; une nouvelle question demande une clé Groq.

## Évaluation

```bash
python eval/run_week5_traced.py --cache only --overwrite   # 30 questions de test, rejouées depuis le cache, sans clé et sans appel API
python eval/run_week5_traced.py --overwrite                # 30 questions avec le LLM (clé Groq nécessaire)
python -m pytest -q --ignore=tests/test_splitting_quick.py
```

Résultats : `eval/week5_traces.json` et `eval/week5_traces.md` ; détail et limites dans le [rapport de la semaine 5](docs/week5/rapport_semaine5.md).

## Équipe

- Nouha HAROUDI (chef d'équipe)
- Hadil BOUKHALFA
- Rania Halima BENZERAFA
- Malak ALIOUAT


## Documentation

### 1. Présentation du projet
- [Mission du projet](docs/week1/fixermission.md)

### 2. Cas pratique et questions de test
- [Questions de test](docs/week1/evaluation/question-test.md)

### 3. Évaluation du LLM sans RAG
- [Analyse des réponses d'un LLM sans RAG](docs/week1/evaluation/Analyse%20des%20réponses%20du%20LLM%20sans%20RAG.md)
- [Réponses avec sources et références](docs/week1/evaluation/Réponses%20avec%20sources%20et%20références.csv)
- [experimentation_LLM_sans_RAG (3).ipynb](docs/week1/evaluation/experimentation_LLM_sans_RAG%20(3).ipynb)
  
### 4. Semaine 2 — collecte automatisée
- [Rapport de la semaine 2](docs/week2/rapport_semaine2.md)
- [Sources et conditions d'utilisation](docs/week2/sources_et_conditions.md)

### 5. Semaines 3 à 5
- [Rapport de la semaine 3](docs/week3/rapport_semaine3.md) et [ontologie](docs/week3/ontology.md)
- [Rapport de la semaine 4](docs/week4/rapport_semaine4.md)
- [Rapport de la semaine 5](docs/week5/rapport_semaine5.md)

## Usage de l'IA

Les outils d'IA utilisés et ce qui a été vérifié par l'équipe : [AI_USAGE.md](AI_USAGE.md).
