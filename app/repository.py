from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import ApprovalEvent, ApprovalRequest, ApprovalStatus, IdempotencyKey


def create_approval_request(db: Session, approval_request: ApprovalRequest) -> ApprovalRequest:
    db.add(approval_request)
    db.flush()
    return approval_request


def get_approval_request(db: Session, workspace_id: str, request_id: str) -> ApprovalRequest | None:
    stmt = select(ApprovalRequest).where(
        ApprovalRequest.id == request_id, ApprovalRequest.workspace_id == workspace_id
    )
    return db.execute(stmt).scalar_one_or_none()


def list_approval_requests(
    db: Session,
    workspace_id: str,
    status: str | None,
    source_type: str | None,
    limit: int,
    offset: int,
) -> tuple[list[ApprovalRequest], int]:
    stmt = select(ApprovalRequest).where(ApprovalRequest.workspace_id == workspace_id)
    if status:
        stmt = stmt.where(ApprovalRequest.status == status)
    if source_type:
        stmt = stmt.where(ApprovalRequest.source_type == source_type)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    stmt = stmt.order_by(ApprovalRequest.created_at.desc()).limit(limit).offset(offset)
    items = list(db.execute(stmt).scalars().all())
    return items, total


def conditional_decide(
    db: Session,
    workspace_id: str,
    request_id: str,
    new_status: ApprovalStatus,
    decided_by: str,
    decision_note: str | None,
    decided_at,
) -> int:
    """Atomically move a request out of `pending`. Returns affected row count."""
    stmt = (
        update(ApprovalRequest)
        .where(
            ApprovalRequest.id == request_id,
            ApprovalRequest.workspace_id == workspace_id,
            ApprovalRequest.status == ApprovalStatus.pending,
        )
        .values(
            status=new_status,
            decided_by=decided_by,
            decided_at=decided_at,
            decision_note=decision_note,
            updated_at=decided_at,
        )
    )
    result = db.execute(stmt)
    return result.rowcount


def add_event(db: Session, event: ApprovalEvent) -> ApprovalEvent:
    db.add(event)
    db.flush()
    return event


def get_idempotency_record(
    db: Session, workspace_id: str, key: str, method: str, path: str
) -> IdempotencyKey | None:
    stmt = select(IdempotencyKey).where(
        IdempotencyKey.workspace_id == workspace_id,
        IdempotencyKey.key == key,
        IdempotencyKey.method == method,
        IdempotencyKey.path == path,
    )
    return db.execute(stmt).scalar_one_or_none()


def save_idempotency_record(db: Session, record: IdempotencyKey) -> IdempotencyKey:
    db.add(record)
    db.flush()
    return record
