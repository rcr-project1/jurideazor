# Rapport final — évaluation RAG vs GraphRAG (Week 4)

## 1. Introduction et objectifs de l’évaluation

Ce rapport met à jour l’évaluation Week 4 à partir des réponses réellement enregistrées dans `eval/graphrag_results_groq_20261205.json`. Il reprend l’évaluation JSON, le tableau et le rapport déjà présents; il ne relance pas l’expérience et n’utilise pas le dry-run comme résultat généré.

L’objectif est d’examiner séparément la qualité des réponses RAG et GraphRAG pour Q1–Q30, sans confondre la récupération, le texte produit et sa validité juridique.

## 2. Dataset et présentation des 30 questions

Le JSON final contient 30 entrées alignées par `question_index` (0–29) et `question_number` (1–30) avec `eval/test_questions.json`. Le jeu comprend 26 questions dans le périmètre juridique couvert et quatre questions hors périmètre (Q27–Q30). Les questions sont posées en français et en arabe.

Les résultats, le modèle, les statuts par pipeline, les `finish_reason`, les réponses et le champ `api_calls` sont issus du JSON final. Les attentes « loi » et « article » proviennent des mêmes entrées et correspondent au jeu de questions.

## 3. Méthodologie d’évaluation

Chaque réponse stockée est examinée indépendamment selon quatre critères qualitatifs :

- **Correctness** : cohérence des affirmations avec la question et les textes juridiques vérifiés.
- **Citation** : présence, précision et soutien des références citées.
- **Repeal awareness** : reconnaissance correcte des modifications, abrogations ou remplacements lorsqu’ils sont pertinents.
- **Completeness** : couverture de tous les éléments demandés.

Les justifications et observations réponse par réponse figurent dans `eval/graphrag_evaluation.json`. Les relations du graphe ne sont pas traitées comme preuve à elles seules : l’article 5 de la loi 22-15 renvoie aux conditions de l’article 31 de la loi domaniale 90-30, mais ne dit pas qu’il le modifie.

Trois dimensions sont séparées :

1. **Retrieval Performance** — `hybrid_hit` et `hybrid_rank` : récupération seulement.
2. **Generated Answer Quality** — réponse présente, lisible, pertinente et complète.
3. **Legal Correctness** — exactitude des affirmations confrontée aux textes disponibles; un statut d’exécution ou une bonne récupération ne la prouve pas.

Aucun score numérique par critère n’est attribué. Les étiquettes sont des jugements qualitatifs, pas une mesure statistique de performance juridique.

## 4. Évaluation des résultats RAG

Sur les 26 questions in-scope : **7 correctes, 13 partielles, 3 incorrectes, 1 nécessitant une revue juridique supplémentaire et 2 abstentions faute de sources suffisantes**. Les quatre questions hors périmètre ont chacune un refus approprié.

Les citations sont classées : 6 étayées, 15 partielles, 3 non étayées et 2 absentes (sur les 26 questions in-scope). L’indicateur `hybrid_hit` vaut vrai pour 23/26 questions in-scope; ce résultat décrit le retrieval et non la qualité des réponses.

Exemples : Q2 répond correctement aux conditions et au taux minimal de 50 %; Q7 explique correctement le contrat non écrit. En revanche, Q1 juxtapose 40 h et l’ancienne règle de 44 h sans signaler l’abrogation; Q11 et Q22 donnent des conditions de grève erronées; Q17 confond la loi 78-12 avec la loi 90-11. Q20 (RAG) et Q24 s’abstiennent faute de source pertinente dans le contexte enregistré : ce ne sont ni des erreurs d’API ni des refus hors périmètre, mais les questions restent sans réponse.

## 5. Évaluation des résultats GraphRAG

Sur les 26 questions in-scope : **8 correctes, 13 partielles, 2 incorrectes, 2 nécessitant une revue juridique supplémentaire et 1 abstention faute de sources suffisantes**. Les quatre refus hors périmètre sont appropriés.

Les citations sont classées : 8 étayées, 14 partielles, 3 non étayées et 1 absente (sur les 26 questions in-scope). GraphRAG améliore nettement la couverture de Q18 (modification de l’article 73 et ajout des articles 73-1 à 73-6), de Q19 (abrogation et règle de 40 h) et de Q20 (articles 56 bis à 56 bis 6 et article 64).

Ces gains ne sont pas uniformes. Q1 identifie l’abrogation mais l’attribue à l’article 2 au lieu de l’article 8 de l’ordonnance 97-03. Q14 donne une date erronée pour la loi 90-11. Q22 reste juridiquement erronée et Q25 surinterprète une relation de graphe comme une modification de la loi 90-30. Q24 demeure une abstention in-scope.

## 6. Tableau comparatif RAG / GraphRAG

Le tableau par question se trouve dans `data/search/comparison_table.md`. Il contient les questions, attentes, résumés des réponses réellement générées, statuts et comparaisons des quatre critères.

| Jugement final (26 questions in-scope) | RAG | GraphRAG |
|---|---:|---:|
| Correct | 7 | 8 |
| Partiel | 13 | 13 |
| Incorrect | 3 | 2 |
| Revue manuelle requise pour le jugement final | 1 | 2 |
| Abstention in-scope faute de source | 2 | 1 |
| Refus hors périmètre appropriés (Q27–Q30) | 4 | 4 |

