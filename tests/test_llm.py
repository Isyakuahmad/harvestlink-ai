import httpx
import pytest
from app import llm
from app.core.config import get_settings

HAUSA = "Na shuka masara a hekta uku yau"
REPLY = (
    '```json\n{"activity_type": "planting", "crop": "masara", '
    '"quantity": 3, "unit": "hekta"}\n```'
)


def fake_model(monkeypatch, content=REPLY, status=200):
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["json"])
        return httpx.Response(
            status, json={"choices": [{"message": {"content": content}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setenv("AI_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(llm.httpx, "post", post)
    return sent


def test_fenced_hausa_reply_is_standardised(monkeypatch):
    fake_model(monkeypatch)
    assert llm.extract_record(HAUSA) == {
        "activity_type": "planting", "crop_name": "maize",
        "quantity": 3, "quantity_unit": "hectare",
    }


@pytest.mark.parametrize("content", [
    "not json", "[1]", '{"activity_type": "unknown"}', '{"activity_type": "delete_records"}',
    '{"activity_type": "planting", "crop": "diamonds"}',
])
def test_unexpected_replies_are_rejected(content):
    assert llm.validate_record(content) is None


@pytest.mark.parametrize("quantity,unit", [("-3", '"kg"'), ('"3"', '"kg"'), ("3", '"baskets"')])
def test_bad_quantity_or_unit_is_dropped(quantity, unit):
    record = llm.validate_record(
        f'{{"activity_type": "harvest", "quantity": {quantity}, "unit": {unit}}}'
    )
    assert record["quantity"] is None and record["quantity_unit"] is None


def test_busy_model_is_ignored(monkeypatch):
    fake_model(monkeypatch, status=503)
    assert llm.extract_record(HAUSA) is None


def test_no_key_means_no_request(monkeypatch):
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: pytest.fail("request sent"))
    assert llm.extract_record(HAUSA) is None


def test_phone_numbers_are_not_sent(monkeypatch):
    sent = fake_model(monkeypatch)
    llm.extract_record("Na shuka masara, kira +2348012345678")
    assert "2348012345678" not in str(sent)
