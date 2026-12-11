from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import SourcingRequest, SupplierListing, TrustVerification, User
from app.schemas import (
    MatchPublic,
    SupplierListingCreate,
    SupplierListingPublic,
    VerificationCreate,
    VerificationPublic,
    VerificationReview,
)

router = APIRouter(prefix="/api/v1", tags=["marketplace and trust"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: User):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access required")


@router.post("/supplier-listings", response_model=SupplierListingPublic, status_code=201)
def create_listing(payload: SupplierListingCreate, db: DatabaseSession, user: CurrentUser):
    if user.role not in {"farmer", "trader", "aggregator"}:
        raise HTTPException(status_code=403, detail="This account type cannot publish supply listings")
    listing = SupplierListing(**payload.model_dump(), supplier_id=user.id)
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


@router.get("/supplier-listings", response_model=list[SupplierListingPublic])
def list_listings(db: DatabaseSession, user: CurrentUser):
    query = db.query(SupplierListing).filter(SupplierListing.status == "available")
    if user.role == "buyer":
        verified_supplier_ids = db.query(TrustVerification.user_id).filter(
            TrustVerification.status == "approved",
            TrustVerification.verification_type.in_(["identity", "business"]),
        )
        return query.filter(
            SupplierListing.quality_verified.is_(True),
            SupplierListing.supplier_id.in_(verified_supplier_ids),
        ).order_by(SupplierListing.created_at.desc()).all()
    return query.filter(SupplierListing.supplier_id == user.id).order_by(
        SupplierListing.created_at.desc()
    ).all()


@router.post("/trust/verifications", response_model=VerificationPublic, status_code=201)
def submit_verification(payload: VerificationCreate, db: DatabaseSession, user: CurrentUser):
    verification = TrustVerification(user_id=user.id, **payload.model_dump())
    db.add(verification)
    db.commit()
    db.refresh(verification)
    return verification


@router.get("/trust/verifications", response_model=list[VerificationPublic])
def list_my_verifications(db: DatabaseSession, user: CurrentUser):
    return db.query(TrustVerification).filter(
        TrustVerification.user_id == user.id
    ).order_by(TrustVerification.created_at.desc()).all()


@router.post("/admin/trust/verifications/{verification_id}/review", response_model=VerificationPublic)
def review_verification(
    verification_id: int,
    payload: VerificationReview,
    db: DatabaseSession,
    user: CurrentUser,
):
    require_admin(user)
    record = db.query(TrustVerification).filter(TrustVerification.id == verification_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Verification record not found")
    record.status = payload.status
    record.reviewer_note = payload.reviewer_note
    record.reviewed_by = user.id
    record.reviewed_at = datetime.now(UTC)
    db.commit()
    db.refresh(record)
    return record


@router.post("/admin/supplier-listings/{listing_id}/quality-review")
def review_listing_quality(
    listing_id: int,
    approved: bool,
    db: DatabaseSession,
    user: CurrentUser,
):
    require_admin(user)
    listing = db.query(SupplierListing).filter(SupplierListing.id == listing_id).first()
    if listing is None:
        raise HTTPException(status_code=404, detail="Supplier listing not found")
    listing.quality_verified = approved
    db.commit()
    return {"listing_id": listing.id, "quality_verified": listing.quality_verified}


@router.get("/sourcing/requests/{request_id}/matches", response_model=list[MatchPublic])
def find_matches(
    request_id: int,
    db: DatabaseSession,
    user: CurrentUser,
):
    if user.role != "buyer":
        raise HTTPException(status_code=403, detail="Only buyer accounts can view sourcing matches")
    request = db.query(SourcingRequest).filter(
        SourcingRequest.id == request_id,
        SourcingRequest.user_id == user.id,
    ).first()
    if request is None:
        raise HTTPException(status_code=404, detail="Sourcing request not found")

    candidates = db.query(SupplierListing).filter(
        SupplierListing.status == "available",
        SupplierListing.quality_verified.is_(True),
        SupplierListing.commodity.ilike(request.commodity),
        SupplierListing.quantity >= request.quantity,
        SupplierListing.unit.ilike(request.unit),
    ).order_by(SupplierListing.created_at.desc()).all()

    matches = []
    for listing in candidates:
        verified_supplier = db.query(TrustVerification.id).filter(
            TrustVerification.user_id == listing.supplier_id,
            TrustVerification.status == "approved",
            TrustVerification.verification_type.in_(["identity", "business"]),
        ).first()
        if not verified_supplier:
            continue
        requested_location = request.sourcing_location.strip().casefold()
        listing_location = listing.location.strip().casefold()
        if requested_location not in {"any", "anywhere", "nigeria"} and (
            requested_location not in listing_location and listing_location not in requested_location
        ):
            continue
        matches.append({
            "listing": listing,
            "match_status": "verified_candidate_pending_direct_confirmation",
            "checks": [
                "Commodity matches exactly (case-insensitive).",
                "Available quantity meets or exceeds the requested quantity.",
                "Unit matches exactly (case-insensitive).",
                "Supplier identity or business verification is approved.",
                "Listing quality evidence was reviewed by an administrator; compliance with every buyer specification still requires human confirmation.",
                "Location passed the basic text comparison.",
                "Supplier must reconfirm current stock, price, quality and delivery before any deal.",
            ],
        })
    return matches
