from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient

def test_should_create_account(client: TestClient):
    # Given: Valid account payload
    payload = {"name": "New E2E Acc", "cash": 1000.0}

    # When: Posting to /accounts
    response = client.post("/accounts", json=payload)

    # Then: Returns 200 and created account
    assert response.status_code == HTTPStatus.OK
    data = response.json()
    assert data["name"] == "New E2E Acc"
    assert data["id"] is not None

def test_should_list_accounts(client: TestClient):
    # Given: Existing account (created via API for isolation or fixture)
    client.post("/accounts", json={"name": "Listable", "cash": 0})

    # When: Getting /accounts
    response = client.get("/accounts")

    # Then: Returns list containing account
    assert response.status_code == HTTPStatus.OK
    accounts = response.json()
    assert len(accounts) >= 1

def test_should_update_account(client: TestClient):
    # Given: Existing account
    create_res = client.post("/accounts", json={"name": "Old Name", "cash": 10})
    acc_id = create_res.json()["id"]

    # When: Patching /accounts/{id}
    response = client.patch(f"/accounts/{acc_id}", json={"name": "New Name"})

    # Then: Returns updated account
    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == "New Name"

def test_should_delete_account(client: TestClient):
    # Given: Existing account
    create_res = client.post("/accounts", json={"name": "To Delete", "cash": 0})
    acc_id = create_res.json()["id"]

    # When: Deleting /accounts/{id}
    response = client.delete(f"/accounts/{acc_id}")

    # Then: Returns 200 OK
    assert response.status_code == HTTPStatus.OK

    # And: Account is not found in list
    list_res = client.get("/accounts")
    assert not any(a["id"] == acc_id for a in list_res.json())

def test_should_return_404_when_deleting_non_existent_account(client: TestClient):
    # Given: Non-existent ID
    invalid_id = 99999

    # When: Deleting
    response = client.delete(f"/accounts/{invalid_id}")

    # Then: Returns 404
    assert response.status_code == HTTPStatus.NOT_FOUND


def test_update_all_prices_endpoint_removed(client: TestClient):
    """배치 커맨드로 대체됨 — POST /assets/update-all-prices 핸들러가 없어야 함"""
    response = client.post("/assets/update-all-prices")
    # 405: PATCH/DELETE /assets/{id} 라우트는 존재하지만 POST 핸들러는 없음
    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED


def test_new_account_has_zero_monthly_contribution(client: TestClient):
    client.post("/accounts", json={"name": "a"})
    assert client.get("/accounts").json()[0]["monthly_contribution"] == 0


def test_patch_updates_monthly_contribution_without_touching_cash(client: TestClient):
    acc = client.post("/accounts", json={"name": "a", "cash": 1000}).json()
    res = client.patch(f"/accounts/{acc['id']}", json={"monthly_contribution": 500000})
    assert res.json()["monthly_contribution"] == 500000 and res.json()["cash"] == 1000
    assert client.get("/accounts").json()[0]["monthly_contribution"] == 500000


def test_patch_rejects_negative_monthly_contribution(client: TestClient):
    acc = client.post("/accounts", json={"name": "a"}).json()
    assert client.patch(f"/accounts/{acc['id']}", json={"monthly_contribution": -1}).status_code == 422


def test_account_list_returns_default_projection_range(client: TestClient):
    # Given a freshly created account
    client.post("/accounts", json={"name": "a"})

    # When listing accounts
    account = client.get("/accounts").json()[0]

    # Then the defaults match the current 10/20/30-year screen
    assert account["projection_interval_years"] == 10
    assert account["projection_end_years"] == 30


def test_patch_account_updates_projection_range(client: TestClient):
    # Given an account
    acc = client.post("/accounts", json={"name": "a"}).json()

    # When patching both projection settings
    res = client.patch(
        f"/accounts/{acc['id']}",
        json={"projection_interval_years": 2, "projection_end_years": 10},
    )

    # Then the values are returned in the response and on the next read
    assert res.status_code == HTTPStatus.OK
    assert res.json()["projection_interval_years"] == 2
    assert res.json()["projection_end_years"] == 10
    account = client.get("/accounts").json()[0]
    assert account["projection_interval_years"] == 2
    assert account["projection_end_years"] == 10


def test_patch_interval_only_keeps_end_years_and_contribution(client: TestClient):
    # Given an account with contribution and end year set
    acc = client.post("/accounts", json={"name": "a"}).json()
    client.patch(
        f"/accounts/{acc['id']}",
        json={"monthly_contribution": 500000, "projection_end_years": 12},
    )

    # When patching only the interval
    res = client.patch(f"/accounts/{acc['id']}", json={"projection_interval_years": 5})

    # Then the other settings are untouched
    assert res.status_code == HTTPStatus.OK
    account = client.get("/accounts").json()[0]
    assert account["projection_interval_years"] == 5
    assert account["projection_end_years"] == 12
    assert account["monthly_contribution"] == 500000


@pytest.mark.parametrize(
    "body",
    [
        {"projection_interval_years": 3},
        {"projection_interval_years": 0},
        {"projection_end_years": 0},
        {"projection_end_years": 51},
        {"projection_end_years": 12.5},
        {"projection_end_years": -1},
    ],
)
def test_patch_account_rejects_invalid_projection_range(client: TestClient, body):
    # Given an account with default settings
    acc = client.post("/accounts", json={"name": "a"}).json()

    # When patching an out-of-range value
    res = client.patch(f"/accounts/{acc['id']}", json=body)

    # Then it is rejected and the stored values are unchanged
    assert res.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    account = client.get("/accounts").json()[0]
    assert account["projection_interval_years"] == 10
    assert account["projection_end_years"] == 30
