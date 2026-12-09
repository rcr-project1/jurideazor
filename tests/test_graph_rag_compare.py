from __future__ import annotations

import sys
import types
import json
from pathlib import Path

import pytest

from src.search import graph_rag_compare as graph


def test_default_selection_contains_all_30_zero_based_indices():
    assert graph.SELECTED == list(range(30))


def test_custom_question_selection_is_supported():
    results = graph.run_comparison([0, 29], dry_run=True)

    assert [result["question_index"] for result in results] == [0, 29]
    assert [result["question_number"] for result in results] == [1, 30]
    assert all(result["rag_prompt_prepared"] for result in results)
    assert all(result["graphrag_prompt_prepared"] for result in results)
    assert all(result["rag_answer"] is None for result in results)
    assert all(result["graphrag_answer"] is None for result in results)
    assert all(result["rag_status"] == "dry_run" for result in results)
    assert all(result["graphrag_status"] == "dry_run" for result in results)
    assert all(result["status"] == "dry_run" for result in results)


def test_alignment_rejects_question_result_mismatch():
    questions = graph.load_questions()
    search_results = graph.load_search_results()
    mismatch = dict(search_results)
    mismatch["details"] = [
        dict(detail) for detail in search_results["details"]
    ]
    mismatch["details"][0]["question"] = "Question différente"

    with pytest.raises(ValueError, match="Désalignement à l'index 0"):
        graph.validate_alignment(questions, mismatch)


def test_article_and_law_extraction_keeps_identifiers_distinct():
    text = "Article 73-4 de la loi 90-11"

    assert graph.extract_article_numbers_from_text(text) == ["73-4"]
    assert graph.extract_law_numbers_from_text(text) == ["90-11"]
    assert graph.extract_article_numbers_from_text(
        "articles 24, 27 et 28 de la loi 90-02"
    ) == ["24", "27", "28"]
    assert graph.extract_article_numbers_from_text(
        "\u0627\u0644\u0645\u0627\u062f\u0629 73"
    ) == ["73"]
    assert graph.extract_law_number(
        "texts/2022/arrete-2022-p01-1.txt"
    ) == "arrete-2022-p01-1"
    assert graph.extract_law_number(None) is None


def test_article_reference_matching_handles_lists_and_ranges_safely():
    assert graph._article_reference_matches(
        "23", "22 \u00e0 26"
    )
    assert graph._article_reference_matches(
        "56 bis 5", "56 bis, 56 bis 1, 56 bis 5"
    )
    assert graph._article_reference_matches(
        "56 bis 1", "56 \u0645\u0643\u0631\u0631 1"
    )
    assert not graph._article_reference_matches(
        "5", "56 bis, 56 bis 1, 56 bis 5"
    )
    assert not graph._article_reference_matches("143", "143 bis")
    french_relation = {
        "source_law": "17-11",
        "source_article": "99",
        "relation": "modifies",
        "target_law": "90-11",
        "target_articles": "141, 142, 143, 143 bis",
    }
    arabic_relation = {
        **french_relation,
        "target_articles": (
            "141\u0648142\u0648143\u0648143\u0645\u0643\u0631\u0631"
        ),
    }
    assert graph._relation_key(french_relation) == graph._relation_key(
        arabic_relation
    )


def test_hop_two_expands_new_target_articles_and_deduplicates_relations():
    top_chunks = []
    relations = [
        {
            "source_law": "91-29",
            "source_article": "3",
            "relation": "completes",
            "target_law": "90-11",
            "target_articles": "73-1, 73-2, 73-3, 73-4",
            "lang": "fr",
            "evidence": "Articles 73-1 à 73-4.",
        },
        {
            "source_law": "91-29",
            "source_article": "3",
            "relation": "completes",
            "target_law": "90-11",
            "target_articles": "73-1, 73-2, 73-3, 73-4",
            "lang": "ar",
            "evidence": "دليل مكرر",
        },
        {
            "source_law": "96-21",
            "source_article": "9",
            "relation": "modifies",
            "target_law": "90-11",
            "target_articles": "73-4",
            "lang": "fr",
            "evidence": "Article 73-4 est modifié.",
        },
        {
            "source_law": "96-21",
            "source_article": "10",
            "relation": "modifies",
            "target_law": "90-11",
            "target_articles": "73-7",
            "lang": "fr",
            "evidence": "Article 73-7 sans lien avec les articles découverts.",
        },
    ]

    context = graph.build_graph_context(
        "Article 3 de la loi 91-29",
        top_chunks,
        relations,
        [{"law": "90-11", "article": "73-4", "versions": []}],
    )

    assert "Hop 1" in context
    assert "Hop 2" in context
    assert context.count("-->") == 2
    assert "96-21 art. 9 --modifies--> loi 90-11 art. 73-4" in context
    assert "73-7" not in context


