"""SqlAlchemyMonthlyPriceRepository integration tests."""
from datetime import datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from src.snowball.adapters.db.repositories import SqlAlchemyMonthlyPriceRepository
from src.snowball.domain.ports import PriceFetchRecord

T = datetime(2026, 11, 30, 12, 0)


@pytest.fixture
def repo(session: Session):
    return SqlAlchemyMonthlyPriceRepository(session)


def _boom():
    raise IntegrityError("x", {}, Exception())


def test_unknown_code_has_no_fetch_and_no_prices(repo):
    assert repo.get_fetch("SPY") is None and repo.get_prices("SPY") == {}


def test_replace_stores_prices_and_marks_found(repo):
    repo.replace("SPY", {"2026-09": 1.0, "2026-10": 2.0}, T)
    assert repo.get_prices("SPY") == {"2026-09": 1.0, "2026-10": 2.0}
    assert repo.get_fetch("SPY") == PriceFetchRecord(fetched_at=T, found=True)


def test_replace_discards_previous_months(repo):
    repo.replace("SPY", {"2026-09": 1.0, "2026-10": 2.0}, T)
    repo.replace("SPY", {"2026-10": 9.0}, T)
    assert repo.get_prices("SPY") == {"2026-10": 9.0}


def test_prices_are_isolated_per_code(repo):
    repo.replace("SPY", {"2026-10": 1.0}, T)
    repo.replace("QQQ", {"2026-10": 2.0}, T)
    assert repo.get_prices("SPY") == {"2026-10": 1.0}


def test_mark_not_found_clears_prices(repo):
    repo.replace("SPY", {"2026-10": 1.0}, T)
    repo.mark_not_found("SPY", T)
    assert repo.get_prices("SPY") == {} and repo.get_fetch("SPY").found is False


def test_mark_not_found_overwrites_existing_fetch_record(repo):
    repo.mark_not_found("SPY", T)
    later = datetime(2026, 12, 1)
    repo.replace("SPY", {"2026-10": 1.0}, later)
    assert repo.get_fetch("SPY") == PriceFetchRecord(fetched_at=later, found=True)


def test_replace_swallows_integrity_error_from_concurrent_writer(repo, session, monkeypatch):
    monkeypatch.setattr(session, "commit", _boom)
    repo.replace("SPY", {"2026-10": 1.0}, T)  # must not raise
    monkeypatch.undo()
    assert repo.get_prices("SPY") == {}


def test_mark_not_found_swallows_integrity_error(repo, session, monkeypatch):
    repo.replace("SPY", {"2026-10": 1.0}, T)
    monkeypatch.setattr(session, "commit", _boom)
    repo.mark_not_found("SPY", datetime(2026, 12, 1))  # must not raise
    monkeypatch.undo()
    assert repo.get_prices("SPY") == {"2026-10": 1.0}
    assert repo.get_fetch("SPY") == PriceFetchRecord(fetched_at=T, found=True)


def test_purge_not_found_removes_only_old_not_found_records(repo):
    from datetime import timedelta
    repo.mark_not_found("OLD", T - timedelta(hours=25))
    repo.mark_not_found("FRESH", T - timedelta(hours=1))
    repo.replace("KEPT", {"2026-10": 1.0}, T - timedelta(days=90))
    repo.purge_not_found(T - timedelta(hours=24))
    assert repo.get_fetch("OLD") is None
    assert repo.get_fetch("FRESH").found is False
    assert repo.get_fetch("KEPT").found is True and repo.get_prices("KEPT") == {"2026-10": 1.0}


@pytest.mark.parametrize("stored", [True, False])
def test_reads_do_not_leave_a_transaction_open(repo, session, stored):
    if stored:
        repo.replace("SPY", {"2026-10": 1.0}, T)
    assert (repo.get_fetch("SPY") is not None) is stored
    assert not session.in_transaction()
    assert repo.get_prices("SPY") == ({"2026-10": 1.0} if stored else {})
    assert not session.in_transaction()
