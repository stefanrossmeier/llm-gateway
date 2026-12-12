"""Monitoring follows published artifacts and rejects unknown release identities."""

import json
import runpy
from pathlib import Path

import pytest
from test_release_assets import fixture

pytestmark = pytest.mark.offline
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def selection(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    select = runpy.run_path(str(ROOT / "scripts/select_monitored_release.py"))["select"]
    _, _, _, data = fixture(tmp_path)
    data["assets"]["container-candidate-assessment-2026-12-12.json"] = {
        "sha256": "a" * 64,
        "size": 1,
    }
    directory = tmp_path / "release"
    directory.mkdir()
    (directory / (data["tag"][1:] + ".json")).write_text(json.dumps(data))
    release = {
        "tag_name": data["tag"],
        "draft": False,
        "immutable": True,
        "published_at": "2026-12-12T08:00:00Z",
    }
    return select, tmp_path, data, release


def test_published_prerelease_selected_and_draft_ignored(selection):
    select, root, data, release = selection
    result = select(root, [release, release | {"draft": True, "tag_name": "v9.0.0"}])
    assert result == {
        "manifest": f"release/{data['tag'][1:]}.json",
        "assessment": "container-candidate-assessment-2026-12-12.json",
        "commit": data["source_commit"],
        "tag": data["tag"],
    }


def test_new_published_release_never_falls_back_to_old_manifest(selection):
    select, root, _, release = selection
    new = release | {"tag_name": "v9.0.0", "published_at": "2026-12-13T08:00:00Z"}
    with pytest.raises(FileNotFoundError):
        select(root, [release, new])
    assert select(root, [release, new], release["tag_name"])["tag"] == release["tag_name"]


@pytest.mark.parametrize("tag", ["v1.0.0\ncommit=evil", "../../escape", "main"])
def test_remote_tag_cannot_inject_path_or_actions_output(selection, tag):
    select, root, _, release = selection
    with pytest.raises(ValueError):
        select(root, [release | {"tag_name": tag}])


def test_mutable_missing_and_mismatched_release_rejected(selection):
    select, root, data, release = selection
    with pytest.raises(ValueError, match="immutable"):
        select(root, [release | {"immutable": False}])
    with pytest.raises(ValueError, match="no published"):
        select(root, [release], "v9.0.0")
    path = root / "release" / (release["tag_name"][1:] + ".json")
    data["tag"] = "v9.0.0"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="tag mismatch"):
        select(root, [release])
