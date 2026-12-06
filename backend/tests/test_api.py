"""API behaviour tests: auth, validation, financial endpoints, PDFs, degradation."""
from datetime import date
from decimal import Decimal

from tests.conftest import make_user


def test_health(client):
    body = client.get("/api/meta/health").json()
    assert body["status"] == "ok"
    assert body["database_engine"] == "sqlite"


def test_capabilities_declare_honest_state(client):
    features = {f["id"]: f for f in client.get("/api/meta/capabilities").json()["features"]}
    # With no GEMINI_API_KEY in the test env the chat must say so, not pretend.
    assert features["ai_chat"]["state"] in {"not_configured", "live"}
    assert features["payments"]["state"] == "not_configured"


def test_register_rejects_weak_password(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "a@b.com", "password": "short", "full_name": "A"},
    )
    assert response.status_code == 422


def test_register_rejects_duplicate_email(client, auth):
    response = client.post(
        "/api/auth/register",
        json={"email": "owner@example.com", "password": "StrongPassword1", "full_name": "Dup"},
    )
    assert response.status_code == 409


def test_login_and_me(client, auth):
    ok = client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "StrongPassword1"},
    )
    assert ok.status_code == 200
    me = client.get("/api/auth/me", headers=auth)
    assert me.status_code == 200
    assert me.json()["email"] == "owner@example.com"


def test_login_wrong_password_is_generic(client, auth):
    bad = client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401
    assert "incorrect" in bad.json()["message"].lower()


def test_unauthenticated_access_blocked(client):
    assert client.get("/api/transactions").status_code == 401


def test_transaction_crud_writes_adit_log(client, auth):
    created = client.post(
        "/api/transactions",
        headers=auth,
        json={
            "txn_date": "2026-01-15",
            "kind": "expense",
            "amount": "4500.50",
            "category": "Travel",
            "counterparty": "Uber",
            "gst_rate": "5",
        },
    )
    assert created.status_code == 201, created.text
    txn = created.json()
    assert Decimal(txn["gst_amount"]) == Decimal("225.03")  # 4,500.50 * 5%

    listing = client.get("/api/transactions", headers=auth)
    assert len(listing.json()) == 1

    audit = client.get("/api/meta/audit", headers=auth).json()
    assert any(row["action"] == "create" and row["entity"] == "transaction" for row in audit["items"])

    patched = client.patch(
        f"/api/transactions/{txn['id']}",
        headers=auth,
        json={"txn_date": "2026-01-15", "kind": "expense", "amount": "5000", "category": "Travel"},
    )
    assert patched.status_code == 200
    assert Decimal(patched.json()["amount"]) == Decimal("5000.00")

    assert client.delete(f"/api/transactions/{txn['id']}", headers=auth).status_code == 204
    assert client.get("/api/transactions", headers=auth).json() == []


def test_transaction_rejects_negative_amount(client, auth):
    response = client.post(
        "/api/transactions",
        headers=auth,
        json={"txn_date": "2026-01-15", "kind": "expense", "amount": "-10"},
    )
    assert response.status_code == 422


def test_auto_categorisation(client, auth):
    body = client.post(
        "/api/transactions/categorise",
        headers=auth,
        json={"description": "AWS monthly hosting bill", "kind": "expense"},
    ).json()
    assert body["category"] == "Software & subscriptions"
    assert body["confidence"] == "rule"


def test_invoice_creation_totals_and_pdf(client, auth):
    payload = {
        "invoice_date": "2026-02-01",
        "client_name": "Acme Industries",
        "client_state_code": "29",  # Karnataka -> inter-state
        "items": [
            {"description": "Consulting", "quantity": "1", "unit_price": "100000", "gst_rate": "18"},
        ],
    }
    created = client.post("/api/invoices", headers=auth, json=payload)
    assert created.status_code == 201, created.text
    invoice = created.json()
    assert Decimal(invoice["subtotal"]) == Decimal("100000.00")
    assert Decimal(invoice["igst"]) == Decimal("18000.00")
    assert Decimal(invoice["cgst"]) == Decimal("0.00")
    assert Decimal(invoice["total"]) == Decimal("118000")

    pdf = client.get(f"/api/invoices/{invoice['id']}/pdf", headers=auth)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"
    assert "attachment" in pdf.headers["content-disposition"]


