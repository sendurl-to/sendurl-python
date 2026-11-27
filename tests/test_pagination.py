"""list() iterators follow pagination.nextCursor until hasMore is false."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

import httpx
import pytest
import respx

from sendurl import AsyncSendURL, SendURL

ITERATORS = [
    ("links", "/links", "links", lambda c: c.links.list(status="active", limit=2), {"status": "active"}),
    ("link clicks", "/links/l1/clicks", "clicks", lambda c: c.links.clicks.list("l1", limit=2), {}),
    (
        "analytics clicks",
        "/analytics/clicks",
        "clicks",
        lambda c: c.analytics.clicks(from_="2026-11-01", to="2026-11-02", limit=2),
        {"from": "2026-11-01", "to": "2026-11-02"},
    ),
    ("folders", "/folders", "folders", lambda c: c.folders.list(limit=2), {}),
    ("tags", "/tags", "tags", lambda c: c.tags.list(limit=2), {}),
    ("domains", "/domains", "domains", lambda c: c.domains.list(limit=2), {}),
]


def _pages(key: str) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("cursor")
        if cursor is None:
            body: Dict[str, Any] = {
                key: [{"id": "1"}, {"id": "2"}],
                "pagination": {"limit": 2, "nextCursor": "P2", "hasMore": True, "total": 3},
            }
        elif cursor == "P2":
            body = {key: [{"id": "3"}], "pagination": {"limit": 2, "nextCursor": None, "hasMore": False}}
        else:
            return httpx.Response(400, json={"error": "validation_error", "message": "bad cursor"})
        return httpx.Response(200, json=body)

    return handler


def _assert_requests(route: respx.Route, path: str, extra: Dict[str, str]) -> None:
    assert route.call_count == 2
    first, second = (call.request for call in route.calls)
    assert first.url.path == "/api/v1" + path
    assert dict(first.url.params) == {**extra, "limit": "2"}
    assert dict(second.url.params) == {**extra, "limit": "2", "cursor": "P2"}


@pytest.mark.parametrize(("name", "path", "key", "call", "extra"), ITERATORS, ids=[i[0] for i in ITERATORS])
def test_sync_iterates_every_page(
    name: str, path: str, key: str, call: Any, extra: Dict[str, str], client: SendURL, mock: respx.MockRouter
) -> None:
    route = mock.get(path).mock(side_effect=_pages(key))
    iterator = call(client)
    assert route.call_count == 0  # lazy: nothing is fetched until you iterate
    ids: List[str] = [item["id"] for item in iterator]
    assert ids == ["1", "2", "3"]
    _assert_requests(route, path, extra)


@pytest.mark.parametrize(("name", "path", "key", "call", "extra"), ITERATORS, ids=[i[0] for i in ITERATORS])
async def test_async_iterates_every_page(
    name: str,
    path: str,
    key: str,
    call: Any,
    extra: Dict[str, str],
    aclient: AsyncSendURL,
    mock: respx.MockRouter,
) -> None:
    route = mock.get(path).mock(side_effect=_pages(key))
    ids = [item["id"] async for item in call(aclient)]
    assert ids == ["1", "2", "3"]
    _assert_requests(route, path, extra)


def test_stops_early_when_caller_breaks(client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.get("/links").mock(side_effect=_pages("links"))
    for item in client.links.list():
        assert item["id"] == "1"
        break
    assert route.call_count == 1


def test_empty_list(client: SendURL, mock: respx.MockRouter) -> None:
    mock.get("/tags").mock(
        return_value=httpx.Response(
            200, json={"tags": [], "pagination": {"nextCursor": None, "hasMore": False}}
        )
    )
    assert list(client.tags.list()) == []


def test_stops_when_has_more_without_cursor(client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.get("/tags").mock(
        return_value=httpx.Response(
            200, json={"tags": [{"id": "1"}], "pagination": {"nextCursor": None, "hasMore": True}}
        )
    )
    assert [t["id"] for t in client.tags.list()] == ["1"]
    assert route.call_count == 1
