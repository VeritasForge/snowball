import pytest
from typer.testing import CliRunner
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool
from unittest.mock import patch

from scripts.manage import app
from src.snowball.adapters.db.models import UserModel
from src.snowball.domain.enums import AssetCategory
from src.snowball.infrastructure.security import PasswordHasher

runner = CliRunner()


@pytest.fixture(name="db_engine")
def db_engine_fixture():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)


def test_list_users_empty(db_engine):
    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["list-users"])
    assert result.exit_code == 0
    assert "등록된 사용자가 없습니다" in result.output


def test_list_users_shows_registered_users(db_engine):
    with Session(db_engine) as session:
        user = UserModel(email="alice@example.com", password_hash="hash")
        session.add(user)
        session.commit()

    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["list-users"])
    assert result.exit_code == 0
    assert "alice@example.com" in result.output
    assert "총 1명" in result.output


def test_reset_password_success(db_engine):
    original_hash = PasswordHasher.get_password_hash("oldpassword")
    with Session(db_engine) as session:
        user = UserModel(email="bob@example.com", password_hash=original_hash)
        session.add(user)
        session.commit()

    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["reset-password", "bob@example.com", "newpassword"])
    assert result.exit_code == 0
    assert "✅" in result.output
    assert "bob@example.com" in result.output

    # Verify password actually changed
    with Session(db_engine) as session:
        from sqlmodel import select
        db_user = session.exec(select(UserModel).where(UserModel.email == "bob@example.com")).first()
        assert PasswordHasher.verify_password("newpassword", db_user.password_hash)
        assert not PasswordHasher.verify_password("oldpassword", db_user.password_hash)


def test_reset_password_user_not_found(db_engine):
    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["reset-password", "nobody@example.com", "pw"])
    assert result.exit_code != 0
    assert "❌" in result.output
    assert "nobody@example.com" in result.output


def test_update_prices_reports_updated_count(db_engine):
    from src.snowball.adapters.db.models import AccountModel, AssetModel

    with Session(db_engine) as session:
        user = UserModel(email="prices@test.com", password_hash="h")
        session.add(user)
        session.commit()
        session.refresh(user)
        account = AccountModel(name="계좌", cash=0.0, user_id=user.id)
        session.add(account)
        session.commit()
        session.refresh(account)
        asset = AssetModel(
            account_id=account.id, name="삼성전자", code="005930",
            category=AssetCategory.STOCK, target_weight=100.0,
            current_price=70000.0, avg_price=65000.0, quantity=10.0
        )
        session.add(asset)
        session.commit()

    with patch("scripts.manage.engine", db_engine), \
         patch("scripts.manage.RealMarketDataProvider") as mock_provider_cls:
        mock_provider = mock_provider_cls.return_value
        mock_provider.fetch_price.return_value = 75000.0

        result = runner.invoke(app, ["update-prices"])

    assert result.exit_code == 0
    assert "1" in result.output


def test_update_prices_no_assets_with_code(db_engine):
    with patch("scripts.manage.engine", db_engine), \
         patch("scripts.manage.RealMarketDataProvider"):
        result = runner.invoke(app, ["update-prices"])

    assert result.exit_code == 0
    assert "0" in result.output


# --- seed-demo ---------------------------------------------------------------

def _demo_accounts(db_engine):
    from sqlmodel import select
    from src.snowball.adapters.db.models import AccountModel
    from scripts.demo_data import DEMO_EMAIL

    with Session(db_engine) as session:
        user = session.exec(select(UserModel).where(UserModel.email == DEMO_EMAIL)).one()
        accounts = session.exec(
            select(AccountModel).where(AccountModel.user_id == user.id)
        ).all()
        return {
            a.name: {
                "cash": a.cash,
                "monthly": a.monthly_contribution,
                "range": (a.projection_interval_years, a.projection_end_years),
                "assets": {x.code: (x.category, x.target_weight) for x in a.assets},
            }
            for a in accounts
        }


