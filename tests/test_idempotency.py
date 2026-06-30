from tests.conftest import auth_headers, create_payload, new_workspace_id


def test_repeated_create_with_same_key_returns_same_request(client):
    ws = new_workspace_id()
    headers = {**auth_headers(ws), "Idempotency-Key": "create-key-1"}
    payload = create_payload()

    first = client.post(f"/api/v1/workspaces/{ws}/approval-requests", json=payload, headers=headers)
    second = client.post(f"/api/v1/workspaces/{ws}/approval-requests", json=payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    listing = client.get(f"/api/v1/workspaces/{ws}/approval-requests", headers=auth_headers(ws))
    assert listing.json()["total"] == 1


def test_same_key_different_payload_is_conflict(client):
    ws = new_workspace_id()
    headers = {**auth_headers(ws), "Idempotency-Key": "create-key-2"}

    first = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests", json=create_payload(), headers=headers
    )
    second = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(title="a different title"),
        headers=headers,
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"


def test_repeated_decide_with_same_key_does_not_conflict(client):
    ws = new_workspace_id()
    created = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests", json=create_payload(), headers=auth_headers(ws)
    ).json()

    decide_headers = {**auth_headers(ws), "Idempotency-Key": "approve-key-1"}
    first = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=decide_headers,
    )
    second = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests/{created['id']}/approve",
        json={"comment": "Approved"},
        headers=decide_headers,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()


def test_idempotency_key_is_scoped_per_workspace(client):
    ws_a = new_workspace_id()
    ws_b = new_workspace_id()
    payload = create_payload()
    key = "shared-key"

    resp_a = client.post(
        f"/api/v1/workspaces/{ws_a}/approval-requests",
        json=payload,
        headers={**auth_headers(ws_a), "Idempotency-Key": key},
    )
    resp_b = client.post(
        f"/api/v1/workspaces/{ws_b}/approval-requests",
        json=payload,
        headers={**auth_headers(ws_b), "Idempotency-Key": key},
    )

    assert resp_a.status_code == 201
    assert resp_b.status_code == 201
    assert resp_a.json()["id"] != resp_b.json()["id"]
