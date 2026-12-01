from enum import StrEnum


def check_in(column: str, enum: type[StrEnum]) -> str:
    """SQL CHECK expression for a TEXT column restricted to enum values."""
    values = ", ".join(f"'{v.value}'" for v in enum)
    return f"{column} IN ({values})"
