"""Unit tests for adapters/external/price_history.py — FdrPriceHistoryProvider."""
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest
import requests

from src.snowball.adapters.external import price_history
from src.snowball.adapters.external.price_history import FdrPriceHistoryProvider
from src.snowball.domain.exceptions import PriceHistoryNotFound, PriceHistoryUnavailable


def _df(rows, col="Close"):
    return pd.DataFrame({col: list(rows.values())}, index=pd.to_datetime(list(rows)))


def _http_error(code):
    err = requests.HTTPError(f"{code} Error")
    err.response = SimpleNamespace(status_code=code)
    return err


@pytest.fixture
def patch_fdr(monkeypatch):
    def _patch(result=None, raises=None):
        calls = []

        def fake(*args):
            calls.append(args)
            if raises is not None:
                raise raises
            return result

        monkeypatch.setattr(price_history.fdr, "DataReader", fake)
        return calls

    return _patch


provider = FdrPriceHistoryProvider(today=lambda: date(2026, 11, 30))


def test_takes_last_trading_day_of_each_month_and_drops_current_month(patch_fdr):
    patch_fdr(_df({"2026-09-29": 10.0, "2026-09-30": 11.0, "2026-10-30": 12.0, "2026-11-27": 13.0}))
    assert provider.fetch_monthly_closes("360750") == {"2026-09": 11.0, "2026-10": 12.0}


def test_prefers_adjusted_close_when_present(patch_fdr):
    df = _df({"2026-10-30": 12.0})
    df["Adj Close"] = [11.5]
    patch_fdr(df)
    assert provider.fetch_monthly_closes("SPY") == {"2026-10": 11.5}


def test_drops_missing_values(patch_fdr):
    patch_fdr(_df({"2026-09-30": 11.0, "2026-10-30": float("nan")}))
    assert provider.fetch_monthly_closes("SPY") == {"2026-09": 11.0}


def test_requests_full_history_from_1990(patch_fdr):
    calls = patch_fdr(_df({"2026-10-30": 1.0}))
    provider.fetch_monthly_closes("SPY")
    assert calls == [("SPY", "1990-01-01")]


@pytest.mark.parametrize("result", [pd.DataFrame(), None])
def test_empty_result_is_not_found(patch_fdr, result):
    patch_fdr(result)
    with pytest.raises(PriceHistoryNotFound):
        provider.fetch_monthly_closes("999999")


def test_only_current_month_data_is_not_found(patch_fdr):
    patch_fdr(_df({"2026-11-27": 13.0}))
    with pytest.raises(PriceHistoryNotFound):
        provider.fetch_monthly_closes("NEW")


def test_http_404_is_not_found(patch_fdr):
    patch_fdr(raises=_http_error(404))
    with pytest.raises(PriceHistoryNotFound):
        provider.fetch_monthly_closes("ZZZZQQ")


@pytest.mark.parametrize("err", [requests.Timeout(), ValueError("<!DOCTYPE HTML>"), _http_error(500)])
def test_other_errors_are_unavailable(patch_fdr, err):
    patch_fdr(raises=err)
    with pytest.raises(PriceHistoryUnavailable):
        provider.fetch_monthly_closes("SPY")


def test_default_today_is_real_date(patch_fdr):
    patch_fdr(_df({"2000-01-31": 1.0}))
    assert FdrPriceHistoryProvider().fetch_monthly_closes("SPY") == {"2000-01": 1.0}