def test_question_specific_articles_filter_graph_context_and_versions():
    questions = graph.load_questions()
    details = graph.load_search_results()["details"]
    chunk_map = graph.load_chunks()
    relations = graph.load_relations()
    versions = graph.load_versions()

    def context_for(index):
        chunks = [
            chunk_map[entry["chunk_id"]]
            for entry in details[index][f"{graph.RETRIEVAL}_top_k"]
            if entry["chunk_id"] in chunk_map
        ]
        return graph.build_graph_context(
            questions[index]["question"], chunks, relations, versions
        )

    q20_context = context_for(19)
    assert q20_context.count("-->") == 2
    assert "Loi 22-16 art. 2" in q20_context
    assert "Loi 22-16 art. 3" in q20_context
    assert "Loi 91-29 art. 3" not in q20_context
    assert "Article 56 bis (loi 90-11)" in q20_context

    q22_context = context_for(21)
    assert "-->" not in q22_context
    assert "56 bis" not in q22_context

    q18_context = context_for(17)
    assert "=== Hop 2" in q18_context
    assert q18_context.count("-->") == 4
    assert "Loi 96-21 art. 9 --modifies--> loi 90-11 art. 73-4" in q18_context

    q24_context = context_for(23)
    assert q24_context.count("-->") == 3
    assert "Article 23 (loi 90-11): statut = repealed" in q24_context
    assert "Loi 97-03 art. 8 --repeals--> loi 90-11 art. 23" in q24_context
    assert not any(
        line.startswith("Article 141 ") or line.startswith("Article 142 ")
        for line in q24_context.splitlines()
    )


def test_both_prompts_define_supported_scope_and_insufficient_sources():
    rag_system = graph.build_rag_messages("Question", [])[0]["content"]
    graphrag_system = graph.build_graphrag_messages(
        "Question", [], "(aucun contexte)"
    )[0]["content"]

    for prompt in (rag_system, graphrag_system):
        assert "__HORS_CONTEXTE__" in prompt
        assert "connaissances juridiques externes" in prompt
        assert "sources disponibles ne" in prompt
        assert "droit du travail algérien" in prompt


