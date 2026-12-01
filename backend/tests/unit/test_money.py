from decimal import Decimal

import pytest

from app.core.money import MoneyError, money, percent_of, rate


def test_money_rounds_half_up_to_kopecks() -> None:
    assert money("10.005") == Decimal("10.01")
    assert money("10.004") == Decimal("10.00")
    assert money("-10.005") == Decimal("-10.01")
    assert money(1_250_000) == Decimal("1250000.00")


def test_money_rejects_float_and_bool() -> None:
    with pytest.raises(MoneyError):
        money(0.1)
    with pytest.raises(MoneyError):
        money(True)


def test_money_rejects_garbage_and_overflow() -> None:
    for bad in ("abc", "NaN", "Infinity", "1000000000000.00"):
        with pytest.raises(MoneyError):
            money(bad)


def test_percent_and_rate_are_exact() -> None:
    assert rate("0.22") == Decimal("0.2200")
    assert percent_of("1000000", "0.035") == Decimal("35000.00")
    # Classic float trap: 0.1 + 0.2 must be exactly 0.30
    assert money(Decimal("0.1") + Decimal("0.2")) == Decimal("0.30")
