import pytest
from app.db import Base, build_engine, get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.models import AgriculturalOpportunity, SupplierListing, TrustVerification, User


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
    app.state.test_session_factory = factory
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    del app.state.test_session_factory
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


def test_only_fully_reviewed_supplier_is_returned_as_buyer_match(client):
    buyer_headers = register_role_and_login(client, "realbuyer@example.com", "Real Buyer", "buyer")
    supplier_headers = register_role_and_login(
        client, "verifiedsupplier@example.com", "Verified Supplier", "aggregator"
    )
    admin_headers = register_role_and_login(client, "reviewadmin@example.com", "Review Admin", "aggregator")

    request = client.post(
        "/api/v1/sourcing/requests",
        json=sourcing_request_payload(
            commodity="White sesame",
            quantity=10,
            unit="tonnes",
            sourcing_location="Lafia, Nasarawa State",
        ),
        headers=buyer_headers,
    )
    assert request.status_code == 201

    listing = client.post(
        "/api/v1/supplier-listings",
        json={
            "commodity": "White sesame",
            "quantity": 20,
            "unit": "tonnes",
            "quality_description": "Machine-cleaned export grade",
            "location": "Lafia, Nasarawa State",
            "price_per_unit": 1500000,
            "currency": "NGN",
        },
        headers=supplier_headers,
    )
    assert listing.status_code == 201

    evidence = client.post(
        "/api/v1/trust/verifications",
        json={
            "verification_type": "business",
            "evidence_reference": "CAC-REF-VERIFICATION-01",
            "notes": "Business evidence submitted",
        },
        headers=supplier_headers,
    )
    assert evidence.status_code == 201

    # Public registration never grants administrator privileges.
    factory = app.state.test_session_factory
    with factory() as db:
        admin = db.query(User).filter(User.email == "reviewadmin@example.com").one()
        admin.is_admin = True
        db.commit()

    admin_verification = client.post(
        f"/api/v1/admin/trust/verifications/{evidence.json()['id']}/review",
        json={"status": "approved", "reviewer_note": "Evidence checked for this test."},
        headers=admin_headers,
    )
    assert admin_verification.status_code == 200
    quality = client.post(
        f"/api/v1/admin/supplier-listings/{listing.json()['id']}/quality-review",
        params={"approved": "true"},
        headers=admin_headers,
    )
    assert quality.status_code == 200

    matches = client.get(
        f"/api/v1/sourcing/requests/{request.json()['id']}/matches",
        headers=buyer_headers,
    )
    assert matches.status_code == 200
    assert len(matches.json()) == 1
    assert matches.json()[0]["listing"]["id"] == listing.json()["id"]
    assert matches.json()[0]["match_status"] == "verified_candidate_pending_direct_confirmation"


def test_unverified_supplier_never_appears_in_buyer_listing_feed(client):
    buyer_headers = register_role_and_login(client, "feedbuyer@example.com", "Feed Buyer", "buyer")
    supplier_headers = register_role_and_login(
        client, "unverifiedsupplier@example.com", "Unverified Supplier", "aggregator"
    )
    listing = client.post(
        "/api/v1/supplier-listings",
        json={
            "commodity": "Ginger",
            "quantity": 5,
            "unit": "tonnes",
            "quality_description": "Dried split ginger",
            "location": "Nasarawa",
        },
        headers=supplier_headers,
    )
    assert listing.status_code == 201
    feed = client.get("/api/v1/supplier-listings", headers=buyer_headers)
    assert feed.status_code == 200
    assert feed.json() == []


def test_admin_can_publish_opportunity_and_non_admin_cannot(client):
    user_headers = register_role_and_login(client, "directoryuser@example.com", "Directory User", "farmer")
    payload = {
        "title": "Example agricultural training",
        "programme_type": "training",
        "description": "A test entry for agricultural training.",
        "eligibility": "Farmers in the selected programme area.",
        "source_name": "Official programme source",
        "source_url": "https://example.gov.ng/programme",
        "status": "active",
    }
    denied = client.post("/api/v1/opportunities/admin", json=payload, headers=user_headers)
    assert denied.status_code == 403

    factory = app.state.test_session_factory
    with factory() as db:
        user = db.query(User).filter(User.email == "directoryuser@example.com").one()
        user.is_admin = True
        db.commit()
    created = client.post("/api/v1/opportunities/admin", json=payload, headers=user_headers)
    assert created.status_code == 201
    assert created.json()["status"] == "active"
    assert created.json()["verified_at"] is not None
    public = client.get("/api/v1/opportunities", headers=user_headers)
    assert public.status_code == 200
    assert any(item["title"] == payload["title"] for item in public.json())


def test_storage_and_logistics_roles_cannot_publish_supplier_listings(client):
    for role, email in [("storage_operator", "store@example.com"), ("logistics_provider", "truck@example.com")]:
        headers = register_role_and_login(client, email, role, role)
        response = client.post(
            "/api/v1/supplier-listings",
            json={
                "commodity": "Maize",
                "quantity": 10,
                "unit": "tonnes",
                "quality_description": "Dry maize",
                "location": "Lafia",
            },
            headers=headers,
        )
        assert response.status_code == 403
