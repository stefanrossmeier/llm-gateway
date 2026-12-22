"""Private diagnostics survive process/restart boundaries without changing accounting."""

import json
import os
from datetime import UTC, datetime, timedelta

import pytest
from test_engine import ProviderDouble, configured
from test_ledger import request
from test_provider_process import prepared

from llm_gateway.providers.process import OwnedProviderProcess
from llm_gateway.providers.runtime import ProviderFailure
from llm_gateway.storage.diagnostics import read_diagnostic, retain_diagnostic
from llm_gateway.storage.sqlite import StoreError

pytestmark = pytest.mark.offline
RECEIPT = "a" * 32
NOW = datetime(2026, 12, 14, tzinfo=UTC)
DIAGNOSTIC = {"http_status": 400, "error": {"message": "invalid tool filter"}}


def save(root, receipt=RECEIPT, diagnostic=None, now=NOW):
    retain_diagnostic(
        root,
        receipt,
        diagnostic if diagnostic is not None else DIAGNOSTIC,
        project_id="fixture",
        request_id="request",
        trace_id="trace",
        config_digest="0" * 64,
        ttl_seconds=60,
        now=now,
    )


def test_retention_is_private_expiring_and_prunes_only_diagnostics(tmp_path):
    tmp_path.chmod(0o700)
    save(tmp_path)
    record = read_diagnostic(tmp_path, RECEIPT, now=NOW)
    assert record["diagnostic"] == DIAGNOSTIC
    assert (tmp_path / "diagnostics").stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "diagnostics" / (RECEIPT + ".json")).stat().st_mode & 0o777 == 0o600
    with pytest.raises(StoreError, match="expired"):
        read_diagnostic(tmp_path, RECEIPT, now=NOW + timedelta(seconds=61))
    marker = tmp_path / "ledger-marker"
    marker.write_text("unchanged")
    save(tmp_path, "b" * 32, now=NOW + timedelta(seconds=61))
    assert not (tmp_path / "diagnostics" / (RECEIPT + ".json")).exists()
    assert marker.read_text() == "unchanged"


def test_diagnostics_reject_unsafe_paths_permissions_sizes_and_identity(tmp_path):
    tmp_path.chmod(0o700)
    with pytest.raises(StoreError, match="receipt_invalid"):
        save(tmp_path, "../escape")
    with pytest.raises(StoreError, match="size_limit"):
        save(tmp_path, diagnostic={"oversize": "x" * 40000})
    save(tmp_path)
    path = tmp_path / "diagnostics" / (RECEIPT + ".json")
    path.chmod(0o644)
    with pytest.raises(StoreError, match="not_private"):
        read_diagnostic(tmp_path, RECEIPT, now=NOW)
    path.chmod(0o600)
    record = json.loads(path.read_text())
    record["receipt_id"] = "b" * 32
    path.write_text(json.dumps(record))
    with pytest.raises(StoreError, match="identity_mismatch"):
        read_diagnostic(tmp_path, RECEIPT, now=NOW)
    path.unlink()
    os.mkfifo(path, 0o600)
    with pytest.raises(StoreError, match="not_private"):
        read_diagnostic(tmp_path, RECEIPT, now=NOW)
    path.unlink()
    path.symlink_to(tmp_path / "target")
    with pytest.raises(OSError):
        read_diagnostic(tmp_path, RECEIPT, now=NOW)


def test_worker_failure_protocol_preserves_private_diagnostic(tmp_path, monkeypatch):
    import llm_gateway.providers.process as process

    monkeypatch.setattr(
        process,
        "run_worker",
        lambda *a, **k: {
            "error": "provider_http_400",
            "dispatched": True,
            "diagnostic": DIAGNOSTIC,
        },
    )
    call, provider = prepared()
    with pytest.raises(ProviderFailure) as caught:
        OwnedProviderProcess(tmp_path).invoke(call, provider)
    assert caught.value.diagnostic == DIAGNOSTIC
    assert str(caught.value) == "provider_http_400"


