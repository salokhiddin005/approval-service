from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, alias_generators


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=alias_generators.to_camel,
        populate_by_name=True,
    )


class ApprovalRequestCreate(CamelModel):
    source_type: str = Field(..., pattern="^(publication|scenario|edit|external)$")
    source_id: str = Field(..., min_length=1, max_length=256)
    title: str = Field(..., min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=4096)
    reviewer_user_ids: list[str] = Field(..., min_length=1)


class ApproveRequest(CamelModel):
    comment: str | None = Field(default=None, max_length=4096)


class RejectRequest(CamelModel):
    reason: str = Field(..., min_length=1, max_length=4096)


class CancelRequest(CamelModel):
    reason: str = Field(..., min_length=1, max_length=4096)


class ApprovalRequestOut(CamelModel):
    id: str
    workspace_id: str
    source_type: str
    source_id: str
    title: str
    description: str | None
    reviewer_user_ids: list[str]
    status: str
    created_by: str
    created_at: datetime
    updated_at: datetime
    decided_by: str | None
    decided_at: datetime | None
    decision_note: str | None

    model_config = ConfigDict(
        alias_generator=alias_generators.to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class ApprovalRequestList(CamelModel):
    items: list[ApprovalRequestOut]
    limit: int
    offset: int
    total: int


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
