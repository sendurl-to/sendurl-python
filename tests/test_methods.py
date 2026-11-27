"""Every method's HTTP method, path, query and body, on the sync and async clients."""

from __future__ import annotations

import datetime as dt
import inspect
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional

import httpx
import pytest
import respx

import sendurl
from sendurl import AsyncSendURL, SendURL

UTC = dt.timezone.utc


@dataclass
class Case:
    id: str
    call: Callable[[Any], Any]
    method: str
    path: str
    params: Dict[str, str] = field(default_factory=dict)
    body: Optional[Dict[str, Any]] = None
    response: Any = field(default_factory=lambda: {"ok": True})


CASES = [
    Case("account.get", lambda c: c.account.get(), "GET", "/me", response={"via": "key"}),
    Case(
        "links.create.full",
        lambda c: c.links.create(
            destination_url="https://example.com/a",
            slug="launch",
            title="Launch",
            folder_id="fold-1",
            domain_id="dom-1",
            expires_at=dt.datetime(2027, 1, 2, 3, 4, 5, tzinfo=UTC),
            password="hunter22",
            ios_url="https://apps.apple.com/app/x",
            android_url="https://play.google.com/store/apps/details?id=x",
            tag_ids=["t1", "t2"],
            qr_style={"fg": "#000000", "bg": "#ffffff", "dots": "rounded", "corners": "dots"},
            preview={"title": "Hello", "description": None, "image": None},
            ab_test={
                "variants": [
                    {"id": "a", "url": "https://example.com/a", "weight": 50},
                    {"id": "b", "url": "https://example.com/b", "weight": 50},
                ]
            },
        ),
        "POST",
        "/links",
        body={
            "destinationUrl": "https://example.com/a",
            "slug": "launch",
            "title": "Launch",
            "folderId": "fold-1",
            "domainId": "dom-1",
            "expiresAt": "2027-01-02T03:04:05+00:00",
            "password": "hunter22",
            "iosUrl": "https://apps.apple.com/app/x",
            "androidUrl": "https://play.google.com/store/apps/details?id=x",
            "tagIds": ["t1", "t2"],
            "qrStyle": {"v": 1, "fg": "#000000", "bg": "#ffffff", "dots": "rounded", "corners": "dots"},
            "preview": {"title": "Hello", "description": None, "image": None},
            "abTest": {
                "variants": [
                    {"id": "a", "url": "https://example.com/a", "weight": 50},
                    {"id": "b", "url": "https://example.com/b", "weight": 50},
                ]
            },
        },
        response={"id": "l1", "shortUrl": "https://snu.to/launch"},
    ),
    Case(
        "links.create.minimal",
        lambda c: c.links.create(destination_url="https://example.com", expires_at="2027-01-01T00:00:00Z"),
        "POST",
        "/links",
        body={"destinationUrl": "https://example.com", "expiresAt": "2027-01-01T00:00:00Z"},
    ),
    Case(
        "links.list_page",
        lambda c: c.links.list_page(
            status=["active", "expired"],
            q="spring sale",
            sort="clicks_desc",
            folder_id="fold-1",
            tag_ids=["t1", "t2"],
            limit=5,
            cursor="CUR",
        ),
        "GET",
        "/links",
        params={
            "status": "active,expired",
            "q": "spring sale",
            "sort": "clicks_desc",
            "folderId": "fold-1",
            "tagIds": "t1,t2",
            "limit": "5",
            "cursor": "CUR",
        },
        response={"links": [], "pagination": {"hasMore": False, "nextCursor": None}},
    ),
    Case(
        "links.list_page.status_str",
        lambda c: c.links.list_page(status="disabled"),
        "GET",
        "/links",
        params={"status": "disabled"},
    ),
    Case("links.get", lambda c: c.links.get("l1"), "GET", "/links/l1"),
    Case(
        "links.get.encoded",
        lambda c: c.links.get("a/b?c"),
        "GET",
        "/links/a%2Fb%3Fc",
    ),
    Case(
        "links.update.sentinel",
        lambda c: c.links.update("l1", title="New title", ios_url=None),
        "PATCH",
        "/links/l1",
        body={"title": "New title", "iosUrl": None},
    ),
    Case(
        "links.update.many",
        lambda c: c.links.update(
            "l1",
            destination_url="https://example.com/new",
            active=False,
            folder_id="fold-2",
            expires_at=dt.datetime(2027, 6, 1, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30))),
            password=None,
            android_url="",
            tag_ids=None,
            qr_style=None,
            preview=None,
            ab_test=None,
        ),
        "PATCH",
        "/links/l1",
        body={
            "destinationUrl": "https://example.com/new",
            "active": False,
            "folderId": "fold-2",
            "expiresAt": "2027-06-01T12:00:00+05:30",
            "password": None,
            "androidUrl": "",
            "tagIds": None,
            "qrStyle": None,
            "preview": None,
            "abTest": None,
        },
    ),
    Case(
        "links.update.clear_expiry",
        lambda c: c.links.update("l1", expires_at=None, tag_ids=["t9"]),
        "PATCH",
        "/links/l1",
        body={"expiresAt": None, "tagIds": ["t9"]},
    ),
    Case(
        "links.delete",
        lambda c: c.links.delete("l1"),
        "DELETE",
        "/links/l1",
        response={"message": "Link deleted"},
    ),
    Case(
        "links.pick_winner",
        lambda c: c.links.pick_winner("l1", variant_id="b"),
        "POST",
        "/links/l1/ab-test/winner",
        body={"variantId": "b"},
    ),
    Case(
        "links.stats",
        lambda c: c.links.stats("l1"),
        "GET",
        "/links/l1/stats",
        response=[{"date": "2026-11-01", "count": 3}],
    ),
    Case(
        "links.clicks.list_page",
        lambda c: c.links.clicks.list_page("l1", limit=3, cursor="CC"),
        "GET",
        "/links/l1/clicks",
        params={"limit": "3", "cursor": "CC"},
    ),
    Case("links.clicks.get", lambda c: c.links.clicks.get("l1", "k1"), "GET", "/links/l1/clicks/k1"),
    Case(
        "analytics.overview",
        lambda c: c.analytics.overview(
            from_=dt.date(2026, 11, 1),
            to="2026-11-07",
            tz="Europe/Paris",
            folder_id="fold-1",
            link_id="l1",
            compare=False,
        ),
        "GET",
        "/analytics/overview",
        params={
            "from": "2026-11-01",
            "to": "2026-11-07",
            "tz": "Europe/Paris",
            "folderId": "fold-1",
            "linkId": "l1",
            "compare": "false",
        },
    ),
    Case(
        "analytics.overview.minimal",
        lambda c: c.analytics.overview(from_="2026-11-01", to=dt.datetime(2026, 11, 7, 23, 0)),
        "GET",
        "/analytics/overview",
        params={"from": "2026-11-01", "to": "2026-11-07"},
    ),
    Case(
        "analytics.breakdown.utm",
        lambda c: c.analytics.breakdown(
            from_="2026-11-01", to="2026-11-07", dimension="utm", by="medium", order="asc", limit=5
        ),
        "GET",
        "/analytics/breakdown",
        params={
            "from": "2026-11-01",
            "to": "2026-11-07",
            "dimension": "utm",
            "by": "medium",
            "order": "asc",
            "limit": "5",
        },
    ),
    Case(
        "analytics.breakdown.city_count",
        lambda c: c.analytics.breakdown(
            from_="2026-11-01", to="2026-11-07", dimension="city", count_only=True, tz="UTC"
        ),
        "GET",
        "/analytics/breakdown",
        params={
            "from": "2026-11-01",
            "to": "2026-11-07",
            "dimension": "city",
            "countOnly": "true",
            "tz": "UTC",
        },
    ),
    Case(
        "analytics.breakdown.social",
        lambda c: c.analytics.breakdown(
            from_="2026-11-01", to="2026-11-07", dimension="referrer", category="social"
        ),
        "GET",
        "/analytics/breakdown",
        params={"from": "2026-11-01", "to": "2026-11-07", "dimension": "referrer", "category": "social"},
    ),
    Case(
        "analytics.clicks_page",
        lambda c: c.analytics.clicks_page(
            from_="2026-11-01", to="2026-11-07", link_id="l1", limit=10, cursor="AC"
        ),
        "GET",
        "/analytics/clicks",
        params={"from": "2026-11-01", "to": "2026-11-07", "linkId": "l1", "limit": "10", "cursor": "AC"},
    ),
    Case(
        "folders.list_page",
        lambda c: c.folders.list_page(limit=2, cursor="F"),
        "GET",
        "/folders",
        params={"limit": "2", "cursor": "F"},
    ),
    Case(
        "folders.create",
        lambda c: c.folders.create(name="Marketing"),
        "POST",
        "/folders",
        body={"name": "Marketing"},
    ),
    Case("tags.list_page", lambda c: c.tags.list_page(), "GET", "/tags"),
    Case(
        "domains.list_page", lambda c: c.domains.list_page(limit=1), "GET", "/domains", params={"limit": "1"}
    ),
    Case("domains.get", lambda c: c.domains.get("d1"), "GET", "/domains/d1"),
]


