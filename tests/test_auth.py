from tests.conftest import auth_headers, create_payload, new_workspace_id


def test_missing_auth_headers_is_unauthorized(client):
    ws = new_workspace_id()
    resp = client.post(f"/api/v1/workspaces/{ws}/approval-requests", json=create_payload())
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_workspace_header_mismatch_is_forbidden(client):
    ws = new_workspace_id()
    other_ws = new_workspace_id()
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(),
        headers=auth_headers(other_ws),
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_missing_action_permission_is_forbidden(client):
    ws = new_workspace_id()
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(),
        headers=auth_headers(ws, actions=("approval:read",)),
    )
    assert resp.status_code == 403


def test_read_only_actor_cannot_decide(client):
    ws = new_workspace_id()
    created = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(),
        headers=auth_headers(ws),
    ).json()

    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=auth_headers(ws, actions=("approval:read",)),
    )
    assert resp.status_code == 403
