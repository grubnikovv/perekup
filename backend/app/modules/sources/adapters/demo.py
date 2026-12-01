"""Sandbox dataset (ТЗ 2.2): clearly synthetic listings, is_demo=true, shown with a banner.

Deterministic (seeded) so tests and screenshots are stable. Prices follow a simple depreciation model
around a typical market price per model; ~12% of cars are priced well below it so the "deals" feed
has something to show. Never mixed with real data: separate source, excluded when demo mode is off.
"""

import random
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.config import get_settings
from app.modules.sources.adapters.base import SourceAdapter
from app.modules.sources.contract import RawListing
from app.modules.sources.models import SourceType

# (make, model, typical price of a 3-year-old car in ₽, years available)
MODELS: list[tuple[str, str, int, tuple[int, int]]] = [
    ("Lada", "Granta", 900_000, (2014, 2024)),
    ("Lada", "Vesta", 1_250_000, (2016, 2024)),
    ("Lada", "Niva Legend", 950_000, (2012, 2024)),
    ("Lada", "Largus", 1_150_000, (2013, 2023)),
    ("Kia", "Rio", 1_450_000, (2012, 2023)),
    ("Kia", "Sportage", 2_700_000, (2011, 2023)),
    ("Kia", "Ceed", 1_750_000, (2013, 2023)),
    ("Hyundai", "Solaris", 1_400_000, (2011, 2022)),
    ("Hyundai", "Creta", 2_050_000, (2016, 2023)),
    ("Hyundai", "Tucson", 2_650_000, (2016, 2023)),
    ("Toyota", "Camry", 3_100_000, (2012, 2023)),
    ("Toyota", "RAV4", 3_300_000, (2013, 2023)),
    ("Toyota", "Corolla", 2_050_000, (2014, 2023)),
    ("Toyota", "Land Cruiser Prado", 5_400_000, (2010, 2023)),
    ("Volkswagen", "Polo", 1_450_000, (2011, 2023)),
    ("Volkswagen", "Tiguan", 2_900_000, (2012, 2023)),
    ("Skoda", "Octavia", 2_000_000, (2013, 2023)),
    ("Skoda", "Rapid", 1_400_000, (2014, 2023)),
    ("Skoda", "Kodiaq", 3_200_000, (2017, 2023)),
    ("Renault", "Logan", 950_000, (2014, 2022)),
    ("Renault", "Duster", 1_550_000, (2012, 2023)),
    ("Renault", "Arkana", 1_900_000, (2019, 2022)),
    ("Nissan", "Qashqai", 2_100_000, (2011, 2021)),
    ("Nissan", "X-Trail", 2_450_000, (2011, 2022)),
    ("Mazda", "CX-5", 2_900_000, (2013, 2023)),
    ("Mitsubishi", "Outlander", 2_500_000, (2013, 2022)),
    ("Haval", "Jolion", 2_000_000, (2021, 2024)),
    ("Chery", "Tiggo 7 Pro", 2_100_000, (2020, 2024)),
    ("Geely", "Coolray", 1_950_000, (2020, 2024)),
    ("BMW", "X5", 6_500_000, (2014, 2023)),
    ("Mercedes-Benz", "E-Class", 4_800_000, (2013, 2023)),
    ("Audi", "A6", 3_900_000, (2012, 2023)),
]
CITIES = [
    ("Москва", 30),
    ("Санкт-Петербург", 14),
    ("Казань", 6),
    ("Екатеринбург", 6),
    ("Новосибирск", 5),
    ("Краснодар", 6),
    ("Нижний Новгород", 5),
    ("Ростов-на-Дону", 5),
    ("Самара", 4),
    ("Воронеж", 4),
    ("Химки", 3),
    ("Подольск", 3),
    ("Тула", 3),
    ("Уфа", 4),
    ("Челябинск", 4),
    ("Пермь", 3),
    ("Тюмень", 3),
]
COLORS = ["белый", "чёрный", "серый", "серебристый", "синий", "красный", "коричневый"]
TRANSMISSIONS = ["automatic", "automatic", "manual", "robot", "cvt"]
SELLERS = ["owner", "owner", "owner", "probable_reseller", "dealer"]


def _price(base: int, age: int, mileage: int, rng: random.Random) -> int:
    value = base * (0.88 ** (age - 3)) * (1 - min(mileage, 300_000) / 1_500_000) * rng.uniform(0.93, 1.08)
    return max(150_000, int(round(value, -4)))


def generate(count: int = 400, seed: int = 2026) -> list[RawListing]:
    rng = random.Random(seed)  # noqa: S311 (synthetic demo data, not security)
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    cities = [c for c, w in CITIES for _ in range(w)]
    out = []
    for i in range(count):
        make, model, base, (y0, y1) = rng.choice(MODELS)
        year = rng.randint(y0, y1)
        age = max(0, now.year - year)
        mileage = max(1000, int(rng.gauss(17_000 * max(age, 0.3), 9_000)) // 1000 * 1000)
        price = _price(base, age, mileage, rng)
        is_deal = rng.random() < 0.12
        if is_deal:
            price = int(round(price * rng.uniform(0.72, 0.85), -4))
        out.append(
            RawListing(
                external_id=f"demo-{i:04d}",
                source_url=None,  # demo data has no original listing
                make=make,
                model=model,
                year=year,
                mileage=mileage,
                price=Decimal(price),
                transmission=rng.choice(TRANSMISSIONS),
                engine_type=rng.choice(["petrol"] * 6 + ["diesel", "hybrid"]),
                color=rng.choice(COLORS),
                city=rng.choice(cities),
                owners_count=rng.randint(1, 4),
                seller_type=rng.choice(SELLERS),
                condition_status=rng.choice(["no_damage"] * 5 + ["cosmetic", "cosmetic", "accident", "unknown"]),
                description="Демонстрационное объявление. Машина и продавец не существуют.",
                published_at=now - timedelta(hours=rng.randint(1, 24 * 21)),
                extra={"demo_deal": is_deal},
            )
        )
    return out


class DemoAdapter(SourceAdapter):
    key = "demo"
    name = "Демо-данные (ненастоящие объявления)"
    source_type = SourceType.DEMO
    is_demo = True
    full_snapshot = True

    def is_configured(self) -> bool:
        return get_settings().demo_mode_enabled

    async def fetch(self, since: datetime | None) -> AsyncIterator[RawListing]:
        for item in generate():
            yield item
