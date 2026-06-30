import hashlib
import json
import logging
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import repository
from app.exceptions import ConflictError, NotFoundError
from app.logging_config import log_event
from app.models import ApprovalEvent, ApprovalRequest, ApprovalStatus, EventType, IdempotencyKey, SourceType
from app.schemas import ApprovalRequestCreate, ApprovalRequestOut

logger = logging.getLogger("approval_service")

_DECISION_EVENT = {
    ApprovalStatus.approved: EventType.approved,
    ApprovalStatus.rejected: EventType.rejected,
    ApprovalStatus.cancelled: EventType.cancelled,
}


def _hash_body(body: dict) -> str:
    canonical = json.dumps(body, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _serialize(approval_request: ApprovalRequest) -> dict:
    return ApprovalRequestOut.model_validate(approval_request).model_dump(by_alias=True, mode="json")


class IdempotencyReplay(Exception):
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self.body = body


def _reserve_idempotency_key(
    db: Session, workspace_id: str, key: str, method: str, path: str, body: dict
) -> IdempotencyKey | None:
    """Reserve the idempotency slot inside a SAVEPOINT.

    Returns the reservation row to fill in on success, or raises IdempotencyReplay
    if a prior (committed) request with the same key+body already completed, or
    ConflictError if the key was reused with a different payload.
    """
    request_hash = _hash_body(body)
    nested = db.begin_nested()
    try:
        record = IdempotencyKey(
            workspace_id=workspace_id,
            key=key,
            method=method,
            path=path,
            request_hash=request_hash,
            response_status=0,
            response_body={},
        )
        repository.save_idempotency_record(db, record)
        nested.commit()
        return record
    except IntegrityError:
        nested.rollback()
        existing = repository.get_idempotency_record(db, workspace_id, key, method, path)
        if existing is None:
            # Lost a race with a request that hasn't committed yet under SQLite's
            # single-writer lock; safest is to treat as a conflicting concurrent retry.
            raise ConflictError("Idempotency-Key is currently being processed by another request")
        if existing.request_hash != request_hash:
            raise ConflictError("Idempotency-Key was reused with a different request payload")
        raise IdempotencyReplay(existing.response_status, existing.response_body)


def create_approval_request(
    db: Session,
    workspace_id: str,
    actor_user_id: str,
    payload: ApprovalRequestCreate,
    idempotency_key: str | None,
    path: str,
) -> tuple[int, dict]:
    body = payload.model_dump(by_alias=True)
    reservation = None
    if idempotency_key:
        try:
            reservation = _reserve_idempotency_key(db, workspace_id, idempotency_key, "POST", path, body)
        except IdempotencyReplay as replay:
            return replay.status_code, replay.body

    approval_request = ApprovalRequest(
        workspace_id=workspace_id,
        source_type=SourceType(payload.source_type),
        source_id=payload.source_id,
        title=payload.title,
        description=payload.description,
        reviewer_user_ids=payload.reviewer_user_ids,
        status=ApprovalStatus.pending,
        created_by=actor_user_id,
    )
    repository.create_approval_request(db, approval_request)

    repository.add_event(
        db,
        ApprovalEvent(
            workspace_id=workspace_id,
            approval_request_id=approval_request.id,
            type=EventType.created,
            actor_user_id=actor_user_id,
            from_status=None,
            to_status=ApprovalStatus.pending,
            note=None,
        ),
    )

    response_body = _serialize(approval_request)
    if reservation is not None:
        reservation.response_status = 201
        reservation.response_body = response_body

    log_event(
        logger,
        "approval_request.created",
        workspace_id=workspace_id,
        approval_request_id=approval_request.id,
        actor_user_id=actor_user_id,
    )
    return 201, response_body


def get_approval_request(db: Session, workspace_id: str, request_id: str) -> dict:
    approval_request = repository.get_approval_request(db, workspace_id, request_id)
    if approval_request is None:
        raise NotFoundError("approval request not found")
    return _serialize(approval_request)


def list_approval_requests(
    db: Session,
    workspace_id: str,
    status: str | None,
    source_type: str | None,
    limit: int,
    offset: int,
) -> dict:
    items, total = repository.list_approval_requests(db, workspace_id, status, source_type, limit, offset)
    return {
        "items": [_serialize(item) for item in items],
        "limit": limit,
        "offset": offset,
        "total": total,
    }


def decide_approval_request(
    db: Session,
    workspace_id: str,
    request_id: str,
    new_status: ApprovalStatus,
    actor_user_id: str,
    note: str | None,
    idempotency_key: str | None,
    path: str,
) -> tuple[int, dict]:
    body = {"note": note}
    reservation = None
    if idempotency_key:
        try:
            reservation = _reserve_idempotency_key(db, workspace_id, idempotency_key, "POST", path, body)
        except IdempotencyReplay as replay:
            return replay.status_code, replay.body

    decided_at = datetime.now(timezone.utc)
    affected = repository.conditional_decide(
        db, workspace_id, request_id, new_status, actor_user_id, note, decided_at
    )

    if affected == 0:
        existing = repository.get_approval_request(db, workspace_id, request_id)
        if existing is None:
            raise NotFoundError("approval request not found")
        raise ConflictError(f"approval request is already in a final state: {existing.status.value}")

    approval_request = repository.get_approval_request(db, workspace_id, request_id)
    repository.add_event(
        db,
        ApprovalEvent(
            workspace_id=workspace_id,
            approval_request_id=request_id,
            type=_DECISION_EVENT[new_status],
            actor_user_id=actor_user_id,
            from_status=ApprovalStatus.pending,
            to_status=new_status,
            note=note,
        ),
    )

    response_body = _serialize(approval_request)
    if reservation is not None:
        reservation.response_status = 200
        reservation.response_body = response_body

    log_event(
        logger,
        "approval_request.decided",
        workspace_id=workspace_id,
        approval_request_id=request_id,
        actor_user_id=actor_user_id,
        new_status=new_status.value,
    )
    return 200, response_body
