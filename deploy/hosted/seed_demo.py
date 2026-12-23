"""Create the 100 tonne maize demo through the public API, so it follows the real rules.

Runs only when DEMO_PASSWORD is set. Safe to run twice: accounts that exist are reused.
"""
import os
import sys
import time
from datetime import date, timedelta

import httpx

BASE = f"http://127.0.0.1:{os.environ.get('PORT', '10000')}"
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "")

FARMERS = [
    ("farmer1@example.com", "Musa Ibrahim", 55, "Lafia, Nasarawa", "Clean dry maize, moisture below 14%"),
    ("farmer2@example.com", "Hauwa Bello", 30, "Keffi, Nasarawa", "Dry white maize, bagged"),
]
BUYER = ("buyer@example.com", "Abuja Grains Ltd")


def login(client: httpx.Client, email: str, password: str) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    response.raise_for_status()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def approve_pending(client: httpx.Client, admin: dict) -> None:
    for case in client.get("/api/v1/admin/verification-cases", headers=admin).json():
        client.post(
            f"/api/v1/admin/verification-cases/{case['id']}/decision", headers=admin,
            json={"decision": "approve", "reason": "Demo account checked by the team"},
        ).raise_for_status()


def wait_for(client: httpx.Client, path: str, headers: dict, done) -> dict:
    for _ in range(60):
        body = client.get(path, headers=headers).json()
        if done(body):
            return body
        time.sleep(1)
    raise RuntimeError(f"Timed out waiting for {path}")


def main() -> int:
    if not DEMO_PASSWORD:
        print("DEMO_PASSWORD not set: skipping demo data")
        return 0
    with httpx.Client(base_url=BASE, timeout=30) as client:
        for _ in range(60):
            try:
                if client.get("/health").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            print("App did not start in time", file=sys.stderr)
            return 1
        for email, name, *_ in FARMERS:
            client.post("/api/v1/auth/register", json={
                "email": email, "full_name": name, "password": DEMO_PASSWORD,
            })
        client.post("/api/v1/auth/register/buyer", json={
            "email": BUYER[0], "full_name": BUYER[1], "password": DEMO_PASSWORD,
            "organization_name": BUYER[1], "buyer_type": "exporter",
            "phone": "+2348000000000", "location": "Abuja",
        })
        admin = login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
        approve_pending(client, admin)
        buyer = login(client, BUYER[0], DEMO_PASSWORD)
        if not client.get("/api/v1/buyer-requirements", headers=buyer).json():
            client.post("/api/v1/buyer-requirements", headers=buyer, json={
                "crop_name": "maize", "min_quantity": 100, "unit": "tonne",
                "location": "Abuja", "quality_requirements": "dry",
            }).raise_for_status()
        queued = 0
        for email, _name, tonnes, place, quality in FARMERS:
            farmer = login(client, email, DEMO_PASSWORD)
            offer = client.post(
                "/api/v1/workflows/produce-offers",
                headers={**farmer, "Idempotency-Key": f"demo-{email}"},
                json={
                    "crop_name": "maize", "quantity": tonnes, "unit": "tonne",
                    "quality_description": quality, "location": place,
                    "available_on": (date.today() + timedelta(days=7)).isoformat(),
                },
            )
            if offer.status_code != 202 or "poll_url" not in offer.json():
                continue  # Already submitted on an earlier start.
            queued += 1
            run = wait_for(
                client, offer.json()["poll_url"], farmer,
                lambda body: body.get("listing_id") is not None,
            )
            print(f"Demo offer queued for {email}, listing {run['listing_id']}")
        if queued:
            wait_for(
                client, "/api/v1/admin/verification-cases", admin,
                lambda cases: sum(c["subject_type"] == "listing" for c in cases) >= queued,
            )
            approve_pending(client, admin)
        print("Demo data ready")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 - the app keeps running without demo data
        print(f"Demo setup failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(0)