def _check(route: respx.Route, case: Case) -> None:
    assert route.call_count == 1
    request = route.calls.last.request
    assert request.method == case.method
    assert request.url.raw_path.split(b"?")[0].decode() == "/api/v1" + case.path
    assert dict(request.url.params) == case.params
    if case.body is None:
        assert request.content == b""
        assert "content-type" not in request.headers
    else:
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == case.body
    assert request.headers["authorization"].startswith("Bearer snu_")
    assert request.headers["user-agent"] == f"sendurl-python/{sendurl.__version__}"


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
def test_sync(case: Case, client: SendURL, mock: respx.MockRouter) -> None:
    route = mock.route(method=case.method, url__regex=r".*").mock(
        return_value=httpx.Response(200, json=case.response)
    )
    result = case.call(client)
    assert result == case.response
    _check(route, case)


@pytest.mark.parametrize("case", CASES, ids=[c.id for c in CASES])
async def test_async(case: Case, aclient: AsyncSendURL, mock: respx.MockRouter) -> None:
    route = mock.route(method=case.method, url__regex=r".*").mock(
        return_value=httpx.Response(200, json=case.response)
    )
    pending = case.call(aclient)
    assert inspect.isawaitable(pending)
    result = await pending
    assert result == case.response
    _check(route, case)


def test_same_surface() -> None:
    """Both clients expose the same resources and methods with the same parameters."""
    sync = SendURL(api_key="snu_x")
    asy = AsyncSendURL(api_key="snu_x")
    for resource in ["account", "links", "analytics", "folders", "tags", "domains", "links.clicks"]:
        s_obj: Any = sync
        a_obj: Any = asy
        for part in resource.split("."):
            s_obj = getattr(s_obj, part)
            a_obj = getattr(a_obj, part)
        s_methods = {n for n in dir(s_obj) if not n.startswith("_") and callable(getattr(s_obj, n))}
        a_methods = {n for n in dir(a_obj) if not n.startswith("_") and callable(getattr(a_obj, n))}
        assert s_methods == a_methods, resource
        for name in s_methods:
            s_sig = inspect.signature(getattr(s_obj, name))
            a_sig = inspect.signature(getattr(a_obj, name))
            assert list(s_sig.parameters) == list(a_sig.parameters), f"{resource}.{name}"
    sync.close()
