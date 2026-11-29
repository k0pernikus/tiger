import os
import sys
from pathlib import Path

from ck3_tiger_release import github
from ck3_tiger_release.source import Head, newest_ck3_head, release_tag


def _source_head(repo: str, requested_branch: str, token: str) -> Head:
    if requested_branch:
        return github.branch_head(repo, requested_branch, token)
    return newest_ck3_head(github.ck3_branch_heads(repo, token))


def main() -> None:
    token = os.environ["GH_TOKEN"]
    head = _source_head(
        os.environ["SOURCE_REPO"], os.environ["REQUESTED_BRANCH"], token
    )
    tag = release_tag(head)
    released = github.release_exists(os.environ["GITHUB_REPOSITORY"], tag, token)
    outputs = {
        "branch": head.branch,
        "sha": head.sha,
        "tag": tag,
        "released": str(released).lower(),
    }
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as file:
        file.writelines(f"{key}={value}\n" for key, value in outputs.items())
    if released:
        sys.stdout.write(f"::notice::{tag} is already released\n")
