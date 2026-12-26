"""Exact, current per-finding evidence must not become a blanket CVE allowlist."""

import base64
import copy
import hashlib
import json
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

pytestmark = pytest.mark.offline
ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 11, 11, 15, tzinfo=UTC)


@pytest.fixture
def evidence(tmp_path):
    module = runpy.run_path(str(ROOT / "scripts/check_image_advisories.py"))
    root = tmp_path / "project"
    (root / "src/llm_gateway").mkdir(parents=True)
    (root / "src/llm_gateway/__init__.py").write_text('"""Synthetic package, never executed."""\n')
    files = [
        "Dockerfile",
        "pyproject.toml",
        "uv.lock",
        "deploy/compose.yaml",
        "deploy/install_security_updates.sh",
        "scripts/probe_native_profile.py",
        "docs/evidence/synthetic.md",
    ]
    reviewed = {}
    for relative in files:
        file = root / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("SYNTHETIC-1 original scoped rationale")
        reviewed[relative] = hashlib.sha256(file.read_bytes()).hexdigest()
    profile = json.loads(
        (ROOT / "docs/evidence/native-profile-arm64-current-2026-11-11.json").read_text()
    )
    profile["sensitive_native_imports"] = []
    profile = {k: profile[k] for k in module["PROFILE_KEYS"] if k in profile}
    config = {
        "architecture": "arm64",
        "os": "linux",
        "rootfs": {"diff_ids": ["sha256:" + "1" * 64]},
        "config": {"User": "10001:10001", "Entrypoint": ["python", "-I"]},
    }
    raw = json.dumps(config).encode()
    target = {
        "config": base64.b64encode(raw).decode(),
        "imageID": "sha256:" + hashlib.sha256(raw).hexdigest(),
        "architecture": "arm64",
        "os": "linux",
    }
    profile.update(
        authored_source_sha256=module["source_digest"](root),
        authored_source_files=1,
        image_runtime_identity_sha256=module["runtime_identity"](target),
    )
    policy = {k: [] for k in module["SCANNER_POLICY_KEYS"]}
    policy.update({"only-fixed": False, "only-notfixed": False, "ignore-wontfix": "", "distro": ""})
    configuration = policy | {"db": {"validate-by-hash-on-start": True, "validate-age": True}}
    component = {
        "namespace": "synthetic:fixture",
        "type": "deb",
        "name": "synthetic",
        "version": "1",
    }
    scan = {
        "source": {"type": "image", "target": target},
        "distro": {"name": "synthetic"},
        "descriptor": {
            "name": "grype",
            "version": "0.121.3",
            "configuration": configuration,
            "timestamp": NOW.isoformat(),
            "db": {"status": {"built": NOW.isoformat(), "valid": True}},
        },
        "matches": [
            {
                "vulnerability": {
                    "id": "SYNTHETIC-1",
                    "namespace": component["namespace"],
                    "severity": "High",
                    "fix": {"state": "fixed", "versions": ["2"]},
                },
                "artifact": {k: component[k] for k in ("type", "name", "version")},
            }
        ],
    }
    assessment = {
        "schema_version": 1,
        "release_applicability_approved": True,
        "reviewed_by": "synthetic offline fixture, no human approval",
        "reviewed_at": (NOW - timedelta(hours=1)).isoformat(),
        "expires_at": (NOW + timedelta(days=1)).isoformat(),
        "scanner_version": "0.121.3",
        "scanner_policy_sha256": module["digest"](policy),
        "distro": scan["distro"],
        "profiles": {"arm64": copy.deepcopy(profile)},
        "reviewed_files": reviewed,
        "findings": [
            {
                "id": "SYNTHETIC-1",
                "source_assessment": "synthetic.md",
                "disposition": "not_affected_restricted_profile",
                "components": [component],
            }
        ],
    }
    return module, root, scan, assessment, profile


def execute(evidence, tmp_path, supplement=None):
    module, root, scan, assessment, profile = evidence
    paths = []
    for name, value in [("scan", scan), ("assessment", assessment), ("profile", profile)]:
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(value))
        paths.append(path)
    module["check"](
        paths[0],
        assessment=paths[1],
        profile=paths[2],
        root=root,
        now=NOW,
        supplement=supplement,
    )


