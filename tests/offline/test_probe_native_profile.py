import base64
import hashlib
import io
import json
import runpy
import subprocess
import sys
import tarfile

import pytest


@pytest.fixture
def image_archive(tmp_path):
    config = {
        "architecture": "amd64",
        "os": "linux",
        "rootfs": {"diff_ids": ["sha256:layer"]},
        "config": {"Env": ["A=B"], "Entrypoint": ["python"]},
    }
    raw = json.dumps(config).encode()
    path = tmp_path / "image.tar"
    with tarfile.open(path, "w") as archive:
        for name, content in (
            ("manifest.json", json.dumps([{"Config": "config.json"}]).encode()),
            ("config.json", raw),
        ):
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return path, raw


def test_archive_identity_matches_scan(image_archive):
    path, raw = image_archive
    probe = runpy.run_path("scripts/probe_native_profile.py")
    checker = runpy.run_path("scripts/check_image_advisories.py")
    target = {
        "config": base64.b64encode(raw).decode(),
        "imageID": "sha256:" + hashlib.sha256(raw).hexdigest(),
        "architecture": "amd64",
    }
    assert probe["archive_runtime_identity"](path, "x86_64") == checker["runtime_identity"](target)


def test_archive_architecture_mismatch_rejected(image_archive, monkeypatch, tmp_path):
    path, _ = image_archive
    output = tmp_path / "profile.json"
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(
            command, 0, stdout='NATIVE_PROFILE {"architecture": "aarch64"}\n'
        )

    def fake_check_output(command, **kwargs):
        if command[1] == "inspect":
            return json.dumps([{"Image": "sha256:loaded"}])
        return json.dumps(
            [{"Architecture": "arm64", "Os": "linux", "RootFS": {"Layers": []}, "Config": {}}]
        )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "probe_native_profile.py",
            "--image",
            "example:local",
            "--archive",
            str(path),
            "--output",
            str(output),
        ],
    )
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(subprocess, "check_output", fake_check_output)
    with pytest.raises(SystemExit, match="archive architecture differs"):
        runpy.run_path("scripts/probe_native_profile.py", run_name="__main__")
    assert not output.exists()
    assert commands[-1][:3] == ["docker", "rm", "-f"]


@pytest.mark.parametrize("platform", [None, "linux/arm64"])
def test_native_probe_passes_optional_platform_to_docker(monkeypatch, platform):
    commands = []

    def fake_run(command, **kwargs):
        commands.append((command, kwargs))
        return subprocess.CompletedProcess(command, 1)

    args = ["probe_native_profile.py", "--image", "example:local"]
    if platform:
        args.extend(["--platform", platform])
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(SystemExit, match="Native profile probe failed"):
        runpy.run_path("scripts/probe_native_profile.py", run_name="__main__")

    command, options = commands[0]
    assert command[:3] == ["docker", "run", "--pull=never"]
    if platform:
        assert command[3:5] == ["--platform", platform]
    else:
        assert "--platform" not in command
    assert options["timeout"] == (600 if platform else 90)
    assert command[command.index("--network") + 1] == "none"
    assert "--read-only" in command
    assert command[command.index("--cap-drop") + 1] == "ALL"
    assert command[command.index("--security-opt") + 1] == "no-new-privileges"
    assert commands[1][0][:3] == ["docker", "rm", "-f"]
