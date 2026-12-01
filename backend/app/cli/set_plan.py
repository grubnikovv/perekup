"""Give a user a plan until online payments exist (stage 9).

docker compose exec api python -m app.cli.set_plan 4829137 PRO --days 30
docker compose exec api python -m app.cli.set_plan user@example.com BUSINESS      # бессрочно
"""

import argparse
import asyncio
from datetime import UTC, datetime, timedelta

import app.db_models  # noqa: F401
from app.core.db import dispose_engine, get_sessionmaker
from app.modules.subscriptions.public import assign_plan
from app.modules.users.public import find_user


async def main(user_ref: str, code: str, days: int | None) -> int:
    async with get_sessionmaker()() as session:
        user = await find_user(session, user_ref)
        if user is None:
            print(f"Пользователь {user_ref} не найден")
            return 1
        until = datetime.now(UTC) + timedelta(days=days) if days else None
        await assign_plan(session, user.id, code.upper(), period_end=until)
        await session.commit()
        suffix = f" до {until:%d.%m.%Y}" if until else " бессрочно"
        print(f"{user.email} (ID {user.public_id}): тариф {code.upper()}{suffix}")
    await dispose_engine()
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("user", help="ID пользователя или email")
    parser.add_argument("plan", choices=["FREE", "START", "PRO", "BUSINESS", "free", "start", "pro", "business"])
    parser.add_argument("--days", type=int, default=None, help="срок в днях (по умолчанию бессрочно)")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.user, args.plan, args.days)))
