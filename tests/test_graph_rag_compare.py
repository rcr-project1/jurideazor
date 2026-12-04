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
    assert observed["max_tokens"] == 2048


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
        {"question": question["question"], "hybrid_top_k": []}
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
