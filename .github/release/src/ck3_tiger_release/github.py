import json
from http import HTTPStatus
from http.client import HTTPSConnection
from urllib.parse import quote

from ck3_tiger_release.source import Head, Source

API_HOST = "api.github.com"


class UnexpectedResponseError(Exception):
    def __init__(self, path: str, status: int, body: object) -> None:
        super().__init__(f"GET {path} answered {status}: {body!r}")


def _request(path: str, token: str, accept: str) -> tuple[int, bytes]:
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
        return response.status, response.read()
    finally:
        connection.close()


def _get(path: str, token: str) -> tuple[int, object]:
    status, body = _request(path, token, "application/vnd.github+json")
    return status, json.loads(body)


def file_text(repo: str, path: str, sha: str, token: str) -> str:
    api_path = f"/repos/{repo}/contents/{path}?ref={sha}"
    status, body = _request(api_path, token, "application/vnd.github.raw+json")
    if status != HTTPStatus.OK:
        raise UnexpectedResponseError(api_path, status, body)
    return body.decode("utf-8")


def _get_ok(path: str, token: str) -> object:
    status, body = _get(path, token)
    if status != HTTPStatus.OK:
        raise UnexpectedResponseError(path, status, body)
    return body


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


def commits_ahead(base: Source, ahead: Source, token: str) -> int:
    owner = ahead.repo.partition("/")[0]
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
    status, body = _get(path, token)
    match status, body:
        case HTTPStatus.NOT_FOUND, _:
            return frozenset()
        case HTTPStatus.OK, {"assets": list(assets)}:
            return frozenset(_asset_name(path, asset) for asset in assets)
        case _:
            raise UnexpectedResponseError(path, status, body)
