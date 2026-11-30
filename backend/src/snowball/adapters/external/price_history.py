import time
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import UTC, date, datetime

import FinanceDataReader as fdr  # type: ignore

from ...domain.exceptions import PriceHistoryNotFound, PriceHistoryUnavailable
from ...domain.ports import FetchOutcome, PriceHistoryProvider
from ...domain.projection import MonthlySeries

HISTORY_START = "1990-01-01"
MAX_WORKERS = 4
FETCH_TIMEOUT = 10.0  # seconds one fetch may run
TOTAL_TIMEOUT = 25.0  # seconds a whole fetch_many may take


def utc_today() -> date:
    return datetime.now(UTC).date()


class FdrPriceHistoryProvider(PriceHistoryProvider):
    def __init__(
        self,
        today: Callable[[], date] = utc_today,
        fetch_timeout: float = FETCH_TIMEOUT,
        total_timeout: float = TOTAL_TIMEOUT,
    ):
        self._today = today
        self._fetch_timeout = fetch_timeout
        self._total_timeout = total_timeout

    def fetch_many(self, codes: Sequence[str]) -> dict[str, FetchOutcome]:
        """Fetch concurrently. A fetch still running at its deadline is reported as unavailable
        and abandoned (its thread finishes in the background); FinanceDataReader has no timeout."""
        unique = list(dict.fromkeys(codes))
        outcomes: dict[str, FetchOutcome] = {}
        started: dict[str, float] = {}
        deadline = time.monotonic() + self._total_timeout
        pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)
        try:
            futures = {pool.submit(self._timed_fetch, code, started): code for code in unique}
            pending = set(futures)
            while pending:
                running = [futures[f] for f in pending if futures[f] in started]
                wake = min([deadline, *(started[c] + self._fetch_timeout for c in running)])
                timeout = max(0.0, wake - time.monotonic())
                done, pending = wait(pending, timeout=timeout, return_when=FIRST_COMPLETED)
                for future in done:
                    outcomes[futures[future]] = self._outcome(future)
                now = time.monotonic()
                for future in [f for f in pending if self._expired(futures[f], started, now, deadline)]:
                    outcomes[futures[future]] = PriceHistoryUnavailable(f"{futures[future]}: timed out")
                    pending.discard(future)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return {code: outcomes[code] for code in unique}

    def _timed_fetch(self, code: str, started: dict[str, float]) -> MonthlySeries:
        started[code] = time.monotonic()
        return self.fetch_monthly_closes(code)

    def _expired(self, code: str, started: dict[str, float], now: float, deadline: float) -> bool:
        return now >= deadline or (code in started and now - started[code] >= self._fetch_timeout)

    @staticmethod
    def _outcome(future: Future) -> FetchOutcome:
        try:
            return future.result()
        except PriceHistoryNotFound:
            return None
        except PriceHistoryUnavailable as exc:
            return exc

    def fetch_monthly_closes(self, code: str) -> MonthlySeries:
        try:
            df = fdr.DataReader(code, HISTORY_START)
        except KeyError as e:  # Yahoo knows the symbol but returned no rows
            raise PriceHistoryNotFound(code) from e
        except Exception as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status == 404:
                raise PriceHistoryNotFound(code) from e
            raise PriceHistoryUnavailable(code) from e

        if df is None or df.empty:
            raise PriceHistoryNotFound(code)

        columns = [c for c in ("Adj Close", "Close") if c in df.columns]
        if not columns:
            raise PriceHistoryUnavailable(f"{code}: no close column")
        column = next((c for c in columns if df[c].notna().any()), columns[-1])
        closes = df[column].dropna().sort_index()
        months = closes.groupby(closes.index.to_period("M")).last()

        current = self._today().strftime("%Y-%m")
        series = {str(p): float(v) for p, v in months.items() if str(p) != current}
        if not series:
            raise PriceHistoryNotFound(code)
        return series
