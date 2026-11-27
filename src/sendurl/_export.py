"""The CSV export's response as a stream of bytes (sync and async)."""

from __future__ import annotations

import os
from types import TracebackType
from typing import AsyncIterator, Iterator, Optional, Type, Union

import httpx

from ._base import BaseClient

PathLike = Union[str, "os.PathLike[str]"]


class CSVStream:
    """The CSV of ``links.export()``, streamed: iterate it for ``bytes`` chunks.

    The request is already answered (errors were raised by ``export()``);
    the body is read as you iterate. Use it as a context manager, or iterate
    it to the end, so the connection is released::

        with client.links.export() as csv:
            for chunk in csv:
                out.write(chunk)
    """

    def __init__(self, response: httpx.Response) -> None:
        self._response = response

    @property
    def headers(self) -> httpx.Headers:
        """The response headers (``Content-Disposition`` names the file)."""
        return self._response.headers

    def __iter__(self) -> Iterator[bytes]:
        try:
            yield from self._response.iter_bytes()
        except httpx.TransportError as exc:
            raise BaseClient._transport_error(exc) from exc
        finally:
            self._response.close()

    def read(self) -> bytes:
        """The whole CSV at once."""
        return b"".join(self)

    def close(self) -> None:
        self._response.close()

    def __enter__(self) -> CSVStream:
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()


class AsyncCSVStream:
    """The CSV of ``links.export()`` on the async client: ``async for chunk in csv``."""

    def __init__(self, response: httpx.Response) -> None:
        self._response = response

    @property
    def headers(self) -> httpx.Headers:
        return self._response.headers

    async def __aiter__(self) -> AsyncIterator[bytes]:
        try:
            async for chunk in self._response.aiter_bytes():
                yield chunk
        except httpx.TransportError as exc:
            raise BaseClient._transport_error(exc) from exc
        finally:
            await self._response.aclose()

    async def read(self) -> bytes:
        """The whole CSV at once."""
        return b"".join([chunk async for chunk in self])

    async def aclose(self) -> None:
        await self._response.aclose()

    async def __aenter__(self) -> AsyncCSVStream:
        return self

    async def __aexit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        await self.aclose()
