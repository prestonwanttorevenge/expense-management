from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "test.db")
    with TestClient(app) as test_client:
        yield test_client


def test_expense_lifecycle_and_summary(client):
    category_response = client.post(
        "/categories", json={"name": "Food", "description": "Meals"}
    )
    assert category_response.status_code == 201
    category = category_response.json()

    expense = client.post(
        "/transactions",
        json={
            "amount": 120000,
            "type": "expense",
            "category_id": category["id"],
            "date": "2026-11-28",
            "note": "Lunch",
        },
    )
    assert expense.status_code == 201
    transaction = expense.json()
    assert transaction["category_name"] == "Food"
    updated = client.patch(
        f"/transactions/{transaction['id']}", json={"amount": 140000, "note": None}
    )
    assert updated.status_code == 200
    assert updated.json()["amount"] == 140000
    assert updated.json()["note"] is None

    income = client.post(
        "/transactions",
        json={
            "amount": 1000000,
            "type": "income",
            "category_id": category["id"],
            "date": "2026-11-28",
        },
    )
    assert income.status_code == 201

    filtered = client.get(
        "/transactions",
        params={"type": "expense", "start_date": "2026-11-01", "end_date": "2026-11-30"},
    )
    assert [row["id"] for row in filtered.json()] == [transaction["id"]]

    summary = client.get(
        "/summary", params={"start_date": "2026-11-01", "end_date": "2026-11-30"}
    )
    assert summary.json() == {
        "income_total": 1000000,
        "expense_total": 140000,
        "balance": 860000,
        "by_category": [
            {"category_id": category["id"], "category_name": "Food", "amount": 140000}
        ],
    }

    expense_summary = client.get(
        "/summary",
        params={"category_id": category["id"], "type": "expense"},
    )
    assert expense_summary.json()["income_total"] == 0
    assert expense_summary.json()["expense_total"] == 140000

    assert client.delete(f"/transactions/{transaction['id']}").status_code == 204
    assert client.get(f"/transactions/{transaction['id']}").status_code == 404


def test_rejects_invalid_amount_and_prevents_deleting_used_category(client):
    category = client.post("/categories", json={"name": "Rent"}).json()
    invalid = client.post(
        "/transactions",
        json={
            "amount": 0,
            "type": "expense",
            "category_id": category["id"],
            "date": date.today().isoformat(),
        },
    )
    assert invalid.status_code == 422

    created = client.post(
        "/transactions",
        json={
            "amount": 1,
            "type": "expense",
            "category_id": category["id"],
            "date": date.today().isoformat(),
        },
    )
    assert created.status_code == 201
    assert client.delete(f"/categories/{category['id']}").status_code == 409


def test_rejects_reversed_date_range(client):
    response = client.get(
        "/transactions",
        params={"start_date": "2026-11-30", "end_date": "2026-11-01"},
    )
    assert response.status_code == 422


def test_dashboard_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Sổ Chi" in response.text
    assert 'id="transaction-form"' in response.text
    assert response.headers["content-type"].startswith("text/html")
    assert client.get("/static/app.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
