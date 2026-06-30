from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app import service
from app.auth import Actor, require_action
from app.db import get_db
from app.models import ApprovalStatus
from app.schemas import (
    ApprovalRequestCreate,
    ApprovalRequestList,
    ApprovalRequestOut,
    ApproveRequest,
    CancelRequest,
    RejectRequest,
)

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/approval-requests", tags=["approval-requests"])


@router.post("", response_model=ApprovalRequestOut, status_code=201)
def create_approval_request(
    workspace_id: str,
    payload: ApprovalRequestCreate,
    response: Response,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_action("approval:create")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    status_code, body = service.create_approval_request(
        db,
        workspace_id=workspace_id,
        actor_user_id=actor.user_id,
        payload=payload,
        idempotency_key=idempotency_key,
        path=router.prefix.format(workspace_id=workspace_id),
    )
    response.status_code = status_code
    return body


@router.get("", response_model=ApprovalRequestList)
def list_approval_requests(
    workspace_id: str,
    status: ApprovalStatus | None = Query(default=None),
    source_type: str | None = Query(default=None, alias="sourceType"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_action("approval:read")),
):
    return service.list_approval_requests(
        db,
        workspace_id=workspace_id,
        status=status.value if status else None,
        source_type=source_type,
        limit=limit,
        offset=offset,
    )


@router.get("/{request_id}", response_model=ApprovalRequestOut)
def get_approval_request(
    workspace_id: str,
    request_id: str,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_action("approval:read")),
):
    return service.get_approval_request(db, workspace_id=workspace_id, request_id=request_id)


@router.post("/{request_id}/approve", response_model=ApprovalRequestOut)
def approve_approval_request(
    workspace_id: str,
    request_id: str,
    payload: ApproveRequest,
    response: Response,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_action("approval:decide")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"{router.prefix.format(workspace_id=workspace_id)}/{request_id}/approve"
    status_code, body = service.decide_approval_request(
        db,
        workspace_id=workspace_id,
        request_id=request_id,
        new_status=ApprovalStatus.approved,
        actor_user_id=actor.user_id,
        note=payload.comment,
        idempotency_key=idempotency_key,
        path=path,
    )
    response.status_code = status_code
    return body


@router.post("/{request_id}/reject", response_model=ApprovalRequestOut)
def reject_approval_request(
    workspace_id: str,
    request_id: str,
    payload: RejectRequest,
    response: Response,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_action("approval:decide")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"{router.prefix.format(workspace_id=workspace_id)}/{request_id}/reject"
    status_code, body = service.decide_approval_request(
        db,
        workspace_id=workspace_id,
        request_id=request_id,
        new_status=ApprovalStatus.rejected,
        actor_user_id=actor.user_id,
        note=payload.reason,
        idempotency_key=idempotency_key,
        path=path,
    )
    response.status_code = status_code
    return body


@router.post("/{request_id}/cancel", response_model=ApprovalRequestOut)
def cancel_approval_request(
    workspace_id: str,
    request_id: str,
    payload: CancelRequest,
    response: Response,
    db: Session = Depends(get_db),
    actor: Actor = Depends(require_action("approval:cancel")),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"{router.prefix.format(workspace_id=workspace_id)}/{request_id}/cancel"
    status_code, body = service.decide_approval_request(
        db,
        workspace_id=workspace_id,
        request_id=request_id,
        new_status=ApprovalStatus.cancelled,
        actor_user_id=actor.user_id,
        note=payload.reason,
        idempotency_key=idempotency_key,
        path=path,
    )
    response.status_code = status_code
    return body
