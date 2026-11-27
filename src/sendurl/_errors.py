"""The exceptions the clients raise.

Every API error has one JSON shape, ``{"error": "<code>", "message": "...",
"issues": [...]}`` plus fields of its own for some codes (``limit``,
``current``, ``feature``, ``requiredPlan``, ...). Branch on ``code`` (stable),
never on ``message`` (may be reworded).
"""

from __future__ import annotations

import email.utils
import json
import time
from typing import Any, Dict, List, Mapping, Optional, Type

__all__ = [
    "APIConnectionError",
    "APITimeoutError",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "InternalServerError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitError",
    "SendURLError",
    "ServiceUnavailableError",
    "UnprocessableEntityError",
]


class SendURLError(Exception):
    """Base class of every error this library raises.

    Attributes:
        status_code: the HTTP status, or ``None`` when no response came back.
        code: the server's stable error code (its ``error`` field), e.g.
            ``"link_not_found"``, ``"plan_upgrade_required"``.
        message: a sentence for a person.
        issues: the field issues of a ``validation_error`` (zod's shape), else ``None``.
        body: the whole JSON error body as a dict (extra fields such as
            ``limit``, ``current``, ``feature``, ``requiredPlan``), else ``None``.
        retry_after: seconds to wait before retrying (``Retry-After`` header,
            or the body's ``retryAfterSeconds``), else ``None``.
    """

    status_code: Optional[int]
    code: Optional[str]
    message: str
    issues: Optional[List[Any]]
    body: Optional[Dict[str, Any]]
    retry_after: Optional[float]

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        code: Optional[str] = None,
        issues: Optional[List[Any]] = None,
        body: Optional[Dict[str, Any]] = None,
        retry_after: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.issues = issues
        self.body = body
        self.retry_after = retry_after

    def __str__(self) -> str:
        prefix = ""
        if self.status_code is not None:
            prefix = f"{self.status_code} "
        if self.code:
            prefix += f"{self.code}: "
        elif prefix:
            prefix = prefix.rstrip() + ": "
        return f"{prefix}{self.message}"

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(status_code={self.status_code!r}, "
            f"code={self.code!r}, message={self.message!r})"
        )


class APIConnectionError(SendURLError):
    """The request never got a response (DNS, refused connection, reset, ...)."""


class APITimeoutError(APIConnectionError):
    """The request timed out."""


class BadRequestError(SendURLError):
    """400: ``validation_error`` (see ``issues``), ``range_outside_history``, ``invalid_json``, ..."""


class AuthenticationError(SendURLError):
    """401: ``missing_token``, ``invalid_token``, ``invalid_api_key`` (revoked or expired key)."""


class PermissionDeniedError(SendURLError):
    """403: ``insufficient_scope``, ``plan_upgrade_required``, ``link_limit_reached``, ...

    ``body`` holds the extra fields (``feature``, ``requiredPlan``, ``limit``, ``current``).
    """


class NotFoundError(SendURLError):
    """404: ``link_not_found``, ``click_not_found``, ``project_not_found``, ``domain_not_found``, ..."""


class ConflictError(SendURLError):
    """409: ``slug_taken``, ``project_name_taken``, ``domain_not_active``, ..."""


class UnprocessableEntityError(SendURLError):
    """422: ``unsafe_destination``, ``too_many_urls``."""


class RateLimitError(SendURLError):
    """429: too many requests (see ``retry_after``)."""


class InternalServerError(SendURLError):
    """5xx."""


class ServiceUnavailableError(InternalServerError):
    """503: ``analytics_unavailable``, ``export_unavailable``, ``domains_unavailable``, ...

    See ``retry_after``.
    """


_BY_STATUS: Mapping[int, Type[SendURLError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: UnprocessableEntityError,
    429: RateLimitError,
    503: ServiceUnavailableError,
}


def error_class(status_code: int) -> Type[SendURLError]:
    cls = _BY_STATUS.get(status_code)
    if cls is not None:
        return cls
    if status_code >= 500:
        return InternalServerError
    return SendURLError


def parse_retry_after(value: Optional[str]) -> Optional[float]:
    """Seconds from a Retry-After header: a number of seconds or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    try:
        seconds = float(value)
    except ValueError:
        try:
            parsed = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError, IndexError):
            return None
        if parsed is None:
            return None
        seconds = parsed.timestamp() - time.time()
    if seconds != seconds:  # NaN
        return None
    return max(0.0, seconds)


def error_from_response(
    status_code: int, headers: Mapping[str, str], content: bytes, reason: str = ""
) -> SendURLError:
    """The exception for an error response, whatever its body (JSON or not)."""
    body: Optional[Dict[str, Any]] = None
    try:
        parsed = json.loads(content) if content else None
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        body = parsed

    code: Optional[str] = None
    message: Optional[str] = None
    issues: Optional[List[Any]] = None
    if body is not None:
        raw_error = body.get("error")
        if isinstance(raw_error, str):
            code = raw_error
        elif isinstance(raw_error, list):
            issues = raw_error
        if isinstance(body.get("message"), str):
            message = body["message"]
        if isinstance(body.get("issues"), list):
            issues = body["issues"]
    if not message:
        if body is None and content:
            text = content.decode("utf-8", errors="replace").strip()
            # A proxy's HTML page or a plain-text error: a short excerpt only.
            message = text[:200] if text and not text.lstrip().startswith("<") else ""
        if not message:
            message = reason or f"HTTP {status_code}"

    retry_after = parse_retry_after(headers.get("retry-after"))
    if retry_after is None and body is not None:
        raw = body.get("retryAfterSeconds")
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            retry_after = float(raw)

    return error_class(status_code)(
        message,
        status_code=status_code,
        code=code,
        issues=issues,
        body=body,
        retry_after=retry_after,
    )