@pytest.mark.parametrize("retained,broken", [(True, False), (False, False), (True, True)])
def test_engine_settles_then_retains_privately_or_reports_capture_failure(
    tmp_path,
    monkeypatch,
    retained,
    broken,
):
    def mutate(data):
        data["evidence_policy"] = {"retain_results": retained, "result_ttl_seconds": 3600}

    failure = ProviderFailure("provider_http_400", dispatched=True, diagnostic=DIAGNOSTIC)
    provider = ProviderDouble(failure=failure)
    engine, authority, _ = configured(tmp_path, provider=provider, mutate=mutate)
    if broken:
        import llm_gateway.service.engine as module

        def fail(*args, **kwargs):
            raise OSError("private storage unavailable")

        monkeypatch.setattr(module, "retain_diagnostic", fail)
    result = engine.run(authority, request())
    receipt = result.receipts[0]
    assert receipt.reconciliation_required and receipt.measured_usd is None
    assert receipt.protected_debit_usd > 0
    assert "invalid tool filter" not in result.model_dump_json()
    if retained and not broken:
        assert result.provider_metadata["provider_diagnostic_receipt_id"] == receipt.receipt_id
        record = read_diagnostic(engine.store.root, receipt.receipt_id)
        assert record["request_id"] == result.request_id
        assert record["diagnostic"] == DIAGNOSTIC
    elif broken:
        assert result.provider_metadata["provider_diagnostic_status"] == "persistence_failed"
    else:
        assert not (engine.store.root / "diagnostics").exists()
    assert len(provider.calls) == 1


def test_operator_cli_reads_without_inference_or_state_lease(tmp_path, capsys):
    from llm_gateway.service.cli import main

    tmp_path.chmod(0o700)
    save(tmp_path, now=datetime.now(UTC))
    assert main(["diagnostics", "--state-dir", str(tmp_path), "--receipt-id", RECEIPT]) == 0
    assert json.loads(capsys.readouterr().out)["diagnostic"] == DIAGNOSTIC
    assert main(["diagnostics", "--state-dir", str(tmp_path), "--receipt-id", "../bad"]) == 2
    assert "diagnostic_unavailable" in capsys.readouterr().err


@pytest.mark.parametrize("broken", [False, True])
def test_http_failure_exposes_capture_status_but_no_private_error(tmp_path, monkeypatch, broken):
    from fastapi.testclient import TestClient
    from test_config import private_file

    from llm_gateway.service.api import create_app

    token = private_file(tmp_path, "operator.token", "a" * 48)

    def mutate(data):
        data["access"] = {
            "principals": {
                "owner": {
                    "token_file": str(token),
                    "aliases": ["summary"],
                    "operations": ["chat"],
                    "permissions": ["infer", "receipts:own"],
                    "run_id": "run-one",
                }
            }
        }
        data["evidence_policy"] = {"retain_results": True, "result_ttl_seconds": 3600}

    provider = ProviderDouble(
        failure=ProviderFailure(
            "provider_http_400",
            dispatched=True,
            diagnostic=DIAGNOSTIC,
        )
    )
    engine, _, _ = configured(tmp_path, provider=provider, mutate=mutate)
    if broken:
        import llm_gateway.service.engine as module

        def fail(*args, **kwargs):
            raise OSError("private diagnostic storage error")

        monkeypatch.setattr(module, "retain_diagnostic", fail)
    with TestClient(create_app(engine)) as client:
        response = client.post(
            "/v1/inferences",
            json=request().model_dump(mode="json"),
            headers={"Authorization": "Bearer " + "a" * 48},
        )
        assert response.status_code == 502
        assert response.headers["x-gateway-diagnostic-status"] == (
            "persistence_failed" if broken else "retained"
        )
        assert response.headers["x-gateway-receipt-id"] == response.json()["error"]["receipt_id"]
        assert "invalid tool filter" not in response.text
