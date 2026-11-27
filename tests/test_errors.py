"""Error responses become the right exception, whatever their body."""

from __future__ import annotations

from typing import Type

import httpx
import pytest
import respx

import sendurl
from sendurl import (
    APIConnectionError,
    APITimeoutError,
    AsyncSendURL,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    SendURL,
    SendURLError,
    ServiceUnavailableError,
    UnprocessableEntityError,
)


@pytest.mark.parametrize(
    ("status", "code", "cls"),
    [
        (400, "validation_error", BadRequestError),
        (401, "invalid_api_key", AuthenticationError),
        (403, "plan_upgrade_required", PermissionDeniedError),
        (404, "link_not_found", NotFoundError),
        (409, "slug_taken", ConflictError),
        (422, "unsafe_destination", UnprocessableEntityError),
        (429, "rate_limited", RateLimitError),
        (500, "internal_error", InternalServerError),
        (502, "bad_gateway", InternalServerError),
        (503, "analytics_unavailable", ServiceUnavailableError),
        (413, "payload_too_large", SendURLError),
    ],
)
def test_status_maps_to_class(
    status: int, code: str, cls: Type[SendURLError], mock: respx.MockRouter, client: SendURL
) -> None:
    mock.post("/links").mock(
        return_value=httpx.Response(status, json={"error": code, "message": "Something happened"})
    )
    with pytest.raises(cls) as info:
        client.links.create(destination_url="https://example.com")
    err = info.value
    assert type(err) is cls
    assert isinstance(err, SendURLError)
    assert err.status_code == status
    assert err.code == code
    assert err.message == "Something happened"
    assert str(err) == f"{status} {code}: Something happened"


def test_service_unavailable_is_internal_server_error() -> None:
    assert issubclass(ServiceUnavailableError, InternalServerError)
    assert issubclass(APITimeoutError, APIConnectionError)
    assert issubclass(APIConnectionError, SendURLError)


def test_validation_issues_and_extra_fields(mock: respx.MockRouter, client: SendURL) -> None:
    issues = [{"code": "custom", "path": ["expiresAt"], "message": "Expiry must be in the future"}]
    mock.post("/links").mock(
        return_value=httpx.Response(
            400,
            json={"error": "validation_error", "message": "Expiry must be in the future", "issues": issues},
        )
    )
    with pytest.raises(BadRequestError) as info:
        client.links.create(destination_url="https://example.com", expires_at="2000-01-01T00:00:00Z")
    assert info.value.issues == issues
    assert info.value.body is not None and info.value.body["issues"] == issues


def test_plan_upgrade_body_extras(mock: respx.MockRouter, client: SendURL) -> None:
    body = {
        "error": "plan_upgrade_required",
        "message": "Deleting links needs a paid plan.",
        "feature": "edit_destination",
        "requiredPlan": "pro",
    }
    mock.delete("/links/l1").mock(return_value=httpx.Response(403, json=body))
    with pytest.raises(PermissionDeniedError) as info:
        client.links.delete("l1")
    assert info.value.body == body
    assert info.value.body is not None and info.value.body["requiredPlan"] == "pro"


def test_retry_after_from_header_and_body(mock: respx.MockRouter) -> None:
    c = SendURL(api_key="snu_x", base_url="https://api.test/api/v1", max_retries=0)
    mock.get("/analytics/overview").mock(
        return_value=httpx.Response(
            503,
            headers={"Retry-After": "5"},
            json={"error": "analytics_unavailable", "message": "Busy", "retryAfterSeconds": 5},
        )
    )
    with pytest.raises(ServiceUnavailableError) as info:
        c.analytics.overview(from_="2026-11-01", to="2026-11-02")
    assert info.value.retry_after == 5.0

    mock.get("/links/export.csv").mock(
        return_value=httpx.Response(
            503, json={"error": "export_unavailable", "message": "Busy", "retryAfterSeconds": 7}
        )
    )
    with pytest.raises(ServiceUnavailableError) as info2:
        c.links.export()
    assert info2.value.retry_after == 7.0
    assert info2.value.code == "export_unavailable"


