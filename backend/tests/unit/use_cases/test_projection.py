from datetime import UTC, datetime, timedelta

import pytest

from src.snowball.domain.enums import ReturnStatus
from src.snowball.domain.exceptions import PriceHistoryNotFound, PriceHistoryUnavailable
from src.snowball.domain.proxy_table import ProxyEntry
from src.snowball.domain.projection import Holding, Substitution
from src.snowball.use_cases.projection import CalculatePortfolioReturnUseCase, utc_now
from src.snowball.domain.ports import PriceFetchRecord
from tests.price_fixtures import FakeProvider, FakeRepo, months

NOW = datetime(2026, 11, 30, 12, 0)


def make(prices, proxy_table=None, repo=None, clock=None):
    repo = repo if repo is not None else FakeRepo()
    provider = FakeProvider(prices)
    clock = clock if clock is not None else [NOW]
    kwargs = {"proxy_table": proxy_table} if proxy_table is not None else {}
    uc = CalculatePortfolioReturnUseCase(repo, provider, now=lambda: clock[0], **kwargs)
    return uc, provider


def test_two_domestic_tickers_give_ok_with_period():
    uc, _ = make({"069500": months("2025-09", 14, 1.01), "148070": months("2025-09", 14, 1.00)})
    r = uc.execute([Holding("069500", 60), Holding("148070", 40)])
    assert r.status == ReturnStatus.OK
    assert (r.period_start, r.period_end) == ("2025-10", "2026-10") and r.years == pytest.approx(13 / 12)
    assert r.annual_return == pytest.approx(1.006 ** 12 - 1)


def test_all_zero_weights_return_no_target_weight_without_fetching():
    uc, provider = make({})
    assert uc.execute([Holding("069500", 0)]).status == ReturnStatus.NO_TARGET_WEIGHT
    assert uc.execute([]).status == ReturnStatus.NO_TARGET_WEIGHT and provider.calls == []


def test_unknown_ticker_is_reported_and_remembered():
    uc, provider = make({"069500": months("2025-09", 14, 1.01), "999999": PriceHistoryNotFound()})
    r = uc.execute([Holding("069500", 50), Holding("999999", 50)])
    assert r.status == ReturnStatus.PRICE_NOT_FOUND and r.missing_codes == ("999999",) and r.annual_return is None
    uc.execute([Holding("999999", 100)])
    assert provider.calls.count("999999") == 1


def test_unknown_ticker_is_retried_after_24_hours():
    clock = [NOW]
    uc, provider = make({"999999": PriceHistoryNotFound()}, clock=clock)
    uc.execute([Holding("999999", 100)])
    clock[0] = NOW + timedelta(hours=25)
    uc.execute([Holding("999999", 100)])
    assert provider.calls.count("999999") == 2


def test_prices_fetched_this_month_are_reused():
    uc, provider = make({"069500": months("2025-09", 14, 1.01)})
    first = uc.execute([Holding("069500", 100)])
    second = uc.execute([Holding("069500", 100)])
    assert provider.calls.count("069500") == 1
    assert second == first


def test_prices_fetched_last_month_are_refetched_and_replaced():
    clock = [NOW]
    repo = FakeRepo()
    uc, provider = make({"069500": months("2025-09", 14, 1.01)}, repo=repo, clock=clock)
    uc.execute([Holding("069500", 100)])
    new_prices = months("2025-10", 14, 1.02)
    provider.prices["069500"] = new_prices
    clock[0] = datetime(2026, 12, 1, 9, 0)
    uc.execute([Holding("069500", 100)])
    assert provider.calls.count("069500") == 2
    assert repo.prices["069500"] == new_prices


def test_provider_failure_propagates():
    uc, _ = make({"069500": PriceHistoryUnavailable()})
    with pytest.raises(PriceHistoryUnavailable):
        uc.execute([Holding("069500", 100)])


def test_malformed_code_is_missing_without_calling_provider():
    uc, provider = make({})
    r = uc.execute([Holding("A B", 50), Holding("USD/KRW", 50)])
    assert r.status == ReturnStatus.PRICE_NOT_FOUND and r.missing_codes == ("A B", "USD/KRW")
    assert provider.calls == []


