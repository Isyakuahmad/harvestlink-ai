from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import FarmActivity, FarmerFarm, User
from app.schemas import FarmActivityCreate, FarmActivityPublic, FarmCreate, FarmPublic

router = APIRouter(prefix="/api/v1/farmer", tags=["farmer records"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_farmer(user: User):
    if user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer account required")


@router.post("/farms", response_model=FarmPublic, status_code=201)
def create_farm(payload: FarmCreate, db: DatabaseSession, user: CurrentUser):
    require_farmer(user)
    farm = FarmerFarm(farmer_id=user.id, **payload.model_dump())
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return farm


@router.get("/farms", response_model=list[FarmPublic])
def list_farms(db: DatabaseSession, user: CurrentUser):
    require_farmer(user)
    return db.query(FarmerFarm).filter(
        FarmerFarm.farmer_id == user.id
    ).order_by(FarmerFarm.created_at.desc()).all()


@router.post("/farms/{farm_id}/activities", response_model=FarmActivityPublic, status_code=201)
def add_activity(
    farm_id: int,
    payload: FarmActivityCreate,
    db: DatabaseSession,
    user: CurrentUser,
):
    require_farmer(user)
    farm = db.query(FarmerFarm).filter(
        FarmerFarm.id == farm_id,
        FarmerFarm.farmer_id == user.id,
    ).first()
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found")
    activity = FarmActivity(farmer_id=user.id, farm_id=farm.id, **payload.model_dump())
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity


@router.get("/activities", response_model=list[FarmActivityPublic])
def list_activities(db: DatabaseSession, user: CurrentUser):
    require_farmer(user)
    return db.query(FarmActivity).filter(
        FarmActivity.farmer_id == user.id
    ).order_by(FarmActivity.activity_date.desc(), FarmActivity.id.desc()).all()


@router.get("/records/report")
def farmer_activity_report(db: DatabaseSession, user: CurrentUser):
    require_farmer(user)
    farms = db.query(FarmerFarm).filter(FarmerFarm.farmer_id == user.id).all()
    activities = db.query(FarmActivity).filter(
        FarmActivity.farmer_id == user.id
    ).order_by(FarmActivity.activity_date.asc()).all()
    return {
        "notice": (
            "This is a farmer-provided activity summary, not a credit score, "
            "loan approval, or independently audited financial statement."
        ),
        "farmer": {"name": user.full_name, "email": user.email},
        "farm_count": len(farms),
        "farms": [
            {
                "farm_name": farm.farm_name,
                "location": farm.location,
                "farm_size": str(farm.farm_size),
                "size_unit": farm.size_unit,
                "crops": farm.crops,
            }
            for farm in farms
        ],
        "activity_count": len(activities),
        "activities": [
            {
                "activity_type": item.activity_type,
                "crop": item.crop,
                "date": item.activity_date.isoformat(),
                "quantity": str(item.quantity) if item.quantity is not None else None,
                "unit": item.unit,
                "evidence_reference": item.evidence_reference,
                "verification_status": item.verification_status,
                "notes": item.notes,
            }
            for item in activities
        ],
        "share_consent_required": True,
    }
}
