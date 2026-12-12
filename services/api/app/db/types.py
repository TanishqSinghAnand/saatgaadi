"""Portable column types.

`Geo` maps to PostGIS ``geography(<TYPE>,4326)`` on PostgreSQL (with GIST indexes
created by the migration) and to plain TEXT (WKT) on SQLite, which keeps the unit
tests dependency-free. Values are written as EWKT; lat/lng float columns stay the
source of truth for application logic, the geography column powers spatial SQL.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.types import TypeDecorator, UserDefinedType

JSONType = JSON().with_variant(JSONB(), "postgresql")


class UTCDateTime(TypeDecorator[datetime]):
    """Timezone-aware UTC datetimes on every backend (SQLite drops tzinfo)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class _PgGeography(UserDefinedType[str]):
    cache_ok = True

    def __init__(self, geom_type: str = "POINT") -> None:
        self.geom_type = geom_type

    def get_col_spec(self, **kw: Any) -> str:
        return f"geography({self.geom_type},4326)"


class geog_from_text(FunctionElement[Any]):
    inherit_cache = True
    name = "geog_from_text"


class geog_as_text(FunctionElement[Any]):
    inherit_cache = True
    name = "geog_as_text"


@compiles(geog_from_text)
def _gft_default(element: Any, compiler: Any, **kw: Any) -> str:
    return compiler.process(element.clauses, **kw)


@compiles(geog_from_text, "postgresql")
def _gft_pg(element: Any, compiler: Any, **kw: Any) -> str:
    return f"ST_GeogFromText({compiler.process(element.clauses, **kw)})"


@compiles(geog_as_text)
def _gat_default(element: Any, compiler: Any, **kw: Any) -> str:
    return compiler.process(element.clauses, **kw)


@compiles(geog_as_text, "postgresql")
def _gat_pg(element: Any, compiler: Any, **kw: Any) -> str:
    return f"ST_AsText({compiler.process(element.clauses, **kw)})"


class Geo(TypeDecorator[str]):
    impl = Text
    cache_ok = True

    def __init__(self, geom_type: str = "POINT") -> None:
        super().__init__()
        self.geom_type = geom_type

    def __repr__(self) -> str:  # used by Alembic autogenerate
        return f"Geo({self.geom_type!r})"

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(_PgGeography(self.geom_type))
        return dialect.type_descriptor(Text())

    def bind_expression(self, bindvalue: Any) -> Any:
        return geog_from_text(bindvalue)

    def column_expression(self, col: Any) -> Any:
        return geog_as_text(col)


def point_wkt(lat: float | None, lng: float | None) -> str | None:
    if lat is None or lng is None:
        return None
    return f"SRID=4326;POINT({lng:.6f} {lat:.6f})"


def polygon_wkt(rings: list[list[list[float]]] | None) -> str | None:
    """GeoJSON polygon coordinates ([[ [lng, lat], ... ]]) -> EWKT."""
    if not rings:
        return None
    parts = []
    for ring in rings:
        pts = list(ring)
        if pts and pts[0] != pts[-1]:
            pts.append(pts[0])
        parts.append("(" + ", ".join(f"{p[0]:.6f} {p[1]:.6f}" for p in pts) + ")")
    return f"SRID=4326;POLYGON({', '.join(parts)})"


def multipolygon_wkt(polygons: list[list[list[list[float]]]] | None) -> str | None:
    if not polygons:
        return None
    polys = []
    for rings in polygons:
        parts = []
        for ring in rings:
            pts = list(ring)
            if pts and pts[0] != pts[-1]:
                pts.append(pts[0])
            parts.append("(" + ", ".join(f"{p[0]:.6f} {p[1]:.6f}" for p in pts) + ")")
        polys.append("(" + ", ".join(parts) + ")")
    return f"SRID=4326;MULTIPOLYGON({', '.join(polys)})"


def linestring_wkt(points: list[tuple[float, float]] | None) -> str | None:
    """points as (lat, lng) tuples."""
    if not points or len(points) < 2:
        return None
    return "SRID=4326;LINESTRING(" + ", ".join(f"{lng:.6f} {lat:.6f}" for lat, lng in points) + ")"
