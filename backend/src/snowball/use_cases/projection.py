import re
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta

from ..domain.enums import ReturnStatus
from ..domain.exceptions import PriceHistoryNotFound, PriceHistoryUnavailable
from ..domain.ports import MonthlyPriceRepository, PriceHistoryProvider
from ..domain.projection import (
    Holding,
    MonthlySeries,
    PortfolioReturn,
    Substitution,
    WeightedReturns,
    calculate_annual_return,
    is_usd_code,
    monthly_returns,
    splice_returns,
    to_krw,
)
from ..domain.proxy_table import PROXY_TABLE, ProxyEntry

FX_CODE = "USD/KRW"
MIN_MONTHS = 12
NOT_FOUND_TTL = timedelta(hours=24)
_CODE_PATTERN = re.compile(r"^[A-Z0-9._-]{1,20}$")


class CalculatePortfolioReturnUseCase:
    def __init__(
        self,
        price_repo: MonthlyPriceRepository,
        provider: PriceHistoryProvider,
        proxy_table: Mapping[str, ProxyEntry] = PROXY_TABLE,
        now: Callable[[], datetime] = datetime.utcnow,
    ) -> None:
        self._repo = price_repo
        self._provider = provider
        self._proxy_table = proxy_table
        self._now = now

    def execute(self, holdings: list[Holding]) -> PortfolioReturn:
        active = [(self._normalize(h.code), h.weight) for h in holdings if h.weight > 0]
        if not active:
            return PortfolioReturn(status=ReturnStatus.NO_TARGET_WEIGHT)

        loaded: dict[str, MonthlySeries | None] = {}
        series: list[WeightedReturns] = []
        substitutions: list[Substitution] = []
        missing: list[str] = []
        for code, weight in active:
            if code is None:
                series.append(WeightedReturns(weight, None))
                continue
            returns = self._returns_for(code, loaded, substitutions)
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

    def _returns_for(
        self, code: str, loaded: dict[str, MonthlySeries | None], substitutions: list[Substitution]
    ) -> MonthlySeries | None:
        """Monthly KRW returns of `code`, or None when the ticker is unknown."""
        if not _CODE_PATTERN.match(code):
            return None
        prices = self._krw_prices(code, loaded)
        if prices is None:
            return None
        own = monthly_returns(prices)
        entry = self._proxy_table.get(code)
        if entry is None:
            return own
        proxy_prices = self._krw_prices(entry.proxy_code, loaded) if entry.fx_exposed else self._prices(
            entry.proxy_code, loaded
        )
        if proxy_prices is None:
            return own
        merged, before_month = splice_returns(own, monthly_returns(proxy_prices))
        if before_month is not None:
            substitution = Substitution(code, entry.proxy_code, before_month)
            if substitution not in substitutions:
                substitutions.append(substitution)
        return merged

    def _krw_prices(self, code: str, loaded: dict[str, MonthlySeries | None]) -> MonthlySeries | None:
        prices = self._prices(code, loaded)
        if prices is None or not is_usd_code(code):
            return prices
        fx = self._prices(FX_CODE, loaded)
        assert fx is not None  # _load raises instead of returning None for FX_CODE
        return to_krw(prices, fx)

    def _prices(self, code: str, loaded: dict[str, MonthlySeries | None]) -> MonthlySeries | None:
        if code not in loaded:
            loaded[code] = self._load(code)
        return loaded[code]

    def _load(self, code: str) -> MonthlySeries | None:
        now = self._now()
        record = self._repo.get_fetch(code)
        if record is not None:
            if record.found and (record.fetched_at.year, record.fetched_at.month) == (now.year, now.month):
                return self._repo.get_prices(code)
            if not record.found and code != FX_CODE and now - record.fetched_at <= NOT_FOUND_TTL:
                return None
        try:
            prices = self._provider.fetch_monthly_closes(code)
        except PriceHistoryNotFound:
            if code == FX_CODE:  # a missing exchange rate is a system failure, never remembered
                raise PriceHistoryUnavailable("exchange rate history not available")
            self._repo.mark_not_found(code, now)
            self._repo.purge_not_found(now - NOT_FOUND_TTL)
            return None
        self._repo.replace(code, prices, now)
        return prices
