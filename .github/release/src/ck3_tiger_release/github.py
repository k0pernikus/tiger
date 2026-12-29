import json
from dataclasses import dataclass
from http import HTTPStatus
from http.client import HTTPSConnection
from urllib.parse import quote

from ck3_tiger_release.source import Head, Source

API_HOST = "api.github.com"


class UnexpectedResponseError(Exception):
    def __init__(self, path: str, status: int, body: object) -> None:
        super().__init__(f"GET {path} answered {status}: {body!r}")


@dataclass(frozen=True, slots=True)
class Raw:
    status: int
    body: bytes


@dataclass(frozen=True, slots=True)
class Answer:
    status: int
    body: object


def _request(path: str, token: str, accept: str) -> Raw:
    connection = HTTPSConnection(API_HOST)
    try:
        connection.request(
            "GET",
            path,
            headers={
                "Accept": accept,
                "Authorization": f"Bearer {token}",
                "User-Agent": "ck3-tiger-release",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        response = connection.getresponse()
        return Raw(response.status, response.read())
    finally:
        connection.close()


def _get(path: str, token: str) -> Answer:
    raw = _request(path, token, "application/vnd.github+json")
    return Answer(raw.status, json.loads(raw.body))


def file_text(repo: str, path: str, sha: str, token: str) -> str:
    api_path = f"/repos/{repo}/contents/{path}?ref={sha}"
    raw = _request(api_path, token, "application/vnd.github.raw+json")
    if raw.status != HTTPStatus.OK:
        raise UnexpectedResponseError(api_path, raw.status, raw.body)
    return raw.body.decode("utf-8")


def _get_ok(path: str, token: str) -> object:
    answer = _get(path, token)
    if answer.status != HTTPStatus.OK:
        raise UnexpectedResponseError(path, answer.status, answer.body)
    return answer.body


def _head(path: str, ref: object) -> Head:
    match ref:
        case {"ref": str(name), "object": {"sha": str(sha)}}:
            return Head(branch=name.removeprefix("refs/heads/"), sha=sha)
        case _:
            raise UnexpectedResponseError(path, HTTPStatus.OK, ref)


def ck3_branch_heads(repo: str, token: str) -> list[Head]:
    path = f"/repos/{repo}/git/matching-refs/heads/adapt/ck3-"
    match _get_ok(path, token):
        case list(refs):
            return [_head(path, ref) for ref in refs]
        case body:
            raise UnexpectedResponseError(path, HTTPStatus.OK, body)


def branch_head(repo: str, branch: str, token: str) -> Head:
    path = f"/repos/{repo}/git/ref/heads/{branch}"
    return _head(path, _get_ok(path, token))


def _owner(repo: str) -> str:
    return repo[: repo.index("/")]


def commits_ahead(base: Source, ahead: Source, token: str) -> int:
    owner = _owner(ahead.repo)
    base_branch = quote(base.head.branch, safe="")
    ahead_branch = quote(ahead.head.branch, safe="")
    path = (
        f"/repos/{base.repo}/compare/{base_branch}...{owner}:{ahead_branch}?per_page=1"
    )
    match _get_ok(path, token):
        case {"ahead_by": int(count)}:
            return count
        case body:
            raise UnexpectedResponseError(path, HTTPStatus.OK, body)


def _asset_name(path: str, asset: object) -> str:
    match asset:
        case {"name": str(name)}:
            return name
        case _:
            raise UnexpectedResponseError(path, HTTPStatus.OK, asset)


def release_asset_names(repo: str, tag: str, token: str) -> frozenset[str]:
    path = f"/repos/{repo}/releases/tags/{tag}"
    match _get(path, token):
        case Answer(status=HTTPStatus.NOT_FOUND):
            return frozenset()
        case Answer(status=HTTPStatus.OK, body={"assets": list(assets)}):
            return frozenset(_asset_name(path, asset) for asset in assets)
        case Answer(status=status, body=body):
            raise UnexpectedResponseError(path, status, body)
