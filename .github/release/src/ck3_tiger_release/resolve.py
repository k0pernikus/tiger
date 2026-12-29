import json
import os
import sys
from pathlib import Path

from ck3_tiger_release import github
from ck3_tiger_release.source import (
    PLATFORMS,
    Source,
    ck3_heads,
    newest_ck3_head,
    patches_digest,
    release_tag,
    supported_game_version,
    unreleased_builds,
)

GAME_CONSTANTS_PATH = "ck3-tiger/src/lib.rs"
PATCH_SUFFIX = ".patch"


def _read_patches(directory: Path) -> dict[str, bytes]:
    return {
        path.name: path.read_bytes()
        for path in directory.iterdir()
        if path.suffix == PATCH_SUFFIX
    }


def _automatic_source(token: str) -> Source:
    upstream_repo = os.environ["UPSTREAM_REPO"]
    upstream_branch = os.environ["UPSTREAM_BRANCH"]
    early_repo = os.environ["EARLY_REPO"]
    upstream = Source(
        upstream_repo, github.branch_head(upstream_repo, upstream_branch, token)
    )
    early_heads = ck3_heads(github.ck3_branch_heads(early_repo, token))
    if not early_heads:
        return upstream
    early = Source(early_repo, newest_ck3_head(early_heads))
    ahead = github.commits_ahead(upstream, early, token)
    if ahead == 0:
        return upstream
    return early


def _source(token: str) -> Source:
    repo = os.environ["REQUESTED_REPO"]
    branch = os.environ["REQUESTED_BRANCH"]
    if not repo and not branch:
        return _automatic_source(token)
    if not repo or not branch:
        raise SystemExit(
            f"give both a repository and a branch, or neither; got {repo!r} and {branch!r}"
        )
    return Source(repo, github.branch_head(repo, branch, token))


def main() -> None:
    token = os.environ["GH_TOKEN"]
    source = _source(token)
    head = source.head
    version = supported_game_version(
        github.file_text(source.repo, GAME_CONSTANTS_PATH, head.sha, token)
    )
    patches = _read_patches(Path(os.environ["PATCHES_DIR"]))
    tag = release_tag(version, head.sha, patches_digest(patches))
    builds = unreleased_builds(
        tag, github.release_asset_names(os.environ["GITHUB_REPOSITORY"], tag, token)
    )
    outputs = {
        "repo": source.repo,
        "branch": head.branch,
        "sha": head.sha,
        "version": version,
        "tag": tag,
        "platforms": json.dumps([build.matrix_entry() for build in builds]),
    }
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as file:
        file.writelines(f"{key}={value}\n" for key, value in outputs.items())
    sys.stdout.write(
        f"::notice::the source is {source.repo} {head.branch} at {head.sha}\n"
    )
    packages = [build.package for build in builds]
    sys.stdout.write(
        f"::notice::{len(builds)} of {len(PLATFORMS)} archives of {tag} are still to be built: {packages}\n"
    )
