"""
astro_geo.py — Local city search + historical timezone for astrology.

Dependencies:
    pip install timezonefinder

Usage:
    from app.astro_geo import AstroGeo

    geo = AstroGeo()
    results = geo.search("Москва")
    city = results[0]

    info = geo.get_birth_time_info(
        latitude=city['latitude'], longitude=city['longitude'],
        year=1994, month=10, day=27, hour=4, minute=0,
    )
    # → {'tz_name': 'Europe/Moscow', 'utc_offset_str': '+03:00', ...}
"""

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from timezonefinder import TimezoneFinder

# Resolve data directory (works both in dev and PyInstaller bundle)
if getattr(sys, "frozen", False):
    _DATA_DIR = Path(sys._MEIPASS) / "data"
else:
    _DATA_DIR = Path(__file__).resolve().parent / "data"

DEFAULT_DB_PATH = _DATA_DIR / "cities.db"


class AstroGeo:
    """
    Unified interface: city search → coordinates → timezone → UTC offset.
    Fully offline, no internet needed.
    """

    def __init__(self, db_path: str = None):
        path = Path(db_path) if db_path else DEFAULT_DB_PATH
        if not path.exists():
            raise FileNotFoundError(
                f"City database not found: {path}\n"
                "Run: python app/build_cities_db.py"
            )
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self._tf = TimezoneFinder(in_memory=True)

    def close(self):
        self.conn.close()

    # ── City search ──────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        limit: int = 20,
        country_code: str = None,
        cis_first: bool = True,
    ) -> list[dict]:
        """
        Search cities by name (supports Cyrillic and Latin, prefix match).

        Args:
            query:        Search query ("Москва", "Tashkent", etc.)
            limit:        Max results
            country_code: Filter by country ("RU", "UA", "KZ", ...)
            cis_first:    If True, CIS cities appear first

        Returns:
            List of dicts with: geonameid, name, asciiname,
            latitude, longitude, country_code, population, timezone, is_cis
        """
        cur = self.conn.cursor()
        fts_query = query.strip().replace('"', '""')
        if not fts_query:
            return []
        fts_query = f'"{fts_query}"*'

        if country_code:
            sql = """
                SELECT c.*
                FROM cities_fts fts
                JOIN cities c ON c.geonameid = fts.rowid
                WHERE cities_fts MATCH ?
                  AND c.country_code = ?
                ORDER BY c.population DESC
                LIMIT ?
            """
            cur.execute(sql, (fts_query, country_code.upper(), limit))
        elif cis_first:
            sql = """
                SELECT c.*
                FROM cities_fts fts
                JOIN cities c ON c.geonameid = fts.rowid
                WHERE cities_fts MATCH ?
                ORDER BY c.is_cis DESC, c.population DESC
                LIMIT ?
            """
            cur.execute(sql, (fts_query, limit))
        else:
            sql = """
                SELECT c.*
                FROM cities_fts fts
                JOIN cities c ON c.geonameid = fts.rowid
                WHERE cities_fts MATCH ?
                ORDER BY c.population DESC
                LIMIT ?
            """
            cur.execute(sql, (fts_query, limit))

        return [dict(row) for row in cur.fetchall()]

    def get_city_by_id(self, geonameid: int) -> Optional[dict]:
        """Get a city by GeoNames ID."""
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM cities WHERE geonameid = ?", (geonameid,))
        row = cur.fetchone()
        return dict(row) if row else None

    # ── Timezone ─────────────────────────────────────────────────────────

    def get_timezone_name(self, latitude: float, longitude: float) -> str:
        """
        Determine IANA timezone from coordinates (offline).
        Returns e.g. 'Europe/Moscow', 'Asia/Tashkent'.
        """
        tz_name = self._tf.timezone_at(lng=longitude, lat=latitude)
        if tz_name is None:
            raise ValueError(
                f"Cannot determine timezone for ({latitude}, {longitude}). "
                "Possibly ocean coordinates."
            )
        return tz_name

    def get_utc_offset(
        self,
        tz_name: str,
        year: int, month: int, day: int,
        hour: int = 12, minute: int = 0,
    ) -> dict:
        """
        Compute exact UTC offset for a timezone on a specific date.
        Accounts for ALL historical changes: decree time, DST reforms, etc.

        Returns:
            {
                'utc_offset_seconds': int,
                'utc_offset_hours': float,
                'utc_offset_str': '+03:00',
                'dst_active': bool,
                'tz_abbreviation': 'MSK',
            }
        """
        tz = ZoneInfo(tz_name)
        dt = datetime(year, month, day, hour, minute, tzinfo=tz)

        offset = dt.utcoffset()
        offset_seconds = int(offset.total_seconds())
        offset_hours = offset_seconds / 3600

        sign = "+" if offset_seconds >= 0 else "-"
        abs_seconds = abs(offset_seconds)
        h, m = divmod(abs_seconds // 60, 60)
        offset_str = f"{sign}{h:02d}:{m:02d}"

        dst = dt.dst()
        dst_active = dst is not None and dst.total_seconds() > 0
        tz_abbr = dt.tzname() or ""

        return {
            "utc_offset_seconds": offset_seconds,
            "utc_offset_hours": offset_hours,
            "utc_offset_str": offset_str,
            "dst_active": dst_active,
            "tz_abbreviation": tz_abbr,
        }

    # ── All-in-one ───────────────────────────────────────────────────────

    def get_birth_time_info(
        self,
        latitude: float,
        longitude: float,
        year: int, month: int, day: int,
        hour: int = 12, minute: int = 0, second: int = 0,
        tz_name: str = None,
    ) -> dict:
        """
        Full birth time calculation: coordinates + date → everything needed.

        Args:
            latitude, longitude: Birth place GPS coordinates
            year, month, day:    Birth date
            hour, minute, second: Birth time (LOCAL)
            tz_name:             IANA timezone (auto-detected if None)

        Returns:
            {
                'tz_name': 'Europe/Moscow',
                'utc_offset_hours': 3.0,
                'utc_offset_str': '+03:00',
                'dst_active': False,
                'tz_abbreviation': 'MSK',
                'local_dt': datetime(...),
                'utc_dt': datetime(..., UTC),
                'julian_day': float,
                'latitude': float,
                'longitude': float,
                'reliability': 'high' | 'medium' | 'low',
            }
        """
        if tz_name is None:
            tz_name = self.get_timezone_name(latitude, longitude)

        tz = ZoneInfo(tz_name)
        local_dt = datetime(year, month, day, hour, minute, second, tzinfo=tz)
        utc_dt = local_dt.astimezone(timezone.utc)
        offset_info = self.get_utc_offset(tz_name, year, month, day, hour, minute)
        jd = self._datetime_to_julian_day(utc_dt)

        if year >= 1970:
            reliability = "high"
        elif year >= 1930:
            reliability = "medium"
        else:
            reliability = "low"

        return {
            "tz_name": tz_name,
            "utc_offset_hours": offset_info["utc_offset_hours"],
            "utc_offset_str": offset_info["utc_offset_str"],
            "dst_active": offset_info["dst_active"],
            "tz_abbreviation": offset_info["tz_abbreviation"],
            "local_dt": local_dt,
            "utc_dt": utc_dt,
            "julian_day": jd,
            "latitude": latitude,
            "longitude": longitude,
            "reliability": reliability,
        }

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _datetime_to_julian_day(dt: datetime) -> float:
        """Convert UTC datetime to Julian Day (Meeus algorithm)."""
        y = dt.year
        m = dt.month
        d = dt.day + (dt.hour + dt.minute / 60.0 + dt.second / 3600.0) / 24.0
        if m <= 2:
            y -= 1
            m += 12
        A = int(y / 100)
        B = 2 - A + int(A / 4)
        return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + B - 1524.5

    def format_for_display(self, city: dict) -> str:
        """Format city for display: 'Moscow, RU (10,381,222)'."""
        pop = city.get("population", 0)
        pop_str = f" ({pop:,})" if pop > 0 else ""
        cc = city.get("country_code", "")
        return f"{city['name']}, {cc}{pop_str}"

    def get_stats(self) -> dict:
        """Database statistics."""
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM cities")
        total = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM cities WHERE is_cis = 1")
        cis = cur.fetchone()[0]
        cur.execute("SELECT COUNT(DISTINCT country_code) FROM cities")
        countries = cur.fetchone()[0]
        return {"total_cities": total, "cis_cities": cis, "countries": countries}
