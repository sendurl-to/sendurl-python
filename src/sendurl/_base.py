"""The transport shared by both clients: configuration, request building,
retries and error mapping. The sync and async clients differ only in how
they send a request and sleep; everything else lives here once."""

from __future__ import annotations

import asyncio
import os
import random
import time
from dataclasses import dataclass, field
from typing import (
    Any,
    AsyncIterator,
    Callable,
    Dict,
    Iterator,
    Mapping,
    Optional,
    Union,
)

import httpx

from ._errors import (
    APIConnectionError,
    APITimeoutError,
    SendURLError,
    error_from_response,
    parse_retry_after,
)
from ._version import __version__

DEFAULT_BASE_URL = "https://api.sendurl.to/api/v1"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2
USER_AGENT = f"sendurl-python/{__version__}"

# Retries: only for GET (the API has no idempotency key, so a retried POST
# could create a link twice), on these statuses or a connection failure.
RETRY_STATUSES = frozenset({429, 502, 503, 504})
INITIAL_BACKOFF = 0.5
MAX_BACKOFF = 8.0
MAX_RETRY_AFTER = 60.0


@dataclass(frozen=True)
class Req:
    """One API call, before it is sent: method, path under the base URL, query, JSON body."""

    method: str
    path: str
    params: Mapping[str, str] = field(default_factory=dict)
    json: Optional[Mapping[str, Any]] = None


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


async def _asleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _checked_base_url(url: str) -> str:
    """The base URL, refused unless it is https (or http on a loopback host),
    so the API key is never sent in clear text over a network."""
    try:
        parsed = httpx.URL(url)
    except Exception:
        raise SendURLError("base_url is not a valid URL.") from None
    scheme = parsed.scheme.lower()
    host = parsed.host.lower().strip("[]")
    if not host:
        raise SendURLError("base_url must be an absolute https:// URL.")
    if scheme == "https":
        return url
    if scheme == "http" and host in LOOPBACK_HOSTS:
        return url
    raise SendURLError(
        "base_url must use https:// (http:// is allowed only for localhost, 127.0.0.1 and ::1), "
        "so the API key is never sent in clear text."
    )


def _query_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


class BaseClient:
    """Configuration and the parts of a request that don't depend on sync or async."""

    base_url: str
    timeout: Union[float, httpx.Timeout]
    max_retries: int

    def __init__(
        self,
        *,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout, None],
        max_retries: int,
    ) -> None:
        key = api_key if api_key is not None else os.environ.get("SENDURL_API_KEY")
        if not isinstance(key, str) or not key.strip():
            raise SendURLError(
                "No API key: pass api_key=... or set the SENDURL_API_KEY environment variable."
            )
        # Name-mangled and never part of repr() or any error message.
        self.__api_key = key.strip()
        url = base_url or os.environ.get("SENDURL_BASE_URL") or DEFAULT_BASE_URL
        self.base_url = _checked_base_url(url).rstrip("/")
        self.timeout = DEFAULT_TIMEOUT if timeout is None else timeout
        if not isinstance(max_retries, int) or max_retries < 0:
            raise ValueError("max_retries must be a non-negative integer")
        self.max_retries = max_retries

    def __repr__(self) -> str:
        return f"{type(self).__name__}(base_url={self.base_url!r})"

    # --- building -------------------------------------------------------------

    def _headers(self, has_body: bool) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.__api_key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if has_body:
            headers["Content-Type"] = "application/json"
        return headers

    def _build(self, http: Union[httpx.Client, httpx.AsyncClient], req: Req) -> httpx.Request:
        params = {k: _query_value(v) for k, v in req.params.items()}
        return http.build_request(
            req.method,
            f"{self.base_url}{req.path}",
            params=params or None,
            json=dict(req.json) if req.json is not None else None,
            headers=self._headers(req.json is not None),
            timeout=self.timeout,
        )

    # --- retries --------------------------------------------------------------

    def _can_retry(self, req: Req, attempt: int) -> bool:
        return req.method == "GET" and attempt < self.max_retries

    def _retry_delay(self, attempt: int, response: Optional[httpx.Response]) -> float:
        if response is not None:
            retry_after = parse_retry_after(response.headers.get("retry-after"))
            if retry_after is not None:
                return min(retry_after, MAX_RETRY_AFTER)
        backoff: float = min(INITIAL_BACKOFF * (2**attempt), MAX_BACKOFF)
        # Full jitter on the upper quarter, so concurrent clients spread out.
        return backoff * (0.75 + random.random() * 0.25)

    # --- answers --------------------------------------------------------------

    @staticmethod
    def _error(response: httpx.Response) -> SendURLError:
        return error_from_response(
            response.status_code, response.headers, response.content, response.reason_phrase
        )

    @staticmethod
    def _redirect_error(response: httpx.Response) -> SendURLError:
        return SendURLError(
            f"The API answered with a redirect ({response.status_code}), which is never followed "
            "(it could send the API key elsewhere). Check base_url: it should be "
            f"{DEFAULT_BASE_URL} or your own platform's /api/v1.",
            status_code=response.status_code,
        )

    @staticmethod
    def _parse(response: httpx.Response) -> Any:
        if not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            raise SendURLError(
                "The API answered with a body that isn't JSON.",
                status_code=response.status_code,
            ) from None

    @staticmethod
    def _transport_error(exc: httpx.TransportError) -> SendURLError:
        if isinstance(exc, httpx.TimeoutException):
            return APITimeoutError(f"Request timed out ({type(exc).__name__}).")
        return APIConnectionError(f"Connection error ({type(exc).__name__}): {exc}")


