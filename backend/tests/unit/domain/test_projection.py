"""Portfolio annual return calculation tests."""
import pytest

from src.snowball.domain.projection import (
    WeightedReturns,
    calculate_annual_return,
    is_usd_code,
    monthly_returns,
    splice_returns,
    to_krw,
)

A = {"2020-01": 0.10, "2020-02": 0.0, "2020-03": -0.05}
B = {"2020-02": 0.05, "2020-03": 0.10}


def test_monthly_returns_skips_month_after_gap():
    assert monthly_returns({"2020-01": 100, "2020-02": 110, "2020-04": 99}) == {"2020-02": pytest.approx(0.10)}


def test_monthly_returns_skips_when_previous_price_is_zero():
    assert monthly_returns({"2020-01": 0, "2020-02": 5}) == {}


def test_monthly_returns_handles_year_boundary():
    assert monthly_returns({"2019-12": 100, "2020-01": 120}) == {"2020-01": pytest.approx(0.20)}


def test_to_krw_keeps_only_common_months():
    assert to_krw({"2020-01": 10, "2020-02": 11}, {"2020-02": 1200}) == {"2020-02": 13200}


def test_splice_uses_proxy_only_before_own_start():
    own = {"2020-03": 0.01, "2020-04": 0.02}
    proxy = {"2020-01": 0.05, "2020-02": 0.06, "2020-03": 0.99}
    assert splice_returns(own, proxy) == (
        {"2020-01": 0.05, "2020-02": 0.06, "2020-03": 0.01, "2020-04": 0.02}, "2020-03")


def test_splice_without_earlier_proxy_months_reports_nothing():
    assert splice_returns({"2020-03": 0.01}, {"2020-03": 0.5}) == ({"2020-03": 0.01}, None)


def test_splice_with_empty_own_returns_empty():
    assert splice_returns({}, {"2020-01": 0.05}) == ({}, None)


def test_annual_return_uses_common_period_and_target_weights():
    r = calculate_annual_return([WeightedReturns(60, A), WeightedReturns(40, B)])
    assert (r.start_month, r.end_month, r.months) == ("2020-02", "2020-03", 2)
    assert r.rate == pytest.approx(1.0302 ** 6 - 1)        # 0.195444…


def test_weights_below_100_leave_remainder_at_zero_return():
    r = calculate_annual_return([WeightedReturns(60, A), WeightedReturns(20, B)])
    assert r.rate == pytest.approx((1.01 * 0.99) ** 6 - 1)


def test_series_without_prices_counts_as_zero_and_keeps_period():
    r = calculate_annual_return([WeightedReturns(60, A), WeightedReturns(20, B), WeightedReturns(20, None)])
    assert r.rate == pytest.approx((1.01 * 0.99) ** 6 - 1)


def test_weights_above_100_are_scaled_down():
    r = calculate_annual_return([WeightedReturns(120, A), WeightedReturns(80, B)])
    assert r.rate == pytest.approx(1.0302 ** 6 - 1)


def test_longest_run_is_used_and_latest_wins_a_tie():
    s = {"2020-01": 0.01, "2020-02": 0.01, "2020-05": 0.02, "2020-06": 0.02}
    r = calculate_annual_return([WeightedReturns(100, s)])
    assert (r.start_month, r.end_month) == ("2020-05", "2020-06")


@pytest.mark.parametrize("series", [[], [WeightedReturns(100, None)],
                                    [WeightedReturns(50, {"2020-01": 0.1}), WeightedReturns(50, {"2021-01": 0.1})]])
def test_annual_return_is_none_without_usable_data(series):
    assert calculate_annual_return(series) is None


@pytest.mark.parametrize("code,expected", [("360750", False), ("0162Z0", False), ("SPY", True), ("BRK.B", True)])
def test_is_usd_code(code, expected):
    assert is_usd_code(code) is expected
