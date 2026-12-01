"""Rework plan limits: the free plan is a trial, not a free source of ready deals.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-01
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Owner decision: on FREE nobody can earn on deals the platform found.
#  - platform_deals: full access to platform-found listings (price, profit, max buy price, risks,
#    link to the original and seller). FREE sees them only as a teaser (blurred, counts and total profit).
#  - own_cars_per_month: full analysis of cars the user adds himself — the "it works" moment.
#  - trial_days (START): one-time free trial of the paid plan per account.
#  - fresh_delay_hours: kept for future tuning; 0 everywhere platform deals are open.
# null = unlimited.
_COMMON_PAID = {
    "platform_deals": True,
    "deals_teaser": True,
    "price_history": True,
    "auctions_calculator": True,
    "alerts": True,
    "instant_alerts": True,
}
NEW = {
    "FREE": {
        "description": "Попробуйте анализ на своих машинах. Найденные платформой выгодные варианты — на платных тарифах.",
        "features": {
            "platform_deals": False,
            "deals_teaser": True,
            "price_history": False,
            "auctions_calculator": False,
            "alerts": False,
            "instant_alerts": False,
            "auto_deep_analysis": False,
            "export": False,
            "teams": False,
        },
        "limits": {
            "own_cars_per_month": 5,
            "saved_searches": 0,
            "photo_ai_per_month": 1,
            "vehicle_checks_per_month": 0,
            "favorites": 0,
            "deals": 3,
            "cost_profiles": 1,
            "seats": 1,
            "fresh_delay_hours": None,
        },
    },
    "START": {
        "description": "Все найденные выгодные машины с прибылью и ссылкой на продавца, мгновенные уведомления.",
        "features": {**_COMMON_PAID, "auto_deep_analysis": False, "export": False, "teams": False},
        "limits": {
            "own_cars_per_month": 30,
            "saved_searches": 5,
            "photo_ai_per_month": 20,
            "vehicle_checks_per_month": 0,
            "favorites": 300,
            "deals": None,
            "cost_profiles": 3,
            "seats": 1,
            "fresh_delay_hours": 0,
            "trial_days": 3,
        },
    },
    "PRO": {
        "description": "Для профессионалов: автоматический глубокий анализ лучших вариантов и проверки истории.",
        "features": {**_COMMON_PAID, "auto_deep_analysis": True, "export": True, "teams": False},
        "limits": {
            "own_cars_per_month": None,
            "saved_searches": 20,
            "photo_ai_per_month": 100,
            "vehicle_checks_per_month": 10,
            "favorites": None,
            "deals": None,
            "cost_profiles": 10,
            "seats": 1,
            "fresh_delay_hours": 0,
        },
    },
    "BUSINESS": {
        "description": "Для команд и дилеров: сотрудники, роли, общие списки и сделки.",
        "features": {**_COMMON_PAID, "auto_deep_analysis": True, "export": True, "teams": True},
        "limits": {
            "own_cars_per_month": None,
            "saved_searches": 60,
            "photo_ai_per_month": 300,
            "vehicle_checks_per_month": 40,
            "favorites": None,
            "deals": None,
            "cost_profiles": None,
            "seats": 5,
            "fresh_delay_hours": 0,
        },
    },
}


def _apply(plans: dict[str, dict[str, object]]) -> None:
    conn = op.get_bind()
    for code, p in plans.items():
        conn.execute(
            sa.text(
                "UPDATE plans SET description = :d, features = CAST(:f AS jsonb), limits = CAST(:l AS jsonb), "
                "updated_at = now() WHERE code = :c"
            ),
            {"d": p["description"], "f": json.dumps(p["features"]), "l": json.dumps(p["limits"]), "c": code},
        )


def upgrade() -> None:
    _apply(NEW)


def downgrade() -> None:
    # Restore the plan set from migration 0002.
    from importlib import import_module

    prev = import_module("migrations.versions.20261201_0002_plans_and_subscriptions")
    _apply({p["code"]: p for p in prev.PLANS})
