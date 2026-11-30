"""Proxy table (대응표) tests."""
from src.snowball.domain.enums import CodeMarket
from src.snowball.domain.projection import classify_code
from src.snowball.domain.proxy_table import PROXY_TABLE


def test_table_keys_match_entry_codes():
    assert all(k == e.code for k, e in PROXY_TABLE.items())


def test_every_entry_has_basis_and_usd_proxy():
    for e in PROXY_TABLE.values():
        assert e.basis.strip() and e.name.strip()
        assert classify_code(e.proxy_code) == CodeMarket.US and classify_code(e.code) == CodeMarket.DOMESTIC


def test_no_entry_is_its_own_or_a_chained_proxy():
    assert all(e.proxy_code not in PROXY_TABLE for e in PROXY_TABLE.values())


def test_initial_entries():
    assert PROXY_TABLE["360750"].proxy_code == "SPY" and PROXY_TABLE["360750"].fx_exposed is True
    assert PROXY_TABLE["133690"].proxy_code == "QQQ"
