"""Only GETs are retried: on connection errors, 429, 502, 503 and 504."""

from __future__ import annotations

from typing import List

import httpx
import pytest
import respx

from sendurl import (
    APIConnectionError,
    AsyncSendURL,
    InternalServerError,
    RateLimitError,
    SendURL,
    ServiceUnavailableError,
)

BUSY = {"error": "analytics_unavailable", "message": "Analytics are busy."}


def test_get_503_retry_after_then_ok(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.get("/analytics/overview").mock(
        side_effect=[
            httpx.Response(503, headers={"Retry-After": "2"}, json=BUSY),
            httpx.Response(200, json={"kpis": {"clicks": 4}}),
        ]
    )
    result = client.analytics.overview(from_="2026-11-01", to="2026-11-07")
    assert result == {"kpis": {"clicks": 4}}
    assert route.call_count == 2
    assert sleeps == [2.0]


def test_get_gives_up_after_max_retries(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.get("/me").mock(return_value=httpx.Response(503, headers={"Retry-After": "1"}, json=BUSY))
    with pytest.raises(ServiceUnavailableError) as info:
        client.account.get()
    assert route.call_count == 3
    assert sleeps == [1.0, 1.0]
    assert info.value.retry_after == 1.0


@pytest.mark.parametrize("status", [429, 502, 504])
def test_get_retries_other_statuses(
    status: int, client: SendURL, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/tags").mock(
        side_effect=[httpx.Response(status), httpx.Response(200, json={"tags": []})]
    )
    assert client.tags.list_page() == {"tags": []}
    assert route.call_count == 2
    assert len(sleeps) == 1
    # No Retry-After: exponential backoff with jitter (first retry 0.375-0.5 s).
    assert 0.375 <= sleeps[0] <= 0.5


def test_backoff_grows(mock: respx.MockRouter, sleeps: List[float]) -> None:
    c = SendURL(api_key="snu_x", base_url="https://api.test/api/v1", max_retries=3)
    mock.get("/me").mock(return_value=httpx.Response(502))
    with pytest.raises(InternalServerError):
        c.account.get()
    assert len(sleeps) == 3
    assert 0.375 <= sleeps[0] <= 0.5
    assert 0.75 <= sleeps[1] <= 1.0
    assert 1.5 <= sleeps[2] <= 2.0


def test_retry_after_is_capped(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    mock.get("/me").mock(
        side_effect=[httpx.Response(429, headers={"Retry-After": "3600"}), httpx.Response(200, json={})]
    )
    client.account.get()
    assert sleeps == [60.0]


@pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 422, 500])
def test_get_does_not_retry_other_errors(
    status: int, client: SendURL, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/me").mock(return_value=httpx.Response(status, json={"error": "x", "message": "x"}))
    with pytest.raises(Exception):  # noqa: B017
        client.account.get()
    assert route.call_count == 1
    assert sleeps == []


def test_post_503_not_retried(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.post("/links").mock(
        return_value=httpx.Response(503, headers={"Retry-After": "1"}, json=BUSY)
    )
    with pytest.raises(ServiceUnavailableError):
        client.links.create(destination_url="https://example.com")
    assert route.call_count == 1
    assert sleeps == []


def test_post_429_not_retried(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.post("/folders").mock(return_value=httpx.Response(429))
    with pytest.raises(RateLimitError):
        client.folders.create(name="x")
    assert route.call_count == 1


def test_patch_and_delete_not_retried(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    patch = mock.patch("/links/l1").mock(return_value=httpx.Response(503, json=BUSY))
    delete = mock.delete("/links/l1").mock(return_value=httpx.Response(502))
    with pytest.raises(ServiceUnavailableError):
        client.links.update("l1", title="x")
    with pytest.raises(InternalServerError):
        client.links.delete("l1")
    assert patch.call_count == 1
    assert delete.call_count == 1
    assert sleeps == []


def test_get_connection_error_retried(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.get("/me").mock(
        side_effect=[httpx.ConnectError("refused"), httpx.Response(200, json={"via": "key"})]
    )
    assert client.account.get() == {"via": "key"}
    assert route.call_count == 2
    assert len(sleeps) == 1


def test_max_retries_zero(mock: respx.MockRouter, sleeps: List[float]) -> None:
    c = SendURL(api_key="snu_x", base_url="https://api.test/api/v1", max_retries=0)
    route = mock.get("/me").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(APIConnectionError):
        c.account.get()
    assert route.call_count == 1
    assert sleeps == []


def test_invalid_max_retries() -> None:
    with pytest.raises(ValueError):
        SendURL(api_key="snu_x", max_retries=-1)


def test_pagination_page_retried(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    route = mock.get("/folders").mock(
        side_effect=[
            httpx.Response(
                200, json={"folders": [{"id": "1"}], "pagination": {"nextCursor": "N", "hasMore": True}}
            ),
            httpx.Response(503, headers={"Retry-After": "0"}, json=BUSY),
            httpx.Response(
                200, json={"folders": [{"id": "2"}], "pagination": {"nextCursor": None, "hasMore": False}}
            ),
        ]
    )
    assert [f["id"] for f in client.folders.list()] == ["1", "2"]
    assert route.call_count == 3
    assert sleeps == [0.0]


async def test_async_get_503_retry_then_ok(
    aclient: AsyncSendURL, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/analytics/breakdown").mock(
        side_effect=[
            httpx.Response(503, headers={"Retry-After": "2"}, json=BUSY),
            httpx.Response(200, json={"rows": []}),
        ]
    )
    result = await aclient.analytics.breakdown(from_="2026-11-01", to="2026-11-07", dimension="country")
    assert result == {"rows": []}
    assert route.call_count == 2
    assert sleeps == [2.0]


async def test_async_post_not_retried(
    aclient: AsyncSendURL, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.post("/links").mock(return_value=httpx.Response(503, json=BUSY))
    with pytest.raises(ServiceUnavailableError):
        await aclient.links.create(destination_url="https://example.com")
    assert route.call_count == 1
    assert sleeps == []


async def test_async_connection_error_retried(
    aclient: AsyncSendURL, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/me").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(APIConnectionError):
        await aclient.account.get()
    assert route.call_count == 3
    assert len(sleeps) == 2
