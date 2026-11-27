from __future__ import annotations

from typing import AsyncIterator, Iterator, List

import pytest
import respx

from sendurl import AsyncSendURL, SendURL, _base

BASE = "https://api.test/api/v1"
KEY = "snu_test_secret_key_0123456789"


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> List[float]:
    """Retry sleeps are recorded instead of slept (sync and async)."""
    recorded: List[float] = []

    def fake_sleep(seconds: float) -> None:
        recorded.append(seconds)

    async def fake_asleep(seconds: float) -> None:
        recorded.append(seconds)

    monkeypatch.setattr(_base, "_sleep", fake_sleep)
    monkeypatch.setattr(_base, "_asleep", fake_asleep)
    return recorded


@pytest.fixture
def mock() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


@pytest.fixture
def client(sleeps: List[float]) -> Iterator[SendURL]:
    with SendURL(api_key=KEY, base_url=BASE) as c:
        yield c


@pytest.fixture
async def aclient(sleeps: List[float]) -> AsyncIterator[AsyncSendURL]:
    async with AsyncSendURL(api_key=KEY, base_url=BASE) as c:
        yield c
