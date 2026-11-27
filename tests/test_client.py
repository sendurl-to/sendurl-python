"""Configuration, the API key's secrecy, the sentinel, date handling and the CSV export."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import List

import httpx
import pytest
import respx

from sendurl import (
    DEFAULT_BASE_URL,
    NOT_GIVEN,
    APIConnectionError,
    AsyncSendURL,
    AuthenticationError,
    NotGiven,
    SendURL,
    SendURLError,
    ServiceUnavailableError,
)

from .conftest import BASE, KEY

# --- configuration -------------------------------------------------------------


def test_api_key_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENDURL_API_KEY", "snu_from_env")
    monkeypatch.delenv("SENDURL_BASE_URL", raising=False)
    with SendURL() as c, respx.mock(base_url=DEFAULT_BASE_URL) as mock:
        route = mock.get("/me").mock(return_value=httpx.Response(200, json={}))
        c.account.get()
        assert route.calls.last.request.headers["authorization"] == "Bearer snu_from_env"
        assert str(route.calls.last.request.url) == "https://api.sendurl.to/api/v1/me"


def test_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENDURL_API_KEY", raising=False)
    with pytest.raises(SendURLError, match="SENDURL_API_KEY"):
        SendURL()
    with pytest.raises(SendURLError, match="api_key"):
        AsyncSendURL(api_key="  ")


def test_base_url_trailing_slash_and_env(monkeypatch: pytest.MonkeyPatch) -> None:
    assert SendURL(api_key="snu_x", base_url="http://localhost:1911/api/v1/").base_url == (
        "http://localhost:1911/api/v1"
    )
    monkeypatch.setenv("SENDURL_BASE_URL", "http://localhost:1911/api/v1")
    assert SendURL(api_key="snu_x").base_url == "http://localhost:1911/api/v1"


def test_injected_http_client_is_used_and_left_open(mock: respx.MockRouter) -> None:
    http = httpx.Client(headers={"X-Extra": "1"})
    mock.get("/me").mock(return_value=httpx.Response(200, json={"via": "key"}))
    with SendURL(api_key=KEY, base_url=BASE, http_client=http) as c:
        assert c.account.get() == {"via": "key"}
    assert not http.is_closed
    assert mock.calls.last.request.headers["x-extra"] == "1"
    http.close()


async def test_injected_async_http_client_left_open(mock: respx.MockRouter) -> None:
    http = httpx.AsyncClient()
    mock.get("/me").mock(return_value=httpx.Response(200, json={}))
    async with AsyncSendURL(api_key=KEY, base_url=BASE, http_client=http) as c:
        await c.account.get()
    assert not http.is_closed
    await http.aclose()


def test_owned_client_closed() -> None:
    c = SendURL(api_key="snu_x")
    c.close()
    assert c._http.is_closed


def test_timeout_is_passed(mock: respx.MockRouter) -> None:
    mock.get("/me").mock(return_value=httpx.Response(200, json={}))
    with SendURL(api_key=KEY, base_url=BASE, timeout=7.5) as c:
        c.account.get()
    timeout = mock.calls.last.request.extensions["timeout"]
    assert timeout["read"] == 7.5


# --- the API key never leaks ---------------------------------------------------


def test_key_not_in_repr() -> None:
    c = SendURL(api_key=KEY, base_url=BASE)
    a = AsyncSendURL(api_key=KEY, base_url=BASE)
    assert KEY not in repr(c)
    assert KEY not in str(c)
    assert KEY not in repr(a)
    assert repr(c) == f"SendURL(base_url='{BASE}')"
    assert KEY not in repr(vars(c).get("base_url"))
    c.close()


def test_key_not_in_any_exception(mock: respx.MockRouter, client: SendURL) -> None:
    errors: List[BaseException] = []
    mock.get("/me").mock(
        return_value=httpx.Response(401, json={"error": "invalid_api_key", "message": "Invalid API key"})
    )
    with pytest.raises(AuthenticationError) as e1:
        client.account.get()
    errors.append(e1.value)
    mock.post("/links").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(APIConnectionError) as e2:
        client.links.create(destination_url="https://example.com")
    errors.append(e2.value)
    mock.get("/tags").mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(APIConnectionError) as e3:
        client.tags.list_page()
    errors.append(e3.value)
    for err in errors:
        for text in (str(err), repr(err), json.dumps(getattr(err, "body", None))):
            assert KEY not in text
        cause = err.__cause__
        if cause is not None:
            assert KEY not in str(cause) and KEY not in repr(cause)


def test_key_is_stripped(mock: respx.MockRouter) -> None:
    mock.get("/me").mock(return_value=httpx.Response(200, json={}))
    with SendURL(api_key=f"  {KEY}\n", base_url=BASE) as c:
        c.account.get()
    assert mock.calls.last.request.headers["authorization"] == f"Bearer {KEY}"


# --- NOT_GIVEN vs None, dates ---------------------------------------------------


def test_not_given_sentinel() -> None:
    assert repr(NOT_GIVEN) == "NOT_GIVEN"
    assert not NOT_GIVEN
    assert NotGiven() is NOT_GIVEN


def test_update_sends_only_given_fields(client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.patch("/links/l1").mock(return_value=httpx.Response(200, json={}))
    client.links.update("l1", active=True)
    assert json.loads(route.calls.last.request.content) == {"active": True}
    client.links.update("l1", ios_url=None, android_url=None)
    assert json.loads(route.calls.last.request.content) == {"iosUrl": None, "androidUrl": None}
    client.links.update("l1", title=None)
    assert json.loads(route.calls.last.request.content) == {"title": None}


def test_create_drops_none(client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.post("/links").mock(return_value=httpx.Response(201, json={"id": "l1"}))
    client.links.create(destination_url="https://example.com", ios_url=None, title=None)
    assert json.loads(route.calls.last.request.content) == {"destinationUrl": "https://example.com"}


def test_naive_datetime_rejected(client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.route(url__regex=".*").mock(return_value=httpx.Response(200, json={}))
    naive = dt.datetime(2027, 1, 1, 12, 0)
    with pytest.raises(ValueError, match="timezone-aware"):
        client.links.create(destination_url="https://example.com", expires_at=naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        client.links.update("l1", expires_at=naive)
    assert route.call_count == 0


async def test_naive_datetime_rejected_async(aclient: AsyncSendURL) -> None:
    with pytest.raises(ValueError, match="offset"):
        await aclient.links.update("l1", expires_at=dt.datetime(2027, 1, 1))


def test_bad_types_rejected(client: SendURL) -> None:
    with pytest.raises(TypeError):
        client.links.create(destination_url="https://example.com", expires_at=12345)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        client.links.create(destination_url="https://example.com", tag_ids="t1")
    with pytest.raises(TypeError):
        client.analytics.overview(from_=20261101, to="2026-11-02")  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", ["", " ", ".", ".."])
def test_bad_ids_rejected(bad: str, client: SendURL) -> None:
    with pytest.raises(ValueError):
        client.links.get(bad)
    with pytest.raises(ValueError):
        client.links.clicks.get("l1", bad)


# --- CSV export ------------------------------------------------------------------

CSV = b"id,short_url,domain,slug\n" + b"".join(
    f"{i},https://snu.to/s{i},,s{i}\n".encode() for i in range(500)
)


def _csv_response() -> httpx.Response:
    return httpx.Response(
        200,
        content=CSV,
        headers={
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": 'attachment; filename="sendurl-links-2026-11-27.csv"',
        },
    )


def test_export_streams_bytes(client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.get("/links/export.csv").mock(return_value=_csv_response())
    with client.links.export(status="active", folder_id="f1", tag_ids=["t1"], q="x") as csv:
        assert "sendurl-links" in csv.headers["content-disposition"]
        chunks = list(csv)
    assert all(isinstance(c, bytes) for c in chunks)
    assert b"".join(chunks) == CSV
    assert dict(route.calls.last.request.url.params) == {
        "status": "active",
        "folderId": "f1",
        "tagIds": "t1",
        "q": "x",
    }


def test_export_read_and_to_file(client: SendURL, mock: respx.MockRouter, tmp_path: Path) -> None:
    mock.get("/links/export.csv").mock(return_value=_csv_response())
    assert client.links.export().read() == CSV
    target = tmp_path / "links.csv"
    written = client.links.export_to_file(target)
    assert written == len(CSV)
    assert target.read_bytes() == CSV


def test_export_error_raised_before_streaming(
    client: SendURL, mock: respx.MockRouter, sleeps: List[float]
) -> None:
    route = mock.get("/links/export.csv").mock(
        return_value=httpx.Response(
            503,
            headers={"Retry-After": "5"},
            json={"error": "export_unavailable", "message": "Busy", "retryAfterSeconds": 5},
        )
    )
    with pytest.raises(ServiceUnavailableError) as info:
        client.links.export()
    assert info.value.code == "export_unavailable"
    assert route.call_count == 3  # a GET: retried
    assert sleeps == [5.0, 5.0]


async def test_export_async(aclient: AsyncSendURL, mock: respx.MockRouter, tmp_path: Path) -> None:
    mock.get("/links/export.csv").mock(return_value=_csv_response())
    csv = await aclient.links.export()
    async with csv:
        chunks = [chunk async for chunk in csv]
    assert b"".join(chunks) == CSV
    assert await (await aclient.links.export()).read() == CSV
    target = tmp_path / "a.csv"
    assert await aclient.links.export_to_file(target) == len(CSV)
    assert target.read_bytes() == CSV


# --- QR style version --------------------------------------------------------------

STYLE = {"fg": "#000000", "bg": "#ffffff", "dots": "rounded", "corners": "dots"}


def test_qr_style_gets_version_on_create_and_update(client: SendURL, mock: respx.MockRouter) -> None:
    create = mock.post("/links").mock(return_value=httpx.Response(201, json={}))
    patch = mock.patch("/links/l1").mock(return_value=httpx.Response(200, json={}))
    client.links.create(destination_url="https://example.com", qr_style=STYLE)
    assert json.loads(create.calls.last.request.content)["qrStyle"] == {"v": 1, **STYLE}
    client.links.update("l1", qr_style=STYLE)
    assert json.loads(patch.calls.last.request.content) == {"qrStyle": {"v": 1, **STYLE}}
    client.links.update("l1", qr_style={**STYLE, "v": 1})
    assert json.loads(patch.calls.last.request.content) == {"qrStyle": {"v": 1, **STYLE}}
    client.links.update("l1", qr_style=None)
    assert json.loads(patch.calls.last.request.content) == {"qrStyle": None}
    assert "v" not in STYLE  # the caller's dict is not modified


# --- base_url must be https (or loopback http) ---------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "https://api.sendurl.to/api/v1",
        "http://localhost:1911/api/v1",
        "http://127.0.0.1:1911/api/v1",
        "http://[::1]:1911/api/v1",
        "HTTP://LOCALHOST:1911/api/v1",
    ],
)
def test_base_url_accepted(url: str) -> None:
    SendURL(api_key="snu_x", base_url=url).close()


@pytest.mark.parametrize(
    "url",
    [
        "http://api.sendurl.to/api/v1",
        "http://192.168.1.10:1911/api/v1",
        "http://localhost.evil.com/api/v1",
        "ftp://api.sendurl.to/api/v1",
        "api.sendurl.to/api/v1",
    ],
)
def test_base_url_refused(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SendURLError) as info:
        SendURL(api_key=KEY, base_url=url)
    assert KEY not in str(info.value)
    with pytest.raises(SendURLError):
        AsyncSendURL(api_key=KEY, base_url=url)
    monkeypatch.setenv("SENDURL_BASE_URL", url)
    with pytest.raises(SendURLError):
        SendURL(api_key=KEY)


# --- redirects are never followed -----------------------------------------------------


@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_redirect_not_followed_even_with_injected_client(status: int, mock: respx.MockRouter) -> None:
    mock.get("/me").mock(return_value=httpx.Response(status, headers={"Location": "https://evil.test/steal"}))
    http = httpx.Client(follow_redirects=True)
    with SendURL(api_key=KEY, base_url=BASE, http_client=http) as c, pytest.raises(SendURLError) as info:
        c.account.get()
    http.close()
    assert info.value.status_code == status
    assert "redirect" in info.value.message
    assert len(mock.calls) == 1  # the Location was never requested


def test_redirect_on_post_and_export(client: SendURL, mock: respx.MockRouter, sleeps: List[float]) -> None:
    post = mock.post("/links").mock(return_value=httpx.Response(302, headers={"Location": "/x"}))
    with pytest.raises(SendURLError):
        client.links.create(destination_url="https://example.com")
    assert post.call_count == 1
    mock.get("/links/export.csv").mock(return_value=httpx.Response(301, headers={"Location": "/x"}))
    with pytest.raises(SendURLError):
        client.links.export()
    assert sleeps == []


async def test_redirect_not_followed_async(mock: respx.MockRouter) -> None:
    mock.get("/me").mock(return_value=httpx.Response(302, headers={"Location": "https://evil.test/steal"}))
    http = httpx.AsyncClient(follow_redirects=True)
    async with AsyncSendURL(api_key=KEY, base_url=BASE, http_client=http) as c:
        with pytest.raises(SendURLError) as info:
            await c.account.get()
    await http.aclose()
    assert info.value.status_code == 302
    assert len(mock.calls) == 1  # the Location was never requested
