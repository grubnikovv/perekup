"""Minimal PostGIS geography type (avoids an extra dependency).

Coordinates are stored as plain lat/lon NUMERIC columns; the `geo` column is a STORED generated
geography(Point, 4326) computed by Postgres, indexed with GiST and used by ST_DWithin radius search.
"""

from typing import Any

from sqlalchemy import Computed
from sqlalchemy.types import UserDefinedType


class Geography(UserDefinedType[Any]):
    cache_ok = True

    def get_col_spec(self, **_: Any) -> str:
        return "geography(Point, 4326)"


def geo_point_computed(lat: str = "lat", lon: str = "lon") -> Computed:
    return Computed(
        f"CASE WHEN {lat} IS NULL OR {lon} IS NULL THEN NULL "
        f"ELSE ST_SetSRID(ST_MakePoint({lon}::float8, {lat}::float8), 4326)::geography END",
        persisted=True,
    )
