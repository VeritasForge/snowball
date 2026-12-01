from http import HTTPStatus
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from main import app
from sqlmodel import Session
from src.snowball.adapters.api.routes import get_market_data, get_price_history_provider
from src.snowball.domain.enums import ReturnStatus
from src.snowball.domain.exceptions import PriceHistoryNotFound, PriceHistoryUnavailable
from src.snowball.domain.ports import MarketDataProvider
from tests.price_fixtures import FakeProvider, months


def test_finance_lookup_success(client: TestClient):
    # Given: Mocked market data provider finding an asset
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.fetch_asset_info.return_value = {
        "name": "Mock Samsung",
        "price": 70000,
        "category": "주식"
    }

    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When: Calling lookup endpoint with valid code
    response = client.get("/finance/lookup?code=005930")

    # Then: Returns asset info
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert data["name"] == "Mock Samsung"
    assert data["price"] == 70000
    assert data["category"] == "주식"

    app.dependency_overrides.pop(get_market_data)

def test_finance_lookup_not_found(client: TestClient):
    # Given: Mocked provider returning None
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.fetch_asset_info.return_value = None

    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When: Calling lookup with invalid code
    response = client.get("/finance/lookup?code=INVALID")

    # Then: 404 Not Found
    assert response.status_code == HTTPStatus.NOT_FOUND

    app.dependency_overrides.pop(get_market_data)


def test_finance_search_success(client):
    # Given
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.return_value = [
        {"name": "삼성전자", "code": "005930", "market": "KOSPI"},
        {"name": "삼성SDI", "code": "006400", "market": "KOSPI"},
    ]
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When
    response = client.get("/finance/search?q=삼성")

    # Then
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert len(data) == 2
    assert data[0]["name"] == "삼성전자"
    assert data[0]["code"] == "005930"
    assert data[0]["market"] == "KOSPI"
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_empty_results(client):
    # Given
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.return_value = []
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When
    response = client.get("/finance/search?q=없는종목")

    # Then
    assert response.status_code == HTTPStatus.OK
    assert response.json() == []
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_query_too_short(client):
    # When: q is 1 character (too short)
    response = client.get("/finance/search?q=삼")
    # Then: 400 Bad Request
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_finance_search_query_too_long(client):
    # When: q exceeds 20 characters
    response = client.get("/finance/search?q=" + "삼" * 21)
    # Then: 400 Bad Request
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_finance_search_query_at_max_length_succeeds(client):
    # Given
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.return_value = []
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When: q is exactly 20 characters (upper boundary, inclusive)
    response = client.get("/finance/search?q=" + "삼" * 20)

    # Then: 200 OK (boundary is valid)
    assert response.status_code == HTTPStatus.OK
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_provider_error(client):
    # Given
    import requests as req_lib
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.side_effect = req_lib.HTTPError("Naver API failed")
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When
    response = client.get("/finance/search?q=삼성")

    # Then: 500 Internal Server Error
    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_rate_limited_returns_429_when_exceeded(client, monkeypatch):
    # Given: a low per-IP limit
    monkeypatch.setenv("FINANCE_RATE_LIMIT", "2/minute")
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.return_value = []
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When: calling beyond the limit from the same client
    assert client.get("/finance/search?q=삼성").status_code == HTTPStatus.OK
    assert client.get("/finance/search?q=삼성").status_code == HTTPStatus.OK
    third = client.get("/finance/search?q=삼성")

    # Then: the third request is rate-limited
    assert third.status_code == HTTPStatus.TOO_MANY_REQUESTS
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_timeout_returns_504(client):
    import httpx
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.side_effect = httpx.ReadTimeout("timed out")
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    response = client.get("/finance/search?q=삼성")

    assert response.status_code == HTTPStatus.GATEWAY_TIMEOUT
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_rate_limited_returns_429(client):
    import httpx
    req = httpx.Request("GET", "https://ac.stock.naver.com/ac")
    resp = httpx.Response(429, request=req)
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.side_effect = httpx.HTTPStatusError("rate limited", request=req, response=resp)
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    response = client.get("/finance/search?q=삼성")

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_upstream_5xx_returns_502(client):
    import httpx
    req = httpx.Request("GET", "https://ac.stock.naver.com/ac")
    resp = httpx.Response(503, request=req)
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.side_effect = httpx.HTTPStatusError("upstream down", request=req, response=resp)
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    response = client.get("/finance/search?q=삼성")

    assert response.status_code == HTTPStatus.BAD_GATEWAY
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_connection_error_returns_503(client):
    import httpx
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.side_effect = httpx.ConnectError("connection refused")
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    response = client.get("/finance/search?q=삼성")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    app.dependency_overrides.pop(get_market_data)


def test_finance_lookup_response_omits_extra_fields(client):
    # Given: provider returns extra fields beyond the response schema
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.fetch_asset_info.return_value = {
        "name": "Mock", "price": 100, "category": "주식", "secret": "leak",
    }
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When
    response = client.get("/finance/lookup?code=005930")

    # Then: response_model filters to the declared fields only
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert set(body.keys()) == {"name", "price", "category"}
    app.dependency_overrides.pop(get_market_data)