@pytest.fixture
def supplemental_evidence(evidence, tmp_path):
    module, _, scan, approval, _ = evidence
    new = copy.deepcopy(scan["matches"][0])
    new["vulnerability"]["id"] = "SYNTHETIC-2"
    scan["matches"].append(new)
    document = tmp_path / "new-review.md"
    document.write_text("SYNTHETIC-2: synthetic operation unreachable in the exact runtime")
    supplement = {
        "schema_version": 1,
        "release_applicability_approved": True,
        "reviewed_by": "synthetic offline fixture",
        "reviewed_at": NOW.isoformat(),
        "expires_at": approval["expires_at"],
        "base_assessment_sha256": module["digest"](approval),
        "source_assessment": document.name,
        "source_assessment_sha256": hashlib.sha256(document.read_bytes()).hexdigest(),
        "findings": [
            {
                "id": "SYNTHETIC-2",
                "disposition": "not_affected_restricted_profile",
                "components": copy.deepcopy(approval["findings"][0]["components"]),
            }
        ],
    }
    return evidence, tmp_path / "supplement.json", supplement, document


def test_supplement_covers_only_reviewed_new_tuple(supplemental_evidence, tmp_path, capsys):
    evidence, path, supplement, _ = supplemental_evidence
    path.write_text(json.dumps(supplement))
    execute(evidence, tmp_path, path)
    assert json.loads(capsys.readouterr().out)["restricted_profile_dispositions_verified"] == 2
    # Omitting the supplement still rejects the new match and identifies it in the log.
    with pytest.raises(SystemExit, match="SYNTHETIC-2"):
        execute(evidence, tmp_path)


def test_supplement_finding_binds_its_own_source_assessment(
    supplemental_evidence, tmp_path, capsys
):
    evidence, path, supplement, _ = supplemental_evidence
    finding_source = tmp_path / "finding-review.md"
    finding_source.write_text("SYNTHETIC-2: finding-specific scoped rationale")
    supplement["findings"][0]["source_assessment"] = finding_source.name
    supplement["findings"][0]["source_assessment_sha256"] = hashlib.sha256(
        finding_source.read_bytes()
    ).hexdigest()
    path.write_text(json.dumps(supplement))

    execute(evidence, tmp_path, path)

    assert json.loads(capsys.readouterr().out)["restricted_profile_dispositions_verified"] == 2


@pytest.mark.parametrize(
    "bad",
    [
        "unapproved",
        "schema",
        "no_reviewer",
        "base",
        "future",
        "expired",
        "renewal",
        "source_changed",
        "finding_source_changed",
        "source_missing",
        "source_escape",
        "source_symlink",
        "rationale",
        "disposition",
        "duplicate",
        "base_duplicate",
        "new_tuple",
        "base_expired",
        "runtime_changed",
        "build_changed",
        "missing_supplement",
    ],
)
def test_supplement_cannot_weaken_original_gate(supplemental_evidence, tmp_path, bad):
    evidence, path, supplement, document = supplemental_evidence
    module, root, scan, approval, profile = evidence
    if bad == "unapproved":
        supplement["release_applicability_approved"] = False
    elif bad == "schema":
        supplement["schema_version"] = 2
    elif bad == "no_reviewer":
        supplement["reviewed_by"] = ""
    elif bad == "base":
        supplement["base_assessment_sha256"] = "0" * 64
    elif bad == "future":
        supplement["reviewed_at"] = (NOW + timedelta(seconds=1)).isoformat()
    elif bad == "expired":
        supplement["expires_at"] = NOW.isoformat()
    elif bad == "renewal":
        supplement["expires_at"] = (NOW + timedelta(days=2)).isoformat()
    elif bad == "source_changed":
        document.write_text("changed")
    elif bad == "finding_source_changed":
        finding_source = tmp_path / "finding-review.md"
        finding_source.write_text("SYNTHETIC-2: original finding rationale")
        supplement["findings"][0]["source_assessment"] = finding_source.name
        supplement["findings"][0]["source_assessment_sha256"] = hashlib.sha256(
            finding_source.read_bytes()
        ).hexdigest()
        finding_source.write_text("changed")
    elif bad == "source_missing":
        document.unlink()
    elif bad == "source_escape":
        supplement["source_assessment"] = "../new-review.md"
    elif bad == "source_symlink":
        target = tmp_path / "elsewhere.md"
        document.rename(target)
        document.symlink_to(target)
    elif bad == "rationale":
        document.write_text("No advisory rationale")
        supplement["source_assessment_sha256"] = hashlib.sha256(document.read_bytes()).hexdigest()
    elif bad == "disposition":
        supplement["findings"][0]["disposition"] = "ignore_low_severity"
    elif bad == "duplicate":
        supplement["findings"].append(copy.deepcopy(supplement["findings"][0]))
    elif bad == "base_duplicate":
        supplement["findings"][0]["id"] = "SYNTHETIC-1"
        document.write_text("SYNTHETIC-1 duplicate base disposition")
        supplement["source_assessment_sha256"] = hashlib.sha256(document.read_bytes()).hexdigest()
    elif bad == "new_tuple":
        scan["matches"][1]["artifact"]["version"] = "2"
    elif bad == "base_expired":
        approval["expires_at"] = NOW.isoformat()
        supplement["base_assessment_sha256"] = module["digest"](approval)
    elif bad == "runtime_changed":
        profile["effective_uid"] = 0
    elif bad == "build_changed":
        (root / "Dockerfile").write_text("changed")
    if bad != "missing_supplement":
        path.write_text(json.dumps(supplement))
    with pytest.raises(SystemExit, match="evidence rejected"):
        execute(evidence, tmp_path, path)


