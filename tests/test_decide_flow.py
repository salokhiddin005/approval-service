from tests.conftest import auth_headers, create_payload, new_workspace_id


def _create(client, ws):
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(),
        headers=auth_headers(ws),
    )
    return resp.json()


def test_approve_flow(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=auth_headers(ws),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "approved"
    assert body["decisionNote"] == "Approved"
    assert body["decidedBy"] == "user-1"
    assert body["decidedAt"] is not None


def test_reject_flow(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/reject",
        json={"reason": "Brand tone is wrong"},
        headers=auth_headers(ws),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_cancel_flow(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/cancel",
        json={"reason": "Draft was removed"},
        headers=auth_headers(ws),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_cannot_transition_out_of_final_state(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    approve = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=auth_headers(ws),
    )
    assert approve.status_code == 200

    reject = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/reject",
        json={"reason": "changed my mind"},
        headers=auth_headers(ws),
    )
    assert reject.status_code == 409
    assert reject.json()["error"]["code"] == "conflict"

    cancel = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/cancel",
        json={"reason": "changed my mind"},
        headers=auth_headers(ws),
    )
    assert cancel.status_code == 409


def test_reject_requires_reason(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/reject",
        json={"reason": ""},
        headers=auth_headers(ws),
    )
    assert resp.status_code == 422


def test_decide_on_missing_request_returns_404(client):
    ws = new_workspace_id()
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/does-not-exist/approve",
        json={"comment": "x"},
        headers=auth_headers(ws),
    )
    assert resp.status_code == 404
