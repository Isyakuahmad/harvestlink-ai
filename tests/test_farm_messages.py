import json

import httpx
from app import llm
from app.core.config import get_settings
from test_procurement import account, client  # noqa: F401

PREVIEW = "/api/v1/farm-records/messages/preview"
HAUSA = "Na shuka masara a hekta uku yau"
PLANTING = {"activity_type": "planting", "crop": "maize", "quantity": 3, "unit": "hectare"}


def fake_models(monkeypatch, *replies):
    """Each call takes the next reply: a dict to answer, or an int HTTP error."""
    calls, queue = [], list(replies)

    def post(url, **kwargs):
        calls.append((kwargs["json"]["model"], kwargs["timeout"]))
        reply = queue.pop(0)
        request = httpx.Request("POST", url)
        if isinstance(reply, int):
            return httpx.Response(reply, request=request)
        message = {"message": {"content": json.dumps(reply)}}
        return httpx.Response(200, json={"choices": [message]}, request=request)

    monkeypatch.setenv("AI_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(llm.httpx, "post", post)
    return calls


def farmer(client):  # noqa: F811
    return account(client, "farmer@example.com", "Test Farmer")


def saved(client, headers):  # noqa: F811
    report = client.get("/api/v1/farm-records/report", headers=headers).json()
    return [a for season in report["seasons"] for a in season["activities"]]


def test_preview_reads_hausa_and_saves_nothing(client, monkeypatch):  # noqa: F811
    calls = fake_models(monkeypatch, PLANTING)
    # Sign in after the settings reload, which changes the test signing key.
    headers = farmer(client)
    body = client.post(PREVIEW, headers=headers, json={"text": HAUSA}).json()
    assert body["status"] == "understood"
    assert body["read_by"] == "ai"
    assert body["record"]["crop_name"] == "maize"
    assert body["record"]["quantity"] == 3
    assert body["seasons"] == []
    assert calls == [("gemini-3.8-flash", 15.0)]
    assert saved(client, headers) == []


def test_second_model_is_tried_when_the_first_fails(client, monkeypatch):  # noqa: F811
    calls = fake_models(monkeypatch, 503, PLANTING)
    body = client.post(PREVIEW, headers=farmer(client), json={"text": HAUSA}).json()
    assert body["status"] == "understood"
    assert [model for model, _ in calls] == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_second_model_differs_from_a_chosen_first_model(client, monkeypatch):  # noqa: F811
    monkeypatch.setenv("AI_MODEL", "gemini-3.5-flash-lite")
    calls = fake_models(monkeypatch, 503, PLANTING)
    client.post(PREVIEW, headers=farmer(client), json={"text": HAUSA})
    assert [model for model, _ in calls] == ["gemini-3.5-flash-lite", "gemini-3.8-flash"]


def test_farmer_is_asked_to_try_again_when_both_fail(client, monkeypatch):  # noqa: F811
    fake_models(monkeypatch, 503, 503)
    # Sign in after the settings reload, which changes the test signing key.
    headers = farmer(client)
    response = client.post(PREVIEW, headers=headers, json={"text": HAUSA})
    assert response.status_code == 503
    assert "try again" in response.json()["detail"]
    assert saved(client, headers) == []


def test_english_rules_need_no_model_and_list_matching_season(client, monkeypatch):  # noqa: F811
    calls = fake_models(monkeypatch)
    # Sign in after the settings reload, which changes the test signing key.
    headers = farmer(client)
    farm = client.post("/api/v1/farm-records/farms", headers=headers, json={
        "farm_name": "Home farm", "location": "Lafia", "acreage": 5, "land_access": "family",
    }).json()
    for crop in ("Corn", "rice"):
        client.post("/api/v1/farm-records/seasons", headers=headers, json={
            "farm_profile_id": farm["id"], "crop_name": crop,
            "season_name": "2026 season", "planted_area": 3,
        })
    body = client.post(PREVIEW, headers=headers,
                       json={"text": "I planted 3 hectares of maize"}).json()
    assert body["read_by"] == "rules"
    assert [s["crop_name"] for s in body["seasons"]] == ["Corn"]
    assert calls == []


def test_crop_problem_is_not_treated_as_an_activity(client, monkeypatch):  # noqa: F811
    calls = fake_models(monkeypatch)
    body = client.post(PREVIEW, headers=farmer(client),
                       json={"text": "My maize leaves have yellow spots"}).json()
    assert body == {"status": "problem"}
    assert calls == []


def test_without_a_key_unreadable_text_is_not_understood(client):  # noqa: F811
    body = client.post(PREVIEW, headers=farmer(client), json={"text": HAUSA}).json()
    assert body == {"status": "not_understood"}


def test_preview_needs_a_signed_in_farmer(client):  # noqa: F811
    assert client.post(PREVIEW, json={"text": HAUSA}).status_code in (401, 403)
    buyer = account(client, "buyer@example.com", "Test Buyer", buyer=True)
    assert client.post(PREVIEW, headers=buyer, json={"text": HAUSA}).status_code == 403

def test_farmer_can_confirm_a_message_into_an_owned_season(client, monkeypatch):  # noqa: F811
    fake_models(monkeypatch, PLANTING)
    headers = farmer(client)
    preview = client.post(PREVIEW, headers=headers, json={"text": HAUSA})
    assert preview.status_code == 200
    assert saved(client, headers) == []

    farm = client.post("/api/v1/farm-records/farms", headers=headers, json={
        "farm_name": "Family farm", "location": "Lafia",
        "acreage": 5, "acreage_unit": "hectare", "land_access": "family",
    })
    assert farm.status_code == 201, farm.text
    season = client.post("/api/v1/farm-records/seasons", headers=headers, json={
        "farm_profile_id": farm.json()["id"], "crop_name": "maize",
        "season_name": "2026 rainy season", "planted_area": 3,
        "area_unit": "hectare",
    })
    assert season.status_code == 201, season.text

    record = preview.json()["record"]
    saved_response = client.post(
        f"/api/v1/farm-records/seasons/{season.json()['id']}/activities",
        headers=headers,
        json={
            "season_id": season.json()["id"], "activity_type": record["activity_type"],
            "description": "Farmer confirmed: " + HAUSA,
            "activity_date": "2026-12-18", "quantity": record["quantity"],
            "quantity_unit": record["quantity_unit"], "source_channel": "web",
        },
    )
    assert saved_response.status_code == 201, saved_response.text
    entries = saved(client, headers)
    assert len(entries) == 1
    assert entries[0]["description"] == "Farmer confirmed: " + HAUSA

    another_farmer = account(client, "another-farmer@example.com", "Another Farmer")
    private_report = client.get("/api/v1/farm-records/report", headers=another_farmer)
    assert private_report.status_code == 200
    assert private_report.json()["seasons"] == []
    foreign_season = client.get(
        f"/api/v1/farm-records/seasons/{season.json()['id']}/activities",
        headers=another_farmer,
    )
    assert foreign_season.status_code == 404