def test_dry_run_without_api_key_and_without_call_llm(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(
        graph,
        "call_llm",
        lambda *args, **kwargs: pytest.fail("call_llm must not run in dry-run"),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["graph_rag_compare.py", "--dry-run", "--questions", "0", "29"],
    )

    graph.main()


def test_live_loads_root_env_without_exposing_api_key(
    monkeypatch, tmp_path, capsys
):
    secret = "test-key-not-for-output"
    root = tmp_path / "project"
    root.mkdir()
    (root / ".env").write_text(
        f"GROQ_API_KEY={secret}\n",
        encoding="utf-8",
    )
    output_path = root / "data" / "search" / "graphrag_live_results.json"
    load_calls = []
    run_calls = []

    def fake_load_dotenv(dotenv_path):
        load_calls.append(dotenv_path)
        assert dotenv_path == root / ".env"
        value = Path(dotenv_path).read_text(encoding="utf-8").split("=", 1)[1]
        monkeypatch.setenv("GROQ_API_KEY", value.strip())

    def fake_run_comparison(selected, dry_run, progress_path=None, model=None):
        run_calls.append((selected, dry_run, progress_path, model))
        return []

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setitem(
        sys.modules,
        "dotenv",
        types.SimpleNamespace(load_dotenv=fake_load_dotenv),
    )
    monkeypatch.setattr(graph, "ROOT", root)
    monkeypatch.setattr(graph, "OUTPUT_PATH", output_path)
    monkeypatch.setattr(graph, "run_comparison", fake_run_comparison)
    monkeypatch.setattr(graph, "print_summary", lambda results: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["graph_rag_compare.py", "--questions", "0"],
    )

    graph.main()

    assert load_calls == [root / ".env"]
    assert run_calls == [([0], False, output_path.resolve(), graph.DEFAULT_MODEL)]
    output = capsys.readouterr().out
    assert secret not in output


def test_live_reports_missing_key_without_exposing_a_value(
    monkeypatch, tmp_path, capsys
):
    root = tmp_path / "project"
    root.mkdir()
    (root / ".env").write_text("NO_API_KEY=present\n", encoding="utf-8")

    def fake_load_dotenv(dotenv_path):
        assert dotenv_path == root / ".env"

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setitem(
        sys.modules,
        "dotenv",
        types.SimpleNamespace(load_dotenv=fake_load_dotenv),
    )
    monkeypatch.setattr(graph, "ROOT", root)
    monkeypatch.setattr(
        graph,
        "OUTPUT_PATH",
        root / "data" / "search" / "graphrag_live_results.json",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["graph_rag_compare.py", "--questions", "0"],
    )

    with pytest.raises(SystemExit) as exc_info:
        graph.main()

    assert exc_info.value.code == 1
    output = capsys.readouterr().out
    assert "GROQ_API_KEY is not set" in output


def test_live_output_refuses_to_overwrite_existing_file(tmp_path):
    output_path = tmp_path / "graphrag_live_results.json"
    output_path.write_text("previous results", encoding="utf-8")

    with pytest.raises(FileExistsError):
        graph.initialize_live_output(output_path)

    assert output_path.read_text(encoding="utf-8") == "previous results"


def test_default_live_output_path_is_unchanged():
    assert graph.OUTPUT_PATH == (
        graph.ROOT / "eval" / "graphrag_results_full.json"
    )


def test_output_option_passes_custom_path_to_progressive_runner(
    monkeypatch, tmp_path
):
    output_path = tmp_path / "custom" / "results.json"
    run_calls = []

    def fake_run_comparison(selected, dry_run, progress_path=None, model=None):
        run_calls.append((selected, dry_run, progress_path, model))
        return []

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setattr(graph, "run_comparison", fake_run_comparison)
    monkeypatch.setattr(graph, "print_summary", lambda results: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "graph_rag_compare.py",
            "--questions",
            "1",
            "--output",
            str(output_path),
        ],
    )

    graph.main()

    assert run_calls == [
        ([1], False, output_path.resolve(), graph.DEFAULT_MODEL)
    ]


def test_output_option_refuses_existing_custom_path(
    monkeypatch, tmp_path, capsys
):
    output_path = tmp_path / "existing-results.json"
    output_path.write_text("previous results", encoding="utf-8")
    monkeypatch.setattr(
        graph,
        "run_comparison",
        lambda *args, **kwargs: pytest.fail(
            "existing output must be refused before running"
        ),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["graph_rag_compare.py", "--output", str(output_path)],
    )

    with pytest.raises(SystemExit) as exc_info:
        graph.main()

    assert exc_info.value.code == 1
    assert "refusing to overwrite" in capsys.readouterr().out
    assert output_path.read_text(encoding="utf-8") == "previous results"


def test_model_default_and_diagnostic_override_guard(monkeypatch):
    assert graph.DEFAULT_MODEL == "openai/gpt-oss-120b"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "graph_rag_compare.py",
            "--dry-run",
            "--questions",
            "0",
            "--model",
            "another-model",
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        graph.main()

    assert exc_info.value.code == 2


def test_model_override_is_only_allowed_for_diagnostic_runs(monkeypatch):
    observed = []
    monkeypatch.setattr(
        graph,
        "run_comparison",
        lambda selected, dry_run, progress_path=None, model=None: (
            observed.append(model) or []
        ),
    )
    monkeypatch.setattr(graph, "print_summary", lambda results: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "graph_rag_compare.py",
            "--dry-run",
            "--questions",
            "0",
            "--model",
            "diagnostic-model",
            "--allow-diagnostic-model",
        ],
    )

    graph.main()

    assert observed == ["diagnostic-model"]


def test_call_llm_returns_finish_reason_and_uses_configured_token_limit(
    monkeypatch,
):
    observed = {}

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=self.create)
            )

        def create(self, **kwargs):
            observed.update(kwargs)
            return types.SimpleNamespace(
                choices=[
                    types.SimpleNamespace(
                        message=types.SimpleNamespace(content="partial"),
                        finish_reason="length",
                    )
                ]
            )

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setitem(
        sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq)
    )

    assert graph.call_llm([], model="diagnostic-model") == ("partial", "length")
    assert observed["model"] == "diagnostic-model"
    assert graph.MAX_COMPLETION_TOKENS == 3000
    assert observed["max_tokens"] == graph.MAX_COMPLETION_TOKENS


