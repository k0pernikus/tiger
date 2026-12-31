import hashlib
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import asdict, dataclass
from typing import Literal

import tree_sitter_rust
from tree_sitter import Language, Node, Parser

SHORT_HASH_LENGTH = 7
CK3_BRANCH_PREFIX = "adapt/ck3-"
GAME_CONSTANTS_ITEM = b"GAME_CONSTS"
VERSION_FIELD = b"version"
VERSION_PARTS = 3
RUST = Language(tree_sitter_rust.language())


@dataclass(frozen=True, slots=True)
class Head:
    branch: str
    sha: str


@dataclass(frozen=True, slots=True)
class Source:
    repo: str
    head: Head


@dataclass(frozen=True, slots=True)
class Platform:
    platform: str
    arch: str
    os: str
    exe: str
    archive: Literal["tar.gz", "zip"]
    may_fail: bool
    rust_target: str


@dataclass(frozen=True, slots=True)
class Build:
    platform: Platform
    package: str

    def matrix_entry(self) -> dict[str, str | bool]:
        return {**asdict(self.platform), "package": self.package}


PLATFORMS = (
    Platform(
        platform="linux",
        arch="x64",
        os="ubuntu-latest",
        exe="",
        archive="tar.gz",
        may_fail=False,
        rust_target="x86_64-unknown-linux-gnu",
    ),
    Platform(
        platform="windows",
        arch="x64",
        os="windows-latest",
        exe=".exe",
        archive="zip",
        may_fail=False,
        rust_target="x86_64-pc-windows-msvc",
    ),
    Platform(
        platform="macos",
        arch="arm64",
        os="macos-15-intel",
        exe="",
        archive="tar.gz",
        may_fail=True,
        rust_target="aarch64-apple-darwin",
    ),
)


class NoCk3BranchError(Exception):
    def __init__(self, branches: list[str]) -> None:
        super().__init__(f"no adapt/ck3-<version> branch among {branches}")


class NoSupportedGameVersionError(Exception):
    def __init__(self, found: list[str]) -> None:
        super().__init__(
            f'expected one `version: "X.Y.Z ..."` field in GAME_CONSTS, found {found}'
        )


def _descendants(node: Node) -> Iterator[Node]:
    yield node
    for child in node.children:
        yield from _descendants(child)


def _names(node: Node, field: str, text: bytes) -> bool:
    named = node.child_by_field_name(field)
    if named is None:
        return False
    return named.text == text


def _string_contents(node: Node) -> Iterator[str]:
    for content in _descendants(node):
        if content.type == "string_content" and content.text is not None:
            yield content.text.decode()


def _is_number(part: str) -> bool:
    return part.isascii() and part.isdigit()


def _version_parts(branch: str) -> list[str]:
    return branch.removeprefix(CK3_BRANCH_PREFIX).split(".")


def _is_ck3_branch(branch: str) -> bool:
    if not branch.startswith(CK3_BRANCH_PREFIX):
        return False
    return all(_is_number(part) for part in _version_parts(branch))


def _version_word(found: list[str]) -> str:
    match found:
        case [text]:
            return _first_word(text, found)
        case _:
            raise NoSupportedGameVersionError(found)


def _first_word(text: str, found: list[str]) -> str:
    match text.split(" "):
        case [word, *_]:
            return word
        case _:
            raise NoSupportedGameVersionError(found)


def supported_game_version(game_constants: str) -> str:
    tree = Parser(RUST).parse(game_constants.encode())
    found = [
        text
        for item in _descendants(tree.root_node)
        if item.type == "const_item" and _names(item, "name", GAME_CONSTANTS_ITEM)
        for field in _descendants(item)
        if field.type == "field_initializer" and _names(field, "field", VERSION_FIELD)
        for text in _string_contents(field)
    ]
    version = _version_word(found)
    parts = version.split(".")
    if len(parts) != VERSION_PARTS or not all(_is_number(part) for part in parts):
        raise NoSupportedGameVersionError(found)
    return version


def ck3_heads(heads: Iterable[Head]) -> list[Head]:
    return [head for head in heads if _is_ck3_branch(head.branch)]


def newest_ck3_head(heads: Iterable[Head]) -> Head:
    listed = list(heads)
    by_version = {
        tuple(int(part) for part in _version_parts(head.branch)): head
        for head in ck3_heads(listed)
    }
    if not by_version:
        raise NoCk3BranchError([head.branch for head in listed])
    return by_version[max(by_version)]


def patches_digest(patches: Mapping[str, bytes]) -> str:
    digest = hashlib.sha256()
    for name, content in sorted(patches.items()):
        digest.update(f"{name}\0{len(content)}\0".encode())
        digest.update(content)
    return digest.hexdigest()[:SHORT_HASH_LENGTH]


def release_tag(game_version: str, sha: str, digest_of_patches: str) -> str:
    return f"ck3-{game_version}-{sha[:SHORT_HASH_LENGTH]}-{digest_of_patches}"


def _package(platform: Platform, tag: str) -> str:
    return f"ck3-tiger-{platform.platform}-{platform.arch}-{tag}"


def _is_released(
    platform: Platform, tag: str, released_assets: Collection[str]
) -> bool:
    return f"{_package(platform, tag)}.{platform.archive}" in released_assets


def unreleased_builds(tag: str, released_assets: Collection[str]) -> list[Build]:
    return [
        Build(platform, _package(platform, tag))
        for platform in PLATFORMS
        if not _is_released(platform, tag, released_assets)
    ]
