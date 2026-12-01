from tests.conftest import PASSWORD, Client, signup, signup_business

API = "/api/v1"


async def test_update_profile_and_settings(client: Client) -> None:
    await signup(client, "u@example.com")
    r = await client.patch(f"{API}/users/me", json={"full_name": "Пётр"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Пётр"
    r = await client.patch(
        f"{API}/users/me/settings",
        json={"theme": "dark", "timezone": "Asia/Novosibirsk", "quiet_hours": {"enabled": True, "start": "22:30"}},
    )
    assert r.status_code == 200
    s = r.json()["settings"]
    assert s == {
        "theme": "dark",
        "timezone": "Asia/Novosibirsk",
        "quiet_hours": {"enabled": True, "start": "22:30", "end": "08:00"},
    }
    # Partial update keeps the rest.
    r = await client.patch(f"{API}/users/me/settings", json={"theme": "light"})
    assert r.json()["settings"]["timezone"] == "Asia/Novosibirsk"


async def test_settings_validation(client: Client) -> None:
    await signup(client, "v@example.com")
    assert (await client.patch(f"{API}/users/me/settings", json={"timezone": "Mars/Base"})).status_code == 400
    r = await client.patch(f"{API}/users/me/settings", json={"quiet_hours": {"start": "25:00"}})
    assert r.status_code == 400
    assert (await client.patch(f"{API}/users/me/settings", json={"theme": "pink"})).status_code == 400


async def test_change_password(client: Client) -> None:
    await signup(client, "p@example.com")
    r = await client.post(f"{API}/users/me/password", json={"current_password": "nope", "new_password": "New-pass-1"})
    assert r.status_code == 400
    assert r.json()["code"] == "wrong_password"
    r = await client.post(f"{API}/users/me/password", json={"current_password": PASSWORD, "new_password": "New-pass-1"})
    assert r.status_code == 204


async def test_consents_journal(client: Client) -> None:
    await signup(client, "c@example.com")
    consents = (await client.get(f"{API}/users/me/consents")).json()
    assert {c["consent_type"] for c in consents} == {"terms", "pdn_processing", "marketing"}
    r = await client.post(f"{API}/users/me/consents", json={"consent_type": "ml_training", "granted": True})
    assert r.status_code == 204
    assert (await client.get(f"{API}/users/me")).json()["allow_ml_training"] is True


async def test_export_personal_data(client: Client) -> None:
    await signup_business(client, "e@example.com")
    await client.post(f"{API}/organizations", json={"name": "Моя команда"})
    data = (await client.post(f"{API}/users/me/export")).json()
    assert data["user"]["email"] == "e@example.com"
    assert data["organizations"][0]["name"] == "Моя команда"
    assert "password_hash" not in str(data)


async def test_delete_account_anonymizes(client: Client, other_client: Client) -> None:
    await signup(client, "del@example.com")
    assert (await client.request("DELETE", f"{API}/users/me", json={"password": "bad"})).status_code == 400
    assert (await client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD})).status_code == 204
    r = await other_client.post(f"{API}/auth/login", json={"email": "del@example.com", "password": PASSWORD})
    assert r.status_code == 401
    # The email is free again.
    await signup(other_client, "del@example.com")


async def test_delete_blocked_while_owning_team(client: Client, other_client: Client) -> None:
    await signup_business(client, "owner@example.com")
    org = (await client.post(f"{API}/organizations", json={"name": "Team"})).json()
    await client.post(f"{API}/organizations/{org['id']}/invites", json={"email": "m@example.com"})
    from tests.conftest import last_token

    await signup(other_client, "m@example.com")
    await other_client.post(f"{API}/organizations/invites/accept", json={"token": last_token("invites/accept")})
    r = await client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD})
    assert r.status_code == 409
