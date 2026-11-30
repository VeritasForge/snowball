from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta

from ..domain.enums import CodeMarket, ReturnStatus
from ..domain.exceptions import PriceHistoryUnavailable
from ..domain.ports import MonthlyPriceRepository, PriceHistoryProvider
from ..domain.projection import (
    Holding,
    MonthlySeries,
    PortfolioReturn,
    Substitution,
    WeightedReturns,
    calculate_annual_return,
    classify_code,
    monthly_returns,
    splice_returns,
    to_krw,
)
from ..domain.proxy_table import PROXY_TABLE, ProxyEntry

FX_CODE = "USD/KRW"
MIN_MONTHS = 12
NOT_FOUND_TTL = timedelta(hours=24)


def utc_now() -> datetime:
    """Current UTC time as a naive datetime (how fetch times are stored)."""
    return datetime.now(UTC).replace(tzinfo=None)


class CalculatePortfolioReturnUseCase:
    def __init__(
        self,
        price_repo: MonthlyPriceRepository,
        provider: PriceHistoryProvider,
        proxy_table: Mapping[str, ProxyEntry] = PROXY_TABLE,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self._repo = price_repo
        self._provider = provider
        self._proxy_table = proxy_table
        self._now = now

    def execute(self, holdings: list[Holding]) -> PortfolioReturn:
        active = [(self._normalize(h.code), h.weight) for h in holdings if h.weight > 0]
        if not active:
            return PortfolioReturn(status=ReturnStatus.NO_TARGET_WEIGHT)

        supported = [c for c, _ in active if c is not None and classify_code(c) != CodeMarket.UNSUPPORTED]
        loaded = self._load(self._needed_codes(supported))
        series: list[WeightedReturns] = []
        substitutions: list[Substitution] = []
        missing: list[str] = []
        for code, weight in active:
            if code is None:
                series.append(WeightedReturns(weight, None))
                continue
            returns = self._returns_for(code, loaded, substitutions) if code in supported else None
            if returns is None:
                if code not in missing:
                    missing.append(code)
                continue
            series.append(WeightedReturns(weight, returns))

        if missing:
            return PortfolioReturn(status=ReturnStatus.PRICE_NOT_FOUND, missing_codes=tuple(missing))
        result = calculate_annual_return(series)
        if result is None or result.months < MIN_MONTHS:
            return PortfolioReturn(status=ReturnStatus.INSUFFICIENT_HISTORY)
        return PortfolioReturn(
            status=ReturnStatus.OK,
            annual_return=result.rate,
            period_start=result.start_month,
            period_end=result.end_month,
            years=result.months / 12,
            substitutions=tuple(s for s in substitutions if s.before_month > result.start_month),
        )

    @staticmethod
    def _normalize(code: str | None) -> str | None:
        cleaned = (code or "").strip().upper()
        return cleaned or None

    def _needed_codes(self, codes: list[str]) -> list[str]:
        """Holding codes, their proxies, and the exchange rate when a USD price must be converted."""
        needed: list[str] = []
        needs_fx = False
        for code in codes:
            needed.append(code)
            needs_fx = needs_fx or classify_code(code) == CodeMarket.US
            entry = self._proxy_table.get(code)
            if entry is not None:
                needed.append(entry.proxy_code)
                needs_fx = needs_fx or entry.fx_exposed
        if needs_fx:
            needed.append(FX_CODE)
        return list(dict.fromkeys(needed))

    def _load(self, codes: list[str]) -> dict[str, MonthlySeries | None]:
        """Prices per code (None = unknown ticker): stored data first, then one upstream batch.

        A code that already has stored prices is never downgraded: if its refresh says
        "not found" or fails, the stored prices are used and its fetch record is left as is,
        so the next request tries again. Only a code without stored prices can be remembered
        as not found, and only its failure fails the request.
        """
        now = self._now()
        loaded: dict[str, MonthlySeries | None] = {}
        stale: set[str] = set()
        to_fetch: list[str] = []
        for code in codes:
            record = self._repo.get_fetch(code)
            if record is not None and record.found:
                if (record.fetched_at.year, record.fetched_at.month) == (now.year, now.month):
                    loaded[code] = self._repo.get_prices(code)
                    continue
                stale.add(code)
            elif record is not None and code != FX_CODE and now - record.fetched_at <= NOT_FOUND_TTL:
                loaded[code] = None
                continue
            to_fetch.append(code)
        if not to_fetch:
            return loaded

        outcomes = self._provider.fetch_many(to_fetch)
        failed: list[str] = []
        newly_not_found = False
        for code in to_fetch:
            outcome = outcomes[code]
            if isinstance(outcome, dict):
                self._repo.replace(code, outcome, now)
                loaded[code] = outcome
            elif code in stale:
                loaded[code] = self._repo.get_prices(code)
            elif outcome is None and code != FX_CODE:  # a missing exchange rate is a failure, never remembered
                self._repo.mark_not_found(code, now)
                newly_not_found = True
                loaded[code] = None
            else:
                failed.append(code)
        if newly_not_found:
            self._repo.purge_not_found(now - NOT_FOUND_TTL)
        if failed:
            raise PriceHistoryUnavailable(", ".join(failed))
        return loaded

    def _returns_for(
        self, code: str, loaded: dict[str, MonthlySeries | None], substitutions: list[Substitution]
    ) -> MonthlySeries | None:
        """Monthly KRW returns of `code`, or None when the ticker is unknown."""
        prices = self._krw_prices(code, loaded)
        if prices is None:
            return None
        own = monthly_returns(prices)
        entry = self._proxy_table.get(code)
        if entry is None:
            return own
        proxy_prices = (
            self._krw_prices(entry.proxy_code, loaded) if entry.fx_exposed else loaded[entry.proxy_code]
        )
        if proxy_prices is None:
            return own
        merged, before_month = splice_returns(own, monthly_returns(proxy_prices))
        if before_month is not None:
            substitution = Substitution(code, entry.proxy_code, before_month)
            if substitution not in substitutions:
                substitutions.append(substitution)
        return merged

    @staticmethod
    def _krw_prices(code: str, loaded: dict[str, MonthlySeries | None]) -> MonthlySeries | None:
        prices = loaded[code]
        if prices is None or classify_code(code) != CodeMarket.US:
            return prices
        fx = loaded[FX_CODE]
        assert fx is not None  # _load raises instead of returning None for FX_CODE
        return to_krw(prices, fx)
