"""Select a published release only when its exact manifest is already trusted."""

import json
import re
from pathlib import Path

from check_release_assets import manifest


def select(root, releases, tag=None):
    published = [r for r in releases if not r["draft"] and r["published_at"]]
    if tag:
        published = [r for r in published if r["tag_name"] == tag]
    if not published:
        raise ValueError("no published release")
    release = max(published, key=lambda r: r["published_at"])
    tag = release["tag_name"]
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:(?:a|b|rc)[0-9]+)?", tag):
        raise ValueError("invalid release tag")
    if release.get("immutable") is not True:
        raise ValueError("release must be immutable")
    relative = Path("release") / (tag[1:] + ".json")
    data = manifest(root / relative)
    if data["tag"] != tag:
        raise ValueError("release/manifest tag mismatch")
    assessments = [
        name
        for name in data["assets"]
        if re.fullmatch(r"container-candidate-assessment-\d{4}-\d{2}-\d{2}\.json", name)
    ]
    if len(assessments) != 1:
        raise ValueError("release must bind exactly one assessment")
    return {
        "manifest": relative.as_posix(),
        "assessment": assessments[0],
        "commit": data["source_commit"],
        "tag": tag,
    }


if __name__ == "__main__":
    import os
    import subprocess

    pages = json.loads(
        subprocess.check_output(
            ["gh", "api", "--paginate", "--slurp", "repos/stefanrossmeier/llm-gateway/releases"],
            text=True,
            timeout=60,
        )
    )
    selected = select(
        Path(__file__).resolve().parents[1],
        [release for page in pages for release in page],
        os.environ.get("RELEASE_EVENT_TAG"),
    )
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        for key, value in selected.items():
            output.write(f"{key}={value}\n")
    print(json.dumps(selected))
