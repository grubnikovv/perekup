"""Plans: free tier by default, teams only on BUSINESS, seats limited by the owner's plan."""

import uuid

from app.core.db import get_sessionmaker
from app.modules.subscriptions.public import get_entitlements
from tests.conftest import Client, grant_plan, last_token, signup, signup_business

API = "/api/v1"


async def test_plans_are_public_and_ordered(client: Client) -> None:
    plans = (await client.get(f"{API}/plans")).json()
    assert [p["code"] for p in plans] == ["FREE", "START", "PRO", "BUSINESS"]
    free = plans[0]
    # FREE is a trial of the analysis on the user's own cars, never free access to platform-found deals.
    assert free["features"]["platform_deals"] is False
    assert free["features"]["deals_teaser"] is True
    assert free["limits"]["own_cars_per_month"] == 5
    assert free["features"]["teams"] is False
    assert all(p["features"]["platform_deals"] for p in plans[1:])
    assert plans[3]["features"]["teams"] is True


async def test_new_user_is_on_free_plan(client: Client) -> None:
    await signup(client, "free@example.com")
    me = (await client.get(f"{API}/subscriptions/me")).json()
    assert me["plan"]["code"] == "FREE"
    assert me["status"] == "default"
    assert me["billing_available"] is False


async def test_team_creation_requires_business(client: Client) -> None:
    await signup(client, "solo@example.com")
    r = await client.post(f"{API}/organizations", json={"name": "Моя команда"})
    assert r.status_code == 402
    assert r.json()["code"] == "plan_required"
    for code in ("START", "PRO"):
        await grant_plan("solo@example.com", code)
        assert (await client.post(f"{API}/organizations", json={"name": "Моя команда"})).status_code == 402
    await grant_plan("solo@example.com", "BUSINESS")
    r = await client.post(f"{API}/organizations", json={"name": "Моя команда"})
    assert r.status_code == 201
    assert r.json()["seats_limit"] == 5
    assert r.json()["seats_used"] == 1
    assert r.json()["plan_active"] is True


async def test_only_one_live_subscription(client: Client) -> None:
    await signup(client, "switch@example.com")
    await grant_plan("switch@example.com", "PRO")
    await grant_plan("switch@example.com", "BUSINESS")
    me = (await client.get(f"{API}/subscriptions/me")).json()
    assert me["plan"]["code"] == "BUSINESS"


async def test_seat_limit_counts_members_and_pending_invites(client: Client) -> None:
    await signup_business(client, "boss@example.com")
    oid = (await client.post(f"{API}/organizations", json={"name": "Дилер"})).json()["id"]
    for i in range(4):  # owner + 4 invites = 5 seats
        r = await client.post(f"{API}/organizations/{oid}/invites", json={"email": f"m{i}@example.com"})
        assert r.status_code == 201
    r = await client.post(f"{API}/organizations/{oid}/invites", json={"email": "extra@example.com"})
    assert r.status_code == 402
    assert r.json()["code"] == "limit_reached"
    # Re-inviting someone already invited does not need a new seat.
    assert (
        await client.post(f"{API}/organizations/{oid}/invites", json={"email": "m0@example.com"})
    ).status_code == 201
    org = (await client.get(f"{API}/organizations/{oid}")).json()
    assert org["seats_used"] == 5


