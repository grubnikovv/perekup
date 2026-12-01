from typing import Any

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.db import get_sessionmaker
from app.modules.audit_logs.models import AuditLog
from tests.conftest import Client, grant_plan, last_token, make_client, signup, signup_business

API = "/api/v1"


async def _team(
    owner: Client, member: Client, role: str = "member", email: str = "member@example.com"
) -> dict[str, Any]:
    await signup_business(owner, "owner@example.com")
    org: dict[str, Any] = (await owner.post(f"{API}/organizations", json={"name": "Перекуп-Команда"})).json()
    r = await owner.post(f"{API}/organizations/{org['id']}/invites", json={"email": email, "role": role})
    assert r.status_code == 201, r.text
    await signup(member, email)
    r = await member.post(f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept", email)})
    assert r.status_code == 200
    assert r.json()["my_role"] == role
    return org


async def test_create_and_list(client: Client) -> None:
    await signup_business(client, "a@example.com")
    r = await client.post(f"{API}/organizations", json={"name": "Автоподбор"})
    assert r.status_code == 201
    assert r.json()["my_role"] == "owner"
    orgs = (await client.get(f"{API}/organizations")).json()
    assert [o["name"] for o in orgs] == ["Автоподбор"]


async def test_isolation_between_users(client: Client, other_client: Client) -> None:
    await signup_business(client, "a@example.com")
    org = (await client.post(f"{API}/organizations", json={"name": "Команда А"})).json()
    await signup(other_client, "b@example.com")
    oid = org["id"]
    assert (await other_client.get(f"{API}/organizations")).json() == []
    # Outsiders get 404, not 403: they must not learn that the organization exists.
    for method, url, body in [
        ("GET", f"/organizations/{oid}", None),
        ("PATCH", f"/organizations/{oid}", {"name": "hacked"}),
        ("DELETE", f"/organizations/{oid}", None),
        ("GET", f"/organizations/{oid}/members", None),
        ("GET", f"/organizations/{oid}/invites", None),
        ("POST", f"/organizations/{oid}/invites", {"email": "b@example.com"}),
    ]:
        r = await other_client.request(method, API + url, json=body)
        assert r.status_code == 404, (method, url, r.status_code)
    assert (await client.get(f"{API}/organizations/{oid}")).json()["name"] == "Команда А"


async def test_invite_flow_and_members(client: Client, other_client: Client) -> None:
    org = await _team(client, other_client)
    members = (await other_client.get(f"{API}/organizations/{org['id']}/members")).json()
    assert {(m["email"], m["role"]) for m in members} == {
        ("owner@example.com", "owner"),
        ("member@example.com", "member"),
    }


async def test_invite_for_other_email_is_rejected(client: Client, other_client: Client) -> None:
    await signup_business(client, "owner@example.com")
    org = (await client.post(f"{API}/organizations", json={"name": "Команда Т"})).json()
    await client.post(f"{API}/organizations/{org['id']}/invites", json={"email": "invited@example.com"})
    await signup(other_client, "intruder@example.com")
    r = await other_client.post(f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept")})
    assert r.status_code == 403


async def test_invite_is_single_use_and_revocable(client: Client, other_client: Client) -> None:
    await signup_business(client, "owner@example.com")
    org = (await client.post(f"{API}/organizations", json={"name": "Команда Т"})).json()
    inv = (await client.post(f"{API}/organizations/{org['id']}/invites", json={"email": "x@example.com"})).json()
    token = last_token("invites/accept")
    assert len((await client.get(f"{API}/organizations/{org['id']}/invites")).json()) == 1
    assert (await client.delete(f"{API}/organizations/{org['id']}/invites/{inv['id']}")).status_code == 204
    await signup(other_client, "x@example.com")
    r = await other_client.post(f"{API}/organizations/invites/accept", json={"token": token})
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_invite"


async def test_member_cannot_manage(client: Client, other_client: Client) -> None:
    org = await _team(client, other_client)
    oid = org["id"]
    r = await other_client.post(f"{API}/organizations/{oid}/invites", json={"email": "z@example.com"})
    assert r.status_code == 403
    assert (await other_client.patch(f"{API}/organizations/{oid}", json={"name": "Mine"})).status_code == 403
    assert (await other_client.delete(f"{API}/organizations/{oid}")).status_code == 403
    owner_id = (await client.get(f"{API}/users/me")).json()["id"]
    assert (await other_client.delete(f"{API}/organizations/{oid}/members/{owner_id}")).status_code == 403


async def test_admin_limits(client: Client, other_client: Client, app: Any) -> None:
    org = await _team(client, other_client, role="admin", email="admin@example.com")
    oid = org["id"]
    r = await other_client.post(
        f"{API}/organizations/{oid}/invites", json={"email": "adm2@example.com", "role": "admin"}
    )
    assert r.status_code == 403
    r = await other_client.post(f"{API}/organizations/{oid}/invites", json={"email": "v@example.com", "role": "viewer"})
    assert r.status_code == 201
    async with make_client(app) as viewer:
        await signup(viewer, "v@example.com")
        await viewer.post(
            f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept", "v@example.com")}
        )
        viewer_id = (await viewer.get(f"{API}/users/me")).json()["id"]
    r = await other_client.patch(f"{API}/organizations/{oid}/members/{viewer_id}", json={"role": "member"})
    assert r.status_code == 204
    r = await other_client.patch(f"{API}/organizations/{oid}/members/{viewer_id}", json={"role": "admin"})
    assert r.status_code == 403
    assert (await other_client.delete(f"{API}/organizations/{oid}/members/{viewer_id}")).status_code == 204


async def test_owner_cannot_leave_but_can_transfer(client: Client, other_client: Client) -> None:
    org = await _team(client, other_client)
    oid = org["id"]
    me = (await client.get(f"{API}/users/me")).json()["id"]
    member_id = (await other_client.get(f"{API}/users/me")).json()["id"]
    assert (await client.delete(f"{API}/organizations/{oid}/members/{me}")).status_code == 409
    await grant_plan("member@example.com", "BUSINESS")  # the team runs on its owner's plan
    r = await client.post(f"{API}/organizations/{oid}/transfer-ownership", json={"user_id": member_id})
    assert r.status_code == 204
    assert (await other_client.get(f"{API}/organizations/{oid}")).json()["my_role"] == "owner"
    assert (await client.get(f"{API}/organizations/{oid}")).json()["my_role"] == "admin"
    # Former owner can now leave.
    assert (await client.delete(f"{API}/organizations/{oid}/members/{me}")).status_code == 204
    assert (await client.get(f"{API}/organizations/{oid}")).status_code == 404


async def test_actions_are_audited_and_audit_is_append_only(client: Client) -> None:
    await signup_business(client, "a@example.com")
    org = (await client.post(f"{API}/organizations", json={"name": "Команда А"})).json()
    await client.patch(f"{API}/organizations/{org['id']}", json={"name": "Команда Б"})
    async with get_sessionmaker()() as s:
        logs = list(await s.scalars(select(AuditLog).where(AuditLog.entity_type == "organization")))
        assert [log.action for log in logs] == ["organization.create", "organization.rename"]
        assert logs[1].before == {"name": "Команда А"}
        assert logs[1].after == {"name": "Команда Б"}
    async with get_sessionmaker()() as s:
        with pytest.raises(DBAPIError, match="append-only"):
            await s.execute(text("UPDATE audit_logs SET action = 'tampered'"))
    async with get_sessionmaker()() as s:
        with pytest.raises(DBAPIError, match="append-only"):
            await s.execute(text("DELETE FROM audit_logs"))
