import re
from collections.abc import Iterable
from dataclasses import dataclass

CK3_BRANCH = re.compile(r"adapt/ck3-(?P<version>\d+(?:\.\d+)*)")
SUPPORTED_GAME_VERSION = re.compile(
    r'^\s*version:\s*"(?P<version>\d+\.\d+\.\d+)\b', re.MULTILINE
)


@dataclass(frozen=True)
class Head:
    branch: str
    sha: str


class NoCk3BranchError(Exception):
    def __init__(self, branches: list[str]) -> None:
        super().__init__(f"no adapt/ck3-<version> branch among {branches}")


class NoSupportedGameVersionError(Exception):
    def __init__(self) -> None:
        super().__init__('no `version: "X.Y.Z ..."` line in the game constants')


def supported_game_version(game_constants: str) -> str:
    match = SUPPORTED_GAME_VERSION.search(game_constants)
    if match is None:
        raise NoSupportedGameVersionError
    return match["version"]


def newest_ck3_head(heads: Iterable[Head]) -> Head:
    listed = list(heads)
    by_version = {
        tuple(int(part) for part in match["version"].split(".")): head
        for head in listed
        if (match := CK3_BRANCH.fullmatch(head.branch))
    }
    if not by_version:
        raise NoCk3BranchError([head.branch for head in listed])
    return by_version[max(by_version)]


def release_tag(head: Head) -> str:
    return f"{head.branch.removeprefix('adapt/')}-{head.sha[:7]}"
