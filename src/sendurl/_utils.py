"""Small helpers shared by the sync and async clients: the NOT_GIVEN sentinel
and the conversions from Python values to what the REST API expects."""

from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, Mapping, Optional, Sequence, Union
from urllib.parse import quote

__all__ = ["NOT_GIVEN", "NotGiven"]


class NotGiven:
    """The type of :data:`NOT_GIVEN`: "this argument was not passed".

    ``update()`` methods default every field to ``NOT_GIVEN`` so that ``None``
    can mean "clear this field" (it is sent as JSON ``null``), while an
    argument left out is not sent at all.
    """

    _instance: Optional[NotGiven] = None

    def __new__(cls) -> NotGiven:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = NotGiven()
"""Sentinel for an argument that was not passed (distinct from ``None``)."""


def path_segment(value: str, name: str) -> str:
    """One URL path segment for an id, percent-encoded (never a path of its own)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    if value in (".", ".."):
        raise ValueError(f"{name} is not a valid id")
    return quote(value, safe="")


def iso_datetime(value: Union[_dt.datetime, str], name: str) -> str:
    """A date-time as the API takes it: ISO 8601 with an offset or Z.

    A ``datetime`` must be timezone-aware (the API refuses a value without an
    offset rather than guess the zone). A string is passed through as is; the
    server validates it.
    """
    if isinstance(value, _dt.datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                f"{name} must be a timezone-aware datetime (the API needs an offset), "
                "e.g. datetime(2027, 1, 1, tzinfo=timezone.utc)"
            )
        return value.isoformat()
    if isinstance(value, str):
        return value
    raise TypeError(f"{name} must be a datetime or an ISO 8601 string")


def iso_date(value: Union[_dt.date, str], name: str) -> str:
    """A calendar date YYYY-MM-DD (a ``date``, the date part of a ``datetime``, or a string)."""
    if isinstance(value, _dt.datetime):
        return value.date().isoformat()
    if isinstance(value, _dt.date):
        return value.isoformat()
    if isinstance(value, str):
        return value
    raise TypeError(f"{name} must be a date or a YYYY-MM-DD string")


def csv_param(value: Union[str, Sequence[str]]) -> str:
    """A query value that takes several items comma-separated (status, tagIds)."""
    if isinstance(value, str):
        return value
    return ",".join(value)


def bool_param(value: bool) -> str:
    return "true" if value else "false"


def compact(values: Mapping[str, Any]) -> Dict[str, Any]:
    """Drop None and NOT_GIVEN (query parameters and create bodies)."""
    return {k: v for k, v in values.items() if v is not None and not isinstance(v, NotGiven)}


def given(values: Mapping[str, Any]) -> Dict[str, Any]:
    """Drop only NOT_GIVEN: None stays and is sent as JSON null (update bodies)."""
    return {k: v for k, v in values.items() if not isinstance(v, NotGiven)}
