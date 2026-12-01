"""Assign a plan to a user until online payments exist (stage 9).

docker compose exec api python -m app.cli.set_plan user@example.com BUSINESS
"""

import asyncio
import sys

from sqlalchemy import select

from app.core.db import dispose_engine, get_sessionmaker
from app.modules.subscriptions.public import assign_plan
from app.modules.users.public import User


async def main(email: str, code: str) -> int:
    async with get_sessionmaker()() as session:
        user = await session.scalar(select(User).where(User.email == email))
        if user is None:
            print(f"Пользователь {email} не найден")
            return 1
        await assign_plan(session, user.id, code.upper())
        await session.commit()
        print(f"{email}: тариф {code.upper()} назначен")
    await dispose_engine()
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2])))
