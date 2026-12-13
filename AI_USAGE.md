# سجل استخدام أدوات الذكاء الاصطناعي (AI_USAGE)

Journal de l'usage des outils d'intelligence artificielle dans le projet Jurideazor, déclaré selon la consigne de l'enseignant. Les chiffres des rapports viennent de scripts relancés, pas des outils d'IA ; les jugements juridiques sont faits par l'équipe.

## 1. Outils d'IA utilisés pour le travail de l'équipe

| Outil | Pour quoi faire | Ce qui a été vérifié par l'équipe |
|---|---|---|
| ChatGPT (OpenAI), site web | Explications, aide à la rédaction, relecture de scripts | Le code est relu et exécuté ; les tests passent |
| Claude (Anthropic), site web | Écrire et relire du code et des scripts (pipeline, trace, format de réponse, cache, jeu de test, filtre hors périmètre, vérificateur de citations), rédiger et relire les rapports et les guides de l'équipe, vérifier les chiffres et les commits des rapports | Chaque chiffre est remesuré par un script ; chaque correction OCR et chaque écart AR/FR est relu sur les PDF du JORADP;Chaque étape relue, testée et vérifiée avant chaque commit |
| GitHub Copilot et OpenCode | Vibe coding : aide au code du graphe et de GraphRAG, et interface web Streamlit (`app/streamlit_app.py`) | Tests du graphe et de la trace ; relecture de la PR #71 ; interface testée sur les questions de la démonstration, chiffres affichés lus dans les fichiers de résultats |

Contenus rédigés avec l'aide de l'IA, puis vérifiés par l'équipe :
- les réponses attendues et les points clés des 30 questions de test (`eval/test_questions.json`) : écrits à partir du texte des articles du corpus, relus par l'équipe ;
- les 34 questions de calibration du filtre hors périmètre (`eval/scope_calibration_questions.json`) : les 16 questions du périmètre vérifiées une à une par Nouha HAROUDI.

## 2. Modèles d'IA utilisés par le système

| Modèle | Rôle dans Jurideazor |
|---|---|
| `openai/gpt-oss-120b` via l'API Groq | Génération des réponses (RAG, GraphRAG, Règles + GraphRAG, `run_traced`) ; modèle imposé par l'enseignant |
| Qwen2.5-VL-3B | OCR des pages arabes scannées du Journal officiel (notebook Kaggle) |
| `intfloat/multilingual-e5-base` | Recherche sémantique (embeddings E5) ; ce n'est pas un modèle génératif |

## 3. Règles suivies

- Aucune clé API dans le dépôt : la clé est lue dans la variable d'environnement `GROQ_API_KEY` ; le fichier `.env` est ignoré par Git.
- Les réponses du modèle sont gardées dans `data/llm_cache/responses.jsonl` pour pouvoir rejouer le jeu de test sans clé et sans appel.
- Une sortie d'un outil d'IA n'est jamais reprise sans vérification : relecture, exécution, tests et mesure.
