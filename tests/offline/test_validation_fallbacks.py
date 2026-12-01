"""Failure of an isolated validator must preserve safe, nonexecutable diagnostics."""

import threading

import pytest
from test_provider_runtime import alias

from llm_gateway.config.models import ProviderConfig
from llm_gateway.contracts import CallerLimits, ChatInput, Message, ResponsesInput
from llm_gateway.isolation.process import WorkerFailure
from llm_gateway.providers.preparation import PreparationError
from llm_gateway.service import validation
from llm_gateway.service.validation import ValidationProcess, _decode, _failed_output

pytestmark = pytest.mark.offline


@pytest.mark.parametrize("kind", ["responses", "chat", "malformed", "surrogate"])
def test_fallback_retains_only_well_formed_function_strings(kind):
    if kind == "chat":
        data = ChatInput(messages=[Message(role="user", content="public")])
        payload = {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {"id": "call-one", "function": {"name": "answer", "arguments": "{}"}}
                        ]
                    }
                }
            ]
        }
    else:
        data = ResponsesInput(input="public")
        payload = {
            "output": [
                {
                    "type": "function_call",
                    "call_id": "call-one",
                    "name": "answer",
                    "arguments": "{}",
                }
            ]
        }
        if kind == "malformed":
            payload["output"][0]["arguments"] = 42
        elif kind == "surrogate":
            payload["output"][0]["arguments"] = "\ud800"
    result = _failed_output(payload, data)
    if kind in {"malformed", "surrogate"}:
        assert result.status == "invalid_document" and result.function_calls == []
    else:
        assert result.status == "invalid_tool_arguments"
        assert result.function_calls[0].arguments == "{}"
        assert result.function_calls[0].diagnostic == "validation_resource_limit"
    assert result.metadata["validation_diagnostic"] == "validation_deadline_or_resource_limit"


@pytest.mark.parametrize("fault", ["os", "worker"])
def test_prepare_validation_failure_has_safe_diagnostic_before_provider(
    tmp_path, monkeypatch, fault
):
    process = ValidationProcess(tmp_path)

    def fail(*args, **kwargs):
        if fault == "os":
            raise OSError("private-canary")
        raise WorkerFailure("worker_process_lost", submitted=False)

    monkeypatch.setattr(process, "_run", fail)
    with pytest.raises(PreparationError) as error:
        process.prepare(
            alias(),
            ProviderConfig(kind="openai"),
            ChatInput(messages=[Message(role="user", content="public")]),
            operation_policy=None,
            caller_limits=CallerLimits(),
            remaining=1,
            cancel=threading.Event(),
        )
    assert "private-canary" not in str(error.value)
    assert str(error.value) in {
        "schema_validation_unavailable",
        "schema_validation_worker_process_lost",
    }


def _prepared_response():
    return {
        "prepared": {
            "operation": "chat",
            "provider_kind": "openai",
            "upstream_model": "model",
            "sdk_model": "openai/model",
            "body_json": "{}",
            "timeout_seconds": 1.0,
            "max_output_tokens": None,
            "input_token_bound": 1,
            "byte_limit": 1024,
            "wire_byte_limit": 1024,
        }
    }


def _prepare(process, *, remaining=100):
    return process.prepare(
        alias(),
        ProviderConfig(kind="openai"),
        ChatInput(messages=[Message(role="user", content="public")]),
        operation_policy=None,
        caller_limits=CallerLimits(),
        remaining=remaining,
        cancel=threading.Event(),
    )


def test_worker_timeout_allows_slow_prepare(tmp_path, monkeypatch):
    process = ValidationProcess(tmp_path)
    observed = []

    def run_worker(*args, timeout, **kwargs):
        observed.append(timeout)
        threading.Event().wait(2.5)
        return _prepared_response()

    monkeypatch.setattr(validation, "run_worker", run_worker)
    assert _prepare(process).operation == "chat"
    assert observed == [validation.WORKER_TIMEOUT_SECONDS]
    assert observed[0] > 2.5


def test_prepare_retries_transient_worker_failure_once_and_succeeds(tmp_path, monkeypatch):
    process = ValidationProcess(tmp_path)
    calls = []

    def run(message, *, remaining, cancel):
        calls.append(remaining)
        if len(calls) == 1:
            raise WorkerFailure("worker_deadline_exceeded")
        return _prepared_response()

    monkeypatch.setattr(process, "_run", run)
    assert _prepare(process).operation == "chat"
    assert len(calls) == 2
    assert calls[1] < calls[0]


def test_prepare_exhausts_transient_worker_retries(tmp_path, monkeypatch):
    process = ValidationProcess(tmp_path)
    calls = 0

    def run(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise WorkerFailure("worker_deadline_exceeded")

    monkeypatch.setattr(process, "_run", run)
    with pytest.raises(PreparationError, match="schema_validation_worker_deadline_exceeded"):
        _prepare(process)
    assert calls == 2


def test_prepare_does_not_retry_when_budget_or_failure_code_disallows_it(tmp_path, monkeypatch):
    process = ValidationProcess(tmp_path)
    calls = 0

    def run(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise WorkerFailure("worker_deadline_exceeded")

    monkeypatch.setattr(process, "_run", run)
    with pytest.raises(PreparationError, match="schema_validation_worker_deadline_exceeded"):
        _prepare(process, remaining=validation.WORKER_TIMEOUT_SECONDS - 0.1)
    assert calls == 1


def test_prepare_does_not_retry_nonretryable_worker_failures(tmp_path, monkeypatch):
    process = ValidationProcess(tmp_path)
    for code in (
        "worker_process_lost",
        "worker_input_invalid",
        "worker_input_too_large",
        "worker_platform_unsupported",
        "worker_cancelled",
    ):
        calls = []

        def run(*args, _code=code, _calls=calls, **kwargs):
            _calls.append(_code)
            raise WorkerFailure(_code)

        monkeypatch.setattr(process, "_run", run)
        with pytest.raises(PreparationError, match=f"schema_validation_{code}"):
            _prepare(process)
        assert calls == [code]


def test_normalize_shares_retry_and_failure_fallback(tmp_path, monkeypatch):
    process = ValidationProcess(tmp_path)
    data = ChatInput(messages=[Message(role="user", content="public")])
    calls = []

    def run(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise WorkerFailure("worker_deadline_exceeded")
        return {"output": {"status": "valid", "function_calls": []}}

    monkeypatch.setattr(process, "_run", run)
    result = process.normalize(
        {"choices": []},
        data,
        alias(),
        operation_policy=None,
        remaining=100,
        cancel=threading.Event(),
    )
    assert result.status == "valid"
    assert len(calls) == 2


def test_bad_worker_decode_is_rejected_and_empty_non_tool_fallback_is_safe():
    with pytest.raises(ValueError, match="validation_failed"):
        _decode({"error": "private-canary"})
    from llm_gateway.contracts import EmbeddingsInput

    result = _failed_output({}, EmbeddingsInput(input=["public"]))
    assert result.status == "invalid_document" and result.function_calls == []
    result = _failed_output(
        {"choices": [42]}, ChatInput(messages=[Message(role="user", content="public")])
    )
    assert result.status == "invalid_document" and result.function_calls == []