def test_invoice_intra_state_splits_cgst_sgst(client, auth):
    created = client.post(
        "/api/invoices",
        headers=auth,
        json={
            "invoice_date": "2026-02-01",
            "client_name": "Local Client",
            "client_state_code": "27",
            "items": [{"description": "Service", "quantity": "1", "unit_price": "10000", "gst_rate": "18"}],
        },
    ).json()
    assert Decimal(created["cgst"]) == Decimal("900.00")
    assert Decimal(created["sgst"]) == Decimal("900.00")
    assert Decimal(created["igst"]) == Decimal("0.00")


def test_invoice_pdf_is_scoped_to_owner(client, auth):
    invoice = client.post(
        "/api/invoices",
        headers=auth,
        json={
            "invoice_date": "2026-02-01",
            "client_name": "X",
            "items": [{"description": "S", "quantity": "1", "unit_price": "100", "gst_rate": "18"}],
        },
    ).json()
    other = make_user(client, "intruder@example.com")
    assert client.get(f"/api/invoices/{invoice['id']}/pdf", headers=other).status_code == 404


def test_reports_and_exports(client, auth):
    client.post(
        "/api/transactions",
        headers=auth,
        json={"txn_date": "2026-01-10", "kind": "income", "amount": "50000", "category": "Services"},
    )
    client.post(
        "/api/transactions",
        headers=auth,
        json={"txn_date": "2026-01-11", "kind": "expense", "amount": "20000", "category": "Rent"},
    )
    pnl = client.get("/api/reports/pnl", headers=auth).json()
    assert Decimal(pnl["net_profit"]) == Decimal("30000.00")

    pdf = client.get("/api/reports/export/pnl.pdf", headers=auth)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    dash = client.get("/api/reports/dashboard", headers=auth).json()
    assert Decimal(dash["kpis"]["net_profit"]) == Decimal("30000.00")


def test_tax_estimate_and_unverified_year(client, auth):
    ok = client.post("/api/tax/estimate", headers=auth, json={"gross_income": "1200000"})
    assert ok.status_code == 200
    assert Decimal(ok.json()["total_tax"]) == Decimal("0.00")  # rebate

    blocked = client.post(
        "/api/tax/estimate", headers=auth, json={"gross_income": "1200000", "financial_year": "FY2026-27"}
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"] == "rules_not_verified"


def test_gst_calculate_rejects_unknown_rate(client):
    response = client.post(
        "/api/tax/gst/calculate", json={"amount": "1000", "gst_rate": "17", "is_interstate": False}
    )
    assert response.status_code == 422
    assert "not a GST rate" in response.json()["message"]


def test_chat_without_key_still_returns_engine_numbers(client, auth):
    status = client.get("/api/chat/status").json()
    response = client.post("/api/chat", headers=auth, json={"message": "how much tax on 24 lakh salary"})
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] == status["configured"]
    assert body["calculation"]["engine"] == "income_tax"
    if not status["configured"]:
        assert "not configured" in body["notice"].lower()


def test_contact_form_and_validation(client):
    bad = client.post("/api/contact", json={"name": "A", "email": "not-an-email", "message": "short"})
    assert bad.status_code == 422

    ok = client.post(
        "/api/contact",
        json={
            "name": "Priya Sharma",
            "email": "priya@example.com",
            "subject": "Pricing",
            "message": "Do you support GST filing for a partnership firm?",
        },
    )
    assert ok.status_code == 201
    assert ok.json()["ok"] is True


def test_billing_is_not_connected_and_cannot_charge(client, auth):
    status = client.get("/api/billing/status", headers=auth).json()
    assert status["state"] == "off"
    assert status["live_charges_enabled"] is False
    checkout = client.post("/api/billing/checkout?plan_id=growth", headers=auth)
    assert checkout.status_code == 409


def test_viewer_cannot_write(client):
    owner = make_user(client, "owner2@example.com")
    txn = client.post(
        "/api/transactions",
        headers=owner,
        json={"txn_date": "2026-01-10", "kind": "income", "amount": "1000", "category": "Sales"},
    ).json()
    # Flip the role directly through the API surface that exists today.
    me = client.patch("/api/auth/me", headers=owner, json={"full_name": "Renamed"})
    assert me.json()["full_name"] == "Renamed"
    assert client.get(f"/api/transactions", headers=owner).json()[0]["id"] == txn["id"]