def test_supplement_requires_original_assessment(evidence, tmp_path):
    module, _, scan, _, _ = evidence
    path = tmp_path / "scan.json"
    path.write_text(json.dumps(scan))
    with pytest.raises(SystemExit, match="supplement requires base"):
        module["check"](path, supplement=path, now=NOW)


def test_exact_review_passes_without_claiming_general_clean_scan(evidence, tmp_path, capsys):
    execute(evidence, tmp_path)
    result = json.loads(capsys.readouterr().out)
    assert result == {
        "raw_matching_advisories": 1,
        "restricted_profile_dispositions_verified": 1,
        "general_clean_scan_claim": False,
    }


@pytest.mark.parametrize(
    "bad",
    [None, "missing_proof", "wrong_hash", "empty_hash", "missing_regression", "unbound_profile"],
)
@pytest.mark.parametrize(
    "advisory,hash_field,regression_field",
    [
        ("CVE-2026-124249", "cookiejar_sha256", "cookie_policy_regression_passed"),
        ("CVE-2026-103995", "http_client_sha256", "http_framing_regression_passed"),
        ("CVE-2026-16052", "http_cookies_sha256", "cookie_attributes_regression_passed"),
    ],
)
def test_backport_requires_exact_hash_and_bound_runtime_regression(
    evidence, tmp_path, bad, advisory, hash_field, regression_field
):
    _, root, scan, approval, profile = evidence
    scan["matches"][0]["vulnerability"]["id"] = advisory
    finding = approval["findings"][0]
    finding.update(id=advisory, disposition="fixed_by_verified_backport")
    proof_hash = "a" * 64
    finding["backport"] = {hash_field: proof_hash}
    profile["runtime_security"] = {
        hash_field: proof_hash,
        regression_field: True,
    }
    approval["profiles"]["arm64"] = copy.deepcopy(profile)
    for relative, content in (
        ("docs/evidence/synthetic.md", advisory + " exact backport rationale"),
        ("scripts/check_runtime_security.py", "synthetic runtime probe source"),
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        approval["reviewed_files"][relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    if bad == "missing_proof":
        finding.pop("backport")
    elif bad == "wrong_hash":
        finding["backport"][hash_field] = "b" * 64
    elif bad == "empty_hash":
        finding["backport"][hash_field] = None
        profile["runtime_security"][hash_field] = None
        approval["profiles"]["arm64"] = copy.deepcopy(profile)
    elif bad == "missing_regression":
        profile["runtime_security"][regression_field] = False
        approval["profiles"]["arm64"] = copy.deepcopy(profile)
    elif bad == "unbound_profile":
        approval["profiles"]["arm64"].pop("runtime_security")
    if bad is None:
        execute(evidence, tmp_path)
    else:
        with pytest.raises(SystemExit, match="backport proof"):
            execute(evidence, tmp_path)


def test_additional_runtime_security_fields_cannot_drift(evidence, tmp_path):
    _, _, _, approval, profile = evidence
    approval["profiles"]["arm64"]["runtime_security"] = {"removed_packages": ["synthetic"]}
    profile["runtime_security"] = {"removed_packages": []}
    with pytest.raises(SystemExit, match="runtime security evidence changed"):
        execute(evidence, tmp_path)


@pytest.mark.parametrize(
    "bad",
    [
        "unapproved",
        "expired",
        "future",
        "long_review",
        "no_reviewer",
        "scanner",
        "filter",
        "approved_filter",
        "hash_validation",
        "age_validation",
        "old_db",
        "invalid_db",
        "old_scan",
        "future_scan",
        "suppressed",
        "distro",
        "not_image",
        "profile",
        "source",
        "build",
        "rationale",
        "disposition",
        "duplicate",
        "config_digest",
        "filesystem",
        "root_uid",
        "capabilities",
        "privileges",
        "writable",
        "inference",
        "new_cve",
        "new_version",
        "new_namespace",
        "new_package",
        "new_type",
    ],
)
def test_changed_missing_stale_or_weaker_evidence_fails_closed(evidence, tmp_path, bad, capsys):
    module, root, scan, approval, profile = evidence
    if bad == "unapproved":
        approval["release_applicability_approved"] = False
    elif bad == "expired":
        approval["expires_at"] = NOW.isoformat()
    elif bad == "future":
        approval["reviewed_at"] = (NOW + timedelta(seconds=1)).isoformat()
    elif bad == "long_review":
        approval["expires_at"] = (NOW + timedelta(days=15)).isoformat()
    elif bad == "no_reviewer":
        approval["reviewed_by"] = ""
    elif bad == "scanner":
        scan["descriptor"]["version"] = "unreviewed"
    elif bad == "filter":
        scan["descriptor"]["configuration"]["ignore"].append({"namespace": "*"})
    elif bad == "approved_filter":
        scan["descriptor"]["configuration"]["only-fixed"] = True
        approval["scanner_policy_sha256"] = module["digest"](
            module["scanner_policy"](scan["descriptor"]["configuration"])
        )
    elif bad.endswith("validation"):
        scan["descriptor"]["configuration"]["db"][
            "validate-by-hash-on-start" if bad == "hash_validation" else "validate-age"
        ] = False
    elif bad == "old_db":
        scan["descriptor"]["db"]["status"]["built"] = (NOW - timedelta(hours=49)).isoformat()
    elif bad == "invalid_db":
        scan["descriptor"]["db"]["status"]["valid"] = False
    elif bad == "old_scan":
        scan["descriptor"]["timestamp"] = (NOW - timedelta(hours=25)).isoformat()
    elif bad == "future_scan":
        scan["descriptor"]["timestamp"] = (NOW + timedelta(minutes=6)).isoformat()
    elif bad == "suppressed":
        scan["ignoredMatches"] = [{"synthetic": "hidden"}]
    elif bad == "distro":
        scan["distro"] = {"name": "other"}
    elif bad == "not_image":
        scan["source"]["type"] = "directory"
    elif bad == "profile":
        profile["native_objects_referencing_libstdcpp"] = []
    elif bad == "source":
        (root / "src/llm_gateway/__init__.py").write_text("changed")
    elif bad == "build":
        (root / "Dockerfile").write_text("changed")
    elif bad == "rationale":
        approval["reviewed_files"].pop("docs/evidence/synthetic.md")
    elif bad == "disposition":
        approval["findings"][0]["disposition"] = "ignore_all_low_severity"
    elif bad == "duplicate":
        approval["findings"].append(copy.deepcopy(approval["findings"][0]))
    elif bad == "config_digest":
        scan["source"]["target"]["imageID"] = "sha256:" + "0" * 64
    elif bad == "filesystem":
        target = scan["source"]["target"]
        config = json.loads(base64.b64decode(target["config"]))
        config["rootfs"]["diff_ids"] = ["sha256:" + "2" * 64]
        raw = json.dumps(config).encode()
        target.update(
            config=base64.b64encode(raw).decode(),
            imageID="sha256:" + hashlib.sha256(raw).hexdigest(),
        )
    elif bad in {"root_uid", "capabilities", "privileges", "writable", "inference"}:
        field, value = {
            "root_uid": ("effective_uid", 0),
            "capabilities": ("effective_capabilities", "1"),
            "privileges": ("no_new_privileges", False),
            "writable": ("read_only_root", False),
            "inference": ("inference_performed", True),
        }[bad]
        profile[field] = value
        approval["profiles"]["arm64"][field] = value
    else:
        match = scan["matches"][0]
        if bad == "new_cve":
            match["vulnerability"]["id"] = "SYNTHETIC-2"
        elif bad == "new_namespace":
            match["vulnerability"]["namespace"] = "other"
        else:
            match["artifact"][
                {"new_version": "version", "new_package": "name", "new_type": "type"}[bad]
            ] = "other"
    with pytest.raises(SystemExit, match="evidence rejected"):
        execute(evidence, tmp_path)
    assert capsys.readouterr().out == ""


def test_assessment_requires_runtime_evidence_and_invalid_json_is_sanitized(tmp_path):
    module = runpy.run_path(str(ROOT / "scripts/check_image_advisories.py"))
    path = tmp_path / "scan.json"
    path.write_text('{"descriptor":{"version":"fixture"},"distro":{"name":"fixture"},"matches":[]}')
    with pytest.raises(SystemExit, match="both assessment"):
        module["check"](path, assessment=path)
    path.write_text('{"private-canary":invalid}')
    with pytest.raises(SystemExit) as error:
        module["check"](path)
    assert "private-canary" not in str(error.value)


def test_default_gate_requires_complete_raw_scan_and_rejects_all_matches(
    evidence, tmp_path, capsys
):
    module, _, scan, _, _ = evidence
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(scan))
    with pytest.raises(SystemExit) as error:
        module["check"](path, now=NOW)
    assert error.value.code == 1
    assert json.loads(capsys.readouterr().out)["unresolved_image_advisories"] == 1
    scan["matches"] = []
    path.write_text(json.dumps(scan))
    module["check"](path, now=NOW)
    assert "no unresolved matching" in capsys.readouterr().out


@pytest.mark.parametrize("kind", ["symlink", "fifo", "oversize"])
def test_gate_reads_only_bounded_regular_evidence_files(tmp_path, kind):
    import os

    module = runpy.run_path(str(ROOT / "scripts/check_image_advisories.py"))
    path = tmp_path / "input"
    if kind == "symlink":
        target = tmp_path / "target"
        target.write_text("private-canary")
        path.symlink_to(target)
    elif kind == "fifo":
        os.mkfifo(path, 0o600)
    else:
        with path.open("wb") as stream:
            stream.truncate(16 * 1024 * 1024 + 1)
    with pytest.raises(SystemExit) as error:
        module["check"](path)
    assert "private-canary" not in str(error.value)


def test_fixable_policy_keeps_unfixed_and_lower_findings_visible(evidence, tmp_path, capsys):
    module, root, scan, assessment, profile = evidence
    scan["matches"][0]["vulnerability"]["fix"] = {"state": "not-fixed", "versions": []}
    extra = copy.deepcopy(scan["matches"][0])
    extra["vulnerability"]["id"] = "UNFIXED"
    scan["matches"].append(extra)
    lower = copy.deepcopy(extra)
    lower["vulnerability"].update(
        id="LOWER", severity="Low", fix={"state": "fixed", "versions": ["2"]}
    )
    scan["matches"].append(lower)
    paths = []
    for name, value in [("scan", scan), ("assessment", assessment), ("profile", profile)]:
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(value))
        paths.append(path)
    result = module["check"](
        paths[0], assessment=paths[1], profile=paths[2], root=root, now=NOW, policy="fixable"
    )
    assert result["raw_matching_advisories"] == 3
    assert result["restricted_profile_dispositions_verified"] == 1
    assert result["unfixed_high_critical"] == 1
    assert result["unfixed_high_critical_dispositioned"] == 1
    assert result["unreviewed_matches"] == 2
    extra["vulnerability"]["fix"] = {"state": "fixed", "versions": ["2"]}
    paths[0].write_text(json.dumps(scan))
    with pytest.raises(SystemExit, match="unreviewed component/advisory"):
        module["check"](
            paths[0], assessment=paths[1], profile=paths[2], root=root, now=NOW, policy="fixable"
        )
