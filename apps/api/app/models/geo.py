"""WGS84 point stored as PostGIS ``geography(Point,4326)``."""

import math
import re
import struct
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Text
from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.elements import BindParameter, ColumnElement
from sqlalchemy.sql.functions import FunctionElement
from sqlalchemy.types import TypeDecorator, TypeEngine, UserDefinedType

_WKT = re.compile(r"POINT\s*\(\s*(\S+)\s+(\S+)\s*\)", re.IGNORECASE)
_EWKB_SRID = 0x20000000
EARTH_RADIUS_M = 6_371_008.8


@dataclass(frozen=True, repr=False)
class GeoPoint:
    lat: float
    lon: float

    def __post_init__(self) -> None:
        if not (math.isfinite(self.lat) and math.isfinite(self.lon)):
            raise ValueError("coordinates must be finite")
        if not (-90 <= self.lat <= 90 and -180 <= self.lon <= 180):
            raise ValueError("coordinates out of range")

    def __repr__(self) -> str:
        return "GeoPoint(<redacted>)"

    def wkt(self) -> str:
        return f"POINT({self.lon!r} {self.lat!r})"


def distance_m(a: GeoPoint, b: GeoPoint) -> float:
    """Great-circle distance; used only by the SQLite test fallback."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    d_lat = lat2 - lat1
    d_lon = math.radians(b.lon - a.lon)
    h = math.sin(d_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(d_lon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


class Geography(UserDefinedType[str]):
    cache_ok = True

    def __init__(self, geometry_type: str = "Point", srid: int | str = 4326) -> None:
        self.geometry_type = geometry_type
        self.srid = int(srid)

    def get_col_spec(self, **_: Any) -> str:
        return f"geography({self.geometry_type},{self.srid})"


# Lets reflection recognise the column so migrations can be compared with the models.
ischema_names["geography"] = Geography


def _parse(value: Any) -> GeoPoint:
    if isinstance(value, memoryview | bytes):
        raw = bytes(value)
    else:
        text = str(value)
        match = _WKT.search(text)
        if match:
            return GeoPoint(lat=float(match.group(2)), lon=float(match.group(1)))
        raw = bytes.fromhex(text)
    order = "<" if raw[0] == 1 else ">"
    (kind,) = struct.unpack_from(f"{order}I", raw, 1)
    offset = 9 if kind & _EWKB_SRID else 5
    lon, lat = struct.unpack_from(f"{order}dd", raw, offset)
    return GeoPoint(lat=lat, lon=lon)


class _AsGeography(FunctionElement[Any]):
    """Sends the WKT parameter as text and converts it to geography on PostgreSQL."""

    inherit_cache = True
    name = "as_geography"


@compiles(_AsGeography)
def _plain(element: _AsGeography, compiler: SQLCompiler, **kw: Any) -> str:
    return compiler.process(element.clauses, **kw)


@compiles(_AsGeography, "postgresql")
def _geography(element: _AsGeography, compiler: SQLCompiler, **kw: Any) -> str:
    (param,) = element.clauses
    rendered = compiler.process(param, **kw).split("::", 1)[0]
    return f"CAST({rendered} AS geography(Point,4326))"


class GeoPointType(TypeDecorator[GeoPoint]):
    """PostGIS geography on PostgreSQL; WKT text on SQLite for local tests."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Geography())
        return dialect.type_descriptor(Text())

    def bind_expression(self, bindvalue: BindParameter[GeoPoint]) -> ColumnElement[Any]:
        return _AsGeography(bindvalue)

    def process_bind_param(self, value: GeoPoint | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        if dialect.name == "postgresql":
            return f"SRID=4326;{value.wkt()}"
        return value.wkt()

    def process_result_value(self, value: Any, dialect: Dialect) -> GeoPoint | None:
        return None if value is None else _parse(value)
