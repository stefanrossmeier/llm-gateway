import hashlib
import json
import runpy
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.offline
ROOT = Path(__file__).resolve().parents[2]


def test_lock_review_binds_exact_bytes_and_rejects_new_findings(tmp_path):
    check = runpy.run_path(str(ROOT / "scripts/check_lock_approval.py"))["check"]
    evidence = tmp_path / "docs/evidence"
    evidence.mkdir(parents=True)
    review_name = "dependency-review-2026-12-11.json"
    lock_bytes = (ROOT / "uv.lock").read_bytes()
    (tmp_path / "uv.lock").write_bytes(lock_bytes)
    original = json.loads(
        (ROOT / "docs/evidence/dependency-review-2026-11-25.json").read_text()
    )
    original["lock_sha256"] = hashlib.sha256(lock_bytes).hexdigest()
    original["packages"] = [
        {"name": package["name"], "version": package["version"]}
        for package in tomllib.loads(lock_bytes.decode())["package"]
        if "registry" in package["source"]
    ]
    (evidence / review_name).write_text(json.dumps(original))
    (evidence / "dependency-review-2026-11-25.json").write_text(json.dumps(original))
    check(tmp_path)
    (tmp_path / "uv.lock").write_bytes((ROOT / "uv.lock").read_bytes() + b"\n# changed\n")
    with pytest.raises(SystemExit, match="mismatched"):
        check(tmp_path)
    (tmp_path / "uv.lock").write_bytes((ROOT / "uv.lock").read_bytes())
    original["automated_findings"] = [{"synthetic": "unresolved"}]
    (evidence / review_name).write_text(json.dumps(original))
    with pytest.raises(SystemExit, match="mismatched"):
        check(tmp_path)


def test_lock_review_requires_a_dated_review(tmp_path):
    check = runpy.run_path(str(ROOT / "scripts/check_lock_approval.py"))["check"]
    (tmp_path / "uv.lock").write_bytes((ROOT / "uv.lock").read_bytes())
    (tmp_path / "docs/evidence").mkdir(parents=True)
    with pytest.raises(SystemExit, match="missing or mismatched"):
        check(tmp_path)


def test_image_gate_rejects_incomplete_scan_even_when_matches_are_empty(tmp_path):
    check = runpy.run_path(str(ROOT / "scripts/check_image_advisories.py"))["check"]
    path = tmp_path / "scan.json"
    path.write_text("{}")
    with pytest.raises(SystemExit, match="incomplete"):
        check(path)
    path.write_text(
        json.dumps(
            {"descriptor": {"version": "fixture"}, "distro": {"name": "fixture"}, "matches": []}
        )
    )
    with pytest.raises(SystemExit, match="missing or invalid evidence"):
        check(path)
