from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import get_current_user
from app.models import SourcingRequest, User
from app.schemas import SourcingRequestCreate, SourcingRequestPublic

router = APIRouter(prefix="/api/v1/sourcing/requests", tags=["sourcing"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post(
    "",
    response_model=SourcingRequestPublic,
    status_code=status.HTTP_201_CREATED,
)
def create_sourcing_request(
    payload: SourcingRequestCreate,
    db: DatabaseSession,
    user: CurrentUser,
):
    sourcing_request = SourcingRequest(
        **payload.model_dump(),
        user_id=user.id,
        status="received",
    )
    db.add(sourcing_request)
    db.commit()
    db.refresh(sourcing_request)
    return sourcing_request


@router.get("", response_model=list[SourcingRequestPublic])
def list_sourcing_requests(db: DatabaseSession, user: CurrentUser):
    return (
        db.query(SourcingRequest)
        .filter(SourcingRequest.user_id == user.id)
        .order_by(SourcingRequest.created_at.desc(), SourcingRequest.id.desc())
        .all()
    )
