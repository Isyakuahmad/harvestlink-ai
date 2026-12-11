from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import AgriculturalOpportunity, User
from app.schemas import OpportunityPublic

router = APIRouter(prefix="/api/v1/opportunities", tags=["agricultural opportunities"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("", response_model=list[OpportunityPublic])
def list_opportunities(db: DatabaseSession, user: CurrentUser):
    return db.query(AgriculturalOpportunity).filter(
        AgriculturalOpportunity.status.in_(["active", "unconfirmed"])
    ).order_by(AgriculturalOpportunity.deadline.asc()).all()
