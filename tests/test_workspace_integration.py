from datetime import date

import pytest
from app.db import Base, build_engine, get_db
from app.main import app
from conftest import make_admin
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def client(tmp_path):
    from app.core.config import get_settings
    get_settings.cache_clear()
    engine = build_engine(f"sqlite:///{tmp_path / 'workspace-integration.db'}")
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    get_settings.cache_clear()


def register_buyer(client, email, name, buyer_type, admin_headers):
    password = "secure-pass-123"
    response = client.post("/api/v1/auth/register/buyer", json={
        "email": email, "full_name": name, "password": password,
        "organization_name": name + " Ltd", "buyer_type": buyer_type,
        "phone": "+2348000000000", "location": "Lafia, Nasarawa",
    })
    assert response.status_code == 201, response.text
    cases = client.get("/api/v1/admin/verification-cases", headers=admin_headers).json()
    case = next(row for row in cases if row["subject_type"] == "user"
                and row["subject"]["email"] == email)
    approved = client.post(
        f"/api/v1/admin/verification-cases/{case['id']}/decision",
        headers=admin_headers,
        json={"decision": "approve", "reason": "Reviewed for integration test"},
    )
    assert approved.status_code == 200, approved.text
    login = client.post("/api/v1/auth/login", json={
        "email": email, "password": password,
    })
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_storage_profile_and_booking_read_apis(client):
    make_admin()
    admin_login = client.post("/api/v1/auth/login", json={
        "email": "admin@example.com", "password": "secure-pass-123",
    })
    admin = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    aggregator = register_buyer(
        client, "aggregator@example.com", "Aggregator", "aggregator", admin,
    )
    operator = register_buyer(
        client, "warehouse@example.com", "Warehouse", "storage_operator", admin,
    )
    profile_data = client.get("/api/v1/auth/profile", headers=operator)
    assert profile_data.status_code == 200
    assert profile_data.json()["buyer_profile"]["buyer_type"] == "storage_operator"

    stock = client.post("/api/v1/aggregator/stock", headers=aggregator, json={
        "crop_name": "sesame", "quantity": 5, "unit": "tonne",
        "quality_description": "Clean dry sesame", "location": "Lafia",
        "ownership_reference": "LOT-001",
    })
    assert stock.status_code == 201, stock.text
    created_profile = client.post("/api/v1/storage/profile", headers=operator, json={
        "facility_name": "Lafia Warehouse", "location": "Lafia",
        "capacity_kg": 10000, "accepted_commodities": ["sesame"],
    })
    assert created_profile.status_code == 201, created_profile.text
    assert client.get("/api/v1/storage/profile", headers=operator).json()["facility_name"] == "Lafia Warehouse"

    booking = client.post("/api/v1/storage/bookings", headers=aggregator, json={
        "stock_lot_id": stock.json()["id"], "quantity_kg": 2000,
    })
    assert booking.status_code == 201, booking.text
    owner_view = client.get("/api/v1/storage/bookings", headers=aggregator)
    operator_view = client.get("/api/v1/storage/bookings", headers=operator)
    assert owner_view.status_code == operator_view.status_code == 200
    assert owner_view.json()[0]["id"] == booking.json()["id"]
    assert operator_view.json()[0]["status"] == "requested"
    accepted = client.post(
        f"/api/v1/storage/bookings/{booking.json()['id']}/accept",
        headers=operator,
    )
    assert accepted.status_code == 200
    assert client.get("/api/v1/storage/bookings", headers=aggregator).json()[0]["status"] == "accepted"


def test_admin_can_review_evidence_and_market_observations(client):
    make_admin()
    admin_login = client.post("/api/v1/auth/login", json={
        "email": "admin@example.com", "password": "secure-pass-123",
    })
    admin = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    farmer = client.post("/api/v1/auth/register", json={
        "email": "farmer@example.com", "full_name": "Farmer One",
        "password": "secure-pass-123",
    })
    assert farmer.status_code == 201
    farmer_login = client.post("/api/v1/auth/login", json={
        "email": "farmer@example.com", "password": "secure-pass-123",
    })
    farmer_headers = {"Authorization": f"Bearer {farmer_login.json()['access_token']}"}
    farm = client.post("/api/v1/farm-records/farms", headers=farmer_headers, json={
        "farm_name": "Family Farm", "location": "Lafia",
        "acreage": 3, "acreage_unit": "hectare", "land_access": "family",
    })
    season = client.post("/api/v1/farm-records/seasons", headers=farmer_headers, json={
        "farm_profile_id": farm.json()["id"], "crop_name": "maize",
        "season_name": "2026", "planted_area": 2, "area_unit": "hectare",
    })
    activity = client.post(
        f"/api/v1/farm-records/seasons/{season.json()['id']}/activities",
        headers=farmer_headers,
        json={"season_id": season.json()["id"], "activity_type": "planting",
              "description": "Planted maize", "activity_date": date.today().isoformat()},
    )
    evidence = client.post(
        f"/api/v1/farm-records/activities/{activity.json()['id']}/evidence",
        headers=farmer_headers,
        json={"evidence_type": "photo", "evidence_uri": "https://files.example/field.jpg"},
    )
    assert evidence.status_code == 201
    grant = client.post("/api/v1/farm-records/sharing", headers=farmer_headers, json={
        "recipient_name": "Demo Bank", "recipient_type": "bank",
        "purpose": "Farm activity history review", "expires_in_days": 7,
    })
    assert grant.status_code == 201, grant.text
    token = grant.json()["access_token"]
    shared = client.get(f"/api/v1/farm-records/shared/{token}")
    assert shared.status_code == 200
    assert shared.json()["recipient"] == "Demo Bank"
    revoked = client.delete(
        f"/api/v1/farm-records/sharing/{grant.json()['share_id']}",
        headers=farmer_headers,
    )
    assert revoked.status_code == 204
    assert client.get(f"/api/v1/farm-records/shared/{token}").status_code == 404
    assert client.get("/api/v1/farm-records/admin/evidence", headers=farmer_headers).status_code == 403
    evidence_queue = client.get("/api/v1/farm-records/admin/evidence", headers=admin)
    assert evidence_queue.status_code == 200
    assert evidence_queue.json()[0]["id"] == evidence.json()["id"]

    buyer = register_buyer(client, "buyer@example.com", "Buyer", "exporter", admin)
    observation = client.post("/api/v1/market-intelligence/observations", headers=buyer, json={
        "commodity": "sesame", "market_name": "Lafia Market", "state": "Nasarawa",
        "observed_on": date.today().isoformat(), "unit": "tonne", "currency": "NGN",
        "min_price": 1400000, "modal_price": 1500000, "max_price": 1600000,
        "quality_grade": "machine cleaned", "source_name": "Test field survey",
    })
    assert observation.status_code == 201, observation.text
    denied = client.get("/api/v1/market-intelligence/admin/observations", headers=buyer)
    assert denied.status_code == 403
    queue = client.get("/api/v1/market-intelligence/admin/observations", headers=admin)
    assert queue.status_code == 200
    assert queue.json()[0]["id"] == observation.json()["id"]
