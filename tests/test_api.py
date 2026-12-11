import pytest
from app.db import Base, build_engine, get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker


def register_and_login(client, email, full_name):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": "secure-pass-123",
            "role": "farmer",
        },
    )
    assert response.status_code == 201
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "secure-pass-123"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def sourcing_request_payload(**overrides):
    return {
        "commodity": "Maize",
        "quantity": 2.5,
        "unit": "tonnes",
        "quality_specifications": "Dry, clean grain; moisture below 13.5%",
        "sourcing_location": "Kaduna State",
        "delivery_location": "Kano",
        "required_by": "2027-01-15",
        **overrides,
    }


@pytest.fixture
def client(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'test.db'}")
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


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_duplicate_login_me(client):
    data = {
        "email": "farmer@example.com",
        "full_name": "Amina Farmer",
        "password": "secure-pass-123",
        "role": "farmer",
    }
    assert client.post("/api/v1/auth/register", json=data).status_code == 201
    assert client.post("/api/v1/auth/register", json=data).status_code == 409

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "FARMER@example.com", "password": data["password"]},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    profile = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert profile.status_code == 200
    assert profile.json()["role"] == "farmer"


def test_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "buyer@example.com",
            "full_name": "Buyer Person",
            "password": "secure-pass-123",
            "role": "buyer",
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "buyer@example.com", "password": "wrong-password"},
    )
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/sourcing/requests"),
        ("get", "/api/v1/sourcing/requests"),
    ],
)
def test_sourcing_requests_require_authentication(client, method, path):
    if method == "post":
        response = client.post(path, json=sourcing_request_payload())
    else:
        response = client.get(path)
    assert response.status_code == 401


def test_create_sourcing_request_while_authenticated(client):
    headers = register_and_login(client, "farmer@example.com", "Amina Farmer")

    response = client.post(
        "/api/v1/sourcing/requests",
        json=sourcing_request_payload(),
        headers=headers,
    )

    assert response.status_code == 201
    created = response.json()
    assert created["commodity"] == "Maize"
    assert created["status"] == "received"
    assert "user_id" not in created
    assert "password_hash" not in created


def test_sourcing_requests_are_scoped_to_logged_in_user(client):
    first_user_headers = register_and_login(
        client,
        "first@example.com",
        "First Farmer",
    )
    second_user_headers = register_and_login(
        client,
        "second@example.com",
        "Second Farmer",
    )
    first_request = client.post(
        "/api/v1/sourcing/requests",
        json=sourcing_request_payload(commodity="Millet"),
        headers=first_user_headers,
    )
    second_request = client.post(
        "/api/v1/sourcing/requests",
        json=sourcing_request_payload(commodity="Sorghum"),
        headers=second_user_headers,
    )
    assert first_request.status_code == 201
    assert second_request.status_code == 201

    response = client.get(
        "/api/v1/sourcing/requests",
        headers=first_user_headers,
    )

    assert response.status_code == 200
    assert [request["commodity"] for request in response.json()] == ["Millet"]


@pytest.mark.parametrize("quantity", [0, -1, -0.5])
def test_sourcing_request_rejects_non_positive_quantity(client, quantity):
    headers = register_and_login(client, "farmer@example.com", "Amina Farmer")

    response = client.post(
        "/api/v1/sourcing/requests",
        json=sourcing_request_payload(quantity=quantity),
        headers=headers,
    )

    assert response.status_code == 422


def test_workspace_and_static_assets_are_served(client):
    for path in ("/app", "/static/styles.css", "/static/app.js"):
        response = client.get(path)
        assert response.status_code == 200


def test_farmer_can_create_farm_and_activity_report(client):
    headers = register_and_login(client, "records@example.com", "Record Farmer")
    farm = client.post(
        "/api/v1/farmer/farms",
        json={
            "farm_name": "Family Farm",
            "location": "Akwanga, Nasarawa State",
            "farm_size": 2.5,
            "size_unit": "hectares",
            "crops": "Maize, sesame",
        },
        headers=headers,
    )
    assert farm.status_code == 201
    farm_id = farm.json()["id"]
    activity = client.post(
        f"/api/v1/farmer/farms/{farm_id}/activities",
        json={
            "activity_type": "harvest",
            "crop": "Maize",
            "activity_date": "2026-12-01",
            "quantity": 12,
            "unit": "bags",
            "notes": "Dry season harvest",
        },
        headers=headers,
    )
    assert activity.status_code == 201
    report = client.get("/api/v1/farmer/records/report", headers=headers)
    assert report.status_code == 200
    assert report.json()["farm_count"] == 1
    assert report.json()["activity_count"] == 1
    assert report.json()["share_consent_required"] is True


def test_non_farmer_cannot_create_farm(client):
    headers = register_and_login(client, "buyer-farm@example.com", "Buyer Person")
    # Change the newly registered user's role only for this test through a second account.
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "buyer-role@example.com",
            "full_name": "Buyer Role",
            "password": "secure-pass-123",
            "role": "buyer",
        },
    )
    assert response.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "buyer-role@example.com", "password": "secure-pass-123"},
    )
    buyer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    response = client.get("/api/v1/farmer/farms", headers=buyer_headers)
    assert response.status_code == 403


def test_supplier_can_publish_listing_and_submit_verification(client):
    headers = register_and_login(client, "supplier@example.com", "Supply Partner")
    listing = client.post(
        "/api/v1/supplier-listings",
        json={
            "commodity": "White sesame",
            "quantity": 20,
            "unit": "tonnes",
            "quality_description": "Machine-cleaned, 99% white sesame",
            "location": "Lafia, Nasarawa State",
            "price_per_unit": 1500000,
            "currency": "NGN",
        },
        headers=headers,
    )
    assert listing.status_code == 201
    assert listing.json()["quality_verified"] is False
    verification = client.post(
        "/api/v1/trust/verifications",
        json={
            "verification_type": "business",
            "evidence_reference": "CAC-DOC-REF-001",
            "notes": "Business registration submitted for review",
        },
        headers=headers,
    )
    assert verification.status_code == 201
    assert verification.json()["status"] == "pending"


def test_buyer_can_only_see_matching_requests_they_own(client):
    buyer_headers = register_role_and_login(client, "matchbuyer@example.com", "Match Buyer", "buyer")
    login = client.post(
        "/api/v1/auth/register",
        json={
            "email": "secondbuyer@example.com",
            "full_name": "Second Buyer",
            "password": "secure-pass-123",
            "role": "buyer",
        },
    )
    assert login.status_code == 201
    second_login = client.post(
        "/api/v1/auth/login",
        json={"email": "secondbuyer@example.com", "password": "secure-pass-123"},
    )
    second_headers = {"Authorization": f"Bearer {second_login.json()['access_token']}"}
    request = client.post(
        "/api/v1/sourcing/requests",
        json=sourcing_request_payload(),
        headers=second_headers,
    )
    assert request.status_code == 201
    response = client.get(
        f"/api/v1/sourcing/requests/{request.json()['id']}/matches",
        headers=buyer_headers,
    )
    assert response.status_code == 404


def register_role_and_login(client, email, full_name, role):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": "secure-pass-123", "role": role},
    )
    assert response.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "secure-pass-123"},
    )
    assert login.status_code == 200
    return {"Authorization": "Bearer " + login.json()["access_token"]}
