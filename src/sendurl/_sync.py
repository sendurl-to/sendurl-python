"""The synchronous client, :class:`SendURL`."""

from __future__ import annotations

from types import TracebackType
from typing import Any, Iterator, List, Mapping, Optional, Sequence, Type, Union, cast

import httpx

from . import _endpoints as ep
from ._base import SyncTransport
from ._endpoints import DateLike, DateTimeLike, StrOrList
from ._export import CSVStream, PathLike
from ._types import (
    Account,
    AnalyticsClick,
    AnalyticsClickList,
    Breakdown,
    Click,
    ClickList,
    DeleteResponse,
    Domain,
    DomainList,
    Folder,
    FolderList,
    Link,
    LinkList,
    Overview,
    StatsDay,
    Tag,
    TagList,
)
from ._utils import NOT_GIVEN, NotGiven

__all__ = ["SendURL"]


class _Resource:
    def __init__(self, client: SendURL) -> None:
        self._client = client


class AccountResource(_Resource):
    def get(self) -> Account:
        """``GET /me``: the workspace the key acts in, its plan, limits and usage."""
        return cast(Account, self._client._request(ep.account_get()))


class LinkClicks(_Resource):
    def list(self, link_id: str, *, limit: Optional[int] = None) -> Iterator[Click]:
        """Every click of a link, newest first, following pages as you iterate.

        ``limit`` is the page size (1-10, default 10), not a total.
        """
        return cast(
            Iterator[Click],
            self._client._paginate(
                lambda cursor: ep.link_clicks_list(link_id, limit=limit, cursor=cursor), "clicks"
            ),
        )

    def list_page(
        self, link_id: str, *, limit: Optional[int] = None, cursor: Optional[str] = None
    ) -> ClickList:
        """One page of a link's clicks (``pagination.nextCursor`` reads the next)."""
        return cast(
            ClickList, self._client._request(ep.link_clicks_list(link_id, limit=limit, cursor=cursor))
        )

    def get(self, link_id: str, click_id: str) -> Click:
        """One click of the link."""
        return cast(Click, self._client._request(ep.link_clicks_get(link_id, click_id)))


