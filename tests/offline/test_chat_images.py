"""Image bytes cross the provider boundary only through an opted-in chat alias."""

import json
from copy import deepcopy

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_api import auth
from test_config import private_file, synthetic_config
from test_engine import ProviderDouble, configured
from test_provider_runtime import alias, payload

from llm_gateway.config.models import ProjectConfig, ProviderConfig
from llm_gateway.contracts import ChatInput, ResponsesInput
from llm_gateway.providers.preparation import PreparationError, prepare
from llm_gateway.providers.pricing import reserve_usd
from llm_gateway.providers.runtime import ProviderFailure, ProviderRuntime
from llm_gateway.service.api import create_app

pytestmark = pytest.mark.offline
PNG = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
    "AAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg=="
)
POLICY = {"media_types": ["image/png"], "max_tokens_per_image": 128}


def message(url=PNG, *, role="user", count=1):
    return {
        "role": role,
        "content": [
            {"type": "text", "text": "Describe this test fixture."},
            *[{"type": "image_url", "image_url": {"url": url}} for _ in range(count)],
        ],
    }


@pytest.mark.parametrize(
    "url",
    [
        "https://example.test/fixture.png",
        "file:///tmp/fixture.png",
        "data:image/svg+xml;base64,PHN2Zz4=",
        "data:image/png;base64,AAAA",
        "data:image/png;base64,AAA===",
        "data:image/jpeg;base64,/9j/=",
        PNG.replace("image/png", "image/jpeg"),
        PNG + "\n",
    ],
)
def test_chat_accepts_only_matching_inline_image_data(url):
    with pytest.raises(ValidationError):
        ChatInput(messages=[message(url)])


def test_images_are_for_chat_user_messages_only():
    with pytest.raises(ValidationError, match="user message"):
        ChatInput(messages=[message(role="assistant")])
    with pytest.raises(ValidationError):
        ResponsesInput(input=[message()])


@pytest.mark.parametrize(
    ("policy", "count", "code"),
    [
        (None, 1, "image_input_not_granted"),
        (POLICY, 2, "image_count_limit"),
        ({**POLICY, "media_types": ["image/webp"]}, 1, "image_media_type_not_granted"),
        ({**POLICY, "max_bytes_per_image": 4}, 1, "image_size_limit"),
    ],
)
def test_alias_limits_are_checked_before_preparing_upstream(policy, count, code):
    with pytest.raises(PreparationError, match=code):
        prepare(
            alias(image_input=policy),
            ProviderConfig(kind="openai"),
            ChatInput(messages=[message(count=count)]),
        )


@pytest.mark.parametrize("kind", ["openai", "openrouter", "openai_chat", "generic"])
def test_provider_dispatch_preserves_image_and_reviewed_budget(kind):
    router = kind in {"openrouter", "openai_chat"}
    if kind in {"openai_chat", "generic"}:
        provider = ProviderConfig(
            kind="openai_chat",
            base_url="https://openrouter.ai/api/v1" if router else "https://inference.example/v1",
            credential={"env_var": "FIXTURE_KEY"},
        )
    else:
        provider = ProviderConfig(kind=kind, credential={"env_var": "FIXTURE_KEY"})
    selected = alias(
        model="fixture/model" if router else "fixture",
        image_input={
            **POLICY,
            **(
                {"openrouter": {"only": ["example/us"], "zdr": True, "disable_reasoning": True}}
                if router
                else {}
            ),
        },
    )
    prepared = prepare(selected, provider, ChatInput(messages=[message()]))
    assert prepared.input_token_bound == (
        prepared.wire_byte_limit + selected.pricing.framing_tokens_per_item + 128
    )
    assert reserve_usd(selected, prepared.input_token_bound, prepared.max_output_tokens) > 0
    calls = []

    def send(request):
        calls.append(request)
        body = json.loads(request.content)
        assert request.url.host == provider.base_url.split("/")[2]
        assert body["messages"] == [message()]
        if router:
            assert body["provider"] == {
                "allow_fallbacks": False,
                "require_parameters": True,
                "data_collection": "deny",
                "zdr": True,
                "only": ["example/us"],
                "max_price": {"prompt": 1.0, "completion": 2.0},
            }
            assert body["reasoning"] == {"enabled": False}
        else:
            assert "provider" not in body
        return httpx.Response(200, json=payload("chat"))

    runtime = ProviderRuntime(
        transport_factory=lambda: httpx.MockTransport(send),
        environment={"FIXTURE_KEY": "fixture-secret"},
    )
    assert runtime.invoke(prepared, provider).payload["choices"][0]["message"]["content"] == "ok"
    assert len(calls) == 1


