"""Matching work shared by the marketplace routes."""
from sqlalchemy.orm import Session

from app.agents.buyer_matching import rank_requirement
from app.models import BuyerRequirement, MatchCandidate, ProduceListing, WorkflowRun
from app.procurement_models import ProcurementTransaction


def to_kg(quantity: float, unit: str) -> float:
    return quantity * (1000 if unit == "tonne" else 1)


def remaining_kg(db: Session, listing: ProduceListing) -> float:
    """Listed quantity minus what confirmed transactions have already committed."""
    committed = db.query(ProcurementTransaction).filter(
        ProcurementTransaction.listing_id == listing.id,
        ProcurementTransaction.status.in_(("confirmed", "delivery_reported", "delivered", "issue_reported")),
    ).all()
    sold = sum(
        to_kg(item.agreed_terms_json["quantity"], item.agreed_terms_json["unit"])
        for item in committed
    )
    return to_kg(listing.quantity, listing.unit) - sold


def match_existing_listings(db: Session, requirement: BuyerRequirement) -> None:
    """Check a new buyer requirement against offers that were submitted before it.

    Offers still in the queue are skipped: the worker matches them when it runs.
    The caller commits.
    """
    rows = (
        db.query(WorkflowRun, ProduceListing)
        .join(ProduceListing, WorkflowRun.listing_id == ProduceListing.id)
        .filter(WorkflowRun.status == "completed", ProduceListing.status != "rejected")
        .all()
    )
    for run, listing in rows:
        left_kg = remaining_kg(db, listing)
        if left_kg <= 0:
            continue
        result = rank_requirement(
            {
                "crop_name": listing.crop_name,
                "quantity": left_kg,
                "unit": "kg",
                "location": listing.location,
                "quality_description": listing.quality_description,
            },
            requirement,
        )
        db.add(MatchCandidate(
            workflow_run_id=run.id,
            buyer_requirement_id=requirement.id,
            score=result.score,
            eligible=result.eligible,
            reasons_json=result.reasons,
        ))
