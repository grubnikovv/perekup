"""Load reference data (vehicle catalog, regions, cities). Safe to run on every start.

docker compose exec api python -m app.cli.seed_reference
"""

import asyncio

from app.core.db import dispose_engine, get_sessionmaker
from app.modules.catalog.seed import seed_catalog, seed_geo


async def main() -> None:
    async with get_sessionmaker()() as session:
        geo = await seed_geo(session)
        catalog = await seed_catalog(session)
        await session.commit()
    await dispose_engine()
    print(f"справочники загружены: {geo} {catalog}")


if __name__ == "__main__":
    asyncio.run(main())
