from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "test.db")
    with TestClient(app) as test_client:
        yield test_client


def _create_category(client: TestClient, name: str, description: str | None = None) -> dict:
    res = client.post(
        "/api/v1/categories",
        json={"name": name, "description": description},
    )
    assert res.status_code == 201
    assert res.headers["location"] == f"/api/v1/categories/{res.json()['id']}"
    return res.json()


def _create_tx(
    client: TestClient,
    *,
    amount: int,
    tx_type: str,
    category_id: int,
    tx_date: str = "2026-11-28",
    note: str | None = None,
) -> dict:
    res = client.post(
        "/api/v1/transactions",
        json={
            "amount": amount,
            "type": tx_type,
            "category_id": category_id,
            "date": tx_date,
            "note": note,
        },
    )
    assert res.status_code == 201
    assert res.headers["location"] == f"/api/v1/transactions/{res.json()['id']}"
    return res.json()


def test_health_and_request_id_header(client):
    root_res = client.get("/health")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "ok"
    assert "x-request-id" in root_res.headers

    v1_res = client.get("/api/v1/health", headers={"X-Request-ID": "trace-123"})
    assert v1_res.status_code == 200
    assert v1_res.headers["x-request-id"] == "trace-123"
    assert v1_res.json() == {"status": "ok", "version": "2.0.0", "database": "ok"}


