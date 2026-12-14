# ruff: noqa: F811  (pytest fixtures are passed in by name)
import threading
import time
from datetime import timedelta

from app import workflow_execution as wx
from app.main import app
from app.models import User, WorkflowRun
from app.supply_chain_models import AggregatorStockLot, StorageBooking, StorageOperatorProfile
from sqlalchemy import event
from sqlalchemy.orm import Session
from test_procurement import account, client  # noqa: F401

PASSWORD = "secure-pass-123"


def session():
    return app.state.workflow_session_factory()


def submit_offer(client, farmer, key):
    response = client.post(
        "/api/v1/workflows/produce-offers", headers={**farmer, "Idempotency-Key": key},
        json={"crop_name": "maize", "quantity": 5, "unit": "tonne", "location": "Kano",
              "quality_description": "Dry white maize", "available_on": "2030-01-01"},
    )
    assert response.status_code == 202, response.text
    return response.json()["workflow_run_id"]


def test_simultaneous_storage_requests_cannot_overbook(client):
    aggregator = account(client, "agg@example.com", "Aggregator", buyer=True)
    account(client, "store@example.com", "Storer", buyer=True)
    with session() as db:
        owner = db.query(User).filter(User.email == "agg@example.com").one()
        storer = db.query(User).filter(User.email == "store@example.com").one()
        lot = AggregatorStockLot(
            aggregator_user_id=owner.id, crop_name="sesame", quantity=10, unit="tonne",
            quality_description="Clean sesame", location="Kano",
            ownership_reference="LOT-1", status="available",
        )
        db.add_all([lot, StorageOperatorProfile(
            user_id=storer.id, facility_name="Store", location="Kano",
            capacity_kg=8000, accepted_commodities=["sesame"],
        )])
        db.commit()
        lot_id = lot.id

    def slow_save(db, context, instances):
        # Hold the first request open long enough for the second to arrive.
        if any(isinstance(item, StorageBooking) for item in db.new):
            time.sleep(0.5)

    codes = []

    def book():
        response = client.post("/api/v1/storage/bookings", headers=aggregator,
                               json={"stock_lot_id": lot_id, "quantity_kg": 6000})
        codes.append(response.status_code)

    event.listen(Session, "before_flush", slow_save)
    try:
        threads = [threading.Thread(target=book) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        event.remove(Session, "before_flush", slow_save)

    assert sorted(codes) == [201, 422]
    with session() as db:
        assert sum(item.quantity_kg for item in db.query(StorageBooking)) == 6000


def test_crashed_final_attempt_is_not_run_again(client):
    farmer = account(client, "farmer@example.com", "Farmer")
    run_id = submit_offer(client, farmer, "crash-key-0001")
    with session() as db:
        run = db.get(WorkflowRun, run_id)
        run.status = "running"
        run.attempt_count = run.max_attempts
        run.locked_at = wx._now() - timedelta(hours=1)
        db.commit()
        assert wx.claim_next_workflow(db) is None
        db.refresh(run)
        assert (run.status, run.attempt_count) == ("failed", run.max_attempts)


def test_farmer_never_sees_internal_error_details(client, monkeypatch):
    farmer = account(client, "farmer@example.com", "Farmer")
    run_id = submit_offer(client, farmer, "error-key-0001")

    def fail(*args, **kwargs):
        raise RuntimeError("database password is SECRET-VALUE")

    monkeypatch.setattr(wx, "assess_listing", fail)
    wx.run_pending_once(app.state.workflow_session_factory)

    response = client.get(f"/api/v1/workflows/{run_id}", headers=farmer)
    assert "SECRET-VALUE" not in response.text
    assert response.json()["last_error"] == "We had a temporary problem and will try again."


def test_blank_registration_values_are_rejected(client):
    farmer = {"email": "blank@example.com", "full_name": "    ", "password": PASSWORD}
    assert client.post("/api/v1/auth/register", json=farmer).status_code == 422
    provider = {
        "email": "move@example.com", "full_name": "Logi", "password": PASSWORD,
        "organization_name": "Movers", "phone": "+2348000000000",
        "service_areas": ["Kano", " "], "transport_modes": [" "],
    }
    url = "/api/v1/auth/register/logistics-provider"
    assert client.post(url, json=provider).status_code == 422
    provider["transport_modes"] = ["Truck"]
    assert client.post(url, json=provider).status_code == 201


def test_password_spaces_are_kept(client):
    password = "  spaced password  "
    body = {"email": "space@example.com", "full_name": " Ada ", "password": password}
    created = client.post("/api/v1/auth/register", json=body)
    assert created.json()["full_name"] == "Ada"
    login = client.post("/api/v1/auth/login", json={"email": body["email"], "password": password})
    assert login.status_code == 200, login.text