"""What is still unknown about a match, worked out by plain rules (no model).

The buyer sees these gaps next to each match, with a question to ask the farmer.
Nothing here approves, rejects or contacts anyone.
"""
from datetime import date

from sqlalchemy.orm import Session

from app.llm import CROPS
from app.models import FarmEvidence, FarmSeason, ProduceListing
from app.procurement_models import ProcurementTransaction

_REASON_GAPS = (
    ("Location compatibility needs human confirmation",
     "Location not confirmed",
     "Can you deliver to, or be collected from, the buyer's location?"),
    ("Quality requirements need manual confirmation",
     "Quality not confirmed against the buyer's terms",
     "Can you send a photo or a sample that shows the quality the buyer asked for?"),
)


def _crop(name: str) -> str:
    value = name.strip().lower()
    return CROPS.get(value, value)


def farmer_facts(db: Session, farmer_id: int, crop_name: str) -> dict:
    """What HarvestLink itself holds about this farmer and crop."""
    seasons = db.query(FarmSeason).filter(FarmSeason.farmer_user_id == farmer_id).all()
    crop_seasons = [s for s in seasons if _crop(s.crop_name) == _crop(crop_name)]
    evidence = db.query(FarmEvidence).filter(FarmEvidence.farmer_user_id == farmer_id).count()
    deliveries = db.query(ProcurementTransaction).filter(
        ProcurementTransaction.farmer_user_id == farmer_id,
        ProcurementTransaction.status == "delivered",
    ).count()
    return {"has_crop_record": bool(crop_seasons), "evidence_count": evidence,
            "deliveries": deliveries}


def evidence_gaps(listing: ProduceListing, reasons: list[str], facts: dict,
                  today: date | None = None) -> dict:
    """Return what is confirmed and what is missing, each gap with a question."""
    today = today or date.today()
    known = ["Farmer identity checked by an administrator", "Offer approved by an administrator"]
    missing: list[dict] = []
    if facts["deliveries"]:
        known.append(f"{facts['deliveries']} completed delivery(ies) on HarvestLink")
    else:
        missing.append({"item": "No completed delivery on HarvestLink yet",
                        "ask": "Can you name a past buyer the team could contact?"})
    if facts["has_crop_record"]:
        known.append("Farm record for this crop")
    else:
        missing.append({"item": "No farm record for this crop",
                        "ask": "When did you plant this crop, and on how much land?"})
    if facts["evidence_count"]:
        known.append("Receipts or photos attached to farm records")
    else:
        missing.append({"item": "No receipt or photo attached to any farm record",
                        "ask": "Can you upload a photo of the crop or a receipt for inputs?"})
    if listing.asking_price is None:
        missing.append({"item": "No asking price",
                        "ask": f"What price per {listing.unit} do you want?"})
    if listing.available_on > today:
        missing.append({"item": f"Not ready until {listing.available_on.isoformat()}",
                        "ask": "Is that date still correct?"})
    for text, item, ask in _REASON_GAPS:
        if text in reasons:
            missing.append({"item": item, "ask": ask})
    if any(reason.startswith("Partial supply") for reason in reasons):
        missing.append({"item": "Covers only part of the request",
                        "ask": "Can you supply more, or when could you?"})
    return {"known": known, "missing": missing}
