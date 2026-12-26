"""Fail before installation when the frozen graph lacks matching review evidence."""

import hashlib
import json
import re
import tomllib
from pathlib import Path


def check(root):
    raw = (root / "uv.lock").read_bytes()
    lock_sha256 = hashlib.sha256(raw).hexdigest()
    evidence = root / "docs/evidence"
    reviews = sorted(
        (
            path
            for path in evidence.glob("dependency-review-*.json")
            if re.fullmatch(r"dependency-review-\d{4}-\d{2}-\d{2}(?:-a\d+)?\.json", path.name)
        ),
        key=lambda path: path.name,
        reverse=True,
    )
    report = None
    for path in reviews:
        candidate = json.loads(path.read_text())
        if candidate.get("lock_sha256") == lock_sha256:
            report = candidate
            break
    if report is None:
        raise SystemExit("Frozen dependency approval missing or mismatched; review before install")

    expected = {
        (p["name"], p["version"])
        for p in tomllib.loads(raw.decode())["package"]
        if "registry" in p["source"]
    }
    reviewed = {(p["name"], p["version"]) for p in report["packages"]}
    if (
        report["automated_findings"]
        or expected != reviewed
        or report["status"] != "no_automated_findings"
    ):
        raise SystemExit("Frozen dependency approval missing or mismatched; review before install")
    print("Frozen graph matches reviewed artifact/advisory evidence")


if __name__ == "__main__":
    check(Path(__file__).resolve().parents[1])