def test_old_jpeg_capability_is_readable_without_granting_new_image_calls():
    config = synthetic_config()
    config["aliases"]["summary"]["capabilities"].append("inline_jpeg")
    with pytest.raises(ValidationError):
        ProjectConfig.model_validate(config)
    legacy = ProjectConfig.model_validate(config, context={"legacy_snapshot": True})
    assert "inline_jpeg" not in legacy.aliases["summary"].capabilities
    assert legacy.aliases["summary"].image_input is None


def test_openrouter_image_settings_cannot_be_applied_to_another_provider():
    config = synthetic_config()
    config["providers"]["router"] = {"kind": "openai"}
    config["aliases"]["summary"]["image_input"] = {**POLICY, "openrouter": {"zdr": True}}
    with pytest.raises(ValidationError, match="requires an OpenRouter provider"):
        ProjectConfig.model_validate(config)


def test_api_keeps_image_opt_in_and_content_retention_separate(tmp_path):
    token = private_file(tmp_path, "image-test.token", "a" * 48)

    def mutate(config):
        prototype = config["aliases"]["summary"]
        prototype["limits"].update(max_input_bytes=4096, max_input_tokens=4096)
        config["aliases"]["vision"] = {**deepcopy(prototype), "image_input": POLICY}
        config["access"]["principals"] = {
            "owner": {
                "token_file": str(token),
                "aliases": ["summary", "vision"],
                "operations": ["chat"],
                "permissions": ["infer", "receipts:own"],
                "run_id": "run-one",
            }
        }
        config["evidence_policy"] = {
            "retain_prompts": True,
            "retain_results": True,
            "cache_enabled": True,
            "result_ttl_seconds": 60,
        }

    provider = ProviderDouble(content="ok")
    engine, _, _ = configured(tmp_path, provider=provider, mutate=mutate)
    with TestClient(create_app(engine)) as client:
        aliases = {
            item["alias"]: item
            for item in client.get("/v1/aliases", headers=auth()).json()["aliases"]
        }
        assert "image_input" in aliases["vision"]["capabilities"]
        assert "image_input" not in aliases["summary"]["capabilities"]
        image_body = {"messages": [message()]}
        blocked = client.post(
            "/v1/chat/completions",
            json={"model": "summary", "request_id": "disabled", **image_body},
            headers=auth(),
        )
        assert blocked.json()["error"]["code"] == "image_input_not_granted"
        assert not provider.calls
        passed = client.post(
            "/v1/chat/completions",
            json={"model": "vision", "request_id": "enabled", **image_body},
            headers=auth(),
        )
        assert passed.status_code == 200 and len(provider.calls) == 1
        replay = client.get("/v1/requests/enabled", headers=auth())
        assert replay.json()["provider_metadata"]["result_available"] is False
        text = client.post(
            "/v1/chat/completions",
            json={
                "model": "vision",
                "request_id": "plain",
                "messages": [
                    {"role": "user", "content": "text-only request"},
                ],
            },
            headers=auth(),
        )
        assert text.status_code == 200
        provider.failure = ProviderFailure(
            "provider_http_400",
            dispatched=True,
            diagnostic={"http_status": 400, "error": {"message": "image response excerpt"}},
        )
        failed = client.post(
            "/v1/chat/completions",
            json={"model": "vision", "request_id": "failed-image", **image_body},
            headers=auth(),
        )
        assert failed.json()["error"]["code"] == "provider_http_400"
        assert not list((engine.store.root / "diagnostics").glob("*.json"))
    with engine.store.connection() as conn:
        for table in ("retained_results", "retained_prompts"):
            assert [
                row["request_id"] for row in conn.execute(f"SELECT request_id FROM {table}")
            ] == ["plain"]