def test_category_full_crud_and_constraints(client):
    food = _create_category(client, "  Ăn uống  ", "  Bữa hằng ngày ")
    assert food["name"] == "Ăn uống"
    assert food["description"] == "Bữa hằng ngày"
    assert food["transaction_count"] == 0
    assert food["created_at"].endswith("Z")
    assert food["updated_at"].endswith("Z")

    # Duplicate name (case-insensitive) -> 409 RFC 7807
    dup = client.post("/api/v1/categories", json={"name": "ĂN UỐNG"})
    assert dup.status_code == 409
    assert dup.headers["content-type"].startswith("application/problem+json")
    assert dup.json()["code"] == "CATEGORY_ALREADY_EXISTS"

    # PATCH partial update
    patched = client.patch(
        f"/api/v1/categories/{food['id']}",
        json={"description": "Cơm trưa và cà phê"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Ăn uống"
    assert patched.json()["description"] == "Cơm trưa và cà phê"

    # PUT full replace
    replaced = client.put(
        f"/api/v1/categories/{food['id']}",
        json={"name": "Ẩm thực", "description": None},
    )
    assert replaced.status_code == 200
    assert replaced.json()["name"] == "Ẩm thực"
    assert replaced.json()["description"] is None

    # GET single & list
    got = client.get(f"/api/v1/categories/{food['id']}")
    assert got.status_code == 200
    assert got.json()["name"] == "Ẩm thực"
    assert len(client.get("/api/v1/categories").json()) == 1

    # DELETE unused category -> 204
    deleted = client.delete(f"/api/v1/categories/{food['id']}")
    assert deleted.status_code == 204
    missing = client.get(f"/api/v1/categories/{food['id']}")
    assert missing.status_code == 404
    assert missing.json()["code"] == "CATEGORY_NOT_FOUND"


def test_category_validation_errors(client):
    food = _create_category(client, "Di chuyển")

    blank = client.post("/api/v1/categories", json={"name": "   "})
    assert blank.status_code == 422
    assert blank.headers["content-type"].startswith("application/problem+json")
    assert blank.json()["code"] == "VALIDATION_ERROR"

    empty_patch = client.patch(f"/api/v1/categories/{food['id']}", json={})
    assert empty_patch.status_code == 422

    null_name_patch = client.patch(
        f"/api/v1/categories/{food['id']}", json={"name": None}
    )
    assert null_name_patch.status_code == 422

    bad_id = client.get("/api/v1/categories/0")
    assert bad_id.status_code == 422


def test_cannot_delete_category_with_transactions(client):
    rent = _create_category(client, "Nhà ở")
    _create_tx(client, amount=5_000_000, tx_type="expense", category_id=rent["id"])

    listed = client.get("/api/v1/categories").json()
    assert listed[0]["transaction_count"] == 1

    conflict = client.delete(f"/api/v1/categories/{rent['id']}")
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "CATEGORY_IN_USE"


def test_transaction_lifecycle_put_patch_and_summary(client):
    food = _create_category(client, "Ăn uống")
    salary = _create_category(client, "Lương")

    tx = _create_tx(
        client,
        amount=120_000,
        tx_type="expense",
        category_id=food["id"],
        tx_date="2026-11-28",
        note="  Cơm trưa  ",
    )
    assert tx["category_name"] == "Ăn uống"
    assert tx["note"] == "Cơm trưa"

    # PATCH partial update + blank note -> None
    patched = client.patch(
        f"/api/v1/transactions/{tx['id']}",
        json={"amount": 150_000, "note": "   "},
    )
    assert patched.status_code == 200
    assert patched.json()["amount"] == 150_000
    assert patched.json()["note"] is None

    # PUT full replacement
    replaced = client.put(
        f"/api/v1/transactions/{tx['id']}",
        json={
            "amount": 200_000,
            "type": "expense",
            "category_id": food["id"],
            "date": "2026-11-27",
            "note": "Ăn tối",
        },
    )
    assert replaced.status_code == 200
    assert replaced.json()["amount"] == 200_000
    assert replaced.json()["date"] == "2026-11-27"

    _create_tx(
        client,
        amount=1_000_000,
        tx_type="income",
        category_id=salary["id"],
        tx_date="2026-11-25",
        note="Thưởng",
    )

    # Summary checks both expense_by_category & income_by_category
    summary = client.get(
        "/api/v1/summary",
        params={"start_date": "2026-11-01", "end_date": "2026-11-30"},
    )
    assert summary.status_code == 200
    data = summary.json()
    assert data["income_total"] == 1_000_000
    assert data["expense_total"] == 200_000
    assert data["balance"] == 800_000
    assert data["transaction_count"] == 2
    assert data["expense_ratio"] == 20.0
    assert data["timeline"] == [
        {
            "period": "2026-11-25",
            "income": 1_000_000,
            "expense": 0,
            "balance": 1_000_000,
            "count": 1,
        },
        {
            "period": "2026-11-27",
            "income": 0,
            "expense": 200_000,
            "balance": -200_000,
            "count": 1,
        },
    ]
    assert data["by_category"] == [
        {
            "category_id": food["id"],
            "category_name": "Ăn uống",
            "amount": 200_000,
            "count": 1,
            "percentage": 100.0,
        }
    ]
    assert data["income_by_category"] == [
        {
            "category_id": salary["id"],
            "category_name": "Lương",
            "amount": 1_000_000,
            "count": 1,
            "percentage": 100.0,
        }
    ]

    # Filtering summary by type=income returns income_by_category in by_category
    inc_summary = client.get("/api/v1/summary", params={"type": "income"}).json()
    assert inc_summary["income_total"] == 1_000_000
    assert inc_summary["expense_total"] == 0
    assert inc_summary["by_category"][0]["category_name"] == "Lương"

    assert client.delete(f"/api/v1/transactions/{tx['id']}").status_code == 204
    assert client.get(f"/api/v1/transactions/{tx['id']}").status_code == 404


def test_transaction_pagination_search_and_sorting(client):
    cat = _create_category(client, "Chi tiêu")
    _create_tx(client, amount=100_000, tx_type="expense", category_id=cat["id"], tx_date="2026-11-01", note="Cà phê sáng")
    _create_tx(client, amount=500_000, tx_type="expense", category_id=cat["id"], tx_date="2026-11-02", note="Đổ xăng")
    _create_tx(client, amount=250_000, tx_type="expense", category_id=cat["id"], tx_date="2026-11-03", note="Mua sách")

    page1 = client.get(
        "/api/v1/transactions",
        params={"limit": 2, "offset": 0, "sort_by": "amount", "order": "desc"},
    )
    assert page1.status_code == 200
    p1 = page1.json()
    assert [row["amount"] for row in p1["items"]] == [500_000, 250_000]
    assert p1["pagination"] == {"total": 3, "limit": 2, "offset": 0, "has_more": True}

    page2 = client.get(
        "/api/v1/transactions",
        params={"limit": 2, "offset": 2, "sort_by": "amount", "order": "desc"},
    ).json()
    assert [row["amount"] for row in page2["items"]] == [100_000]
    assert page2["pagination"]["has_more"] is False

    search = client.get("/api/v1/transactions", params={"q": "XĂNG"}).json()
    assert search["pagination"]["total"] == 1
    assert search["items"][0]["note"] == "Đổ xăng"


def test_transaction_validation_and_error_cases(client):
    cat = _create_category(client, "Khác")

    invalid_amount = client.post(
        "/api/v1/transactions",
        json={
            "amount": 0,
            "type": "expense",
            "category_id": cat["id"],
            "date": date.today().isoformat(),
        },
    )
    assert invalid_amount.status_code == 422
    assert invalid_amount.headers["content-type"].startswith("application/problem+json")

    missing_cat = client.post(
        "/api/v1/transactions",
        json={
            "amount": 50_000,
            "type": "expense",
            "category_id": 9999,
            "date": date.today().isoformat(),
        },
    )
    assert missing_cat.status_code == 404
    assert missing_cat.json()["code"] == "CATEGORY_NOT_FOUND"

    reversed_dates = client.get(
        "/api/v1/transactions",
        params={"start_date": "2026-11-30", "end_date": "2026-11-01"},
    )
    assert reversed_dates.status_code == 422
    assert reversed_dates.json()["code"] == "INVALID_DATE_RANGE"

    tx = _create_tx(client, amount=10_000, tx_type="expense", category_id=cat["id"])
    assert client.patch(f"/api/v1/transactions/{tx['id']}", json={}).status_code == 422
    assert client.patch(f"/api/v1/transactions/{tx['id']}", json={"amount": None}).status_code == 422
    assert client.delete(f"/api/v1/transactions/9999").status_code == 404


def test_dashboard_and_static_assets_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "Alikaka" in res.text
    assert 'id="transaction-form"' in res.text
    assert 'id="category-form"' in res.text
    assert 'id="confirm-dialog"' in res.text
    assert "heart-pattern.jpg" not in res.text
    assert res.headers["content-type"].startswith("text/html")

    assert client.get("/static/app.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/alikaka-logo.svg").status_code == 200


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"sort_by": "invalid"},
        {"order": "sideways"},
        {"type": "transfer"},
        {"category_id": 0},
    ],
)
def test_transactions_rejects_invalid_query_parameters(client, params):
    res = client.get("/api/v1/transactions", params=params)
    assert res.status_code == 422
    assert res.headers["content-type"].startswith("application/problem+json")
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_not_found_endpoints_return_rfc7807(client):
    for method, url, body in [
        ("GET", "/api/v1/categories/999", None),
        ("PUT", "/api/v1/categories/999", {"name": "Test"}),
        ("PATCH", "/api/v1/categories/999", {"name": "Test"}),
        ("DELETE", "/api/v1/categories/999", None),
        ("GET", "/api/v1/transactions/999", None),
        (
            "PUT",
            "/api/v1/transactions/999",
            {
                "amount": 1000,
                "type": "expense",
                "category_id": 1,
                "date": "2026-11-20",
            },
        ),
        ("PATCH", "/api/v1/transactions/999", {"amount": 2000}),
    ]:
        res = client.request(method, url, json=body)
        assert res.status_code == 404
        assert res.headers["content-type"].startswith("application/problem+json")


