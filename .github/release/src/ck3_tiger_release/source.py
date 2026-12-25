import hashlib
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass

import tree_sitter_rust
from tree_sitter import Language, Node, Parser

SHORT_HASH_LENGTH = 7
CK3_BRANCH_PREFIX = "adapt/ck3-"
GAME_CONSTANTS_ITEM = b"GAME_CONSTS"
VERSION_FIELD = b"version"
VERSION_PARTS = 3
RUST = Language(tree_sitter_rust.language())


@dataclass(frozen=True)
class Head:
    branch: str
    sha: str


@dataclass(frozen=True)
class Source:
    repo: str
    head: Head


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
    if len(found) != 1:
        raise NoSupportedGameVersionError(found)
    version = found[0].split(" ", 1)[0]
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
