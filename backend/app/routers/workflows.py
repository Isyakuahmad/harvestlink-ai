import hashlib
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.schemas import (
    BuyerRequirementInput,
    ProduceOfferInput,
)
from app.db import get_db
from app.dependencies import get_current_user
from app.matching import match_existing_listings
from app.models import (
    AgentTask,
    BuyerRequirement,
    User,
    WorkflowRun,
)

router = APIRouter(prefix="/api/v1", tags=["marketplace workflow"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/buyer-requirements", status_code=201)
def create_buyer_requirement(
    payload: BuyerRequirementInput, db: DatabaseSession, user: CurrentUser
):
    if user.role != "buyer":
        raise HTTPException(status_code=403, detail="Only buyer accounts can create requirements")
    if user.verification_status != "verified":
        raise HTTPException(status_code=403, detail="Buyer verification approval is required")
    requirement = BuyerRequirement(
        buyer_user_id=user.id,
        **payload.model_dump(),
    )
    db.add(requirement)
    db.flush()
    match_existing_listings(db, requirement)
    db.commit()
    db.refresh(requirement)
    return {
        "id": requirement.id,
        "crop_name": requirement.crop_name,
        "min_quantity": requirement.min_quantity,
        "max_quantity": requirement.max_quantity,
        "unit": requirement.unit,
        "location": requirement.location,
        "is_active": requirement.is_active,
    }


@router.get("/buyer-requirements")
def list_buyer_requirements(db: DatabaseSession, user: CurrentUser):
    items = (
        db.query(BuyerRequirement)
        .filter(BuyerRequirement.buyer_user_id == user.id)
        .order_by(BuyerRequirement.created_at.desc())
        .all()
    )
    return [
        {
            "id": item.id,
            "crop_name": item.crop_name,
            "min_quantity": item.min_quantity,
            "max_quantity": item.max_quantity,
            "unit": item.unit,
            "location": item.location,
            "is_active": item.is_active,
        }
        for item in items
    ]


@router.get("/workflows")
def list_farmer_workflows(db: DatabaseSession, user: CurrentUser):
    """Return the signed-in farmer's recent offer workflows and their agent stages."""
    if user.role != "farmer":
        raise HTTPException(status_code=403, detail="Farmer accounts only")

    runs = (
        db.query(WorkflowRun)
        .filter(WorkflowRun.farmer_user_id == user.id)
        .order_by(WorkflowRun.created_at.desc())
        .limit(50)
        .all()
    )
    summaries = []
    for run in runs:
        tasks = (
            db.query(AgentTask)
            .filter(AgentTask.workflow_run_id == run.id)
            .order_by(AgentTask.id.asc())
            .all()
        )
        summaries.append({
            "workflow_run_id": run.id,
            "listing_id": run.listing_id,
            "status": run.status,
            "offer": run.result_json.get("request", {}),
            "result": run.result_json.get("response"),
            "attempt_count": run.attempt_count,
            "max_attempts": run.max_attempts,
            "last_error": _public_error(run),
            "agent_tasks": [
                {
                    "agent_name": task.agent_name,
                    "status": task.status,
                    "output": task.output_json,
                }
                for task in tasks
            ],
        })
    return summaries


@router.post("/workflows/produce-offers", status_code=202)
def submit_produce_offer(
    payload: ProduceOfferInput,
    db: DatabaseSession,
    user: CurrentUser,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
):
    if user.role != "farmer":
        raise HTTPException(status_code=403, detail="Only farmer accounts can submit offers")

    request_data = payload.model_dump(mode="json")
    canonical = json.dumps(request_data, sort_keys=True, separators=(",", ":"))
    request_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    existing = db.query(WorkflowRun).filter(
        WorkflowRun.farmer_user_id == user.id,
        WorkflowRun.idempotency_key == idempotency_key,
    ).first()
    if existing:
        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="This Idempotency-Key was already used with a different offer",
            )
        return {
            "workflow_run_id": existing.id,
            "status": existing.status,
            "listing_id": existing.listing_id,
            "duplicate_request": True,
        }

    run = WorkflowRun(
        farmer_user_id=user.id,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        status="queued",
        result_json={"request": request_data},
        attempt_count=0,
        max_attempts=5,
    )
    db.add(run)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(WorkflowRun).filter(
            WorkflowRun.farmer_user_id == user.id,
            WorkflowRun.idempotency_key == idempotency_key,
        ).first()
        if existing is None:
            raise
        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="This Idempotency-Key was already used with a different offer",
            )
        return {
            "workflow_run_id": existing.id,
            "status": existing.status,
            "listing_id": existing.listing_id,
            "duplicate_request": True,
        }
    db.refresh(run)
    return {
        "workflow_run_id": run.id,
        "status": run.status,
        "listing_id": run.listing_id,
        "duplicate_request": False,
        "poll_url": f"/api/v1/workflows/{run.id}",
    }


@router.post("/workflows/{workflow_run_id}/retry", status_code=202)
def retry_failed_workflow(workflow_run_id: int, db: DatabaseSession, user: CurrentUser):
    run = db.query(WorkflowRun).filter(
        WorkflowRun.id == workflow_run_id,
        WorkflowRun.farmer_user_id == user.id,
    ).first()
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    if run.status != "failed":
        raise HTTPException(status_code=409, detail="Only failed workflows can be manually retried")
    run.status = "queued"
    run.attempt_count = 0
    run.next_retry_at = None
    run.locked_at = None
    run.last_error = None
    db.commit()
    return {"workflow_run_id": run.id, "status": run.status}


def _public_error(run: WorkflowRun) -> str | None:
    """Diagnostic details stay in the database and server logs, not in responses."""
    if not run.last_error:
        return None
    if run.status == "failed":
        return "We could not process this offer. You can retry it."
    return "We had a temporary problem and will try again."


@router.get("/workflows/{workflow_run_id}")
def get_workflow_run(workflow_run_id: int, db: DatabaseSession, user: CurrentUser):
    run = (
        db.query(WorkflowRun)
        .filter(
            WorkflowRun.id == workflow_run_id,
            WorkflowRun.farmer_user_id == user.id,
        )
        .first()
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Workflow run not found")
    tasks = (
        db.query(AgentTask)
        .filter(AgentTask.workflow_run_id == run.id)
        .order_by(AgentTask.id.asc())
        .all()
    )
    return {
        "workflow_run_id": run.id,
        "listing_id": run.listing_id,
        "status": run.status,
        "result": run.result_json.get("response", run.result_json if run.status == "completed" else None),
        "attempt_count": run.attempt_count,
        "max_attempts": run.max_attempts,
        "next_retry_at": run.next_retry_at,
        "last_error": _public_error(run),
        "agent_tasks": [
            {
                "task_id": task.id,
                "agent_name": task.agent_name,
                "status": task.status,
                "input": task.input_json,
                "output": task.output_json,
                "error": task.error_message,
            }
            for task in tasks
        ],
    }