def test_seed_demo_creates_user_accounts_and_assets(db_engine):
    # Given: an empty local database
    from scripts.demo_data import DEMO_ACCOUNTS, DEMO_EMAIL, DEMO_PASSWORD

    # When
    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["seed-demo"])

    # Then: the demo user can log in with the documented password
    assert result.exit_code == 0
    assert DEMO_EMAIL in result.output
    with Session(db_engine) as session:
        from sqlmodel import select
        user = session.exec(select(UserModel).where(UserModel.email == DEMO_EMAIL)).one()
        assert PasswordHasher.verify_password(DEMO_PASSWORD, user.password_hash)

    # And: every demo account exists with its assets and projection settings
    accounts = _demo_accounts(db_engine)
    assert set(accounts) == {a.name for a in DEMO_ACCOUNTS}
    for demo in DEMO_ACCOUNTS:
        saved = accounts[demo.name]
        assert saved["cash"] == demo.cash
        assert saved["monthly"] == demo.monthly_contribution
        assert saved["range"] == (demo.projection_interval_years, demo.projection_end_years)
        assert saved["assets"] == {
            x.code: (x.category, x.target_weight) for x in demo.assets
        }


def test_seed_demo_data_shows_each_projection_case():
    # The data set must keep the cases the projection screen is checked with.
    from scripts.demo_data import DEMO_ACCOUNTS

    ranges = {(a.projection_interval_years, a.projection_end_years) for a in DEMO_ACCOUNTS}
    assert (10, 30) in ranges  # default view
    assert (2, 10) in ranges   # near-term, five rows
    assert (5, 25) in ranges
    codes = {x.code for a in DEMO_ACCOUNTS for x in a.assets}
    assert "360750" in codes   # listed in the proxy table → substitution note
    for account in DEMO_ACCOUNTS:
        assert sum(x.target_weight for x in account.assets) == 100
        assert all(isinstance(x.category, AssetCategory) for x in account.assets)


def test_seed_demo_twice_does_not_duplicate(db_engine):
    with patch("scripts.manage.engine", db_engine):
        runner.invoke(app, ["seed-demo"])
        first = _demo_accounts(db_engine)
        result = runner.invoke(app, ["seed-demo"])

    assert result.exit_code == 0
    assert _demo_accounts(db_engine) == first
    with Session(db_engine) as session:
        from sqlmodel import select
        from scripts.demo_data import DEMO_EMAIL
        assert len(session.exec(select(UserModel).where(UserModel.email == DEMO_EMAIL)).all()) == 1


def test_seed_demo_keeps_an_existing_demo_account_untouched(db_engine):
    # Given: the demo data was seeded and the user then changed one account
    from sqlmodel import select
    from src.snowball.adapters.db.models import AccountModel
    from scripts.demo_data import DEMO_ACCOUNTS

    with patch("scripts.manage.engine", db_engine):
        runner.invoke(app, ["seed-demo"])
    name = DEMO_ACCOUNTS[0].name
    with Session(db_engine) as session:
        account = session.exec(select(AccountModel).where(AccountModel.name == name)).one()
        account.cash = 123.0
        session.add(account)
        session.commit()

    # When
    with patch("scripts.manage.engine", db_engine):
        runner.invoke(app, ["seed-demo"])

    # Then: the edited account is neither reset nor duplicated
    assert _demo_accounts(db_engine)[name]["cash"] == 123.0


@pytest.mark.parametrize("url", [
    "postgresql://user:pw@ep-example.neon.tech/neondb",
    "postgresql://user:pw@db.internal:5432/snowball",
])
def test_seed_demo_refuses_a_non_local_database(url):
    # A demo login with a published password must never reach a shared database.
    from sqlalchemy.engine import make_url
    from unittest.mock import MagicMock

    remote = MagicMock()
    remote.url = make_url(url)
    with patch("scripts.manage.engine", remote):
        result = runner.invoke(app, ["seed-demo"])

    assert result.exit_code == 1
    assert "로컬" in result.output
    remote.connect.assert_not_called()


