"""Shared in-memory fakes and helpers for price-history tests."""
from collections.abc import Sequence
from datetime import datetime

from src.snowball.domain.ports import (
    FetchOutcome,
    MonthlyPriceRepository,
    PriceFetchRecord,
    PriceHistoryProvider,
)
from src.snowball.domain.projection import MonthlySeries


def months(start: str, n: int, growth: float) -> MonthlySeries:
    """n monthly prices from `start` ("YYYY-MM"); first is 100.0, each `growth` times the previous."""
    year, mon = (int(p) for p in start.split("-"))
    result: MonthlySeries = {}
    price = 100.0
    for i in range(n):
        index = year * 12 + mon - 1 + i
        result[f"{index // 12:04d}-{index % 12 + 1:02d}"] = price
        price *= growth
    return result


class FakeRepo(MonthlyPriceRepository):
    def __init__(self) -> None:
        self.fetches: dict[str, PriceFetchRecord] = {}
        self.prices: dict[str, MonthlySeries] = {}

    def get_fetch(self, code: str) -> PriceFetchRecord | None:
        return self.fetches.get(code)

    def get_prices(self, code: str) -> MonthlySeries:
        return dict(self.prices.get(code, {}))

    def replace(self, code: str, prices: MonthlySeries, fetched_at: datetime) -> None:
        self.prices[code] = dict(prices)
        self.fetches[code] = PriceFetchRecord(fetched_at, True)

    def mark_not_found(self, code: str, fetched_at: datetime) -> None:
        self.prices.pop(code, None)
        self.fetches[code] = PriceFetchRecord(fetched_at, False)

    def purge_not_found(self, older_than: datetime) -> None:
        for code in [c for c, r in self.fetches.items() if not r.found and r.fetched_at < older_than]:
            del self.fetches[code]


class FakeProvider(PriceHistoryProvider):
    """`calls`: one entry per code requested upstream; `batches`: the codes of each fetch_many call."""

    def __init__(self, prices: dict[str, MonthlySeries | Exception]) -> None:
        self.prices = prices
        self.calls: list[str] = []
        self.batches: list[list[str]] = []

    def fetch_many(self, codes: Sequence[str]) -> dict[str, FetchOutcome]:
        self.batches.append(list(codes))
        return super().fetch_many(codes)

    def fetch_monthly_closes(self, code: str) -> MonthlySeries:
        self.calls.append(code)
        value = self.prices[code]
        if isinstance(value, Exception):
            raise value
        return dict(value)
