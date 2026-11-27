"""Typed shapes of the API's JSON responses (and a few request objects).

Responses are returned as plain dicts parsed from JSON; these ``TypedDict``s
describe them for type checkers and editors. Keys stay camelCase, exactly as
on the wire. Every TypedDict is ``total=False``: a field may be absent, and a
field the server adds later simply shows up in the dict, so a new server
release never breaks your code.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, TypedDict, Union

__all__ = [
    "AbTest",
    "AbTestParam",
    "AbTestVariant",
    "Account",
    "AccountKey",
    "AccountPlan",
    "AccountUsage",
    "AnalyticsClick",
    "AnalyticsClickList",
    "AnalyticsLimits",
    "AnalyticsLocked",
    "AnalyticsPrevious",
    "AnalyticsRange",
    "Breakdown",
    "BreakdownLink",
    "BreakdownRow",
    "Click",
    "ClickList",
    "DeleteResponse",
    "Domain",
    "DomainList",
    "DomainUsage",
    "Folder",
    "FolderList",
    "Kpis",
    "Link",
    "LinkDomain",
    "LinkList",
    "LinkPreview",
    "LinkTag",
    "Overview",
    "Pagination",
    "QrStyle",
    "ReferrerKey",
    "StatsDay",
    "Tag",
    "TagList",
]


class Pagination(TypedDict, total=False):
    limit: int
    nextCursor: Optional[str]
    hasMore: bool
    total: int


# --- links -------------------------------------------------------------------


class LinkTag(TypedDict, total=False):
    id: str
    name: str
    color: str


class LinkDomain(TypedDict, total=False):
    id: str
    hostname: str
    removed: bool
    active: bool


class _QrStyleRequired(TypedDict):
    fg: str
    bg: str
    dots: Literal["square", "rounded", "dots"]
    corners: Literal["square", "rounded", "dots"]


class QrStyle(_QrStyleRequired, total=False):
    """``links.qrStyle``: exactly ``{"v": 1, "fg": "#rrggbb", "bg": "#rrggbb", "dots": ..., "corners": ...}``.

    The API refuses any other key. ``v`` (always 1) may be left out when you
    send a style: the client adds it. ``fg`` and ``bg`` are hex colours, the
    foreground darker than the background (contrast at least 4:1); ``dots``
    and ``corners`` are ``"square"``, ``"rounded"`` or ``"dots"``. A style equal
    to the plain code is stored as ``None``.
    """

    v: Literal[1]


class LinkPreview(TypedDict, total=False):
    """``links.preview``: the card social and chat apps show (title 1-120,
    description up to 300, image an https URL)."""

    v: int
    title: str
    description: Optional[str]
    image: Optional[str]


class AbTestVariant(TypedDict, total=False):
    id: str  # "a" | "b" | "c" | "d"
    url: str
    weight: int  # 1-99, the weights sum to 100


class AbTest(TypedDict, total=False):
    v: int
    variants: List[AbTestVariant]
    startedAt: str


class AbTestParam(TypedDict, total=False):
    """An A/B test to start or edit: 2-4 variants (Free: 2) whose weights sum to 100."""

    variants: List[AbTestVariant]


class Link(TypedDict, total=False):
    """A link, as ``create``, ``get``, ``update`` and each ``list`` item return it.

    ``totalClicks`` is on list items and ``get``; ``qrScans`` and
    ``hasVariantClicks`` only on ``get``. The password itself is never
    returned to an API key: ``passwordProtected`` says whether one is set.
    """

    id: str
    slug: str
    shortUrl: str
    qrUrl: str
    destinationUrl: str
    iosUrl: Optional[str]
    androidUrl: Optional[str]
    title: Optional[str]
    active: bool
    moderated: bool
    expiresAt: Optional[str]
    passwordProtected: bool
    limitDisabled: bool
    visitsCount: int
    visitsLimit: Optional[int]
    folderId: Optional[str]
    orgId: Optional[str]
    userId: Optional[str]
    domainId: Optional[str]
    domain: Optional[LinkDomain]
    tags: List[LinkTag]
    qrStyle: Optional[QrStyle]
    preview: Optional[LinkPreview]
    abTest: Optional[AbTest]
    totalClicks: int
    qrScans: int
    hasVariantClicks: bool
    createdAt: str
    updatedAt: str


class LinkSummary(TypedDict, total=False):
    totalLinks: int
    activeLinks: int
    totalClicks: int


class LinkUsage(TypedDict, total=False):
    linksUsed: int
    linksLimit: int


class LinkListPlan(TypedDict, total=False):
    slug: str
    name: str
    linksLimit: int
    visitsLimitPerLink: Optional[int]


class LinkListFilter(TypedDict, total=False):
    status: Optional[str]
    tagIds: Optional[List[str]]
    q: Optional[str]


class LinkList(TypedDict, total=False):
    """One page of ``GET /links``. ``summary`` may be ``None`` for a very large workspace."""

    links: List[Link]
    summary: Optional[LinkSummary]
    usage: LinkUsage
    plan: LinkListPlan
    filter: LinkListFilter
    sort: str
    pagination: Pagination


class DeleteResponse(TypedDict, total=False):
    message: str


class StatsDay(TypedDict, total=False):
    """One UTC day with at least one click."""

    date: str
    count: int


class Click(TypedDict, total=False):
    """One click of a link. Never the visitor's IP address.

    ``city`` is ``None`` with ``cityLocked: True`` on the Free plan.
    """

    id: str
    linkId: str
    clickedAt: str
    userAgent: Optional[str]
    referer: Optional[str]
    country: Optional[str]
    city: Optional[str]
    cityLocked: bool
    device: Optional[str]
    deviceVendor: Optional[str]
    deviceModel: Optional[str]
    browser: Optional[str]
    browserVersion: Optional[str]
    browserMajor: Optional[str]
    browserType: Optional[str]
    engineName: Optional[str]
    engineVersion: Optional[str]
    os: Optional[str]
    osVersion: Optional[str]
    cpuArchitecture: Optional[str]
    source: Optional[str]
    variant: Optional[str]


class ClickList(TypedDict, total=False):
    clicks: List[Click]
    pagination: Pagination


# --- account -----------------------------------------------------------------


class AccountPlan(TypedDict, total=False):
    slug: str
    name: str
    linksLimit: int
    visitsLimitPerLink: Optional[int]
    subdomainsLimit: int
    customDomainsLimit: int
    previewsLimit: Optional[int]
    qrStylesLimit: Optional[int]
    abTestsLimit: Optional[int]
    abVariantsMax: int


class AccountUsage(TypedDict, total=False):
    linksUsed: int
    linksAtVisitLimit: int
    linksOverHalfVisitLimit: int
    previewsUsed: int
    qrStylesUsed: int
    abTestsUsed: int


class AccountKey(TypedDict, total=False):
    id: str
    name: str
    keyPrefix: str
    expiresAt: Optional[str]
    scopes: Optional[List[str]]


class _IdName(TypedDict, total=False):
    id: str
    name: str


class Account(TypedDict, total=False):
    """``GET /me``: the workspace (org) the key acts in, its plan, limits and usage.

    ``folder`` is the folder a folder-level key is confined to (``None`` for an org key).
    """

    via: str
    org: _IdName
    role: Optional[str]
    folder: Optional[_IdName]
    plan: AccountPlan
    usage: AccountUsage
    key: AccountKey


# --- folders, tags, domains --------------------------------------------------


class Folder(TypedDict, total=False):
    id: str
    name: str
    isDefault: bool
    linksCount: int
    createdAt: str
    updatedAt: str


class FolderList(TypedDict, total=False):
    folders: List[Folder]
    pagination: Pagination


class Tag(TypedDict, total=False):
    id: str
    name: str
    color: str
    linksCount: int
    createdAt: str


class TagUsage(TypedDict, total=False):
    tagsUsed: int
    tagsLimit: Optional[int]


class TagList(TypedDict, total=False):
    tags: List[Tag]
    usage: TagUsage
    pagination: Pagination


class DomainDnsRecord(TypedDict, total=False):
    name: str
    target: str
    value: Optional[str]
    verified: bool


class DomainDns(TypedDict, total=False):
    cname: DomainDnsRecord
    txt: DomainDnsRecord
    advice: str


class DomainCloudflare(TypedDict, total=False):
    status: Optional[str]
    sslStatus: Optional[str]
    message: Optional[str]


class Domain(TypedDict, total=False):
    """A snu.to subdomain or a custom domain. ``status``: ``pending``, ``active`` or ``failed``."""

    id: str
    type: str
    hostname: str
    hostnameUnicode: str
    status: str
    linksCount: int
    createdAt: str
    verifiedAt: Optional[str]
    checkedAt: Optional[str]
    dns: Optional[DomainDns]
    cloudflare: Optional[DomainCloudflare]


class _UsedLimit(TypedDict, total=False):
    used: int
    limit: int


class DomainUsage(TypedDict, total=False):
    subdomains: _UsedLimit
    customDomains: _UsedLimit


class DomainList(TypedDict, total=False):
    domains: List[Domain]
    usage: DomainUsage
    subdomainParent: str
    cnameTarget: str
    pagination: Pagination


# --- analytics ---------------------------------------------------------------

# The range answered (dates possibly clamped to today), with its instants.
# Functional syntax: "from" is a Python keyword.

AnalyticsRange = TypedDict(
    "AnalyticsRange",
    {
        "from": str,
        "to": str,
        "tz": str,
        "days": int,
        "granularity": str,
        "start": str,
        "end": str,
    },
    total=False,
)


class AnalyticsPrevious(TypedDict, total=False):
    start: str
    end: str


class AnalyticsLimits(TypedDict, total=False):
    historyDays: int
    earliest: str


class AnalyticsLocked(TypedDict, total=False):
    uniqueVisitors: bool
    city: bool
    utm: bool


class ReferrerKey(TypedDict, total=False):
    """A referrer channel: ``kind`` is ``qr``, ``direct``, ``other`` or ``host``."""

    kind: str
    host: Optional[str]
    source: Optional[str]
    label: str


class Kpis(TypedDict, total=False):
    clicks: int
    uniqueVisitors: Optional[int]
    dailyAverage: float
    qrScans: int
    previous: Optional[Dict[str, Any]]


class BreakdownLink(TypedDict, total=False):
    id: str
    slug: str
    title: Optional[str]
    shortUrl: str
    active: bool
    moderated: bool
    expiresAt: Optional[str]
    passwordProtected: bool


class Overview(TypedDict, total=False):
    """``GET /analytics/overview``. Nested aggregates are plain dicts; see the API reference."""

    range: AnalyticsRange
    previous: Optional[AnalyticsPrevious]
    limits: AnalyticsLimits
    kpis: Kpis
    locked: AnalyticsLocked
    links: Optional[Dict[str, Any]]
    topLinks: Optional[List[Dict[str, Any]]]
    topTags: Optional[Dict[str, Any]]
    social: Dict[str, Any]
    olderClicks: Optional[bool]
    series: List[Dict[str, Any]]
    breakdowns: Dict[str, Any]
    generatedAt: str


class BreakdownRow(TypedDict, total=False):
    """``key`` is a string (or ``None`` for unknown), a :class:`ReferrerKey` for
    ``referrer``, ``{"country", "city"}`` for ``city``, the link id for ``link``."""

    key: Union[str, Dict[str, Any], None]
    clicks: int
    uniqueVisitors: Optional[int]
    share: float
    previousClicks: int
    change: Optional[float]
    spark: List[int]
    link: BreakdownLink
    variant: Dict[str, Any]


class Breakdown(TypedDict, total=False):
    """``GET /analytics/breakdown``. With ``dimension="city", count_only=True``
    only ``dimension``, ``countOnly``, ``cities``, ``topCityShare``, ``range``
    and ``limits`` are present."""

    dimension: str
    by: str
    category: str
    order: str
    range: AnalyticsRange
    previous: AnalyticsPrevious
    limits: AnalyticsLimits
    rows: List[BreakdownRow]
    abTest: Optional[AbTest]
    rowCount: int
    total: Dict[str, Any]
    restClicks: int
    locked: AnalyticsLocked
    countOnly: bool
    cities: int
    topCityShare: Optional[float]


class AnalyticsClick(TypedDict, total=False):
    id: str
    linkId: str
    slug: str
    shortUrl: str
    clickedAt: str
    country: Optional[str]
    city: Optional[str]
    cityLocked: bool
    device: Optional[str]
    browser: Optional[str]
    os: Optional[str]
    referrer: ReferrerKey


class AnalyticsClickList(TypedDict, total=False):
    """``pagination.total`` (the range's click count) is on the first page only."""

    clicks: List[AnalyticsClick]
    pagination: Pagination
