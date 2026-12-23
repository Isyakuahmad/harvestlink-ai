from datetime import date, timedelta

import httpx
from app import llm
from app.core.config import get_settings
from app.workflow_execution import run_pending_once
from test_procurement import account, approve_listing, client  # noqa: F401

MATCHES = "/api/v1/marketplace/matches"
SIGN = {"password": "secure-pass-123"}


def setup_match(client, price=None):  # noqa: F811
    farmer = account(client, "farmer@example.com", "Farmer Demo")
    buyer = account(client, "buyer@example.com", "Buyer Demo", buyer=True)
    admin = client.post("/api/v1/auth/login", json={"email": "admin@example.com", **SIGN})
    admin = {"Authorization": f"Bearer {admin.json()['access_token']}"}
    client.post("/api/v1/buyer-requirements", headers=buyer, json={
        "crop_name": "maize", "min_quantity": 100, "unit": "tonne", "location": "Abuja",
    })
    body = {
        "crop_name": "maize", "quantity": 55, "unit": "tonne",
        "quality_description": "Clean dry maize", "location": "Lafia, Nasarawa",
        "available_on": (date.today() + timedelta(days=10)).isoformat(),
    }
    if price:
        body["asking_price"] = price
    offer = client.post("/api/v1/workflows/produce-offers", json=body,
                        headers={**farmer, "Idempotency-Key": "evidence-offer-key"})
    run_id = offer.json()["workflow_run_id"]
    run_pending_once(client.app.state.workflow_session_factory)
    listing_id = client.get(f"/api/v1/workflows/{run_id}", headers=farmer).json()["listing_id"]
    approve_listing(client, admin, listing_id)
    return farmer, buyer


def test_match_lists_what_is_missing_with_a_question_for_each(client):  # noqa: F811
    _, buyer = setup_match(client)
    evidence = client.get(MATCHES, headers=buyer).json()[0]["evidence"]
    missing = {gap["item"] for gap in evidence["missing"]}
    assert "No asking price" in missing
    assert "No farm record for this crop" in missing
    assert "Covers only part of the request" in missing
    assert "Location not confirmed" in missing
    assert all(gap["ask"] for gap in evidence["missing"])
    assert "Farmer identity checked by an administrator" in evidence["known"]


def test_price_and_farm_records_remove_gaps(client):  # noqa: F811
    farmer, buyer = setup_match(client, price=300000)
    farm = client.post("/api/v1/farm-records/farms", headers=farmer, json={
        "farm_name": "Home", "location": "Lafia", "acreage": 20, "land_access": "owned",
    }).json()
    client.post("/api/v1/farm-records/seasons", headers=farmer, json={
        "farm_profile_id": farm["id"], "crop_name": "corn",
        "season_name": "2026", "planted_area": 10,
    })
    evidence = client.get(MATCHES, headers=buyer).json()[0]["evidence"]
    missing = {gap["item"] for gap in evidence["missing"]}
    assert "No asking price" not in missing
    assert "No farm record for this crop" not in missing
    assert "Farm record for this crop" in evidence["known"]


def fake_model(monkeypatch, reply):
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"])
        request = httpx.Request("POST", url)
        if isinstance(reply, int):
            return httpx.Response(reply, request=request)
        body = {"choices": [{"message": {"content": reply}}]}
        return httpx.Response(200, json=body, request=request)

    monkeypatch.setenv("AI_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(llm.httpx, "post", post)
    return sent


def test_explanation_is_written_in_hausa_from_facts_only(client, monkeypatch):  # noqa: F811
    sent = fake_model(monkeypatch, "Wannan masara ta kai tan 55 daga cikin 100 da ake bukata.")
    _, buyer = setup_match(client)
    match_id = client.get(MATCHES, headers=buyer).json()[0]["match_id"]
    response = client.post(f"{MATCHES}/{match_id}/explain?language=ha", headers=buyer)
    assert response.status_code == 200, response.text
    assert response.json()["written_by_ai"] is True
    assert "Hausa" in sent[0]["messages"][0]["content"]
    facts = sent[0]["messages"][1]["content"]
    assert "Farmer Demo" not in facts and "Lafia" not in facts


def test_explanation_with_an_invented_number_is_dropped(client, monkeypatch):  # noqa: F811
    fake_model(monkeypatch, "This lot is 90 tonnes and guaranteed.")
    _, buyer = setup_match(client)
    match_id = client.get(MATCHES, headers=buyer).json()[0]["match_id"]
    body = client.post(f"{MATCHES}/{match_id}/explain", headers=buyer).json()
    assert body == {"explanation": None, "language": "en", "written_by_ai": False}


def test_explanation_asks_to_try_again_when_models_are_busy(client, monkeypatch):  # noqa: F811
    fake_model(monkeypatch, 503)
    _, buyer = setup_match(client)
    match_id = client.get(MATCHES, headers=buyer).json()[0]["match_id"]
    response = client.post(f"{MATCHES}/{match_id}/explain", headers=buyer)
    assert response.status_code == 503 and "try again" in response.json()["detail"]
    # The rule-based gaps do not need the model.
    assert client.get(MATCHES, headers=buyer).json()[0]["evidence"]["missing"]


def test_only_the_buyer_can_explain_and_language_is_checked(client, monkeypatch):  # noqa: F811
    fake_model(monkeypatch, "ok")
    farmer, buyer = setup_match(client)
    match_id = client.get(MATCHES, headers=buyer).json()[0]["match_id"]
    assert client.post(f"{MATCHES}/{match_id}/explain", headers=farmer).status_code == 403
    assert client.post(f"{MATCHES}/{match_id}/explain?language=fr", headers=buyer).status_code == 422
    assert client.post(f"{MATCHES}/99999/explain", headers=buyer).status_code == 404
