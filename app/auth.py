from dataclasses import dataclass

from fastapi import Depends, Header, Path

from app.exceptions import ForbiddenError, UnauthorizedError

VALID_ACTIONS = {"approval:read", "approval:create", "approval:decide", "approval:cancel"}


@dataclass(frozen=True)
class Actor:
    user_id: str
    workspace_id: str
    actions: frozenset[str]


def get_actor(
    workspace_id: str = Path(...),
    x_workspace_id: str | None = Header(default=None, alias="X-Workspace-Id"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_user_actions: str | None = Header(default=None, alias="X-User-Actions"),
) -> Actor:
    """Auth stub: trusts the caller's headers instead of verifying a real token.

    See README "Auth" section for the header contract and rationale.
    """
    if not x_user_id or not x_workspace_id:
        raise UnauthorizedError("X-User-Id and X-Workspace-Id headers are required")
    if x_workspace_id != workspace_id:
        raise ForbiddenError("X-Workspace-Id header does not match the workspace in the URL")

    actions = frozenset(a.strip() for a in (x_user_actions or "").split(",") if a.strip())
    return Actor(user_id=x_user_id, workspace_id=workspace_id, actions=actions & VALID_ACTIONS)


def require_action(action: str):
    if action not in VALID_ACTIONS:
        raise ValueError(f"unknown action: {action}")

    def dependency(actor: Actor = Depends(get_actor)) -> Actor:
        if action not in actor.actions:
            raise ForbiddenError(f"missing required permission: {action}")
        return actor

    return dependency
