"""Make a user an administrator (owner of the platform).

docker compose exec api python -m app.cli.make_admin you@example.com
"""

import asyncio
import sys

import app.db_models  # noqa: F401
from app.core.db import dispose_engine, get_sessionmaker
from app.modules.users.public import UserRole, find_user


async def main(user_ref: str) -> int:
    async with get_sessionmaker()() as session:
        user = await find_user(session, user_ref)
        if user is None:
            print(f"Пользователь {user_ref} не найден")
            return 1
        user.role = UserRole.ADMIN
        await session.commit()
        print(f"{user.email} (ID {user.public_id}) теперь администратор")
    await dispose_engine()
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(asyncio.run(main(sys.argv[1])))