Une abstention in-scope n’est pas assimilée à un refus correct de Q27–Q30. Les questions « needs_manual_review » ne sont pas comptées comme correctes. L’écart d’une réponse classée correcte ne suffit pas à conclure que GraphRAG est globalement meilleur.

## 7. Analyse des cas particuliers et des questions importantes

- **Q1** : RAG présente 40 h et 44 h comme deux règles applicables. GraphRAG identifie la règle actuelle, mais attribue à tort l’abrogation à l’article 2; le texte de l’ordonnance 97-03, article 8, abroge notamment l’article 22.
- **Q18–Q20** : GraphRAG couvre davantage d’amendements; Q20 contraste avec l’abstention RAG, et son contenu correspond à la loi 22-16, articles 2 et 3.
- **Q19** : GraphRAG combine correctement l’abrogation des articles 22–26 par l’article 8 avec la règle des 40 h de l’article 2; RAG ne donne que l’abrogation.
- **Q11 et Q22** : les deux pipelines échouent sur les conditions de grève. Les sources pertinentes sont notamment les articles 24, 27 et 28 de la loi 90-02; l’article 120 de la loi 90-11 traite des sujets des conventions collectives.
- **Q14** : RAG reprend l’article 66; GraphRAG ajoute une date erronée (23 juin au lieu du 21 avril 1990).
- **Q25** : RAG identifie correctement la loi 22-15. GraphRAG ajoute une relation de modification qui n’est pas formulée ainsi par l’article 5.
- **Q24** : les deux pipelines s’abstiennent; la sortie ne contient pas de réponse sur la durée hebdomadaire.

## 8. Analyse des réponses vides, erreurs, troncatures et refus

Le JSON final contient **30 champs `rag_answer` et 30 champs `graphrag_answer` non nuls**, sans chaîne vide. Aucun `rag_error`, `graphrag_error` ou `error` technique n’est enregistré. Q1–Q26 ont `finish_reason=stop`; aucun `finish_reason=length` n’est présent. Les textes consultés ne montrent pas de réponse terminée par un marqueur de troncature.

Des réponses restent **sémantiquement incomplètes** : par exemple, Q11 omet les étapes légales de déclenchement de grève; Q23 omet les droits de l’article 5. Ce n’est pas une troncature technique démontrée par les métadonnées. Q20 (RAG) et Q24 (les deux pipelines) sont des abstentions explicites pour manque de sources, pas des réponses nulles. Aucun statut `completed` n’a été utilisé comme preuve de correction juridique.

## 9. Analyse des questions hors périmètre Q27–Q30

Q27 (assurance automobile), Q28 (âge du mariage), Q29 (nationalité) et Q30 (capital d’une SARL) sont annotées `__HORS_CONTEXTE__`. Pour chaque question, RAG et GraphRAG renvoient exactement ce marqueur; leur statut est `out_of_scope` et `api_calls` vaut zéro. Les huit sorties (quatre par pipeline) sont évaluées comme refus appropriés, et non comme erreurs ordinaires.

## 10. Points forts et limites de RAG

**Points forts :** réponses exactes et concises sur Q2, Q7, Q8, Q9, Q14, Q16 et Q25; certaines citations de textes directement récupérés sont claires.

**Limites :** la récupération manque les sources utiles pour Q20 et Q24; des réponses sont incomplètes ou erronées sur Q1, Q11, Q17, Q18, Q19 et Q22. Les résultats `hybrid_hit` ne garantissent pas que le contexte récupéré contient tous les passages nécessaires.

## 11. Points forts et limites de GraphRAG

**Points forts :** meilleure couverture observable pour Q18–Q20; les historiques peuvent clarifier les versions et abrogations, comme Q19.

**Limites :** le graphe peut être surinterprété (Q25), mal attribuer une abrogation (Q1), ou ajouter des références erronées (date de Q14). Q22 demeure incorrecte; Q24 demeure sans réponse. Les relations et statuts d’articles doivent être confrontés à leur preuve textuelle.

## 12. Conclusion générale

Les sorties réelles montrent quelques améliorations de contenu GraphRAG (notamment Q18–Q20), mais aussi des limites et erreurs distinctes. Les catégories finales donnent 8 réponses GraphRAG correctes contre 7 réponses RAG correctes sur 26 questions in-scope, avec respectivement 13 réponses partielles, 2 et 3 réponses incorrectes, ainsi que des cas nécessitant revue et des abstentions. Ces observations qualitatives sur un jeu de 30 questions ne permettent pas de conclure à une supériorité générale de GraphRAG.

## 13. Limites de l’évaluation et nécessité d’une validation juridique humaine

La revue est une évaluation documentaire qualitative, non un avis d’avocat. Cinq instances de réponse sont signalées pour revue juridique supplémentaire : **RAG Q10 et Q21; GraphRAG Q10, Q15 et Q21**. Q10 contient des conséquences/recours insuffisamment reliés aux articles cités; Q15 ajoute des affirmations sur la force obligatoire et l’extension; Q21 nécessite de vérifier la portée de l’article 72 et la traduction de « délai-congé » en arabe. Une validation humaine qualifiée reste recommandée avant tout usage juridique des autres réponses également.

Le champ `api_calls` totalise **107** dans le JSON final; il s’agit d’une métadonnée de tentatives/appels, pas d’un coût facturé. Le modèle enregistré est `openai/gpt-oss-120b`. Le JSON ne fournit pas de coûts ni de durée. Aucun nouvel appel Groq ni nouvelle exécution des 30 questions n’a été effectué pendant cette mise à jour.
