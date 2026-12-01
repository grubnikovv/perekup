"""Search, listing card, plan-based redaction, manual add, import, admin sync."""

import io
from typing import Any

import pytest
from openpyxl import Workbook
from sqlalchemy import update

from app.core.db import get_sessionmaker
from app.modules.users.models import User
from tests.conftest import Client, grant_plan, signup

API = "/api/v1"


async def _admin(client: Client, email: str = "boss@example.com") -> None:
    await signup(client, email)
    async with get_sessionmaker()() as s:
        await s.execute(update(User).where(User.email == email).values(role="admin"))
        await s.commit()


@pytest.fixture
async def demo(client: Client) -> None:
    await _admin(client)
    r = await client.post(f"{API}/admin/sources/demo/sync")
    assert r.json()["status"] == "succeeded"


async def _search(client: Client, **body: Any) -> dict[str, Any]:
    r = await client.post(f"{API}/search", json=body)
    assert r.status_code == 200, r.text
    data: dict[str, Any] = r.json()
    return data


async def test_paid_user_sees_everything_and_paginates(client: Client, demo: None) -> None:
    await grant_plan("boss@example.com", "START")
    page1 = await _search(client, limit=50)
    assert page1["total"] == 400
    assert page1["demo_mode"] is True
    card = page1["items"][0]
    assert card["locked"] is False
    assert card["price"] is not None
    assert card["city"] is not None
    assert card["is_demo"] is True
    seen = {c["id"] for c in page1["items"]}
    cursor = page1["next_cursor"]
    while cursor:
        page = await _search(client, limit=50, cursor=cursor)
        ids = {c["id"] for c in page["items"]}
        assert not ids & seen  # keyset pagination never repeats
        seen |= ids
        cursor = page["next_cursor"]
    assert len(seen) == 400
    dates = [c["published_at"] for c in page1["items"]]
    assert dates == sorted(dates, reverse=True)


async def test_filters_and_sorting(client: Client, demo: None) -> None:
    await grant_plan("boss@example.com", "PRO")
    makes = (await client.get(f"{API}/catalog/makes")).json()
    toyota = next(m["id"] for m in makes if m["name"] == "Toyota")
    res = await _search(
        client, filters={"make_ids": [toyota], "year_from": 2018, "price_to": "4000000"}, sort="price_asc", limit=100
    )
    assert res["total"] > 0
    for c in res["items"]:
        assert c["make"] == "Toyota"
        assert c["year"] >= 2018
        assert float(c["price"]) <= 4_000_000
    prices = [float(c["price"]) for c in res["items"]]
    assert prices == sorted(prices)
    auto = await _search(client, filters={"transmissions": ["manual"]}, limit=100)
    assert all(c["transmission"] == "manual" for c in auto["items"])


async def test_radius_search(client: Client, demo: None) -> None:
    await grant_plan("boss@example.com", "START")
    moscow = (await client.get(f"{API}/catalog/cities", params={"q": "Москва"})).json()[0]
    res = await _search(
        client, filters={"geo": {"mode": "radius", "city_id": moscow["id"], "radius_km": 60}}, limit=100
    )
    assert res["total"] > 0
    assert {c["city"] for c in res["items"]} <= {"Москва", "Химки", "Подольск"}
    assert all(c["distance_km"] is not None and c["distance_km"] <= 60 for c in res["items"])
    bad = await client.post(f"{API}/search", json={"filters": {"geo": {"mode": "radius"}}})
    assert bad.status_code == 400


async def test_free_plan_gets_teaser_only(client: Client, demo: None) -> None:
    """FREE must not be able to earn on platform-found cars: hidden fields never leave the server."""
    res = await _search(client, limit=20)  # boss is FREE by default
    assert res["locked_filters"]
    for c in res["items"]:
        assert c["locked"] is True
        assert c["price"] is not None  # owner decision: price is visible on FREE
        assert c["city"] is None
        assert c["seller_type"] is None
        assert c["mileage"] % 10_000 == 0
        assert c["mileage_rounded"] is True
        assert c["region"]
        assert c["model"]
        assert c["year"]
    # Price filters work; mileage filters can't be used to bisect the hidden exact mileage.
    unfiltered = await _search(client, limit=1)
    assert (await _search(client, filters={"price_from": "100", "price_to": "200"}, limit=1))["total"] == 0
    filtered = await _search(client, filters={"mileage_from": 1, "mileage_to": 2}, limit=1)
    assert filtered["total"] == unfiltered["total"]
    by_price = await _search(client, sort="price_asc", limit=20)
    prices = [float(c["price"]) for c in by_price["items"]]
    assert prices == sorted(prices)
    detail = (await client.get(f"{API}/listings/{res['items'][0]['id']}")).json()
    assert detail["description"] is None
    assert detail["source_url"] is None
    assert detail["city"] is None
    assert detail["price_history"] == []
    assert detail["vin_masked"] is None


async def test_manual_add_own_car_is_fully_visible_and_quota(client: Client) -> None:
    await signup(client, "free@example.com")
    q = (await client.get(f"{API}/listings/quota")).json()
    assert q == {"own_cars_left": 5, "own_cars_limit": 5}
    body = {
        "make": "Тойота",
        "model": "Камри",
        "year": 2019,
        "mileage": 85000,
        "price": "2450000",
        "city": "Казань",
        "transmission": "automatic",
    }
    r = await client.post(f"{API}/listings", json=body)
    assert r.status_code == 201, r.text
    car = r.json()
    assert car["locked"] is False
    assert car["is_mine"] is True
    assert car["price"] == "2450000.00"
    assert car["city"] == "Казань"
    assert car["generation"] == "XV70"
    assert car["price_history"][0]["change"] == "created"
    mine = await _search(client, filters={"scope": "mine"})
    assert mine["total"] == 1
    assert mine["items"][0]["locked"] is False
    for _ in range(4):
        assert (await client.post(f"{API}/listings", json=body)).status_code == 201
    r = await client.post(f"{API}/listings", json=body)
    assert r.status_code == 402
    assert r.json()["code"] == "limit_reached"