@pytest.mark.parametrize("code", ["N225", "BTC-KRW", "7203.T", "KOSPI"])
def test_unsupported_code_is_missing_without_calling_provider_or_storing(code):
    repo = FakeRepo()
    uc, provider = make({"069500": months("2025-09", 14, 1.01)}, repo=repo)
    r = uc.execute([Holding("069500", 50), Holding(code, 50)])
    assert r.status == ReturnStatus.PRICE_NOT_FOUND and r.missing_codes == (code,)
    assert provider.calls == ["069500"]
    assert code not in repo.fetches and code not in repo.prices


def test_unsupported_code_is_never_converted_with_exchange_rate():
    uc, provider = make({"069500": months("2025-09", 14, 1.01)})
    uc.execute([Holding("069500", 50), Holding("N225", 50)])
    assert "USD/KRW" not in provider.calls


def test_domestic_code_with_letters_is_not_converted():
    uc, provider = make({"0162Z0": months("2025-09", 14, 1.01)})
    r = uc.execute([Holding("0162Z0", 100)])
    assert r.annual_return == pytest.approx(1.01 ** 12 - 1)
    assert provider.calls == ["0162Z0"]


def test_us_class_share_is_converted_with_exchange_rate():
    uc, provider = make({"BRK.B": months("2025-09", 14, 1.0), "USD/KRW": months("2025-09", 14, 1.01)})
    r = uc.execute([Holding("brk.b", 100)])
    assert r.annual_return == pytest.approx(1.01 ** 12 - 1)
    assert provider.calls == ["BRK.B", "USD/KRW"]


def test_code_is_trimmed_uppercased_and_fetched_once():
    uc, provider = make({"SPY": months("2025-09", 14, 1.0), "USD/KRW": months("2025-09", 14, 1.0)})
    r = uc.execute([Holding(" spy ", 50), Holding("SPY", 50)])
    assert r.status == ReturnStatus.OK
    assert provider.calls == ["SPY", "USD/KRW"]


def test_holding_without_code_counts_as_zero_return():
    uc, _ = make({"069500": months("2025-09", 14, 1.01)})
    r = uc.execute([Holding("069500", 50), Holding(None, 50), Holding("", 0)])
    assert r.status == ReturnStatus.OK and r.missing_codes == ()
    assert r.annual_return == pytest.approx(1.005 ** 12 - 1)


def test_usd_ticker_is_converted_with_exchange_rate():
    uc, _ = make({"SPY": months("2025-09", 14, 1.0), "USD/KRW": months("2025-09", 14, 1.01)})
    r = uc.execute([Holding("SPY", 100)])
    assert r.annual_return == pytest.approx(1.01 ** 12 - 1)


def test_missing_exchange_rate_is_a_failure_not_a_missing_ticker():
    uc, _ = make({"SPY": months("2025-09", 14, 1.0), "USD/KRW": PriceHistoryNotFound()})
    with pytest.raises(PriceHistoryUnavailable):
        uc.execute([Holding("SPY", 100)])


def test_less_than_12_months_is_insufficient_history():
    uc, _ = make({"069500": months("2025-09", 12, 1.01)})
    assert uc.execute([Holding("069500", 100)]).status == ReturnStatus.INSUFFICIENT_HISTORY


def test_no_common_months_is_insufficient_history():
    uc, _ = make({"069500": months("2020-01", 14, 1.01), "148070": months("2025-09", 14, 1.01)})
    r = uc.execute([Holding("069500", 50), Holding("148070", 50)])
    assert r.status == ReturnStatus.INSUFFICIENT_HISTORY and r.annual_return is None


def test_exactly_12_months_of_returns_is_ok():
    uc, _ = make({"069500": months("2025-09", 13, 1.01)})
    r = uc.execute([Holding("069500", 100)])
    assert r.status == ReturnStatus.OK and r.years == pytest.approx(1.0)


def test_short_history_is_extended_with_proxy():
    table = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
    uc, _ = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2023-09", 38, 1.00),
                  "USD/KRW": months("2023-09", 38, 1.02)}, proxy_table=table)
    r = uc.execute([Holding("360750", 100)])
    assert r.period_start == "2023-10" and r.substitutions == (Substitution("360750", "SPY", "2025-10"),)
    assert r.annual_return == pytest.approx((1.02 ** 24 * 1.01 ** 13) ** (12 / 37) - 1)


