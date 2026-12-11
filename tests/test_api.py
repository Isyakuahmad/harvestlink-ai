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