async def test_invited_free_user_can_join(client: Client, other_client: Client) -> None:
    await signup_business(client, "boss@example.com")
    oid = (await client.post(f"{API}/organizations", json={"name": "Дилер"})).json()["id"]
    await client.post(f"{API}/organizations/{oid}/invites", json={"email": "worker@example.com"})
    await signup(other_client, "worker@example.com")  # stays on FREE
    r = await other_client.post(f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept")})
    assert r.status_code == 200
    assert r.json()["my_role"] == "member"


async def test_owner_losing_plan_freezes_growth_but_keeps_team(client: Client, other_client: Client) -> None:
    await signup_business(client, "boss@example.com")
    oid = (await client.post(f"{API}/organizations", json={"name": "Дилер"})).json()["id"]
    await client.post(f"{API}/organizations/{oid}/invites", json={"email": "late@example.com"})
    await grant_plan("boss@example.com", "FREE")

    org = (await client.get(f"{API}/organizations/{oid}")).json()
    assert org["plan_active"] is False  # data is still there
    r = await client.post(f"{API}/organizations/{oid}/invites", json={"email": "new@example.com"})
    assert r.status_code == 402
    await signup(other_client, "late@example.com")
    r = await other_client.post(f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept")})
    assert r.status_code == 402


async def test_transfer_requires_business_for_new_owner(client: Client, other_client: Client) -> None:
    await signup_business(client, "boss@example.com")
    oid = (await client.post(f"{API}/organizations", json={"name": "Дилер"})).json()["id"]
    await client.post(f"{API}/organizations/{oid}/invites", json={"email": "heir@example.com"})
    await signup(other_client, "heir@example.com")
    await other_client.post(f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept")})
    heir_id = (await other_client.get(f"{API}/users/me")).json()["id"]
    r = await client.post(f"{API}/organizations/{oid}/transfer-ownership", json={"user_id": heir_id})
    assert r.status_code == 402
    await grant_plan("heir@example.com", "BUSINESS")
    r = await client.post(f"{API}/organizations/{oid}/transfer-ownership", json={"user_id": heir_id})
    assert r.status_code == 204


async def test_entitlements_default_without_subscription(client: Client) -> None:
    user = await signup(client, "ent@example.com")
    async with get_sessionmaker()() as session:
        ent = await get_entitlements(session, uuid.UUID(user["id"]))
    assert ent.plan.code == "FREE"
    assert ent.limit("saved_searches") == 0
    assert ent.limit("seats") == 1
    assert not ent.has("teams")


async def test_no_trial_endpoint(client: Client) -> None:
    await signup(client, "notrial@example.com")
    assert (await client.post(f"{API}/subscriptions/trial")).status_code in (404, 405)


async def test_prices(client: Client) -> None:
    plans = {p["code"]: p for p in (await client.get(f"{API}/plans")).json()}
    assert plans["FREE"]["price_month"] == "0.00"
    assert plans["START"]["price_month"] == "1490.00"
    assert plans["PRO"]["price_month"] == "3990.00"
    assert plans["BUSINESS"]["price_month"] == "9990.00"
    for code in ("START", "PRO", "BUSINESS"):
        assert float(plans[code]["price_month_yearly"]) < float(plans[code]["price_month"])
    assert "trial_days" not in plans["START"]["limits"]


async def test_every_user_gets_public_id(client: Client, other_client: Client) -> None:
    a = await signup(client, "ida@example.com")
    b = await signup(other_client, "idb@example.com")
    assert 1_000_000 <= a["public_id"] <= 9_999_999
    assert a["public_id"] != b["public_id"]


async def test_admin_grants_plan_by_public_id_for_days(client: Client, other_client: Client) -> None:
    from sqlalchemy import update

    from app.modules.users.models import User

    relative = await signup(other_client, "relative@example.com")
    await signup(client, "owner@example.com")
    body = {"user": f"ID {relative['public_id']}", "plan": "PRO", "days": 30}
    assert (await client.post(f"{API}/admin/users/plan", json=body)).status_code == 403  # not admin yet
    async with get_sessionmaker()() as session:
        await session.execute(update(User).where(User.email == "owner@example.com").values(role="admin"))
        await session.commit()
    r = await client.get(f"{API}/admin/users/lookup", params={"q": str(relative["public_id"])})
    assert r.status_code == 200
    assert r.json()["plan_code"] == "FREE"
    r = await client.post(f"{API}/admin/users/plan", json=body)
    assert r.status_code == 200
    assert r.json()["plan_code"] == "PRO"
    assert r.json()["plan_until"] is not None
    me = (await other_client.get(f"{API}/subscriptions/me")).json()
    assert me["plan"]["code"] == "PRO"
    # Unlimited grant by email.
    r = await client.post(f"{API}/admin/users/plan", json={"user": "relative@example.com", "plan": "BUSINESS"})
    assert r.json()["plan_until"] is None
    assert (await client.get(f"{API}/admin/users/lookup", params={"q": "9999999"})).status_code in (404, 200)
