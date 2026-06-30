from tests.conftest import auth_headers, create_payload, new_workspace_id


def _create(client, ws, **overrides):
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(**overrides),
        headers=auth_headers(ws),
    )
    assert resp.status_code == 201
    return resp.json()


def test_get_single_approval_request(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    resp = client.get(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}",
        headers=auth_headers(ws),
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_get_missing_approval_request_returns_404(client):
    ws = new_workspace_id()
    resp = client.get(
        f"/api/v1/workspaces/{ws}/approval-requests/does-not-exist",
        headers=auth_headers(ws),
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_list_approval_requests_in_workspace(client):
    ws = new_workspace_id()
    _create(client, ws, title="first")
    _create(client, ws, title="second")
    resp = client.get(f"/api/v1/workspaces/{ws}/approval-requests", headers=auth_headers(ws))
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert len(body["items"]) == 2


def test_list_filters_by_status(client):
    ws = new_workspace_id()
    created = _create(client, ws)
    client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/approve",
        json={"comment": "lgtm"},
        headers=auth_headers(ws),
    )
    _create(client, ws, title="still pending")

    resp = client.get(
        f"/api/v1/workspaces/{ws}/approval-requests",
        params={"status": "approved"},
        headers=auth_headers(ws),
    )
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["status"] == "approved"


def test_workspace_isolation_on_list_and_get(client):
    ws_a = new_workspace_id()
    ws_b = new_workspace_id()
    created = _create(client, ws_a)

    resp = client.get(
        f"/api/v1/workspaces/{ws_b}/approval-requests/{created['id']}",
        headers=auth_headers(ws_b),
    )
    assert resp.status_code == 404

    resp = client.get(f"/api/v1/workspaces/{ws_b}/approval-requests", headers=auth_headers(ws_b))
    assert resp.json()["total"] == 0
