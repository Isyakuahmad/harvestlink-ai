import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "HarvestLink",
    instructions=(
        "Use HarvestLink's authenticated REST API. Never invent stock or matches. "
        "Supplier candidates must be reconfirmed directly before a transaction."
    ),
)


def _api_get(path: str):
    base = os.environ.get("HARVESTLINK_API_URL", "http://127.0.0.1:8000").rstrip("/")
    token = os.environ.get("HARVESTLINK_ACCESS_TOKEN", "")
    if not token:
        raise ValueError("Set HARVESTLINK_ACCESS_TOKEN to a valid HarvestLink user token.")
    request = Request(
        base + path,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise ValueError("HarvestLink API returned HTTP " + str(exc.code)) from exc
    except URLError:
        raise ValueError("HarvestLink API is not reachable. Check HARVESTLINK_API_URL.") from None


@mcp.tool()
def list_my_sourcing_requests() -> list[dict]:
    """List sourcing requests belonging to the authenticated HarvestLink user."""
    return _api_get("/api/v1/sourcing/requests")


@mcp.tool()
def find_verified_supplier_candidates(sourcing_request_id: int) -> list[dict]:
    """Find only listings that pass HarvestLink's deterministic verification and matching rules."""
    if sourcing_request_id < 1:
        raise ValueError("sourcing_request_id must be positive")
    return _api_get("/api/v1/sourcing/requests/" + str(sourcing_request_id) + "/matches")


@mcp.tool()
def get_my_farmer_activity_report() -> dict:
    """Retrieve the authenticated farmer's own farm and activity report."""
    return _api_get("/api/v1/farmer/records/report")


@mcp.tool()
def list_agricultural_opportunities() -> list[dict]:
    """List agricultural programmes currently published in HarvestLink's sourced directory."""
    return _api_get("/api/v1/opportunities")


if __name__ == "__main__":
    mcp.run()