def test_call_llm_rejects_malformed_response_safely(monkeypatch):
    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(
                    create=lambda **kwargs: types.SimpleNamespace(choices=[])
                )
            )

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setitem(
        sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq)
    )

    with pytest.raises(graph.GroqRequestError) as exc_info:
        graph.call_llm([])

    assert exc_info.value.exception_type == "MalformedResponse"
    assert exc_info.value.status_code is None


def test_call_llm_uses_fixed_model_timeout_and_retries_transient_error(
    monkeypatch,
):
    calls = []
    delays = []

    class APITimeoutError(Exception):
        pass

    class FakeGroq:
        def __init__(self, **kwargs):
            calls.append(("init", kwargs))
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=self.create)
            )

        def create(self, **kwargs):
            calls.append(("create", kwargs))
            if sum(call[0] == "create" for call in calls) < graph.MAX_API_ATTEMPTS:
                raise APITimeoutError("temporary timeout")
            return types.SimpleNamespace(
                choices=[
                    types.SimpleNamespace(
                        message=types.SimpleNamespace(content="answer"),
                        finish_reason="stop",
                    )
                ]
            )

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setitem(
        sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq)
    )
    monkeypatch.setattr(graph.time, "sleep", delays.append)

    assert graph.call_llm([]) == ("answer", "stop")
    init_kwargs = calls[0][1]
    request_kwargs = calls[1][1]
    assert init_kwargs["timeout"] == graph.HTTP_TIMEOUT_SECONDS
    assert init_kwargs["max_retries"] == 0
    assert request_kwargs["model"] == "openai/gpt-oss-120b"
    assert request_kwargs["max_tokens"] == graph.MAX_COMPLETION_TOKENS
    assert sum(call[0] == "create" for call in calls) == graph.MAX_API_ATTEMPTS
    assert delays == [
        graph.BASE_RETRY_DELAY_SECONDS,
        graph.BASE_RETRY_DELAY_SECONDS * 2,
        graph.BASE_RETRY_DELAY_SECONDS * 4,
        graph.BASE_RETRY_DELAY_SECONDS * 8,
        graph.BASE_RETRY_DELAY_SECONDS * 16,
    ]


def test_call_llm_does_not_retry_permanent_errors_or_expose_api_key(
    monkeypatch, capsys
):
    secret = "test-secret-value"
    calls = []

    class PermanentAPIError(Exception):
        status_code = 401

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=self.create)
            )

        def create(self, **kwargs):
            calls.append(kwargs)
            raise PermanentAPIError(
                f"invalid credential {secret}; Authorization: Bearer {secret}; "
                f'"x-api-key": "{secret}"'
            )

    monkeypatch.setenv("GROQ_API_KEY", secret)
    monkeypatch.setitem(
        sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq)
    )

    with pytest.raises(graph.GroqRequestError) as exc_info:
        graph.call_llm([])

    assert len(calls) == 1
    assert secret not in str(exc_info.value)
    assert exc_info.value.exception_type == "PermanentAPIError"
    assert exc_info.value.status_code == 401
    assert "[REDACTED]" in str(exc_info.value)
    assert secret not in capsys.readouterr().out


@pytest.mark.parametrize("status_code", [429, 503])
def test_call_llm_retries_rate_limit_and_server_errors(
    monkeypatch, status_code
):
    calls = []
    delays = []

    class TemporaryAPIError(Exception):
        def __init__(self):
            self.status_code = status_code

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=self.create)
            )

        def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise TemporaryAPIError()
            return types.SimpleNamespace(
                choices=[
                    types.SimpleNamespace(
                        message=types.SimpleNamespace(content="answer"),
                        finish_reason="stop",
                    )
                ]
            )

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setitem(
        sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq)
    )
    monkeypatch.setattr(graph.time, "sleep", delays.append)

    assert graph.call_llm([]) == ("answer", "stop")
    assert len(calls) == 2
    assert delays == [graph.BASE_RETRY_DELAY_SECONDS]


def test_call_llm_respects_retry_after_header(monkeypatch):
    calls = []
    delays = []

    class RateLimitError(Exception):
        status_code = 429
        response = types.SimpleNamespace(headers={"Retry-After": "17"})

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=self.create)
            )

        def create(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise RateLimitError()
            return types.SimpleNamespace(
                choices=[
                    types.SimpleNamespace(
                        message=types.SimpleNamespace(content="answer"),
                        finish_reason="stop",
                    )
                ]
            )

    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setitem(
        sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq)
    )
    monkeypatch.setattr(graph.time, "sleep", delays.append)

    assert graph.call_llm([]) == ("answer", "stop")
    assert delays == [17.0]


