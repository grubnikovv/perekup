"""Money and percent primitives. Floats are forbidden for any monetary value (ТЗ 17, 25.2)."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

KOPECK = Decimal("0.01")
RATE_STEP = Decimal("0.0001")
MAX_MONEY = Decimal("999999999999.99")  # NUMERIC(14, 2)


class MoneyError(ValueError):
    pass


def _to_decimal(value: object) -> Decimal:
    if isinstance(value, bool | float):
        raise MoneyError("float/bool values are not allowed for money; use str, int or Decimal")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int | str):
        try:
            result = Decimal(value)
        except InvalidOperation as exc:
            raise MoneyError(f"invalid money value: {value!r}") from exc
    else:
        raise MoneyError(f"unsupported money type: {type(value).__name__}")
    if not result.is_finite():
        raise MoneyError("money must be finite")
    return result


def money(value: object) -> Decimal:
    """Normalize a value to rubles with kopecks (ROUND_HALF_UP), within NUMERIC(14, 2)."""
    result = _to_decimal(value).quantize(KOPECK, rounding=ROUND_HALF_UP)
    if abs(result) > MAX_MONEY:
        raise MoneyError("money value exceeds NUMERIC(14, 2)")
    return result


def rate(value: object) -> Decimal:
    """Normalize a fraction (0.2200 = 22%) to 4 decimal places."""
    return _to_decimal(value).quantize(RATE_STEP, rounding=ROUND_HALF_UP)


def percent_of(amount: object, fraction: object) -> Decimal:
    return money(_to_decimal(amount) * _to_decimal(fraction))
