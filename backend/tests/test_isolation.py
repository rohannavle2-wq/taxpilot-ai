"""Per-user isolation and RBAC. A leak here is a data breach, so test it directly."""
from decimal import Decimal

from sqlalchemy import select

from app.db import get_db
from app.models import Transaction, User
from app.security import hash_password
from tests.conftest import make_user


def test_other_user_cannot_read_transaction(client):
    a = make_user(client, "alice@example.com")
    b = make_user(client, "bob@example.com")
    txn = client.post(
        "/api/transactions",
        headers=a,
        json={"txn_date": "2026-01-01", "kind": "income", "amount": "90000", "category": "Sales"},
    ).json()

    assert client.get("/api/transactions", headers=b).json() == []
    assert client.get(f"/api/transactions/{txn['id']}", headers=b).status_code in (404, 405)


def test_other_user_cannot_mutate_or_delete(client):
    a = make_user(client, "alice@example.com")
    b = make_user(client, "bob@example.com")
    txn = client.post(
        "/api/transactions",
        headers=a,
        json={"txn_date": "2026-01-01", "kind": "income", "amount": "90000", "category": "Sales"},
    ).json()

    patch = client.patch(
        f"/api/transactions/{txn['id']}",
        headers=b,
        json={"txn_date": "2026-01-01", "kind": "income", "amount": "1", "category": "X"},
    )
    assert patch.status_code == 404
    assert client.delete(f"/api/transactions/{txn['id']}", headers=b).status_code == 404

    # The original is untouched.
    still = client.get("/api/transactions", headers=a).json()
    assert Decimal(still[0]["amount"]) == Decimal("90000.00")


def test_invoice_isolation(client):
    a = make_user(client, "alice@example.com")
    b = make_user(client, "bob@example.com")
    invoice = client.post(
        "/api/invoices",
        headers=a,
        json={
            "invoice_date": "2026-01-05",
            "client_name": "Alice Client",
            "items": [{"description": "Work", "quantity": "1", "unit_price": "5000", "gst_rate": "18"}],
        },
    ).json()

    assert client.get(f"/api/invoices/{invoice['id']}", headers=b).status_code == 404
    assert client.get(f"/api/invoices/{invoice['id']}/pdf", headers=b).status_code == 404
    assert client.patch(f"/api/invoices/{invoice['id']}/status?new_status=paid", headers=b).status_code == 404
    assert client.get("/api/invoices", headers=b).json() == []


def test_document_isolation(client):
    a = make_user(client, "alice@example.com")
    b = make_user(client, "bob@example.com")
    upload = client.post(
        "/api/documents",
        headers=a,
        files={"file": ("note.txt", b"GSTIN 27AAPFU0939F1ZV total Rs 1,180.00", "text/plain")},
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]
    assert client.get(f"/api/documents/{doc_id}", headers=b).status_code == 404


def test_audit_log_is_per_user(client):
    a = make_user(client, "alice@example.com")
    b = make_user(client, "bob@example.com")
    client.post(
        "/api/transactions",
        headers=a,
        json={"txn_date": "2026-01-01", "kind": "income", "amount": "500", "category": "Sales"},
    )
    a_log = client.get("/api/meta/audit", headers=a).json()
    b_log = client.get("/api/meta/audit", headers=b).json()
    assert any(row["entity"] == "transaction" for row in a_log["items"])
    assert not any(row["entity"] == "transaction" for row in b_log["items"])


def test_viewer_role_cannot_create(client):
    """Promote via the DB, then confirm the write gate rejects the viewer."""
    make_user(client, "viewer@example.com")
    login = client.post(
        "/api/auth/login", json={"email": "viewer@example.com", "password": "StrongPassword1"}
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    # The fixture's dependency override owns the session; drive it directly.
    from fastapi.testclient import TestClient
    from app.main import app

    override = app.dependency_overrides[get_db]
    generator = override()
    db = next(generator)
    try:
        user = db.scalar(select(User).where(User.email == "viewer@example.com"))
        user.role = "viewer"
        db.commit()
    finally:
        db.close()

    blocked = client.post(
        "/api/transactions",
        headers=headers,
        json={"txn_date": "2026-01-01", "kind": "expense", "amount": "100", "category": "Rent"},
    )
    assert blocked.status_code == 403
    assert "role" in blocked.json()["message"].lower()