class SyncTransport(BaseClient):
    """Sends requests with an ``httpx.Client``."""

    _http: httpx.Client

    def __init__(
        self,
        *,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout, None],
        max_retries: int,
        http_client: Optional[httpx.Client],
    ) -> None:
        super().__init__(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=max_retries)
        self._owns_http = http_client is None
        self._http = http_client if http_client is not None else httpx.Client()

    def close(self) -> None:
        """Close the underlying HTTP client (not one you passed in as ``http_client``)."""
        if self._owns_http:
            self._http.close()

    def _send(self, req: Req, *, stream: bool = False) -> httpx.Response:
        attempt = 0
        while True:
            request = self._build(self._http, req)
            try:
                response = self._http.send(request, stream=stream, follow_redirects=False)
            except httpx.TransportError as exc:
                if self._can_retry(req, attempt):
                    _sleep(self._retry_delay(attempt, None))
                    attempt += 1
                    continue
                raise self._transport_error(exc) from exc
            if response.status_code < 300:
                return response
            if response.status_code < 400:
                response.close()
                raise self._redirect_error(response)
            if response.status_code in RETRY_STATUSES and self._can_retry(req, attempt):
                delay = self._retry_delay(attempt, response)
                response.close()
                _sleep(delay)
                attempt += 1
                continue
            try:
                response.read()
            finally:
                response.close()
            raise self._error(response)

    def _request(self, req: Req) -> Any:
        return self._parse(self._send(req))

    def _paginate(self, build: Callable[[Optional[str]], Req], items_key: str) -> Iterator[Any]:
        cursor: Optional[str] = None
        while True:
            page = self._request(build(cursor))
            if not isinstance(page, dict):
                return
            yield from page.get(items_key) or []
            pagination = page.get("pagination") or {}
            cursor = pagination.get("nextCursor")
            if not pagination.get("hasMore") or not cursor:
                return


class AsyncTransport(BaseClient):
    """Sends requests with an ``httpx.AsyncClient``."""

    _http: httpx.AsyncClient

    def __init__(
        self,
        *,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout, None],
        max_retries: int,
        http_client: Optional[httpx.AsyncClient],
    ) -> None:
        super().__init__(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=max_retries)
        self._owns_http = http_client is None
        self._http = http_client if http_client is not None else httpx.AsyncClient()

    async def aclose(self) -> None:
        """Close the underlying HTTP client (not one you passed in as ``http_client``)."""
        if self._owns_http:
            await self._http.aclose()

    async def _send(self, req: Req, *, stream: bool = False) -> httpx.Response:
        attempt = 0
        while True:
            request = self._build(self._http, req)
            try:
                response = await self._http.send(request, stream=stream, follow_redirects=False)
            except httpx.TransportError as exc:
                if self._can_retry(req, attempt):
                    await _asleep(self._retry_delay(attempt, None))
                    attempt += 1
                    continue
                raise self._transport_error(exc) from exc
            if response.status_code < 300:
                return response
            if response.status_code < 400:
                await response.aclose()
                raise self._redirect_error(response)
            if response.status_code in RETRY_STATUSES and self._can_retry(req, attempt):
                delay = self._retry_delay(attempt, response)
                await response.aclose()
                await _asleep(delay)
                attempt += 1
                continue
            try:
                await response.aread()
            finally:
                await response.aclose()
            raise self._error(response)

    async def _request(self, req: Req) -> Any:
        return self._parse(await self._send(req))

    async def _paginate(self, build: Callable[[Optional[str]], Req], items_key: str) -> AsyncIterator[Any]:
        cursor: Optional[str] = None
        while True:
            page = await self._request(build(cursor))
            if not isinstance(page, dict):
                return
            for item in page.get(items_key) or []:
                yield item
            pagination = page.get("pagination") or {}
            cursor = pagination.get("nextCursor")
            if not pagination.get("hasMore") or not cursor:
                return


__all__ = [
    "DEFAULT_BASE_URL",
    "AsyncTransport",
    "BaseClient",
    "Req",
    "SyncTransport",
]