class Links(_Resource):
    def __init__(self, client: SendURL) -> None:
        super().__init__(client)
        self.clicks = LinkClicks(client)

    def create(
        self,
        *,
        destination_url: str,
        slug: Optional[str] = None,
        title: Optional[str] = None,
        folder_id: Optional[str] = None,
        domain_id: Optional[str] = None,
        expires_at: Optional[DateTimeLike] = None,
        password: Optional[str] = None,
        ios_url: Optional[str] = None,
        android_url: Optional[str] = None,
        tag_ids: Optional[Sequence[str]] = None,
        qr_style: Optional[Mapping[str, Any]] = None,
        preview: Optional[Mapping[str, Any]] = None,
        ab_test: Optional[Mapping[str, Any]] = None,
    ) -> Link:
        """``POST /links``: create a short link. Arguments left as ``None`` are not sent.

        ``expires_at`` takes a timezone-aware ``datetime`` or an ISO 8601
        string with an offset. ``qr_style`` is ``{"fg", "bg", "dots", "corners"}``
        (see :class:`QrStyle`; ``"v": 1`` is added for you). Never retried (it
        could create the link twice).
        """
        req = ep.links_create(
            destination_url=destination_url,
            slug=slug,
            title=title,
            folder_id=folder_id,
            domain_id=domain_id,
            expires_at=expires_at,
            password=password,
            ios_url=ios_url,
            android_url=android_url,
            tag_ids=tag_ids,
            qr_style=qr_style,
            preview=preview,
            ab_test=ab_test,
        )
        return cast(Link, self._client._request(req))

    def list(
        self,
        *,
        status: Optional[StrOrList] = None,
        q: Optional[str] = None,
        sort: Optional[str] = None,
        folder_id: Optional[str] = None,
        tag_ids: Optional[Sequence[str]] = None,
        limit: Optional[int] = None,
    ) -> Iterator[Link]:
        """Every link matching the filters, following pages as you iterate.

        ``status``: ``"active"``, ``"disabled"``, ``"expired"``, ``"protected"``,
        ``"limit_reached"`` or a list of them (any). ``sort``:
        ``"created_desc"`` (default), ``"clicks_desc"``, ``"clicks_asc"``.
        ``limit`` is the page size (1-10).
        """
        return cast(
            Iterator[Link],
            self._client._paginate(
                lambda cursor: ep.links_list(
                    status=status,
                    q=q,
                    sort=sort,
                    folder_id=folder_id,
                    tag_ids=tag_ids,
                    limit=limit,
                    cursor=cursor,
                ),
                "links",
            ),
        )

    def list_page(
        self,
        *,
        status: Optional[StrOrList] = None,
        q: Optional[str] = None,
        sort: Optional[str] = None,
        folder_id: Optional[str] = None,
        tag_ids: Optional[Sequence[str]] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> LinkList:
        """One page of ``GET /links`` with ``summary``, ``usage`` and ``pagination``."""
        req = ep.links_list(
            status=status, q=q, sort=sort, folder_id=folder_id, tag_ids=tag_ids, limit=limit, cursor=cursor
        )
        return cast(LinkList, self._client._request(req))

    def get(self, link_id: str) -> Link:
        """``GET /links/:id``."""
        return cast(Link, self._client._request(ep.links_get(link_id)))

    def update(
        self,
        link_id: str,
        *,
        destination_url: Union[str, NotGiven] = NOT_GIVEN,
        title: Union[str, NotGiven, None] = NOT_GIVEN,
        active: Union[bool, NotGiven] = NOT_GIVEN,
        folder_id: Union[str, NotGiven] = NOT_GIVEN,
        expires_at: Union[DateTimeLike, NotGiven, None] = NOT_GIVEN,
        password: Union[str, NotGiven, None] = NOT_GIVEN,
        ios_url: Union[str, NotGiven, None] = NOT_GIVEN,
        android_url: Union[str, NotGiven, None] = NOT_GIVEN,
        tag_ids: Union[Sequence[str], NotGiven, None] = NOT_GIVEN,
        qr_style: Union[Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
        preview: Union[Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
        ab_test: Union[Mapping[str, Any], NotGiven, None] = NOT_GIVEN,
    ) -> Link:
        """``PATCH /links/:id``: change only the fields you pass.

        ``None`` clears a field (sent as ``null``): ``ios_url=None`` removes the
        iOS target, ``expires_at=None`` the expiry, ``ab_test=None`` ends the
        test without a winner, ``qr_style=None`` resets the plain code. A field
        you leave out is not touched. ``qr_style`` takes the same object as
        ``create()``.
        """
        req = ep.links_update(
            link_id,
            destination_url=destination_url,
            title=title,
            active=active,
            folder_id=folder_id,
            expires_at=expires_at,
            password=password,
            ios_url=ios_url,
            android_url=android_url,
            tag_ids=tag_ids,
            qr_style=qr_style,
            preview=preview,
            ab_test=ab_test,
        )
        return cast(Link, self._client._request(req))

    def delete(self, link_id: str) -> DeleteResponse:
        """``DELETE /links/:id`` (paid plans; Free gets ``plan_upgrade_required``: disable it instead)."""
        return cast(DeleteResponse, self._client._request(ep.links_delete(link_id)))

    def pick_winner(self, link_id: str, variant_id: str) -> Link:
        """``POST /links/:id/ab-test/winner``: end the test; the variant's URL becomes the destination."""
        req = ep.links_pick_winner(link_id, variant_id=variant_id)
        return cast(Link, self._client._request(req))

    def stats(self, link_id: str) -> List[StatsDay]:
        """``GET /links/:id/stats``: all-time clicks per UTC day (days with clicks only), oldest first."""
        return cast(List[StatsDay], self._client._request(ep.links_stats(link_id)))

    def export(
        self,
        *,
        status: Optional[StrOrList] = None,
        q: Optional[str] = None,
        folder_id: Optional[str] = None,
        tag_ids: Optional[Sequence[str]] = None,
    ) -> CSVStream:
        """``GET /links/export.csv``: every matching link as CSV, streamed.

        Errors (e.g. ``export_unavailable``) are raised here; iterate the
        returned :class:`CSVStream` for ``bytes`` chunks.
        """
        req = ep.links_export(status=status, q=q, folder_id=folder_id, tag_ids=tag_ids)
        return CSVStream(self._client._send(req, stream=True))

    def export_to_file(
        self,
        path: PathLike,
        *,
        status: Optional[StrOrList] = None,
        q: Optional[str] = None,
        folder_id: Optional[str] = None,
        tag_ids: Optional[Sequence[str]] = None,
    ) -> int:
        """Write the CSV export to ``path``; returns the number of bytes written."""
        written = 0
        csv = self.export(status=status, q=q, folder_id=folder_id, tag_ids=tag_ids)
        with csv, open(path, "wb") as out:
            for chunk in csv:
                out.write(chunk)
                written += len(chunk)
        return written


class Analytics(_Resource):
    """``/analytics/*``. Send these one at a time: busy answers are 503
    ``analytics_unavailable`` (retried for you, honouring ``Retry-After``)."""

    def overview(
        self,
        *,
        from_: DateLike,
        to: DateLike,
        tz: Optional[str] = None,
        folder_id: Optional[str] = None,
        link_id: Optional[str] = None,
        compare: Optional[bool] = None,
    ) -> Overview:
        """KPIs, series, top links/tags/social and breakdowns over ``from_``..``to`` (inclusive)."""
        req = ep.analytics_overview(
            from_=from_, to=to, tz=tz, folder_id=folder_id, link_id=link_id, compare=compare
        )
        return cast(Overview, self._client._request(req))

    def breakdown(
        self,
        *,
        from_: DateLike,
        to: DateLike,
        dimension: str,
        tz: Optional[str] = None,
        folder_id: Optional[str] = None,
        link_id: Optional[str] = None,
        order: Optional[str] = None,
        limit: Optional[int] = None,
        by: Optional[str] = None,
        category: Optional[str] = None,
        count_only: Optional[bool] = None,
    ) -> Breakdown:
        """Clicks ranked by ``dimension``: ``link``, ``country``, ``device``,
        ``browser``, ``os``, ``referrer``, ``variant`` (needs ``link_id``), and
        on Pro and above ``city`` and ``utm`` (``by``: source, medium, campaign)."""
        req = ep.analytics_breakdown(
            from_=from_,
            to=to,
            dimension=dimension,
            tz=tz,
            folder_id=folder_id,
            link_id=link_id,
            order=order,
            limit=limit,
            by=by,
            category=category,
            count_only=count_only,
        )
        return cast(Breakdown, self._client._request(req))

    def clicks(
        self,
        *,
        from_: DateLike,
        to: DateLike,
        tz: Optional[str] = None,
        folder_id: Optional[str] = None,
        link_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Iterator[AnalyticsClick]:
        """Every click in the range, newest first, following pages as you iterate."""
        return cast(
            Iterator[AnalyticsClick],
            self._client._paginate(
                lambda cursor: ep.analytics_clicks(
                    from_=from_,
                    to=to,
                    tz=tz,
                    folder_id=folder_id,
                    link_id=link_id,
                    limit=limit,
                    cursor=cursor,
                ),
                "clicks",
            ),
        )

    def clicks_page(
        self,
        *,
        from_: DateLike,
        to: DateLike,
        tz: Optional[str] = None,
        folder_id: Optional[str] = None,
        link_id: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> AnalyticsClickList:
        """One page of clicks in the range."""
        req = ep.analytics_clicks(
            from_=from_, to=to, tz=tz, folder_id=folder_id, link_id=link_id, limit=limit, cursor=cursor
        )
        return cast(AnalyticsClickList, self._client._request(req))


class Folders(_Resource):
    def list(self, *, limit: Optional[int] = None) -> Iterator[Folder]:
        """Every folder (Default first). Org-level keys only."""
        return cast(
            Iterator[Folder],
            self._client._paginate(lambda cursor: ep.folders_list(limit=limit, cursor=cursor), "folders"),
        )

    def list_page(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> FolderList:
        return cast(FolderList, self._client._request(ep.folders_list(limit=limit, cursor=cursor)))

    def create(self, *, name: str) -> Folder:
        """``POST /folders`` (name 1-100 characters, unique ignoring case)."""
        return cast(Folder, self._client._request(ep.folders_create(name=name)))


class Tags(_Resource):
    def list(self, *, limit: Optional[int] = None) -> Iterator[Tag]:
        """Every tag of the workspace, by name."""
        return cast(
            Iterator[Tag],
            self._client._paginate(lambda cursor: ep.tags_list(limit=limit, cursor=cursor), "tags"),
        )

    def list_page(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> TagList:
        return cast(TagList, self._client._request(ep.tags_list(limit=limit, cursor=cursor)))


class Domains(_Resource):
    def list(self, *, limit: Optional[int] = None) -> Iterator[Domain]:
        """Every domain (snu.to subdomains and custom domains), newest first."""
        return cast(
            Iterator[Domain],
            self._client._paginate(lambda cursor: ep.domains_list(limit=limit, cursor=cursor), "domains"),
        )

    def list_page(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> DomainList:
        return cast(DomainList, self._client._request(ep.domains_list(limit=limit, cursor=cursor)))

    def get(self, domain_id: str) -> Domain:
        return cast(Domain, self._client._request(ep.domains_get(domain_id)))


class SendURL(SyncTransport):
    """The synchronous SendURL client.

    Args:
        api_key: an API key (``snu_...``); defaults to ``$SENDURL_API_KEY``.
        base_url: defaults to ``$SENDURL_BASE_URL``, else ``https://api.sendurl.to/api/v1``.
        timeout: seconds (or an ``httpx.Timeout``) per request; default 30.
        max_retries: retries of a GET on a connection error, 429, 502, 503
            or 504 (default 2). POST, PATCH and DELETE are never retried.
        http_client: an ``httpx.Client`` to use (proxies, transports...);
            ``close()`` leaves it open.
    """

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout, None] = 30.0,
        max_retries: int = 2,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            http_client=http_client,
        )
        self.account = AccountResource(self)
        self.links = Links(self)
        self.analytics = Analytics(self)
        self.folders = Folders(self)
        self.tags = Tags(self)
        self.domains = Domains(self)

    def __enter__(self) -> SendURL:
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()
