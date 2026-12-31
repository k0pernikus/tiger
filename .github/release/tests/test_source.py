import pytest

from ck3_tiger_release.source import (
    Head,
    NoCk3BranchError,
    NoSupportedGameVersionError,
    newest_ck3_head,
    patches_digest,
    release_tag,
    supported_game_version,
    unreleased_builds,
)

CK3_LIB_RS_1_21 = """use tiger_bin_shared::GameConsts;

pub const GAME_CONSTS: &GameConsts = &GameConsts {
    name: "Crusader Kings 3",
    name_short: "CK3",
    version: "1.21.0 (Florin)",
    app_id: 1_158_310,
    signature_file: "game/events/witch_events.txt",
    paradox_dir: "Crusader Kings III",
};
"""


@pytest.mark.unit
def test_supported_game_version_reads_the_game_constants() -> None:
    assert supported_game_version(CK3_LIB_RS_1_21) == "1.21.0"


@pytest.mark.unit
def test_supported_game_version_reads_only_the_game_constants() -> None:
    source = """pub const SAVE_CONSTS: &SaveConsts = &SaveConsts {
    version: "9.9.9",
};

pub const GAME_CONSTS: &GameConsts = &GameConsts {
    name: "Crusader Kings 3",
    version: "1.21.2 (Florin)",
};
"""
    assert supported_game_version(source) == "1.21.2"


@pytest.mark.unit
@pytest.mark.parametrize(
    "source",
    [
        'pub const GAME_CONSTS: &GameConsts = &GameConsts { name: "CK3" };',
        'pub const GAME_CONSTS: &GameConsts = &GameConsts { version: "1.21 (Florin)" };',
        'pub const GAME_CONSTS: &GameConsts = &GameConsts { version: "v1.21.0" };',
    ],
    ids=["no version field", "two parts", "not a number"],
)
def test_supported_game_version_raises_without_an_x_y_z_version(source: str) -> None:
    with pytest.raises(NoSupportedGameVersionError):
        supported_game_version(source)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("heads", "newest"),
    [
        (
            [
                Head("adapt/ck3-1.9.0", "a" * 40),
                Head("adapt/ck3-1.10.0", "b" * 40),
            ],
            Head("adapt/ck3-1.10.0", "b" * 40),
        ),
        (
            [
                Head("adapt/ck3-1.21.0.3", "c" * 40),
                Head("adapt/ck3-1.21.0.3-wip", "d" * 40),
                Head("adapt/ck3-1.20.1.1", "e" * 40),
            ],
            Head("adapt/ck3-1.21.0.3", "c" * 40),
        ),
        (
            [
                Head("adapt/ck3-1.21", "f" * 40),
                Head("adapt/ck3-1.21.0.3", "0" * 40),
            ],
            Head("adapt/ck3-1.21.0.3", "0" * 40),
        ),
    ],
    ids=[
        "numeric not lexical order",
        "only adapt/ck3-<version> branches",
        "longer version is newer",
    ],
)
def test_newest_ck3_head_picks_the_highest_game_version(
    heads: list[Head], newest: Head
) -> None:
    assert newest_ck3_head(heads) == newest


@pytest.mark.unit
def test_newest_ck3_head_raises_without_a_ck3_branch() -> None:
    with pytest.raises(NoCk3BranchError, match="claude-config"):
        newest_ck3_head([Head("claude-config", "1" * 40)])


@pytest.mark.unit
def test_patches_digest_ignores_the_order_the_patches_are_listed_in() -> None:
    listed_first = {"a.patch": b"one", "b.patch": b"two"}
    listed_last = {"b.patch": b"two", "a.patch": b"one"}
    assert patches_digest(listed_first) == patches_digest(listed_last)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("before", "after"),
    [
        ({"a.patch": b"one"}, {"a.patch": b"two"}),
        ({"a.patch": b"one"}, {"b.patch": b"one"}),
        ({"a.patch": b"one"}, {"a.patch": b"one", "b.patch": b""}),
        ({"a": b"bc"}, {"ab": b"c"}),
    ],
    ids=[
        "a patch changes",
        "a patch is renamed",
        "a patch is added",
        "a name moves into the content",
    ],
)
def test_patches_digest_changes_with_any_change_to_the_patches(
    before: dict[str, bytes], after: dict[str, bytes]
) -> None:
    assert patches_digest(before) != patches_digest(after)


@pytest.mark.unit
def test_release_tag_names_the_game_version_the_commit_and_the_patches() -> None:
    sha = "fe3a7aa" + "0" * 33
    assert release_tag("1.21.2", sha, "1234abc") == "ck3-1.21.2-fe3a7aa-1234abc"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("released_assets", "packages"),
    [
        (
            [],
            [
                "ck3-tiger-linux-x64-ck3-1.21.2-9ead4a8-0422d39",
                "ck3-tiger-windows-x64-ck3-1.21.2-9ead4a8-0422d39",
                "ck3-tiger-macos-arm64-ck3-1.21.2-9ead4a8-0422d39",
            ],
        ),
        (
            [
                "ck3-tiger-linux-x64-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
                "ck3-tiger-windows-x64-ck3-1.21.2-9ead4a8-0422d39.zip",
                "tiger-source-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
            ],
            ["ck3-tiger-macos-arm64-ck3-1.21.2-9ead4a8-0422d39"],
        ),
        (
            [
                "ck3-tiger-linux-x64-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
                "ck3-tiger-macos-arm64-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
                "ck3-tiger-windows-x64-ck3-1.21.2-9ead4a8-0422d39.zip",
                "tiger-source-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
            ],
            [],
        ),
        (
            [
                "ck3-tiger-linux-x64-ck3-1.21.0.3-e63c24f-dbf2461.tar.gz",
                "ck3-tiger-macos-arm64-ck3-1.21.0.3-e63c24f-dbf2461.tar.gz",
                "ck3-tiger-windows-x64-ck3-1.21.0.3-e63c24f-dbf2461.zip",
                "tiger-source-ck3-1.21.0.3-e63c24f-dbf2461.tar.gz",
            ],
            [
                "ck3-tiger-linux-x64-ck3-1.21.2-9ead4a8-0422d39",
                "ck3-tiger-windows-x64-ck3-1.21.2-9ead4a8-0422d39",
                "ck3-tiger-macos-arm64-ck3-1.21.2-9ead4a8-0422d39",
            ],
        ),
    ],
    ids=[
        "no release yet",
        "one archive still missing",
        "every archive released",
        "archives of another tag",
    ],
)
def test_unreleased_builds_are_the_platforms_whose_archive_is_missing(
    released_assets: list[str], packages: list[str]
) -> None:
    builds = unreleased_builds("ck3-1.21.2-9ead4a8-0422d39", released_assets)
    assert [build.package for build in builds] == packages


@pytest.mark.unit
def test_unreleased_build_names_the_runner_and_the_archive_to_attach() -> None:
    released_assets = [
        "ck3-tiger-linux-x64-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
        "ck3-tiger-macos-arm64-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
        "tiger-source-ck3-1.21.2-9ead4a8-0422d39.tar.gz",
    ]
    builds = unreleased_builds("ck3-1.21.2-9ead4a8-0422d39", released_assets)
    assert [build.matrix_entry() for build in builds] == [
        {
            "platform": "windows",
            "arch": "x64",
            "os": "windows-latest",
            "exe": ".exe",
            "archive": "zip",
            "may_fail": False,
            "rust_target": "x86_64-pc-windows-msvc",
            "package": "ck3-tiger-windows-x64-ck3-1.21.2-9ead4a8-0422d39",
        }
    ]
