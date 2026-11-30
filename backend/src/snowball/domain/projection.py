"""Portfolio annual return calculation (pure domain logic)."""
import re
from dataclasses import dataclass

from .enums import CodeMarket, ReturnStatus

MonthlySeries = dict[str, float]  # "YYYY-MM" -> value


@dataclass(frozen=True)
class Holding:
    code: str | None
    weight: float  # percent (60 = 60%)


@dataclass(frozen=True)
class WeightedReturns:
    weight: float
    returns: MonthlySeries | None  # None = always 0% return


@dataclass(frozen=True)
class AnnualReturn:
    rate: float
    start_month: str
    end_month: str
    months: int


@dataclass(frozen=True)
class Substitution:
    code: str
    proxy_code: str
    before_month: str


@dataclass(frozen=True)
class PortfolioReturn:
    status: ReturnStatus
    annual_return: float | None = None
    period_start: str | None = None
    period_end: str | None = None
    years: float | None = None
    substitutions: tuple[Substitution, ...] = ()
    missing_codes: tuple[str, ...] = ()


_DOMESTIC_PATTERN = re.compile(r"^[0-9][0-9A-Z]{5}$")  # 360750, 0162Z0
_US_PATTERN = re.compile(r"^[A-Z]{1,5}([.-][A-Z])?$")  # SPY, BRK.B
# FinanceDataReader index aliases: US-shaped, but not USD-priced holdings.
INDEX_ALIASES = frozenset({
    "KS11", "KOSPI", "KQ11", "KOSDAQ", "KS200", "KPI200", "DJI", "IXIC", "US500", "RUT", "VIX",
    "N225", "SSEC", "FTSE", "HSI", "FCHI", "GDAXI", "US5YT", "US10YT", "US30YT",
})


def classify_code(code: str) -> CodeMarket:
    """Domestic (KRW), US (USD), or unsupported (exchange suffixes, pairs, indexes, anything else)."""
    if _DOMESTIC_PATTERN.match(code):
        return CodeMarket.DOMESTIC
    if _US_PATTERN.match(code) and code not in INDEX_ALIASES:
        return CodeMarket.US
    return CodeMarket.UNSUPPORTED


def _month_index(month: str) -> int:
    year, mon = month.split("-")
    return int(year) * 12 + int(mon) - 1


def monthly_returns(prices: MonthlySeries) -> MonthlySeries:
    result: MonthlySeries = {}
    by_index = {_month_index(m): p for m, p in prices.items()}
    for month, price in prices.items():
        previous = by_index.get(_month_index(month) - 1)
        if previous is not None and previous > 0:
            result[month] = price / previous - 1
    return result


def to_krw(prices: MonthlySeries, fx: MonthlySeries) -> MonthlySeries:
    return {m: p * fx[m] for m, p in prices.items() if m in fx}


def splice_returns(own: MonthlySeries, proxy: MonthlySeries) -> tuple[MonthlySeries, str | None]:
    if not own:
        return {}, None
    first = min(own)
    earlier = {m: r for m, r in proxy.items() if m < first}
    merged = {**earlier, **own}
    return dict(sorted(merged.items())), (first if earlier else None)


def _longest_recent_run(months: list[str]) -> list[str]:
    best: list[str] = []
    run: list[str] = []
    for month in sorted(months):
        if run and _month_index(month) == _month_index(run[-1]) + 1:
            run.append(month)
        else:
            run = [month]
        if len(run) >= len(best):  # >= so the latest run wins a tie
            best = run
    return best


def calculate_annual_return(series: list[WeightedReturns]) -> AnnualReturn | None:
    priced = [s.returns for s in series if s.returns is not None]
    if not priced:
        return None
    common = set(priced[0]).intersection(*priced[1:])
    if not common:
        return None
    run = _longest_recent_run(list(common))
    divisor = max(100.0, sum(s.weight for s in series))
    growth = 1.0
    for month in run:
        growth *= 1 + sum(s.weight * s.returns[month] for s in series if s.returns is not None) / divisor
    return AnnualReturn(
        rate=growth ** (12 / len(run)) - 1,
        start_month=run[0],
        end_month=run[-1],
        months=len(run),
    )
