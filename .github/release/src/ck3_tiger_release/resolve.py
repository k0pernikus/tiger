import os
import sys
from pathlib import Path

from ck3_tiger_release import github
from ck3_tiger_release.source import (
    Head,
    newest_ck3_head,
    patches_digest,
    release_tag,
    supported_game_version,
)

GAME_CONSTANTS_PATH = "ck3-tiger/src/lib.rs"
PATCH_SUFFIX = ".patch"


def _read_patches(directory: Path) -> dict[str, bytes]:
    return {
        path.name: path.read_bytes()
        for path in directory.iterdir()
        if path.suffix == PATCH_SUFFIX
    }


def _source_head(repo: str, requested_branch: str, token: str) -> Head:
    if requested_branch:
        return github.branch_head(repo, requested_branch, token)
    return newest_ck3_head(github.ck3_branch_heads(repo, token))


def main() -> None:
    token = os.environ["GH_TOKEN"]
    source_repo = os.environ["SOURCE_REPO"]
    head = _source_head(source_repo, os.environ["REQUESTED_BRANCH"], token)
    version = supported_game_version(
        github.file_text(source_repo, GAME_CONSTANTS_PATH, head.sha, token)
    )
    patches = _read_patches(Path(os.environ["PATCHES_DIR"]))
    tag = release_tag(head, patches_digest(patches))
    released = github.release_exists(os.environ["GITHUB_REPOSITORY"], tag, token)
    outputs = {
        "branch": head.branch,
        "sha": head.sha,
        "version": version,
        "tag": tag,
        "released": str(released).lower(),
    }
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as file:
        file.writelines(f"{key}={value}\n" for key, value in outputs.items())
    if released:
        sys.stdout.write(f"::notice::{tag} is already released\n")
