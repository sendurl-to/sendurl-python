"""Every API call as a pure function from Python arguments to a :class:`Req`.

Both clients' resources call these, so the mapping from snake_case arguments
to the API's camelCase query and body (and every conversion) is written once.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, Mapping, Optional, Sequence, Union

from ._base import Req
from ._utils import (
    NotGiven,
    bool_param,
    compact,
    csv_param,
    given,
    iso_date,
    iso_datetime,
    path_segment,
)

DateLike = Union[_dt.date, str]
DateTimeLike = Union[_dt.datetime, str]
StrOrList = Union[str, Sequence[str]]


def _links(link_id: str) -> str:
    return f"/links/{path_segment(link_id, 'link_id')}"


def _page_params(limit: Optional[int], cursor: Optional[str]) -> Dict[str, Any]:
    return compact({"limit": limit, "cursor": cursor})


def _tag_ids(value: Optional[Sequence[str]]) -> Optional[list[str]]:
    if value is None:
        return None
    if isinstance(value, str):
        raise TypeError("tag_ids must be a list of tag ids, not a string")
    return list(value)


def _expires(value: Union[DateTimeLike, NotGiven, None]) -> Union[str, NotGiven, None]:
    if value is None or isinstance(value, NotGiven):
        return value
    return iso_datetime(value, "expires_at")


def _obj(value: Union[Mapping[str, Any], NotGiven, None]) -> Union[Dict[str, Any], NotGiven, None]:
    if value is None or isinstance(value, NotGiven):
        return value
    return dict(value)


def _qr_style(value: Union[Mapping[str, Any], NotGiven, None]) -> Union[Dict[str, Any], NotGiven, None]:
    """A QR style with its version: the API takes exactly fg, bg, dots, corners and v (1)."""
    if value is None or isinstance(value, NotGiven):
        return value
    style = dict(value)
    style.setdefault("v", 1)
    return style


# --- account -----------------------------------------------------------------


def account_get() -> Req:
    return Req("GET", "/me")


# --- links -------------------------------------------------------------------


def links_create(
    *,
    destination_url: str,
    slug: Optional[str],
    title: Optional[str],
    folder_id: Optional[str],
    domain_id: Optional[str],
    expires_at: Optional[DateTimeLike],
    password: Optional[str],
    ios_url: Optional[str],
    android_url: Optional[str],
    tag_ids: Optional[Sequence[str]],
    qr_style: Optional[Mapping[str, Any]],
    preview: Optional[Mapping[str, Any]],
    ab_test: Optional[Mapping[str, Any]],
) -> Req:
    body = compact(
        {
            "destinationUrl": destination_url,
            "slug": slug,
            "title": title,
            "folderId": folder_id,
            "domainId": domain_id,
            "expiresAt": _expires(expires_at),
            "password": password,
            "iosUrl": ios_url,
            "androidUrl": android_url,
            "tagIds": _tag_ids(tag_ids),
            "qrStyle": _qr_style(qr_style),
            "preview": _obj(preview),
            "abTest": _obj(ab_test),
        }
    )
    return Req("POST", "/links", json=body)


def links_list(
    *,
    status: Optional[StrOrList],
    q: Optional[str],
    sort: Optional[str],
    folder_id: Optional[str],
    tag_ids: Optional[Sequence[str]],
    limit: Optional[int],
    cursor: Optional[str],
) -> Req:
    tags = _tag_ids(tag_ids)
    params = compact(
        {
            "status": csv_param(status) if status is not None else None,
            "q": q,
            "sort": sort,
            "folderId": folder_id,
            "tagIds": ",".join(tags) if tags else None,
        }
    )
    params.update(_page_params(limit, cursor))
    return Req("GET", "/links", params=params)


def links_get(link_id: str) -> Req:
    return Req("GET", _links(link_id))


def links_update(
    link_id: str,
    *,
    destination_url: Union[str, NotGiven],
    title: Union[str, NotGiven, None],
    active: Union[bool, NotGiven],
    folder_id: Union[str, NotGiven],
    expires_at: Union[DateTimeLike, NotGiven, None],
    password: Union[str, NotGiven, None],
    ios_url: Union[str, NotGiven, None],
    android_url: Union[str, NotGiven, None],
    tag_ids: Union[Sequence[str], NotGiven, None],
    qr_style: Union[Mapping[str, Any], NotGiven, None],
    preview: Union[Mapping[str, Any], NotGiven, None],
    ab_test: Union[Mapping[str, Any], NotGiven, None],
) -> Req:
    body = given(
        {
            "destinationUrl": destination_url,
            "title": title,
            "active": active,
            "folderId": folder_id,
            "expiresAt": _expires(expires_at),
            "password": password,
            "iosUrl": ios_url,
            "androidUrl": android_url,
            "tagIds": tag_ids if isinstance(tag_ids, NotGiven) else _tag_ids(tag_ids),
            "qrStyle": _qr_style(qr_style),
            "preview": _obj(preview),
            "abTest": _obj(ab_test),
        }
    )
    return Req("PATCH", _links(link_id), json=body)


def links_delete(link_id: str) -> Req:
    return Req("DELETE", _links(link_id))


def links_pick_winner(link_id: str, *, variant_id: str) -> Req:
    return Req("POST", f"{_links(link_id)}/ab-test/winner", json={"variantId": variant_id})


def links_export(
    *,
    status: Optional[StrOrList],
    q: Optional[str],
    folder_id: Optional[str],
    tag_ids: Optional[Sequence[str]],
) -> Req:
    tags = _tag_ids(tag_ids)
    params = compact(
        {
            "status": csv_param(status) if status is not None else None,
            "q": q,
            "folderId": folder_id,
            "tagIds": ",".join(tags) if tags else None,
        }
    )
    return Req("GET", "/links/export.csv", params=params)


def links_stats(link_id: str) -> Req:
    return Req("GET", f"{_links(link_id)}/stats")


def link_clicks_list(link_id: str, *, limit: Optional[int], cursor: Optional[str]) -> Req:
    return Req("GET", f"{_links(link_id)}/clicks", params=_page_params(limit, cursor))


def link_clicks_get(link_id: str, click_id: str) -> Req:
    return Req("GET", f"{_links(link_id)}/clicks/{path_segment(click_id, 'click_id')}")


# --- analytics ---------------------------------------------------------------


def _range(
    from_: DateLike,
    to: DateLike,
    tz: Optional[str],
    folder_id: Optional[str],
    link_id: Optional[str],
) -> Dict[str, Any]:
    return compact(
        {
            "from": iso_date(from_, "from_"),
            "to": iso_date(to, "to"),
            "tz": tz,
            "folderId": folder_id,
            "linkId": link_id,
        }
    )


def analytics_overview(
    *,
    from_: DateLike,
    to: DateLike,
    tz: Optional[str],
    folder_id: Optional[str],
    link_id: Optional[str],
    compare: Optional[bool],
) -> Req:
    params = _range(from_, to, tz, folder_id, link_id)
    if compare is not None:
        params["compare"] = bool_param(compare)
    return Req("GET", "/analytics/overview", params=params)


def analytics_breakdown(
    *,
    from_: DateLike,
    to: DateLike,
    dimension: str,
    tz: Optional[str],
    folder_id: Optional[str],
    link_id: Optional[str],
    order: Optional[str],
    limit: Optional[int],
    by: Optional[str],
    category: Optional[str],
    count_only: Optional[bool],
) -> Req:
    params = _range(from_, to, tz, folder_id, link_id)
    params.update(
        compact(
            {
                "dimension": dimension,
                "order": order,
                "limit": limit,
                "by": by,
                "category": category,
                "countOnly": bool_param(count_only) if count_only is not None else None,
            }
        )
    )
    return Req("GET", "/analytics/breakdown", params=params)


def analytics_clicks(
    *,
    from_: DateLike,
    to: DateLike,
    tz: Optional[str],
    folder_id: Optional[str],
    link_id: Optional[str],
    limit: Optional[int],
    cursor: Optional[str],
) -> Req:
    params = _range(from_, to, tz, folder_id, link_id)
    params.update(_page_params(limit, cursor))
    return Req("GET", "/analytics/clicks", params=params)


# --- folders, tags, domains --------------------------------------------------


def folders_list(*, limit: Optional[int], cursor: Optional[str]) -> Req:
    return Req("GET", "/folders", params=_page_params(limit, cursor))


def folders_create(*, name: str) -> Req:
    return Req("POST", "/folders", json={"name": name})


def tags_list(*, limit: Optional[int], cursor: Optional[str]) -> Req:
    return Req("GET", "/tags", params=_page_params(limit, cursor))


def domains_list(*, limit: Optional[int], cursor: Optional[str]) -> Req:
    return Req("GET", "/domains", params=_page_params(limit, cursor))


def domains_get(domain_id: str) -> Req:
    return Req("GET", f"/domains/{path_segment(domain_id, 'domain_id')}")
