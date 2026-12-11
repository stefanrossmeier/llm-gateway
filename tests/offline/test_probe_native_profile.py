import runpy
import subprocess
import sys

import pytest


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
