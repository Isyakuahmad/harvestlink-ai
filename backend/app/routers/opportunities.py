from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import AgriculturalOpportunity, User
from app.schemas import OpportunityCreate, OpportunityPublic

router = APIRouter(prefix="/api/v1/opportunities", tags=["agricultural opportunities"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("", response_model=list[OpportunityPublic])
def list_opportunities(db: DatabaseSession, user: CurrentUser):
    return db.query(AgriculturalOpportunity).filter(
        AgriculturalOpportunity.status.in_(["active", "unconfirmed"])
    ).order_by(AgriculturalOpportunity.deadline.asc()).all()


@router.post("/admin", response_model=OpportunityPublic, status_code=201)
def create_opportunity(payload: OpportunityCreate, db: DatabaseSession, user: CurrentUser):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access required")
    opportunity = AgriculturalOpportunity(
        **payload.model_dump(),
        verified_at=datetime.now(UTC) if payload.status == "active" else None,
    )
    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)
    return opportunity
