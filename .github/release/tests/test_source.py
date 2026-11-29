import pytest

from ck3_tiger_release.source import Head, NoCk3BranchError, newest_ck3_head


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
