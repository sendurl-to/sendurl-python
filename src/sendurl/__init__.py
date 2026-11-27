"""The official Python client for the SendURL REST API.

>>> from sendurl import SendURL
>>> client = SendURL()  # reads SENDURL_API_KEY
>>> link = client.links.create(destination_url="https://example.com")
>>> link["shortUrl"]
"""

from ._async import AsyncSendURL
from ._base import DEFAULT_BASE_URL
from ._errors import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    SendURLError,
    ServiceUnavailableError,
    UnprocessableEntityError,
)
from ._export import AsyncCSVStream, CSVStream
from ._sync import SendURL
from ._types import (
    AbTest,
    AbTestParam,
    AbTestVariant,
    Account,
    AnalyticsClick,
    AnalyticsClickList,
    Breakdown,
    BreakdownRow,
    Click,
    ClickList,
    DeleteResponse,
    Domain,
    DomainList,
    Folder,
    FolderList,
    Link,
    LinkList,
    LinkPreview,
    Overview,
    Pagination,
    QrStyle,
    StatsDay,
    Tag,
    TagList,
)
from ._utils import NOT_GIVEN, NotGiven
from ._version import __version__

__all__ = [
    "DEFAULT_BASE_URL",
    "NOT_GIVEN",
    "APIConnectionError",
    "APITimeoutError",
    "AbTest",
    "AbTestParam",
    "AbTestVariant",
    "Account",
    "AnalyticsClick",
    "AnalyticsClickList",
    "AsyncCSVStream",
    "AsyncSendURL",
    "AuthenticationError",
    "BadRequestError",
    "Breakdown",
    "BreakdownRow",
    "CSVStream",
    "Click",
    "ClickList",
    "ConflictError",
    "DeleteResponse",
    "Domain",
    "DomainList",
    "Folder",
    "FolderList",
    "InternalServerError",
    "Link",
    "LinkList",
    "LinkPreview",
    "NotFoundError",
    "NotGiven",
    "Overview",
    "Pagination",
    "PermissionDeniedError",
    "QrStyle",
    "RateLimitError",
    "SendURL",
    "SendURLError",
    "ServiceUnavailableError",
    "StatsDay",
    "Tag",
    "TagList",
    "UnprocessableEntityError",
    "__version__",
]
