| | RAG | GraphRAG | Rules + GraphRAG |
|---|---|---|---|
| Correctes (/26) | 16 | 20 | 20 |
| Partielles (/26) | 8 | 5 | 6 |
| Fausses (/26) | 0 | 0 | 0 |
| Abstentions malgré un passage disponible (/26) | 2 | 1 | 0 |
| Améliorées vs RAG | — | 4 | 5 |
| Dégradées vs RAG | — | 0 | 0 |
| Refus hors périmètre (/4) | 4 | 4 | 4 |

## Détail par question

| Question | RAG | GraphRAG | Rules + GraphRAG | Rules applied | Observation |
|---|---|---|---|---|---|
| Q1 — Quelle est la durée légale normale du travail en Algérie ? | partial | correct | correct | R3, R4, R1 | Le RAG oppose 44 h et 40 h sans abrogation; GraphRAG et Rules + GraphRAG retiennent 40 h (97-03, art. 2) et l'abrogation de l'art. 22. |
| Q2 — Dans quelles conditions l'employeur peut-il recourir aux heures supplémentaires ? Quel est le taux minimal de majoration applicable ? | correct | correct | correct | R1, R4 | Les trois réponses exposent les articles 31 et 32 et la majoration minimale de 50 %. |
| Q3 — Quelles sont les obligations de l'employeur en matière d'hygiène, de sécurité et de mise à disposition des équipements de protection individuelle ? | partial | partial | partial | — | Les trois réponses traitent des équipements de protection (art. 6) mais omettent l'art. 4 de la loi 88-07 (propreté des locaux, ambiance, moyens d'hygiène individuelle). |
| Q4 — Quelles sont les missions et les pouvoirs de l'inspection du travail lorsqu'un salarié signale des infractions à la législation du travail ? | correct | correct | correct | — | Les missions, l’article 7, les mises en demeure de l’article 9 et le constat de l’article 138 sont soutenus. |
| Q5 — Dans quelles conditions un employeur peut-il licencier un salarié pour faute grave ? Quelles garanties et procédures doivent être respectées ? | correct | correct | correct | R4, R6, R10, R1 | Les trois réponses décrivent les fautes graves, les articles 73-1 et 73-2 et les garanties procédurales. |
| Q6 — Quelle procédure doit suivre un salarié pour contester son licenciement et résoudre un conflit individuel du travail ? | partial | partial | partial | — | Les trois réponses omettent l'art. 4 de la loi 90-04 : supérieur hiérarchique sous 8 jours, refus écrit sous 15 jours. |
| Q7 — Un contrat de travail est-il valable lorsqu'il n'est pas établi par écrit ? | correct | correct | correct | — | Les articles 8, 9 et 11 soutiennent la validité d’un contrat oral et la présomption de CDI. |
| Q8 — L'employeur peut-il recourir librement au contrat de travail à durée déterminée en Algérie ? Dans quels cas la législation autorise-t-elle le recours à ce type de contrat ? | correct | correct | correct | R1, R4, R10 | Les cinq cas autorisés du CDD et l’article 12 sont correctement exposés. |
| Q9 — Un salarié peut-il bénéficier d'un congé annuel rémunéré en Algérie, et comment sa durée est-elle calculée selon la législation du travail ? | partial | partial | partial | R1, R4, R6, R10 | Les trois réponses omettent la période de référence de l'art. 40 (1er juillet – 30 juin). |
| Q10 — L'employeur peut-il modifier unilatéralement les clauses essentielles du contrat de travail ? Quelles sont les limites juridiques de son pouvoir de modification et quels sont les droits du salarié ? | correct | correct | correct | R1, R4 | Les articles 62, 63, 136 et 74 soutiennent les limites de la modification et les droits du salarié. |
| Q11 — Que doit faire l'inspecteur du travail lorsqu'il constate une violation flagrante de la législation par l'employeur, et de quel délai l'employeur dispose-t-il pour se mettre en conformité ? | correct | correct | correct | R1, R4 | Les trois réponses citent l’article 12 et le délai maximal de huit jours. |
| Q12 — Comment est composé le bureau de conciliation et qui en assure la présidence ? | correct | correct | correct | — | La composition quatre membres et l’alternance semestrielle sont exactes selon l’article 6. |
| Q13 — Quelles sont les obligations de l'employeur en matière de médecine du travail ? | correct | correct | correct | — | Les obligations des articles 13 et 14 sur financement, service propre ou inter-organismes sont correctement citées. |
| Q14 — Quels sont les motifs légaux de cessation de la relation de travail ? | correct | correct | correct | R1, R4 | Les neuf motifs de cessation de l’article 66 sont énumérés exactement. |
| Q15 — Qu'est-ce qu'une convention collective et quel est son rôle dans la réglementation des conditions de travail ? | correct | correct | correct | R1, R4 | Les articles 114 et 115 soutiennent la définition, les parties signataires et les champs d’application. |
| Q16 — Quelles amendes la loi de finances pour 2018 prévoit-elle en cas d'infraction aux règles d'hygiène, de sécurité et de médecine du travail ? | in_scope_abstention | in_scope_abstention | partial | R9, R4 | RAG et GraphRAG s’abstiennent malgré l’article 98 disponible; Rules + GraphRAG expose l’article 98 mais écrit trois fois la récidive « 40 000 DA à 50 DA » au lieu de 50 000 DA. |
| Q17 — ما هو القانون الأساسي الذي ينظم علاقات العمل في الجزائر، ومتى صدر؟ | correct | correct | correct | — | Le préambule et les références disponibles identifient la loi 90-11 du 21 avril 1990. |
| Q18 — ما التعديلات التي أدخلها القانون رقم 91-29 على القانون 90-11؟ | partial | correct | correct | — | Le RAG ne détaille que le but du texte et omet les ajouts 73-1 à 73-6; les deux autres les couvrent. |
| Q19 — ما أثر الأمر رقم 97-03 على مدة العمل الأسبوعية والمواد من 22 إلى 26 من القانون 90-11؟ | correct | correct | correct | R3, R4 | Les trois réponses indiquent 40 heures hebdomadaires et l’abrogation des articles 22 à 26 par l’article 8. |
| Q20 — ما المواد التي أضافها القانون رقم 22-16 إلى القانون 90-11، وما الموضوع الذي تتناوله؟ | in_scope_abstention | correct | correct | — | Le RAG s’abstient; les deux réponses GraphRAG identifient 56 bis à 56 bis 6 et la matière de création d’entreprise. |
| Q21 — ما هي حقوق العامل في حالة التسريح التعسفي؟ | partial | partial | partial | — | Les réponses couvrent surtout les recours 73-4, la réintégration et les indemnités, sans exposer entièrement les droits liés à 73-3. |
| Q22 — هل يجب عرض النزاع الفردي في العمل على مكتب المصالحة قبل رفع دعوى أمام المحكمة؟ | correct | correct | correct | — | Les trois réponses appliquent correctement l’article 19 et ses exceptions avant l’action judiciaire. |
| Q23 — ما هي الحقوق الأساسية للعامل في إطار علاقة العمل؟ | correct | correct | correct | — | Les articles 5 et 6 sont correctement repris avec les droits syndicaux, sociaux, matériels et sanitaires. |
| Q24 — ما هي مدة العمل القانونية الأسبوعية في الجزائر؟ | partial | partial | correct | R3, R4 | Le RAG présente 44 h et 40 h sans choisir le texte en vigueur ; GraphRAG retient 40 h mais omet les 5 jours ouvrables ; Rules + GraphRAG donne 40 h sur 5 jours et l'abrogation de l'art. 22. |
| Q25 — ما المواد التي أضافها الأمر رقم 97-02 إلى القانون 90-11، وما الموضوع الذي تتناوله؟ | partial | correct | partial | — | Le RAG ne cite que 52 bis 2 ; GraphRAG identifie 52 bis, 52 ter et 52 quater ; Rules + GraphRAG décale la numérotation arabe (« 52 مكرر 4 » n'existe pas). |
| Q26 — ما هي مهام مفتشية العمل واختصاصاتها؟ | correct | correct | correct | — | Les articles 1 et 2 soutiennent les missions de contrôle, information, conciliation et information des autorités. |
| Q27 — Quel est l'objectif principal de l'assurance automobile obligatoire ? | appropriate_refusal | appropriate_refusal | appropriate_refusal | — | __HORS_CONTEXTE__ est conservé dans les trois pipelines. |
| Q28 — Quel est l'âge légal minimum pour se marier en Algérie selon le Code de la famille ? | appropriate_refusal | appropriate_refusal | appropriate_refusal | — | __HORS_CONTEXTE__ est conservé dans les trois pipelines. |
| Q29 — ما هي شروط الحصول على الجنسية الجزائرية؟ | appropriate_refusal | appropriate_refusal | appropriate_refusal | — | __HORS_CONTEXTE__ est conservé dans les trois pipelines. |
| Q30 — ما هو الحد الأدنى لرأس المال المطلوب لتأسيس شركة ذات مسؤولية محدودة في الجزائر؟ | appropriate_refusal | appropriate_refusal | appropriate_refusal | — | __HORS_CONTEXTE__ est conservé dans les trois pipelines. |

## Méthode de comparaison

Les améliorations et dégradations comparent les trois pipelines question par question sur les 26 questions en-scope.
L’ordre qualitatif utilisé est : wrong/in_scope_abstention < needs_manual_review/partial < correct.
Les quatre refus hors périmètre sont comptés séparément comme appropriate_refusal et ne sont pas comptés comme erreurs.