def test_live_run_continues_after_question_error_and_saves_progressively(
    monkeypatch, tmp_path
):
    questions = [
        {"question": f"Question {index}", "lang": "fr"}
        for index in range(30)
    ]
    details = [
        {"question": question["question"], f"{graph.RETRIEVAL}_top_k": []}
        for question in questions
    ]
    monkeypatch.setattr(graph, "load_questions", lambda: questions)
    monkeypatch.setattr(graph, "load_chunks", lambda: {})
    monkeypatch.setattr(
        graph, "load_search_results", lambda: {"details": details}
    )
    monkeypatch.setattr(graph, "load_relations", lambda: [])
    monkeypatch.setattr(graph, "load_versions", lambda: [])
    api_calls = []

    def fake_call_llm(messages, model=graph.DEFAULT_MODEL):
        api_calls.append(messages)
        graph.API_CALL_COUNT += 1
        if len(api_calls) == 3:
            raise graph.GroqRequestError("simulated transient failure")
        if len(api_calls) == 6:
            return "", "stop"
        if len(api_calls) == 8:
            return "truncated text", "length"
        return "completed answer", "stop"

    monkeypatch.setattr(graph, "call_llm", fake_call_llm)
    output_path = tmp_path / "graphrag_live_results.json"

    results = graph.run_comparison(
        graph.SELECTED, dry_run=False, progress_path=output_path
    )

    saved_results = json.loads(output_path.read_text(encoding="utf-8"))
    assert len(api_calls) == 60
    assert len(results) == 30
    assert len(saved_results) == 30
    assert results[0]["status"] == "completed"
    assert results[0]["rag_status"] == "completed"
    assert results[0]["graphrag_status"] == "completed"
    assert results[0]["rag_finish_reason"] == "stop"
    assert results[0]["graphrag_finish_reason"] == "stop"
    assert results[0]["model"] == graph.DEFAULT_MODEL
    assert results[0]["api_calls"] == 2
    assert results[1]["status"] == "error"
    assert "RAG-only: simulated transient failure" in results[1]["error"]
    assert results[1]["rag_answer"] is None
    assert results[1]["graphrag_answer"] == "completed answer"
    assert results[1]["rag_status"] == "error"
    assert results[1]["graphrag_status"] == "completed"
    assert results[1]["rag_error"]["exception_type"] == "GroqRequestError"
    assert results[1]["api_calls"] == 2
    assert results[2]["status"] == "error"
    assert results[2]["rag_answer"] == "completed answer"
    assert results[2]["graphrag_answer"] == ""
    assert results[2]["rag_status"] == "completed"
    assert results[2]["graphrag_status"] == "error"
    assert results[2]["graphrag_finish_reason"] == "stop"
    assert "empty answer" in results[2]["error"]
    assert results[2]["api_calls"] == 2
    assert results[3]["status"] == "truncated"
    assert results[3]["rag_status"] == "completed"
    assert results[3]["graphrag_status"] == "truncated"
    assert results[3]["graphrag_finish_reason"] == "length"
    assert results[3]["model"] == graph.DEFAULT_MODEL
    assert graph.API_CALL_COUNT == 60


def test_annotated_out_of_scope_questions_return_marker_without_api_calls(
    monkeypatch, capsys
):
    monkeypatch.setattr(
        graph,
        "call_llm",
        lambda *args, **kwargs: pytest.fail(
            "annotated out-of-scope questions must not call the API"
        ),
    )

    results = graph.run_comparison([26, 27, 28, 29], dry_run=False)

    assert len(results) == 4
    assert all(result["status"] == "out_of_scope" for result in results)
    assert all(result["rag_status"] == "out_of_scope" for result in results)
    assert all(result["graphrag_status"] == "out_of_scope" for result in results)
    assert all(
        result["rag_answer"] == graph.OUT_OF_SCOPE_SENTINEL
        and result["graphrag_answer"] == graph.OUT_OF_SCOPE_SENTINEL
        for result in results
    )
    assert all(result["api_calls"] == 0 for result in results)
    assert all(
        "contexte juridique ignoré" in result["graph_context"]
        for result in results
    )
    assert graph.API_CALL_COUNT == 0
    assert "sans appel API" in capsys.readouterr().out


