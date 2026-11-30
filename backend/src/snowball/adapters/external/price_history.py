from collections.abc import Callable
from datetime import date

import FinanceDataReader as fdr  # type: ignore

from ...domain.exceptions import PriceHistoryNotFound, PriceHistoryUnavailable
from ...domain.ports import PriceHistoryProvider
from ...domain.projection import MonthlySeries

HISTORY_START = "1990-01-01"


class FdrPriceHistoryProvider(PriceHistoryProvider):
    def __init__(self, today: Callable[[], date] = date.today):
        self._today = today

    def fetch_monthly_closes(self, code: str) -> MonthlySeries:
        try:
            df = fdr.DataReader(code, HISTORY_START)
        except Exception as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status == 404:
                raise PriceHistoryNotFound(code) from e
            raise PriceHistoryUnavailable(code) from e

        if df is None or df.empty:
            raise PriceHistoryNotFound(code)

        column = "Adj Close" if "Adj Close" in df.columns else "Close"
        closes = df[column].dropna().sort_index()
        months = closes.groupby(closes.index.to_period("M")).last()

        current = self._today().strftime("%Y-%m")
        series = {str(p): float(v) for p, v in months.items() if str(p) != current}
        if not series:
            raise PriceHistoryNotFound(code)
        return series