def test_non_json_html_error(mock: respx.MockRouter, client: SendURL) -> None:
    mock.post("/links").mock(
        return_value=httpx.Response(502, content=b"<html><body>Bad gateway</body></html>")
    )
    with pytest.raises(InternalServerError) as info:
        client.links.create(destination_url="https://example.com")
    assert info.value.status_code == 502
    assert info.value.code is None
    assert info.value.body is None
    assert info.value.message == "Bad Gateway"
    assert str(info.value) == "502: Bad Gateway"


def test_non_json_text_error(mock: respx.MockRouter, client: SendURL) -> None:
    mock.post("/links").mock(return_value=httpx.Response(400, content=b"Too many headers"))
    with pytest.raises(BadRequestError) as info:
        client.links.create(destination_url="https://example.com")
    assert info.value.message == "Too many headers"


def test_empty_error_body(mock: respx.MockRouter, client: SendURL) -> None:
    mock.delete("/links/x").mock(return_value=httpx.Response(404))
    with pytest.raises(NotFoundError) as info:
        client.links.delete("x")
    assert info.value.message == "Not Found"


def test_legacy_array_error_body(mock: respx.MockRouter, client: SendURL) -> None:
    issues = [{"path": ["destinationUrl"], "message": "Invalid url"}]
    mock.post("/links").mock(return_value=httpx.Response(400, json={"error": issues}))
    with pytest.raises(BadRequestError) as info:
        client.links.create(destination_url="nope")
    assert info.value.code is None
    assert info.value.issues == issues


def test_non_json_success_body(mock: respx.MockRouter, client: SendURL) -> None:
    mock.get("/me").mock(return_value=httpx.Response(200, content=b"<html>proxy</html>"))
    with pytest.raises(SendURLError, match="isn't JSON"):
        client.account.get()


def test_connection_error_post(mock: respx.MockRouter, client: SendURL) -> None:
    route = mock.post("/links").mock(side_effect=httpx.ConnectError("Connection refused"))
    with pytest.raises(APIConnectionError) as info:
        client.links.create(destination_url="https://example.com")
    assert not isinstance(info.value, APITimeoutError)
    assert info.value.status_code is None
    assert route.call_count == 1


def test_timeout(mock: respx.MockRouter, client: SendURL, sleeps: list) -> None:  # type: ignore[type-arg]
    route = mock.get("/me").mock(side_effect=httpx.ReadTimeout("timed out"))
    with pytest.raises(APITimeoutError):
        client.account.get()
    assert route.call_count == 3  # a GET: the first try and two retries


def test_timeout_post_not_retried(mock: respx.MockRouter, client: SendURL) -> None:
    route = mock.post("/folders").mock(side_effect=httpx.WriteTimeout("timed out"))
    with pytest.raises(APITimeoutError):
        client.folders.create(name="x")
    assert route.call_count == 1


async def test_async_errors(mock: respx.MockRouter, aclient: AsyncSendURL) -> None:
    mock.get("/links/nope").mock(
        return_value=httpx.Response(404, json={"error": "link_not_found", "message": "Link not found"})
    )
    with pytest.raises(NotFoundError) as info:
        await aclient.links.get("nope")
    assert info.value.code == "link_not_found"

    mock.post("/links").mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(APITimeoutError):
        await aclient.links.create(destination_url="https://example.com")


def test_errors_exported() -> None:
    for name in [
        "SendURLError",
        "BadRequestError",
        "AuthenticationError",
        "PermissionDeniedError",
        "NotFoundError",
        "ConflictError",
        "UnprocessableEntityError",
        "RateLimitError",
        "InternalServerError",
        "ServiceUnavailableError",
        "APIConnectionError",
        "APITimeoutError",
    ]:
        assert hasattr(sendurl, name)