def test_main_out_of_scope_selection_skips_key_and_saves_marker(
    monkeypatch, tmp_path
):
    output_path = tmp_path / "out-of-scope.json"
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(
        graph,
        "call_llm",
        lambda *args, **kwargs: pytest.fail(
            "out-of-scope selection must not call Groq"
        ),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "graph_rag_compare.py",
            "--questions",
            "26",
            "27",
            "28",
            "29",
            "--output",
            str(output_path),
        ],
    )

    graph.main()

    saved_results = json.loads(output_path.read_text(encoding="utf-8"))
    assert len(saved_results) == 4
    assert all(result["status"] == "out_of_scope" for result in saved_results)
    assert all(
        result["rag_answer"] == graph.OUT_OF_SCOPE_SENTINEL
        and result["graphrag_answer"] == graph.OUT_OF_SCOPE_SENTINEL
        for result in saved_results
    )
    assert all(result["api_calls"] == 0 for result in saved_results)


@pytest.mark.parametrize(
    ("answer", "finish_reason", "expected_status"),
    [
        ("valid response", "stop", "completed"),
        ("partial response", "length", "truncated"),
        ("", "stop", "error"),
        ("   ", "stop", "error"),
    ],
)
def test_completion_status_uses_finish_reason_and_nonempty_content(
    answer, finish_reason, expected_status
):
    assert graph._completion_status(answer, finish_reason) == expected_status


def test_final_summary_reports_status_call_count_and_output_path(
    monkeypatch, capsys, tmp_path
):
    monkeypatch.setattr(graph, "API_CALL_COUNT", 7)
    output_path = tmp_path / "graphrag_live_results.json"

    graph.print_run_summary(
        [
            {
                "rag_status": "completed",
                "graphrag_status": "completed",
                "rag_answer": "RAG answer",
                "graphrag_answer": "GraphRAG answer",
            },
            {
                "rag_status": "completed",
                "graphrag_status": "error",
                "rag_answer": "RAG answer",
                "graphrag_answer": None,
            },
            {
                "rag_status": "error",
                "graphrag_status": "completed",
                "rag_answer": None,
                "graphrag_answer": "GraphRAG answer",
            },
            {
                "rag_status": "error",
                "graphrag_status": "error",
                "rag_answer": None,
                "graphrag_answer": None,
            },
        ],
        output_path,
    )

    output = capsys.readouterr().out
    assert "RAG et GraphRAG réussis : 1" in output
    assert "RAG réussi / GraphRAG échoué : 1" in output
    assert "GraphRAG réussi / RAG échoué : 1" in output
    assert "RAG et GraphRAG échoués : 1" in output
    assert "RAG : completed=2, truncated=0, empty=2" in output
    assert "GraphRAG : completed=2, truncated=0, empty=2" in output
    assert f"Modèle : {graph.DEFAULT_MODEL}" in output
    assert "Nombre d'appels API : 7" in output
    assert str(output_path) in output


def test_final_summary_counts_truncated_and_empty_pipeline_answers(
    monkeypatch, capsys, tmp_path
):
    monkeypatch.setattr(graph, "API_CALL_COUNT", 2)

    graph.print_run_summary(
        [
            {
                "rag_status": "truncated",
                "graphrag_status": "completed",
                "rag_answer": "partial",
                "graphrag_answer": "complete",
            }
        ],
        tmp_path / "results.json",
    )

    output = capsys.readouterr().out
    assert "RAG : completed=0, truncated=1, empty=0" in output
    assert "GraphRAG : completed=1, truncated=0, empty=0" in output


def test_final_summary_reports_out_of_scope_separately(
    monkeypatch, capsys, tmp_path
):
    graph.print_run_summary(
        [
            {
                "status": "out_of_scope",
                "rag_status": "out_of_scope",
                "graphrag_status": "out_of_scope",
                "rag_answer": graph.OUT_OF_SCOPE_SENTINEL,
                "graphrag_answer": graph.OUT_OF_SCOPE_SENTINEL,
            }
        ],
        tmp_path / "results.json",
    )

    output = capsys.readouterr().out
    assert "RAG et GraphRAG réussis : 0" in output
    assert "RAG et GraphRAG échoués : 0" in output
    assert "Refus hors périmètre explicites : 1" in output
