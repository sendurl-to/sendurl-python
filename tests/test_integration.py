"""End-to-end scenario against a real SendURL platform.

Skipped unless both SENDURL_BASE_URL and SENDURL_API_KEY are set, e.g. against
a local stack:

    SENDURL_BASE_URL=http://localhost:1911/api/v1 SENDURL_API_KEY=snu_... \\
        uv run pytest tests/test_integration.py -v

It creates one link (and disables or deletes it at the end). Use an org-level
key with every scope.
"""

from __future__ import annotations

import datetime as dt
import os
import uuid

import pytest

from sendurl import (
    AsyncSendURL,
    BadRequestError,
    NotFoundError,
    PermissionDeniedError,
    SendURL,
)

BASE_URL = os.environ.get("SENDURL_BASE_URL")
API_KEY = os.environ.get("SENDURL_API_KEY")

pytestmark = pytest.mark.skipif(
    not (BASE_URL and API_KEY), reason="set SENDURL_BASE_URL and SENDURL_API_KEY to run"
)


def _today() -> str:
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def test_full_scenario() -> None:
    with SendURL(api_key=API_KEY, base_url=BASE_URL) as client:
        me = client.account.get()
        assert me["via"] == "key"
        assert "plan" in me and "usage" in me

        slug = f"sdk-py-{uuid.uuid4().hex[:10]}"
        link = client.links.create(
            destination_url="https://example.com/sdk-python", slug=slug, title="SDK test"
        )
        link_id = link["id"]
        try:
            assert link["slug"] == slug
            assert link["destinationUrl"] == "https://example.com/sdk-python"
            assert link["shortUrl"].endswith("/" + slug)

            got = client.links.get(link_id)
            assert got["id"] == link_id
            assert "password" not in got

            found = None
            for item in client.links.list(q=slug):
                if item["id"] == link_id:
                    found = item
                    break
            assert found is not None, "the new link is in the list"

            page = client.links.list_page(limit=1)
            assert len(page["links"]) <= 1
            assert "pagination" in page

            updated = client.links.update(link_id, title="SDK test (renamed)", ios_url=None)
            assert updated["title"] == "SDK test (renamed)"
            assert updated.get("iosUrl") is None

            stats = client.links.stats(link_id)
            assert isinstance(stats, list)

            clicks = list(client.links.clicks.list(link_id))
            assert isinstance(clicks, list)

            today = _today()
            overview = client.analytics.overview(from_=today, to=today)
            assert "kpis" in overview and "range" in overview

            folders = list(client.folders.list())
            assert any(f.get("isDefault") for f in folders)

            tags = list(client.tags.list())
            assert isinstance(tags, list)

            with pytest.raises(NotFoundError) as not_found:
                client.links.get(str(uuid.uuid4()))
            assert not_found.value.code == "link_not_found"

            with pytest.raises(BadRequestError) as invalid:
                client.links.list_page(limit=11)
            assert invalid.value.code == "validation_error"
            assert invalid.value.issues
        finally:
            try:
                deleted = client.links.delete(link_id)
                assert deleted.get("message")
            except PermissionDeniedError as exc:
                # The Free plan can't delete links: disable it instead (a pass).
                assert exc.code == "plan_upgrade_required"
                client.links.update(link_id, active=False)


async def test_async_subset() -> None:
    async with AsyncSendURL(api_key=API_KEY, base_url=BASE_URL) as client:
        me = await client.account.get()
        assert "plan" in me
        page = await client.links.list_page(limit=2)
        assert "links" in page
        count = 0
        async for _ in client.links.list(limit=2):
            count += 1
            if count >= 3:
                break
        today = _today()
        overview = await client.analytics.overview(from_=today, to=today)
        assert "kpis" in overview
        with pytest.raises(NotFoundError):
            await client.links.get(str(uuid.uuid4()))
