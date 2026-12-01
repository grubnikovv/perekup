"""Run a source synchronization now.

docker compose exec api python -m app.cli.sync_source demo
python -m app.cli.sync_source demo --if-empty   # used on start: fill the sandbox once
"""

import argparse
import asyncio

import app.db_models  # noqa: F401
from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker


async def main(key: str, if_empty: bool) -> None:
    from sqlalchemy import func, select

    from app.modules.listings.public import Listing
    from app.modules.sources.public import get_source
    from app.modules.sources.sync import run_sync

    async with get_sessionmaker()() as session:
        if key == "demo" and not get_settings().demo_mode_enabled:
            print("демо-режим выключен (DEMO_MODE_ENABLED=false)")
            return
        if if_empty:
            src = await get_source(session, key)
            n = await session.scalar(select(func.count()).select_from(Listing).where(Listing.source_id == src.id))
            if n:
                print(f"{key}: уже есть {n} объявлений, пропускаю")
                return
        job = await run_sync(session, key, triggered_by="admin")
        await session.commit()
        print(
            f"{key}: {job.status}, получено {job.received_count}, новых {job.created_count}, ошибок {job.error_count}"
        )
    await dispose_engine()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("key")
    p.add_argument("--if-empty", action="store_true")
    a = p.parse_args()
    asyncio.run(main(a.key, a.if_empty))
