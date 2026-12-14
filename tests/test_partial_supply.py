# ruff: noqa: F811  (pytest fixtures are passed in by name)
from datetime import date, timedelta

from app.main import app
from app.workflow_execution import run_pending_once
from conftest import make_admin
from test_procurement import account, approve_listing, client  # noqa: F401

PASSWORD = "secure-pass-123"


def setup_people(client):
    farmer = account(client, "farmer@example.com", "Farmer Demo")
    buyer = account(client, "buyer@example.com", "Buyer Demo", buyer=True)
    make_admin(PASSWORD)
    login = client.post("/api/v1/auth/login", json={
        "email": "admin@example.com", "password": PASSWORD,
    })
    return farmer, buyer, {"Authorization": f"Bearer {login.json()['access_token']}"}


def need(client, buyer, minimum, maximum=None):
    response = client.post("/api/v1/buyer-requirements", headers=buyer, json={
        "crop_name": "maize", "min_quantity": minimum, "max_quantity": maximum,
        "unit": "tonne", "location": "Kano",
    })
    assert response.status_code == 201, response.text


def offer(client, farmer, admin, quantity, key, unit="tonne", approve=True):
    response = client.post(
        "/api/v1/workflows/produce-offers", headers={**farmer, "Idempotency-Key": key},
        json={
            "crop_name": "maize", "quantity": quantity, "unit": unit,
            "location": "Dawanau, Kano", "quality_description": "Dry white maize, bagged",
            "available_on": str(date.today() + timedelta(days=30)),
        },
    )
    assert response.status_code == 202, response.text
    run_pending_once(app.state.workflow_session_factory)
    run = client.get(f"/api/v1/workflows/{response.json()['workflow_run_id']}", headers=farmer)
    listing_id = run.json()["listing_id"]
    if approve:
        approve_listing(client, admin, listing_id)


def supply(client, buyer):
    return client.get("/api/v1/marketplace/supply", headers=buyer).json()


def matches(client, buyer):
    return client.get("/api/v1/marketplace/matches", headers=buyer).json()


def test_small_lots_are_added_up_as_partial_supply(client):
    farmer, buyer, admin = setup_people(client)
    need(client, buyer, 100)
    offer(client, farmer, admin, 30, "partial-offer-0001")
    offer(client, farmer, admin, 500, "partial-offer-0002", unit="kg")

    [summary] = supply(client, buyer)
    assert (summary["found"], summary["needed"], summary["listing_count"]) == (30.5, 100, 2)
    assert summary["minimum_met"] is False
    assert any("Partial supply: 30 of the 100 tonne" in r for m in matches(client, buyer)
               for r in m["reasons"])


def test_new_request_finds_listings_submitted_before_it(client):
    farmer, buyer, admin = setup_people(client)
    offer(client, farmer, admin, 30, "earlier-offer-0001")
    need(client, buyer, 10, 50)

    assert [m["quantity"] for m in matches(client, buyer)] == [30]
    assert supply(client, buyer)[0]["minimum_met"] is True


def test_unapproved_and_oversized_listings_are_not_counted(client):
    farmer, buyer, admin = setup_people(client)
    offer(client, farmer, admin, 60, "oversized-offer-01")
    offer(client, farmer, admin, 20, "pending-offer-0001", approve=False)
    need(client, buyer, 10, 50)

    assert matches(client, buyer) == []
    assert supply(client, buyer)[0]["found"] == 0