def test_hedged_proxy_ignores_exchange_rate():
    table = {"360750": ProxyEntry("360750", "hedged", "SPY", False, "t")}
    uc, provider = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2023-09", 38, 1.01)},
                        proxy_table=table)
    r = uc.execute([Holding("360750", 100)])
    assert r.annual_return == pytest.approx(1.01 ** 12 - 1)
    assert "USD/KRW" not in provider.calls


def test_missing_proxy_falls_back_to_own_history():
    table = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
    uc, _ = make({"360750": months("2025-09", 14, 1.01), "SPY": PriceHistoryNotFound(),
                  "USD/KRW": months("2023-09", 38, 1.0)}, proxy_table=table)
    r = uc.execute([Holding("360750", 100)])
    assert r.status == ReturnStatus.OK and r.substitutions == () and r.period_start == "2025-10"


def test_substitution_outside_period_is_not_reported():
    table = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
    uc, _ = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2023-09", 38, 1.00),
                  "USD/KRW": months("2023-09", 38, 1.02), "069500": months("2025-10", 14, 1.01)},
                 proxy_table=table)
    r = uc.execute([Holding("360750", 50), Holding("069500", 50)])
    assert r.status == ReturnStatus.OK and r.period_start == "2025-11" and r.substitutions == ()


def test_duplicate_missing_code_is_reported_once():
    uc, _ = make({"999999": PriceHistoryNotFound()})
    r = uc.execute([Holding("999999", 50), Holding(" 999999", 50)])
    assert r.missing_codes == ("999999",)


def test_proxy_without_earlier_months_adds_no_substitution():
    table = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
    uc, _ = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2025-09", 14, 1.0),
                  "USD/KRW": months("2025-09", 14, 1.0)}, proxy_table=table)
    r = uc.execute([Holding("360750", 100)])
    assert r.status == ReturnStatus.OK and r.substitutions == ()


def test_same_substitution_is_reported_once_for_duplicate_holdings():
    table = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
    uc, _ = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2023-09", 38, 1.00),
                  "USD/KRW": months("2023-09", 38, 1.02)}, proxy_table=table)
    r = uc.execute([Holding("360750", 50), Holding(" 360750", 50)])
    assert r.substitutions == (Substitution("360750", "SPY", "2025-10"),)


def test_missing_exchange_rate_is_never_remembered_as_not_found():
    repo = FakeRepo()
    uc, provider = make({"SPY": months("2025-09", 14, 1.0), "USD/KRW": PriceHistoryNotFound()}, repo=repo)
    with pytest.raises(PriceHistoryUnavailable):
        uc.execute([Holding("SPY", 100)])
    assert "USD/KRW" not in repo.fetches
    provider.prices["USD/KRW"] = months("2025-09", 14, 1.01)
    r = uc.execute([Holding("SPY", 100)])
    assert r.status == ReturnStatus.OK
    assert provider.calls.count("USD/KRW") == 2


def test_stale_not_found_record_for_exchange_rate_is_ignored():
    repo = FakeRepo()
    repo.mark_not_found("USD/KRW", NOW)
    uc, provider = make({"SPY": months("2025-09", 14, 1.0), "USD/KRW": months("2025-09", 14, 1.01)}, repo=repo)
    assert uc.execute([Holding("SPY", 100)]).status == ReturnStatus.OK
    assert "USD/KRW" in provider.calls


def test_new_not_found_purges_expired_not_found_records_of_other_codes():
    repo = FakeRepo()
    repo.mark_not_found("OLD", NOW - timedelta(hours=25))
    repo.mark_not_found("YOUNG", NOW - timedelta(hours=23))
    uc, _ = make({"999999": PriceHistoryNotFound()}, repo=repo)
    uc.execute([Holding("999999", 100)])
    assert repo.get_fetch("OLD") is None
    assert repo.get_fetch("YOUNG") is not None and repo.get_fetch("999999") is not None


TABLE = {"360750": ProxyEntry("360750", "TIGER 미국S&P500", "SPY", True, "t")}
STALE = datetime(2026, 10, 31, 23, 0)  # last month: needs a refresh