@pytest.mark.parametrize("url", [
    "sqlite:///./snowball.db",
    "postgresql://user:pw@localhost:5432/snowball_db",
    "postgresql://user:pw@127.0.0.1/snowball_db",
])
def test_is_local_database_accepts_local_urls(url):
    from sqlalchemy.engine import make_url
    from scripts.manage import is_local_database

    assert is_local_database(make_url(url)) is True


def test_seed_demo_creates_tables_in_a_brand_new_database():
    # Given: a database file nobody has started the server against yet
    from scripts.demo_data import DEMO_ACCOUNTS

    fresh = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    # When
    with patch("scripts.manage.engine", fresh):
        result = runner.invoke(app, ["seed-demo"])

    # Then
    assert result.exit_code == 0
    assert set(_demo_accounts(fresh)) == {a.name for a in DEMO_ACCOUNTS}


# --- seed-demo --on-first-run (used by `make be`) -----------------------------

def test_seed_demo_on_first_run_fills_a_database_without_the_demo_user(db_engine):
    from scripts.demo_data import DEMO_ACCOUNTS, DEMO_EMAIL

    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["seed-demo", "--on-first-run"])

    assert result.exit_code == 0
    assert DEMO_EMAIL in result.output
    assert set(_demo_accounts(db_engine)) == {a.name for a in DEMO_ACCOUNTS}


def test_seed_demo_on_first_run_does_not_bring_back_a_deleted_account(db_engine):
    # Given: demo data was seeded once and the user then deleted one demo account
    from sqlmodel import select
    from src.snowball.adapters.db.models import AccountModel
    from scripts.demo_data import DEMO_ACCOUNTS

    with patch("scripts.manage.engine", db_engine):
        runner.invoke(app, ["seed-demo", "--on-first-run"])
    deleted = DEMO_ACCOUNTS[0].name
    with Session(db_engine) as session:
        session.delete(session.exec(select(AccountModel).where(AccountModel.name == deleted)).one())
        session.commit()

    # When: the server is started again
    with patch("scripts.manage.engine", db_engine):
        result = runner.invoke(app, ["seed-demo", "--on-first-run"])

    # Then
    assert result.exit_code == 0
    assert deleted not in _demo_accounts(db_engine)
    assert len(_demo_accounts(db_engine)) == len(DEMO_ACCOUNTS) - 1


def test_seed_demo_without_the_flag_still_restores_a_deleted_account(db_engine):
    from sqlmodel import select
    from src.snowball.adapters.db.models import AccountModel
    from scripts.demo_data import DEMO_ACCOUNTS

    with patch("scripts.manage.engine", db_engine):
        runner.invoke(app, ["seed-demo"])
    with Session(db_engine) as session:
        session.delete(
            session.exec(select(AccountModel).where(AccountModel.name == DEMO_ACCOUNTS[0].name)).one()
        )
        session.commit()

    with patch("scripts.manage.engine", db_engine):
        runner.invoke(app, ["seed-demo"])

    assert set(_demo_accounts(db_engine)) == {a.name for a in DEMO_ACCOUNTS}


def test_seed_demo_on_first_run_skips_a_non_local_database_without_failing():
    # `make be` must still start the server when DATABASE_URL points elsewhere.
    from sqlalchemy.engine import make_url
    from unittest.mock import MagicMock

    remote = MagicMock()
    remote.url = make_url("postgresql://user:pw@ep-example.neon.tech/neondb")
    with patch("scripts.manage.engine", remote):
        result = runner.invoke(app, ["seed-demo", "--on-first-run"])

    assert result.exit_code == 0
    assert "건너뜁니다" in result.output
    remote.connect.assert_not_called()