async def test_private_listing_isolation(client: Client, other_client: Client) -> None:
    await signup(client, "a@example.com")
    await signup(other_client, "b@example.com")
    car = (
        await client.post(
            f"{API}/listings", json={"make": "Kia", "model": "Rio", "year": 2018, "mileage": 70000, "price": "1100000"}
        )
    ).json()
    assert (await other_client.get(f"{API}/listings/{car['id']}")).status_code == 404
    assert (await _search(other_client, filters={"scope": "mine"}))["total"] == 0
    market = await _search(other_client, limit=100)
    assert car["id"] not in {c["id"] for c in market["items"]}  # private cars never leak into the market
    assert (await other_client.delete(f"{API}/listings/{car['id']}")).status_code == 404
    assert (await client.delete(f"{API}/listings/{car['id']}")).status_code == 204


def _xlsx(rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def test_import_xlsx_with_russian_values_and_row_errors(client: Client) -> None:
    await signup(client, "imp@example.com")
    await grant_plan("imp@example.com", "PRO")
    tpl = await client.get(f"{API}/listings/import/template")
    assert tpl.status_code == 200
    assert tpl.content[:2] == b"PK"
    data = _xlsx(
        [
            ["Марка", "Модель", "Год выпуска", "Пробег", "Цена", "Город", "КПП", "Привод", "VIN"],
            ["Тойота", "Камри", 2019, "85 000 км", "2 450 000 ₽", "Казань", "АКПП", "передний", "XW7BF4FK10S123456"],
            ["Hyundai", "Solaris", 2017, 120000, 950000, "СПб", "механика", "передний", ""],
            ["Kia", "Rio", "двадцатый", 50000, 1000000, "Москва", "автомат", "", ""],  # bad year
            ["Lada", "Vesta", 2020, 40000, "", "Москва", "робот", "", ""],  # no price
            ["Lada", "Granta", 2021, 30000, 800000, "Москва", "телепорт", "", ""],  # unknown gearbox
        ]
    )
    r = await client.post(f"{API}/listings/import", files={"file": ("cars.xlsx", data)})
    assert r.status_code == 202, r.text
    job = r.json()
    assert job["status"] == "done"
    assert job["total_rows"] == 5
    assert job["created_count"] == 2
    assert job["failed_count"] == 3
    assert {e["row"] for e in job["errors"]} == {4, 5, 6}
    assert any("телепорт" in e["message"] for e in job["errors"])
    mine = await _search(client, filters={"scope": "mine"}, sort="price_desc")
    assert [c["model"] for c in mine["items"]] == ["Camry", "Solaris"]
    assert mine["items"][1]["city"] == "Санкт-Петербург"
    # Re-upload with a new price updates the same car and records the price history.
    data2 = _xlsx([["Марка", "Модель", "Год", "Цена", "VIN"], ["Toyota", "Camry", 2019, 2390000, "XW7BF4FK10S123456"]])
    job2 = (await client.post(f"{API}/listings/import", files={"file": ("cars2.xlsx", data2)})).json()
    assert job2["updated_count"] == 1 or job2["created_count"] == 1
    assert len((await client.get(f"{API}/listings/import")).json()) == 2


async def test_import_csv_cp1251_and_bad_files(client: Client) -> None:
    await signup(client, "csv@example.com")
    csv_text = "Марка;Модель;Год;Пробег;Цена;Город\nKia;Rio;2018;70000;1100000;Казань\n"
    r = await client.post(f"{API}/listings/import", files={"file": ("cars.csv", csv_text.encode("cp1251"))})
    assert r.status_code == 202, r.text
    assert r.json()["created_count"] == 1
    bad = await client.post(f"{API}/listings/import", files={"file": ("virus.xlsx", b"MZ\x90\x00 not excel")})
    assert bad.status_code == 400
    assert bad.json()["code"] == "bad_file"
    nocols = await client.post(f"{API}/listings/import", files={"file": ("x.csv", "Цвет;Руль\nбелый;левый\n".encode())})
    assert nocols.status_code == 400


async def test_import_respects_free_quota(client: Client) -> None:
    await signup(client, "q@example.com")
    rows = [["Марка", "Модель", "Год", "Пробег", "Цена"]] + [
        ["Kia", "Rio", 2018, 10000 + i * 1000, 1000000 + i] for i in range(8)
    ]
    job = (await client.post(f"{API}/listings/import", files={"file": ("q.xlsx", _xlsx(rows))})).json()
    assert job["created_count"] == 5
    assert job["skipped_quota"] == 3


async def test_admin_sources_status(client: Client, demo: None) -> None:
    sources = {s["key"]: s for s in (await client.get(f"{API}/admin/sources")).json()}
    assert sources["demo"]["status"] == "active"
    assert sources["demo"]["jobs"][0]["created_count"] == 400
    assert sources["torgi_gov"]["status"] == "not_configured"
    public = {s["key"] for s in (await client.get(f"{API}/sources")).json()}
    assert public == {"demo", "torgi_gov"}  # private sources (manual, import) are not listed


async def test_admin_endpoints_require_admin(client: Client) -> None:
    await signup(client, "user@example.com")
    assert (await client.get(f"{API}/admin/sources")).status_code == 403
    assert (await client.post(f"{API}/admin/sources/demo/sync")).status_code == 403
