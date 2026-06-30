from tests.conftest import auth_headers, create_payload, new_workspace_id


def test_create_approval_request_success(client):
    ws = new_workspace_id()
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(),
        headers=auth_headers(ws),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["sourceType"] == "publication"
    assert body["sourceId"] == "pub_123"
    assert body["status"] == "pending"
    assert body["reviewerUserIds"] == ["usr_1", "usr_2"]
    assert body["createdBy"] == "user-1"
    assert body["workspaceId"] == ws
    assert body["id"]


def test_create_rejects_invalid_source_type(client):
    ws = new_workspace_id()
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(sourceType="invalid"),
        headers=auth_headers(ws),
    )
    assert resp.status_code == 422


def test_create_requires_at_least_one_reviewer(client):
    ws = new_workspace_id()
    resp = client.post(
        f"/api/v1/workspaces/{ws}/approval-requests",
        json=create_payload(reviewerUserIds=[]),
        headers=auth_headers(ws),
    )
    assert resp.status_code == 422