def test_summary_negative_balance_and_search_by_category_name(client):
    cat = _create_category(client, "Giải trí")
    _create_tx(
        client,
        amount=350_000,
        tx_type="expense",
        category_id=cat["id"],
        tx_date="2026-11-10",
        note=None,
    )

    # Search by category name (case-insensitive Unicode)
    found = client.get("/api/v1/transactions", params={"q": "GIẢI TRÍ"}).json()
    assert found["pagination"]["total"] == 1

    # Summary when income_total == 0 -> expense_ratio is None, balance is negative
    summary = client.get("/api/v1/summary", params={"q": "giải trí"}).json()
    assert summary["income_total"] == 0
    assert summary["expense_total"] == 350_000
    assert summary["balance"] == -350_000
    assert summary["expense_ratio"] is None
    assert summary["transaction_count"] == 1


def test_summary_timeline_group_by_month_and_validation(client):
    cat = _create_category(client, "Sinh hoạt")
    _create_tx(client, amount=100_000, tx_type="expense", category_id=cat["id"], tx_date="2026-10-05")
    _create_tx(client, amount=250_000, tx_type="expense", category_id=cat["id"], tx_date="2026-11-02")
    _create_tx(client, amount=900_000, tx_type="income", category_id=cat["id"], tx_date="2026-11-10")

    monthly = client.get("/api/v1/summary", params={"group_by": "month"})
    assert monthly.status_code == 200
    assert monthly.json()["timeline"] == [
        {
            "period": "2026-10",
            "income": 0,
            "expense": 100_000,
            "balance": -100_000,
            "count": 1,
        },
        {
            "period": "2026-11",
            "income": 900_000,
            "expense": 250_000,
            "balance": 650_000,
            "count": 2,
        },
    ]

    invalid = client.get("/api/v1/summary", params={"group_by": "week"})
    assert invalid.status_code == 422
    assert invalid.headers["content-type"].startswith("application/problem+json")