def test_finance_search_response_omits_extra_fields(client):
    # Given: provider returns an extra key per item
    mock_provider = MagicMock(spec=MarketDataProvider)
    mock_provider.search_by_name.return_value = [
        {"name": "삼성전자", "code": "005930", "market": "코스피", "reutersCode": "005930"},
    ]
    from main import app
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    from src.snowball.adapters.api.routes import get_current_user
    app.dependency_overrides[get_current_user] = lambda: type('User', (), {'id': 'dummy'})
    app.dependency_overrides[get_market_data] = lambda: mock_provider

    # When
    response = client.get("/finance/search?q=삼성")

    # Then: each item is filtered to the declared fields only
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert set(body[0].keys()) == {"name", "code", "market"}
    app.dependency_overrides.pop(get_market_data)


# --- POST /finance/portfolio-return -------------------------------------------------

@pytest.fixture
def fake_provider():
    provider = FakeProvider({})
    app.dependency_overrides[get_price_history_provider] = lambda: provider
    return provider


def _body(code="069500", weight=100):
    return {"items": [{"code": code, "weight": weight}]}


def test_portfolio_return_ok(client, fake_provider):
    fake_provider.prices["069500"] = months("2025-09", 14, 1.01)
    res = client.post("/finance/portfolio-return", json=_body())
    assert res.status_code == HTTPStatus.OK
    assert res.json() == {
        "status": ReturnStatus.OK, "annual_return": pytest.approx(1.01 ** 12 - 1),
        "period_start": "2025-10", "period_end": "2026-10",
        "years": pytest.approx(13 / 12), "substitutions": [], "missing_codes": [],
    }


def test_portfolio_return_reports_missing_ticker(client, fake_provider):
    fake_provider.prices["999999"] = PriceHistoryNotFound()
    body = client.post("/finance/portfolio-return", json=_body("999999")).json()
    assert body["status"] == ReturnStatus.PRICE_NOT_FOUND
    assert body["missing_codes"] == ["999999"] and body["annual_return"] is None


def test_portfolio_return_works_without_login(session: Session, fake_provider):
    from fastapi.testclient import TestClient
    from src.snowball.infrastructure.db import get_session
    app.dependency_overrides[get_session] = lambda: session
    fake_provider.prices["069500"] = months("2025-09", 14, 1.01)
    anonymous = TestClient(app, base_url="http://testserver/api/v1")
    assert anonymous.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.OK


def test_portfolio_return_stores_prices_for_next_call(client, fake_provider):
    fake_provider.prices["069500"] = months("2025-09", 14, 1.01)
    client.post("/finance/portfolio-return", json=_body())
    client.post("/finance/portfolio-return", json=_body())
    assert len(fake_provider.calls) == 1


def test_upstream_failure_returns_503_without_details(client, fake_provider):
    fake_provider.prices["069500"] = PriceHistoryUnavailable("secret upstream text")
    res = client.post("/finance/portfolio-return", json=_body())
    assert res.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert "secret" not in res.text
    assert res.json()["detail"] == "Price history temporarily unavailable"


@pytest.mark.parametrize("body", [
    {"items": [{"code": "A", "weight": 1}] * 31}, {"items": [{"code": "A", "weight": -1}]},
    {"items": [{"code": "A", "weight": 1, "x": 1}]}, {}])
def test_portfolio_return_rejects_bad_input(client, fake_provider, body):
    assert client.post("/finance/portfolio-return", json=body).status_code == HTTPStatus.UNPROCESSABLE_ENTITY


def test_portfolio_return_is_rate_limited(client, fake_provider, monkeypatch):
    monkeypatch.setenv("PORTFOLIO_RETURN_RATE_LIMIT", "2/minute")
    fake_provider.prices["069500"] = months("2025-09", 14, 1.01)
    assert client.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.OK
    assert client.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.OK
    assert client.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.TOO_MANY_REQUESTS


def test_portfolio_return_default_limit_is_20_per_minute(client, fake_provider, monkeypatch):
    monkeypatch.delenv("FINANCE_RATE_LIMIT", raising=False)
    monkeypatch.delenv("PORTFOLIO_RETURN_RATE_LIMIT", raising=False)
    fake_provider.prices["069500"] = months("2025-09", 14, 1.01)
    for _ in range(20):
        assert client.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.OK
    assert client.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.TOO_MANY_REQUESTS


def test_portfolio_return_limit_ignores_finance_limit_env(client, fake_provider, monkeypatch):
    monkeypatch.setenv("FINANCE_RATE_LIMIT", "1/minute")
    monkeypatch.delenv("PORTFOLIO_RETURN_RATE_LIMIT", raising=False)
    fake_provider.prices["069500"] = months("2025-09", 14, 1.01)
    for _ in range(2):
        assert client.post("/finance/portfolio-return", json=_body()).status_code == HTTPStatus.OK
