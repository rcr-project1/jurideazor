from src.search import graph_rag_compare as graph


def test_build_graph_context_with_trace_returns_required_dictionary():
    trace = graph.build_graph_context_with_trace(
        "Article 3 de la loi 91-29",
        [
            {
                "source_file": "texts/1991/loi-91-29.txt",
                "article": "3",
            }
        ],
        [],
        [],
    )

    assert isinstance(trace, dict)
    assert set(trace) >= {
        "text",
        "anchors",
        "relations_used",
        "versions_used",
    }
    assert isinstance(trace["text"], str)
    assert isinstance(trace["anchors"], list)
    assert isinstance(trace["relations_used"], list)
    assert isinstance(trace["versions_used"], list)


def test_build_graph_context_compatibility_wrapper_returns_same_text():
    question = "Article 3 de la loi 91-29"
    chunks = [
        {
            "source_file": "texts/1991/loi-91-29.txt",
            "article": "3",
        }
    ]
    relations = [
        {
            "source_law": "91-29",
            "source_article": "3",
            "relation": "completes",
            "target_law": "90-11",
            "target_articles": "73-1, 73-2, 73-4",
            "lang": "fr",
            "evidence": "Articles 73-1 a 73-4.",
        }
    ]

    trace = graph.build_graph_context_with_trace(
        question,
        chunks,
        relations,
        [{"law": "90-11", "article": "73-1", "versions": []}],
    )
    compatibility_text = graph.build_graph_context(
        question,
        chunks,
        relations,
        [{"law": "90-11", "article": "73-1", "versions": []}],
    )

    assert compatibility_text == trace["text"]


def test_relation_trace_preserves_source_target_evidence_and_hop():
    question = "Article 3 de la loi 91-29"
    chunks = [
        {
            "source_file": "texts/1991/loi-91-29.txt",
            "article": "3",
        }
    ]
    relations = [
        {
            "source_law": "91-29",
            "source_article": "3",
            "relation": "completes",
            "target_law": "90-11",
            "target_articles": "73-1, 73-2, 73-4",
            "lang": "fr",
            "evidence": "Articles 73-1 a 73-4.",
        },
        {
            "source_law": "96-21",
            "source_article": "9",
            "relation": "modifies",
            "target_law": "90-11",
            "target_articles": "73-4",
            "lang": "fr",
            "evidence": "Article 73-4 est modifie.",
        },
        {
            "source_law": "96-21",
            "source_article": "10",
            "relation": "modifies",
            "target_law": "90-11",
            "target_articles": "73-7",
            "lang": "fr",
            "evidence": "Relation sans lien.",
        },
    ]

    trace = graph.build_graph_context_with_trace(
        question,
        chunks,
        relations,
        [
            {"law": "90-11", "article": "73-1", "versions": []},
            {"law": "90-11", "article": "73-4", "versions": []},
        ],
    )

    hop1 = [
        relation
        for relation in trace["relations_used"]
        if relation["hop"] == 1
    ]
    assert {
        "source_law": "91-29",
        "source_article": "3",
        "relation": "completes",
        "target_law": "90-11",
        "target_articles": "73-1, 73-2, 73-4",
        "target_articles_full": "73-1, 73-2, 73-4",
        "evidence": "Articles 73-1 a 73-4.",
        "hop": 1,
    } in hop1
    hop2 = [
        relation
        for relation in trace["relations_used"]
        if relation["hop"] == 2
    ]
    assert {
        "source_law": "96-21",
        "source_article": "9",
        "relation": "modifies",
        "target_law": "90-11",
        "target_articles": "73-4",
        "target_articles_full": "73-4",
        "evidence": "Article 73-4 est modifie.",
        "hop": 2,
    } in hop2

    unrelated = [
        relation
        for relation in trace["relations_used"]
        if relation["target_articles"] == "73-7"
    ]
    assert unrelated == []


def test_version_trace_preserves_t7_divergence_information():
    trace = graph.build_graph_context_with_trace(
        "Quelle est la durée maximale de la période d'essai "
        "prévue par l'article 18 de la loi 90-11 ?",
        [
            {
                "source_file": "texts/1990/loi-90-11.txt",
                "article": "18",
            }
        ],
        [],
        [],
    )

    assert "=== Écart constaté entre les éditions officielles ===" in trace["text"]
    divergence_entries = [
        version
        for version in trace["versions_used"]
        if version.get("divergence_ar_fr") == "true"
    ]
    assert len(divergence_entries) == 1
    divergence = divergence_entries[0]
    assert divergence["law"] == "90-11"
    assert divergence["article"] == "18"
    assert divergence["value_ar"] == "six (06) mois"
    assert divergence["value_fr"] == "dix (10) mois"
    assert "édition arabe" in divergence["ref_ar"]
    assert "édition française" in divergence["ref_fr"]
    assert divergence["reference_edition"] == "ar"


def test_relation_trace_records_the_target_articles_shown_to_the_model():
    """The model sees "art. 22" for a relation on "22 à 26": the trace must say 22."""
    question = "Que prévoyait l'article 22 de la loi 90-11 ?"
    chunks = [{"source_file": "texts/1990/loi-90-11.txt", "article": "22"}]
    relations = [
        {
            "source_law": "97-03",
            "source_article": "8",
            "relation": "repeals",
            "target_law": "90-11",
            "target_articles": "22 à 26",
            "lang": "fr",
            "evidence": "Sont abrogés les articles 22 à 26 de la loi 90-11.",
        }
    ]

    trace = graph.build_graph_context_with_trace(question, chunks, relations, [])

    assert "--repeals--> loi 90-11 art. 22" in trace["text"]
    [relation] = trace["relations_used"]
    assert relation["target_articles"] == "22"
    assert relation["target_articles_full"] == "22 à 26"


def test_empty_context_has_no_relation():
    trace = graph.build_graph_context_with_trace("Question sans ancrage", [], [], [])

    assert trace["relations_used"] == []
    assert trace["text"].startswith("(aucun contexte")
