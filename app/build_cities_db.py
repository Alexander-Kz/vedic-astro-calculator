#!/usr/bin/env python3
"""
Build the cities SQLite database from GeoNames data.

Downloads cities15000.zip from GeoNames, parses the TSV,
and builds an FTS5-indexed SQLite database for fast city search.

Usage:
    python app/build_cities_db.py

Output:
    app/data/cities.db (~8-10 MB)
"""

import csv
import io
import os
import sqlite3
import sys
import urllib.request
import zipfile
from pathlib import Path

GEONAMES_URL = "https://download.geonames.org/export/dump/cities15000.zip"
TSV_FILENAME = "cities15000.txt"

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "data" / "cities.db"

# CIS country codes (for prioritizing in search results)
CIS_CODES = {"RU", "UA", "BY", "KZ", "UZ", "TJ", "KG", "TM", "AZ", "AM", "GE", "MD"}

# GeoNames TSV column indices (see readme.txt at geonames.org)
COL_GEONAMEID = 0
COL_NAME = 1
COL_ASCIINAME = 2
COL_ALTERNATENAMES = 3
COL_LATITUDE = 4
COL_LONGITUDE = 5
COL_COUNTRY_CODE = 8
COL_POPULATION = 14
COL_TIMEZONE = 17


def download_geonames():
    """Download and extract cities15000.txt, return as string."""
    print(f"Downloading {GEONAMES_URL} ...")
    response = urllib.request.urlopen(GEONAMES_URL)
    data = response.read()
    print(f"  Downloaded {len(data) / 1024 / 1024:.1f} MB")

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        with zf.open(TSV_FILENAME) as f:
            text = f.read().decode("utf-8")
    print(f"  Extracted {TSV_FILENAME} ({len(text) / 1024 / 1024:.1f} MB)")
    return text


def build_database(tsv_text):
    """Parse TSV and build SQLite database with FTS5."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    # Main table
    cur.execute("""
        CREATE TABLE cities (
            geonameid INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            asciiname TEXT,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            country_code TEXT,
            population INTEGER DEFAULT 0,
            timezone TEXT,
            is_cis INTEGER DEFAULT 0
        )
    """)

    # FTS5 virtual table for full-text search (name + asciiname + alternate names)
    cur.execute("""
        CREATE VIRTUAL TABLE cities_fts USING fts5(
            name, asciiname, alternatenames,
            content='',
            tokenize='unicode61'
        )
    """)

    # Parse TSV
    reader = csv.reader(io.StringIO(tsv_text), delimiter="\t", quoting=csv.QUOTE_NONE)
    cities_rows = []
    fts_rows = []
    count = 0

    for row in reader:
        if len(row) < 18:
            continue
        try:
            gid = int(row[COL_GEONAMEID])
            name = row[COL_NAME]
            asciiname = row[COL_ASCIINAME]
            alternatenames = row[COL_ALTERNATENAMES]
            lat = float(row[COL_LATITUDE])
            lon = float(row[COL_LONGITUDE])
            cc = row[COL_COUNTRY_CODE]
            pop = int(row[COL_POPULATION]) if row[COL_POPULATION] else 0
            tz = row[COL_TIMEZONE]
            is_cis = 1 if cc in CIS_CODES else 0

            cities_rows.append((gid, name, asciiname, lat, lon, cc, pop, tz, is_cis))
            fts_rows.append((gid, name, asciiname, alternatenames))
            count += 1
        except (ValueError, IndexError):
            continue

    # Bulk insert
    cur.executemany(
        "INSERT INTO cities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        cities_rows,
    )
    cur.executemany(
        "INSERT INTO cities_fts(rowid, name, asciiname, alternatenames) VALUES (?, ?, ?, ?)",
        fts_rows,
    )

    # Index for sorting
    cur.execute("CREATE INDEX idx_cities_population ON cities(population DESC)")
    cur.execute("CREATE INDEX idx_cities_country ON cities(country_code)")

    conn.commit()
    conn.close()

    db_size = DB_PATH.stat().st_size / 1024 / 1024
    print(f"\nDone! {count:,} cities → {DB_PATH} ({db_size:.1f} MB)")


def main():
    tsv_text = download_geonames()
    build_database(tsv_text)

    # Quick test
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    print("\n--- Quick test ---")
    # Search for Moscow
    cur.execute("""
        SELECT c.* FROM cities_fts fts
        JOIN cities c ON c.geonameid = fts.rowid
        WHERE cities_fts MATCH '"Москва"*'
        ORDER BY c.is_cis DESC, c.population DESC
        LIMIT 3
    """)
    for row in cur.fetchall():
        print(f"  {row['name']}, {row['country_code']} — pop: {row['population']:,} — tz: {row['timezone']}")

    # Search for London
    cur.execute("""
        SELECT c.* FROM cities_fts fts
        JOIN cities c ON c.geonameid = fts.rowid
        WHERE cities_fts MATCH '"London"*'
        ORDER BY c.is_cis DESC, c.population DESC
        LIMIT 3
    """)
    for row in cur.fetchall():
        print(f"  {row['name']}, {row['country_code']} — pop: {row['population']:,} — tz: {row['timezone']}")

    # Stats
    cur.execute("SELECT COUNT(*) FROM cities")
    total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM cities WHERE is_cis = 1")
    cis = cur.fetchone()[0]
    print(f"\nTotal: {total:,} cities | CIS: {cis:,}")

    conn.close()


if __name__ == "__main__":
    main()