def stored_repo(*codes, at=STALE):
    repo = FakeRepo()
    for code in codes:
        repo.replace(code, months("2025-09", 14, 1.01), at)
    return repo


def test_all_needed_codes_are_requested_in_one_batch():
    uc, provider = make({"360750": months("2025-09", 14, 1.01), "SPY": months("2023-09", 38, 1.0),
                         "QQQ": months("2023-09", 38, 1.0), "USD/KRW": months("2023-09", 38, 1.0),
                         "069500": months("2025-09", 14, 1.01)}, proxy_table=TABLE)
    r = uc.execute([Holding("360750", 40), Holding("QQQ", 30), Holding("069500", 20), Holding("SPY", 10)])
    assert r.status == ReturnStatus.OK
    assert provider.batches == [["360750", "SPY", "QQQ", "069500", "USD/KRW"]]


def test_only_missing_or_stale_codes_are_requested():
    repo = stored_repo("069500", at=NOW)
    repo.replace("148070", months("2025-09", 14, 1.0), STALE)
    uc, provider = make({"148070": months("2025-09", 14, 1.0), "114800": months("2025-09", 14, 1.0)}, repo=repo)
    uc.execute([Holding("069500", 40), Holding("148070", 30), Holding("114800", 30)])
    assert provider.batches == [["148070", "114800"]]


def test_nothing_is_requested_when_everything_is_fresh():
    uc, provider = make({}, repo=stored_repo("069500", at=NOW))
    assert uc.execute([Holding("069500", 100)]).status == ReturnStatus.OK
    assert provider.batches == []


def test_domestic_only_portfolio_does_not_request_exchange_rate():
    uc, provider = make({"069500": months("2025-09", 14, 1.01)})
    uc.execute([Holding("069500", 100)])
    assert provider.batches == [["069500"]]


@pytest.mark.parametrize("refresh", [PriceHistoryNotFound(), PriceHistoryUnavailable()])
def test_stored_prices_are_kept_and_used_when_refresh_fails(refresh):
    repo = stored_repo("069500")
    uc, provider = make({"069500": refresh}, repo=repo)
    r = uc.execute([Holding("069500", 100)])
    assert provider.calls == ["069500"]
    assert r.status == ReturnStatus.OK and r.annual_return == pytest.approx(1.01 ** 12 - 1)
    assert repo.prices["069500"] == months("2025-09", 14, 1.01)
    assert repo.fetches["069500"] == PriceFetchRecord(STALE, True)


def test_stored_exchange_rate_is_kept_when_refresh_fails():
    repo = stored_repo("USD/KRW")
    uc, _ = make({"SPY": months("2025-09", 14, 1.0), "USD/KRW": PriceHistoryNotFound()}, repo=repo)
    r = uc.execute([Holding("SPY", 100)])
    assert r.status == ReturnStatus.OK and r.annual_return == pytest.approx(1.01 ** 12 - 1)
    assert repo.fetches["USD/KRW"] == PriceFetchRecord(STALE, True)


def test_failure_of_a_stored_code_does_not_discard_codes_that_succeeded():
    repo = stored_repo("069500")
    uc, _ = make({"069500": PriceHistoryUnavailable(), "148070": months("2025-09", 14, 1.0)}, repo=repo)
    r = uc.execute([Holding("069500", 50), Holding("148070", 50)])
    assert r.status == ReturnStatus.OK
    assert repo.fetches["148070"] == PriceFetchRecord(NOW, True)


def test_failure_of_a_new_code_raises_but_keeps_codes_that_succeeded():
    repo = FakeRepo()
    uc, _ = make({"069500": PriceHistoryUnavailable(), "148070": months("2025-09", 14, 1.0)}, repo=repo)
    with pytest.raises(PriceHistoryUnavailable):
        uc.execute([Holding("069500", 50), Holding("148070", 50)])
    assert repo.fetches["148070"] == PriceFetchRecord(NOW, True)
    assert "069500" not in repo.fetches


def test_default_clock_is_naive_utc():
    uc = CalculatePortfolioReturnUseCase(FakeRepo(), FakeProvider({}))
    assert uc._now is utc_now
    now = utc_now()
    assert now.tzinfo is None
    assert abs(now - datetime.now(UTC).replace(tzinfo=None)) < timedelta(seconds=5)
