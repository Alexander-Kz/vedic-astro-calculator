#!/usr/bin/env python3
"""
Universal Vedic Astrology Calculator v4 — 100% LOCAL
=====================================================

A comprehensive Vedic (Jyotish) sidereal astrology calculator that runs
entirely locally using the Swiss Ephemeris (pyswisseph). All planetary
positions are sidereal, computed with the True Chitrapaksha ayanamsa
(SE_SIDM_TRUE_CITRA=27), compatible with Jagannatha Hora.

WHAT IT COMPUTES
────────────────
  1. Natal D1 Rashi chart — 9 planets (Sun through Ketu), 12 houses,
     Nakshatra/Pada, retrograde status
  2. Panchanga — Tithi, Nakshatra, Yoga, Karana, day of week, day/night birth
  3. Rasi Chakra — sign lords, Graha Drishti (planetary aspects), planetary
     dignities (exaltation, debilitation, own sign, mooltrikona)
  4. Chara Karakas — Jaimini variable significators (Atmakaraka through
     Darakaraka) based on degree-in-sign
  5. Yogi / AvaYogi / SahaYogi planets
  6. All 16 divisional charts: D2 Hora, D3 Drekkana, D4 Chaturthamsha,
     D7 Saptamamsha, D9 Navamsha, D10 Dashamsha, D12–D60
  7. Vimshottari Dasha — configurable depth 1-5:
       Level 1: Mahadasha (major periods, 6-20 years each)
       Level 2: Antardasha (sub-periods within each Mahadasha)
       Level 3: Pratyantara (sub-sub-periods, ~2-9 months each)
       Level 4: Sookshma (weekly-level, ~1-4 weeks each)
       Level 5: Prana (daily-level, ~1-5 days each)
     Levels 1-2 always cover the full 100-year timeline.
     Levels 3+ are filtered to a date range (default ±3 years from today).
  8. Ashtakavarga — BAV (Bindu Ashtaka Varga) and SAV (Sarvashtakavarga)
     strength scoring using BPHS bindu tables for all 7 planets + Lagna
  9. Yoga detection — 30+ classical planetary combinations (Raja, Dhana,
     Mahapurusha, Gajakesari, Budhaditya, Chandra/Solar yogas, etc.)
 10. Dosha detection — Mangal Dosha, Kaal Sarpa, Grahan, Pitru, Guru Chandal
 11. Bhava Chalit — equal-house midpoint chart showing planets that shift
     between Rasi and Bhava houses
 12. Transits — sign ingresses for slow planets (Jupiter, Saturn, Rahu, Ketu)
     with SAV bindus and natal aspects, plus Sade Sati detection
     (default ±5 years, configurable)
 13. Tajaka Varshaphal — solar return annual charts for every year since birth
 14. Tithi Pravesha — annual tithi return charts (recent years)
 15. Synastry — chart overlay between two people (optional)
 16. Western natal chart — tropical Placidus via Node.js (optional)

OUTPUT
──────
  Results are saved to results_v4/<name>_<date>/raw/ with subfolders:
    main/       — D1 natal, main vargas (D2, D3, D9, D10), dasha, transits
    additional/ — remaining divisional charts, Tajaka, Tithi Pravesha

  Two LLM-optimized Markdown files are generated in the raw/ folder:
    llm_main.md       — natal chart, main vargas, dasha, transits
    llm_additional.md — additional vargas, Tajaka, Tithi Pravesha

CONFIG FILE FORMAT (JSON)
─────────────────────────
  {
    "name": "John Doe",
    "birth_date": "01/01/1990",
    "birth_time": "22:00",
    "timezone": "+03:00",
    "latitude": 55.7558,
    "longitude": 37.6173,
    "city": "Moscow"
  }

USAGE
─────
  # Basic run (dasha depth 2 = Mahadasha + Antardasha)
  python calculate_all_v4.py --config person.json

  # With Pratyantara sub-periods (±3 years from today)
  python calculate_all_v4.py --config person.json --dasha-levels 3

  # Prana-level detail for a specific 2-week window
  python calculate_all_v4.py --config person.json --dasha-levels 5 \\
      --dasha-from 24/02/2026 --dasha-to 10/03/2026

  # Synastry between two people
  python calculate_all_v4.py --config person.json --person2 partner.json

  # Skip optional phases
  python calculate_all_v4.py --config person.json --skip-western --skip-tajaka

CLI OPTIONS
───────────
  --config PATH              Person config JSON (required)
  --person2 PATH             Second person config for synastry
  --dasha-levels {1,2,3,4,5} Dasha depth (default: 2)
  --dasha-from DD/MM/YYYY    Start date for deep dasha levels 3+ (default: -3yr)
  --dasha-to DD/MM/YYYY      End date for deep dasha levels 3+ (default: +3yr)
  --transit-from DD/MM/YYYY  Start date for transits (default: -5yr)
  --transit-to DD/MM/YYYY    End date for transits (default: +5yr)
  --skip-western             Skip Western natal chart (Node.js)
  --skip-tajaka              Skip Tajaka and Tithi Pravesha annual charts

DEPENDENCIES
────────────
  • Python 3.10+
  • pyswisseph (pip install pyswisseph)
  • Node.js (optional, for Western chart only)
"""

import argparse, json, math, os, subprocess, sys, time as _time
from pathlib import Path

try:
    import swisseph as swe
except ImportError:
    sys.exit("ERROR: pyswisseph required. Install: pip install pyswisseph")

# ─── ANSI PROGRESS ───────────────────────────────────────────────────────────

class Progress:
    R="\033[0m";B="\033[1m";D="\033[2m";GR="\033[92m";YL="\033[93m"
    CY="\033[96m";RD="\033[91m";MG="\033[95m";WH="\033[97m"
    def __init__(s,t):s.total=t;s.cur=0;s.t0=_time.time();s.pt0=s.t0;s.durs=[];s.pn=""
    def _f(s,sec):m,sec=divmod(int(sec),60);h,m=divmod(m,60);return f"{h}h{m:02d}m{sec:02d}s"if h else(f"{m}m{sec:02d}s"if m else f"{sec}s")
    def _eta(s):return"est..."if not s.durs else s._f(sum(s.durs)/len(s.durs)*(s.total-s.cur))
    def _bar(s,f,w=35):n=int(w*f);return f"[{'█'*n}{'░'*(w-n)}] {f*100:5.1f}%"
    def banner(s,c):print(f"\n{s.B}{s.CY}╔══════════════════════════════════════════════════════════════╗\n║     ✦  UNIVERSAL ASTROLOGY CALCULATOR v4 (LOCAL)  ✦          ║\n╚══════════════════════════════════════════════════════════════╝{s.R}\n  {s.WH}Name:{s.R}     {c['name']}\n  {s.WH}Birth:{s.R}    {c['birth_date']} {c['birth_time']} UTC{c['timezone']}\n  {s.WH}Location:{s.R} {c['city']} ({c['latitude']}, {c['longitude']})\n  {s.WH}Ayanamsa:{s.R} True Chitrapaksha (Jagannatha Hora compatible)\n  {s.WH}Phases:{s.R}   {s.total}\n",flush=True)
    def phase(s,n):s.cur+=1;s.pn=n;s.pt0=_time.time();el=s._f(_time.time()-s.t0);print(f"\n{s.B}{s.CY}{'═'*62}{s.R}\n  {s.B}[{s.cur}/{s.total}] {s.YL}{n}{s.R}\n  {s.D}Elapsed: {el}  ·  ETA: ~{s._eta()}  ·  Overall: {s._bar(s.cur/s.total)}{s.R}\n{s.CY}{'─'*62}{s.R}",flush=True)
    def done(s,e=""):d=_time.time()-s.pt0;s.durs.append(d);x=f" · {e}"if e else"";print(f"  {s.GR}✓ {s.pn}{s.R} {s.D}({s._f(d)}{x}){s.R}",flush=True)
    def item(s,l,d=""):x=f" {s.D}→ {d}{s.R}"if d else"";print(f"    {s.GR}•{s.R} {l}{x}",flush=True)
    def warn(s,l,m=""):print(f"    {s.RD}✗{s.R} {l} {s.D}{m[:80]}{s.R}",flush=True)
    def progress(s,d,t,l=""):b=s._bar(d/t if t else 0,20);x=f"  {l}"if l else"";print(f"    {s.D}{b}{x} ({d}/{t}){s.R}",end="\r",flush=True)
    def progress_end(s):print("",flush=True)
    def saved(s,p):print(f"    {s.MG}💾{s.R} {os.path.relpath(p)}",flush=True)
    def finish(s,b):t=s._f(_time.time()-s.t0);print(f"\n{s.B}{s.GR}{'═'*62}\n  ✦ ALL CALCULATIONS COMPLETE (LOCAL) v4 ✦\n{'═'*62}{s.R}\n  Total: {s.B}{t}{s.R}  ·  Phases: {s.cur}/{s.total}\n  Results: {s.B}{b}{s.R}\n",flush=True)

# ─── PATHS ────────────────────────────────────────────────────────────────────

SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
JS_CHART = SCRIPT_DIR / "western_chart.js"
RESULTS_DIR = PROJECT_DIR / "results_v4"

# Import shared modules from app/
sys.path.insert(0, str(PROJECT_DIR))
from app.ashtakavarga import calc_ashtakavarga
from app.yogas import detect_yogas
from app.doshas import detect_doshas
from app.bhava_chalit import calc_bhava_chalit
from app.transits_v2 import calc_transits_v2

# ─── CONSTANTS ────────────────────────────────────────────────────────────────

SWE_PLANETS = {
    "Sun": swe.SUN, "Moon": swe.MOON, "Mars": swe.MARS, "Mercury": swe.MERCURY,
    "Jupiter": swe.JUPITER, "Venus": swe.VENUS, "Saturn": swe.SATURN,
    "Rahu": swe.TRUE_NODE, "Ketu": swe.TRUE_NODE,
}
PLANETS = ["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn","Rahu","Ketu"]
SEVEN = ["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn"]
SIGNS = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo",
         "Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"]
SIGN_LORDS = {
    0:"Mars",1:"Venus",2:"Mercury",3:"Moon",4:"Sun",5:"Mercury",
    6:"Venus",7:"Mars",8:"Jupiter",9:"Saturn",10:"Saturn",11:"Jupiter"
}
NAKSHATRA_NAMES = [
    "Ashwini","Bharani","Krittika","Rohini","Mrigashira","Ardra",
    "Punarvasu","Pushya","Ashlesha","Magha","Purva Phalguni","Uttara Phalguni",
    "Hasta","Chitra","Swati","Vishakha","Anuradha","Jyeshtha",
    "Moola","Purva Ashadha","Uttara Ashadha","Shravana","Dhanishtha",
    "Shatabhisha","Purva Bhadrapada","Uttara Bhadrapada","Revati"
]
NAKSHATRA_LORDS = ["Ketu","Venus","Sun","Moon","Mars","Rahu","Jupiter","Saturn","Mercury"]*3
DASA_YEARS = {"Ketu":7,"Venus":20,"Sun":6,"Moon":10,"Mars":7,"Rahu":18,"Jupiter":16,"Saturn":19,"Mercury":17}
NAK_DEG = 360.0/27
YOGA_NAMES = [
    "Vishkambha","Preeti","Ayushman","Saubhagya","Shobhana","Atiganda","Sukarma",
    "Dhriti","Shula","Ganda","Vriddhi","Dhruva","Vyaghata","Harshana","Vajra",
    "Siddhi","Vyatipata","Variyan","Parigha","Shiva","Siddha","Sadhya","Shubha",
    "Shukla","Brahman","Indra","Vaidhriti"
]
KARANA_NAMES = [
    "Kimstughna","Bava","Balava","Kaulava","Taitila","Gara","Vanija","Vishti",
    "Shakuni","Chatushpada","Naga","Kimstughna","Bava","Balava","Kaulava",
    "Taitila","Gara","Vanija","Vishti","Shakuni","Chatushpada","Naga",
    "Kimstughna","Bava","Balava","Kaulava","Taitila","Gara","Vanija","Vishti"
]
TITHI_NAMES = [
    "Pratipada","Dwitiya","Tritiya","Chaturthi","Panchami","Shashthi",
    "Saptami","Ashtami","Navami","Dashami","Ekadashi","Dwadashi",
    "Trayodashi","Chaturdashi","Purnima",
    "Pratipada","Dwitiya","Tritiya","Chaturthi","Panchami","Shashthi",
    "Saptami","Ashtami","Navami","Dashami","Ekadashi","Dwadashi",
    "Trayodashi","Chaturdashi","Amavasya"
]

# Ayanamsa: TRUE_CITRA (index 27) — matches Jagannatha Hora
AYANAMSA_ID = 27  # swe.SIDM_TRUE_CITRA

# ─── CORE UTILITIES ──────────────────────────────────────────────────────────

def _norm(d):
    return d % 360.0

def _sign_idx(lon):
    return int(_norm(lon) / 30) % 12

def _sign_name(lon):
    return SIGNS[_sign_idx(lon)]

def _house_from_lon(planet_lon, lagna_lon):
    return (_sign_idx(planet_lon) - _sign_idx(lagna_lon)) % 12 + 1

def _deg_in_sign(lon):
    return _norm(lon) % 30

# ─── SWISS EPHEMERIS CORE ─────────────────────────────────────────────────────

def parse_time_to_utc(cfg, date_str, time_str="12:00", tz_str=None):
    """Parse DD/MM/YYYY + HH:MM + timezone to Julian Day UT."""
    if tz_str is None:
        tz_str = cfg["timezone"]  # v4: always use birth timezone for birth calcs
    dd,mm,yyyy = date_str.split("/")
    hh,mi = time_str.split(":")[:2]
    hour = int(hh) + int(mi)/60.0
    sign = 1
    tz = tz_str
    if tz.startswith("-"):
        sign = -1; tz = tz[1:]
    elif tz.startswith("+"):
        tz = tz[1:]
    parts = tz.split(":")
    tz_h = int(parts[0]) if parts else 0
    tz_m = int(parts[1]) if len(parts)>1 else 0
    utc_hour = hour - sign*(tz_h + tz_m/60.0)
    return swe.julday(int(yyyy), int(mm), int(dd), utc_hour)


def calc_positions(jd_ut):
    """Sidereal positions (True Chitrapaksha) for all 9 bodies."""
    swe.set_sid_mode(AYANAMSA_ID)
    positions = {}
    retrogrades = {}
    flags = swe.FLG_SIDEREAL | swe.FLG_SPEED | swe.FLG_MOSEPH
    for pname in PLANETS:
        if pname == "Ketu":
            positions[pname] = _norm(positions["Rahu"] + 180)
            retrogrades[pname] = retrogrades["Rahu"]
        else:
            pid = SWE_PLANETS[pname]
            xx, _ = swe.calc_ut(jd_ut, pid, flags)
            positions[pname] = _norm(xx[0])
            retrogrades[pname] = xx[3] < 0  # negative speed = retrograde
    return positions, retrogrades


def calc_houses(jd_ut, lat, lon):
    """Tropical house cusps (Placidus) → sidereal ASC."""
    swe.set_sid_mode(AYANAMSA_ID)
    cusps, ascmc = swe.houses(jd_ut, lat, lon, b'P')
    ayan = swe.get_ayanamsa_ut(jd_ut)
    asc_sid = _norm(float(cusps[0]) - ayan)
    return list(cusps), asc_sid, ayan


def nakshatra_from_lon(lon):
    lon = _norm(lon)
    idx = int(lon / NAK_DEG) % 27
    rem = lon % NAK_DEG
    pada = min(int(rem / (NAK_DEG/4)) + 1, 4)
    return {"index":idx, "name":NAKSHATRA_NAMES[idx], "pada":pada, "longitude_in_nakshatra":rem}


def tithi_from_lon(sun_lon, moon_lon):
    diff = _norm(moon_lon - sun_lon)
    num = min(int(diff/12.0)+1, 30)
    return {"number":num, "name":TITHI_NAMES[num-1]}


def yoga_from_lon(sun_lon, moon_lon):
    return YOGA_NAMES[int(_norm(sun_lon+moon_lon)/NAK_DEG)%27]


def karana_from_lon(sun_lon, moon_lon):
    return KARANA_NAMES[int(_norm(moon_lon-sun_lon)/6.0)%30]


def day_of_week(jd):
    return ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"][int(jd+0.5)%7]


def _jd_to_date(jd):
    y,m,d,u = swe.revjul(jd)
    return f"{int(d):02d}/{int(m):02d}/{int(y)}"


def _jd_to_datetime(jd):
    y,m,d,u = swe.revjul(jd)
    hh = int(u); mm = int((u-hh)*60); ss = int(((u-hh)*60-mm)*60)
    return f"{int(d):02d}/{int(m):02d}/{int(y)} {hh:02d}:{mm:02d}:{ss:02d}"

# ─── DIVISIONAL CHARTS ───────────────────────────────────────────────────────
# All formulas per Brihat Parashara Hora Shastra (BPHS)

def _modality(si):
    """0=movable(chara), 1=fixed(sthira), 2=dual(dwiswabhava)"""
    return si % 3

def _element(si):
    """0=fire, 1=earth, 2=air, 3=water"""
    return si % 4

def lon_to_d2(lon):
    """D2 Hora: odd sign 0-15°→Leo, 15-30°→Cancer; even sign 0-15°→Cancer, 15-30°→Leo."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    hora = 0 if dis < 15 else 1
    if si%2==0:  # odd sign (0-indexed even)
        d2_sign = 4 if hora==0 else 3  # Leo / Cancer
    else:  # even sign
        d2_sign = 3 if hora==0 else 4  # Cancer / Leo
    d2_deg = (dis % 15) * 2
    return d2_sign*30.0 + d2_deg

def lon_to_d3(lon):
    """D3 Drekkana: 3 parts (10° each). 1st=self, 2nd=5th from, 3rd=9th from."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis/10), 2)
    offsets = [0, 4, 8]
    d3_sign = (si + offsets[part]) % 12
    d3_deg = (dis*3) % 30
    return d3_sign*30.0 + d3_deg

def lon_to_d4(lon):
    """D4 Chaturthamsha: 4 parts (7.5° each). Count by 4th signs from self."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*4/30), 3)
    d4_sign = (si + part*3) % 12
    d4_deg = (dis*4) % 30
    return d4_sign*30.0 + d4_deg

def lon_to_d7(lon):
    """D7 Saptamamsha: 7 parts. Odd signs from self, even signs from 7th."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*7/30), 6)
    if si%2==0:  # odd sign
        d7_sign = (si + part) % 12
    else:  # even sign
        d7_sign = (si + 6 + part) % 12
    d7_deg = (dis*7) % 30
    return d7_sign*30.0 + d7_deg

def lon_to_d9(lon):
    """D9 Navamsha: 9 parts (3°20' each). By element: Fire→Aries, Earth→Cap, Air→Libra, Water→Cancer."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*9/30), 8)
    starts = {0:0,4:0,8:0, 1:9,5:9,9:9, 2:6,6:6,10:6, 3:3,7:3,11:3}
    ns = (starts[si] + part) % 12
    nd = (dis*9) % 30
    return ns*30.0 + nd

def lon_to_d10(lon):
    """D10 Dashamsha: 10 parts (3° each). Odd signs from self, even from 9th.
    FIXED: even sign offset = +8 (9th from = self+8 in 0-index)."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*10/30), 9)
    if si%2==0:  # odd sign (traditional 1,3,5...)
        ds = (si + part) % 12
    else:  # even sign (traditional 2,4,6...)
        ds = (si + 8 + part) % 12  # +8 = 9th from (counting self as 1st)
    dd = (dis*10) % 30
    return ds*30.0 + dd

def lon_to_d12(lon):
    """D12 Dvadashamsha: 12 parts (2.5° each). Count from the sign itself."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*12/30), 11)
    ds = (si + part) % 12
    dd = (dis*12) % 30
    return ds*30.0 + dd

def lon_to_d16(lon):
    """D16 Shodashamsha: 16 parts (1.875° each). Movable→Aries, Fixed→Leo, Dual→Sagittarius."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*16/30), 15)
    mod = _modality(si)
    start = [0, 4, 8][mod]
    ds = (start + part) % 12
    dd = (dis*16) % 30
    return ds*30.0 + dd

def lon_to_d20(lon):
    """D20 Vimshamsha: 20 parts (1.5° each). Movable→Aries, Fixed→Sagittarius, Dual→Leo."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*20/30), 19)
    mod = _modality(si)
    start = [0, 8, 4][mod]
    ds = (start + part) % 12
    dd = (dis*20) % 30
    return ds*30.0 + dd

def lon_to_d24(lon):
    """D24 Chaturvimshamsha: 24 parts (1.25° each). Odd signs→Leo, Even signs→Cancer."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*24/30), 23)
    start = 4 if si%2==0 else 3  # Leo for odd, Cancer for even
    ds = (start + part) % 12
    dd = (dis*24) % 30
    return ds*30.0 + dd

def lon_to_d27(lon):
    """D27 Saptavimshamsha/Bhamsha: 27 parts. Fire→Aries, Earth→Cancer, Air→Libra, Water→Capricorn."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*27/30), 26)
    elem = _element(si)
    start = [0, 3, 6, 9][elem]
    ds = (start + part) % 12
    dd = (dis*27) % 30
    return ds*30.0 + dd

def lon_to_d30(lon):
    """D30 Trimshamsha: unequal divisions per BPHS."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    if si%2==0:  # odd sign
        if dis < 5:    ds = 0   # Aries (Mars)
        elif dis < 10: ds = 10  # Aquarius (Saturn)
        elif dis < 18: ds = 8   # Sagittarius (Jupiter)
        elif dis < 25: ds = 2   # Gemini (Mercury)
        else:          ds = 6   # Libra (Venus)
    else:  # even sign
        if dis < 5:    ds = 1   # Taurus (Venus)
        elif dis < 12: ds = 5   # Virgo (Mercury)
        elif dis < 20: ds = 11  # Pisces (Jupiter)
        elif dis < 25: ds = 9   # Capricorn (Saturn)
        else:          ds = 7   # Scorpio (Mars)
    # Approximate degree within the D30 sign
    dd = (dis * 30 / 30) % 30  # simplified — each D30 has unique mapping
    return ds*30.0 + dd

def lon_to_d40(lon):
    """D40 Khavedamsha: 40 parts (0.75° each). Odd signs→Aries, Even signs→Libra."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*40/30), 39)
    start = 0 if si%2==0 else 6
    ds = (start + part) % 12
    dd = (dis*40) % 30
    return ds*30.0 + dd

def lon_to_d45(lon):
    """D45 Akshavedamsha: 45 parts (0.667° each). Movable→Aries, Fixed→Leo, Dual→Sagittarius."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*45/30), 44)
    mod = _modality(si)
    start = [0, 4, 8][mod]
    ds = (start + part) % 12
    dd = (dis*45) % 30
    return ds*30.0 + dd

def lon_to_d60(lon):
    """D60 Shashtiamsha: 60 parts (0.5° each). Count from the sign itself."""
    lon=_norm(lon); si=_sign_idx(lon); dis=_deg_in_sign(lon)
    part = min(int(dis*60/30), 59)
    ds = (si + part) % 12
    dd = (dis*60) % 30
    return ds*30.0 + dd


VARGA_FUNCS = {
    "D2":  ("Hora — Wealth", lon_to_d2),
    "D3":  ("Drekkana — Siblings, courage", lon_to_d3),
    "D4":  ("Chaturthamsha — Property, fortune", lon_to_d4),
    "D7":  ("Saptamamsha — Children", lon_to_d7),
    "D9":  ("Navamsha — Marriage, dharma", lon_to_d9),
    "D10": ("Dashamsha — Career, profession", lon_to_d10),
    "D12": ("Dvadashamsha — Parents", lon_to_d12),
    "D16": ("Shodashamsha — Vehicles", lon_to_d16),
    "D20": ("Vimshamsha — Spiritual progress", lon_to_d20),
    "D24": ("Chaturvimshamsha — Education", lon_to_d24),
    "D27": ("Saptavimshamsha — Strength", lon_to_d27),
    "D30": ("Trimshamsha — Misfortunes", lon_to_d30),
    "D40": ("Khavedamsha — Maternal ancestry", lon_to_d40),
    "D45": ("Akshavedamsha — Paternal ancestry", lon_to_d45),
    "D60": ("Shashtiamsha — Past karma", lon_to_d60),
}

# Divisional charts placed in main/ subfolder; rest go to additional/
MAIN_VARGAS = {"D2", "D3", "D9", "D10"}

# LLM-optimized abbreviations
SIGN_ABBR = {
    "Aries":"Ari","Taurus":"Tau","Gemini":"Gem","Cancer":"Can","Leo":"Leo","Virgo":"Vir",
    "Libra":"Lib","Scorpio":"Sco","Sagittarius":"Sag","Capricorn":"Cap","Aquarius":"Aqu","Pisces":"Pis"
}
PLANET_ABBR = {
    "Sun":"Su","Moon":"Mo","Mars":"Ma","Mercury":"Me","Jupiter":"Ju",
    "Venus":"Ve","Saturn":"Sa","Rahu":"Ra","Ketu":"Ke"
}

def build_varga_chart(varga_key, positions, retrogrades, asc_sid, varga_func):
    """Build a divisional chart dict for any varga."""
    lagna = varga_func(asc_sid)
    chart = {
        "chart": varga_key,
        "description": VARGA_FUNCS[varga_key][0],
        "lagna_longitude": lagna,
        "lagna_sign": _sign_name(lagna),
        "planets": {},
        "houses": {}
    }
    for pname in PLANETS:
        vlon = varga_func(positions[pname])
        chart["planets"][pname] = {
            "NirayanaLongitude": vlon,
            "Sign": _sign_name(vlon),
            "House": _house_from_lon(vlon, lagna),
            "DegreeInSign": round(_deg_in_sign(vlon), 4),
            "Retrograde": retrogrades.get(pname, False),
        }
    for i in range(12):
        hlon = _norm(lagna + i*30)
        chart["houses"][str(i+1)] = {
            "HouseSignName": _sign_name(hlon),
            "SignLord": SIGN_LORDS[_sign_idx(hlon)],
        }
    return chart

# ─── SPECIAL CALCULATIONS ────────────────────────────────────────────────────

def calc_atmakaraka(positions):
    """Jaimini Atmakaraka: planet with highest degree in its sign (among 7 + optional Rahu)."""
    karakas = []
    for p in SEVEN:
        dis = _deg_in_sign(positions[p])
        karakas.append((dis, p))
    # Rahu uses 30 - deg_in_sign (reversed)
    rahu_dis = 30.0 - _deg_in_sign(positions["Rahu"])
    karakas.append((rahu_dis, "Rahu"))
    karakas.sort(key=lambda x: x[0], reverse=True)

    karaka_names = ["Atmakaraka","Amatyakaraka","Bhratrikaraka","Matrikaraka",
                    "Putrakaraka","Gnatikaraka","Darakaraka","(8th)"]
    result = {}
    for i, (deg, planet) in enumerate(karakas):
        if i < len(karaka_names):
            result[karaka_names[i]] = {"planet": planet, "degree_in_sign": round(deg, 4)}
    return result


def calc_yogi_planets(sun_lon, moon_lon):
    """Yogi, AvaYogi, SahaYogi (DuplicateYogi) from Sun+Moon+93°20'."""
    yogi_point = _norm(sun_lon + moon_lon + 93 + 20/60.0)
    yogi_nak = int(yogi_point / NAK_DEG) % 27
    yogi_planet = NAKSHATRA_LORDS[yogi_nak]
    avayogi_nak = (yogi_nak + 5) % 27  # 6th nakshatra from yogi
    avayogi_planet = NAKSHATRA_LORDS[avayogi_nak]
    sahayogi_planet = SIGN_LORDS[_sign_idx(yogi_point)]
    return {
        "yogi_point": round(yogi_point, 4),
        "yogi_point_sign": _sign_name(yogi_point),
        "yogi_nakshatra": NAKSHATRA_NAMES[yogi_nak],
        "yogi_planet": yogi_planet,
        "avayogi_nakshatra": NAKSHATRA_NAMES[avayogi_nak],
        "avayogi_planet": avayogi_planet,
        "sahayogi_planet": sahayogi_planet,
    }


def calc_rasi_aspects(positions):
    """Vedic Rashi-based aspects (Graha Drishti). Returns dict of planet → list of aspected signs."""
    # Standard aspects: all planets aspect 7th. Mars also 4,8. Jupiter also 5,9. Saturn also 3,10.
    special = {"Mars":[4,8], "Jupiter":[5,9], "Saturn":[3,10]}
    aspects = {}
    for p in PLANETS:
        p_si = _sign_idx(positions[p])
        aspected = [(p_si + 6) % 12]  # 7th from (0-indexed +6)
        for extra in special.get(p, []):
            aspected.append((p_si + extra - 1) % 12)  # Nth house = +N-1 in 0-indexed
        aspects[p] = [SIGNS[s] for s in aspected]
    return aspects


def calc_dignities(positions):
    """Exaltation, debilitation, own sign, mooltrikona for each planet."""
    exaltation = {"Sun":0,"Moon":1,"Mars":9,"Mercury":5,"Jupiter":3,"Venus":11,"Saturn":6,"Rahu":1,"Ketu":7}
    debilitation = {"Sun":6,"Moon":7,"Mars":3,"Mercury":11,"Jupiter":9,"Venus":5,"Saturn":0,"Rahu":7,"Ketu":1}
    own_signs = {"Sun":[4],"Moon":[3],"Mars":[0,7],"Mercury":[2,5],"Jupiter":[8,11],
                 "Venus":[1,6],"Saturn":[9,10],"Rahu":[],"Ketu":[]}
    mooltrikona = {"Sun":4,"Moon":1,"Mars":0,"Mercury":5,"Jupiter":8,"Venus":6,"Saturn":10,"Rahu":-1,"Ketu":-1}
    result = {}
    for p in PLANETS:
        si = _sign_idx(positions[p])
        status = []
        if si == exaltation.get(p, -1): status.append("Exalted")
        if si == debilitation.get(p, -1): status.append("Debilitated")
        if si in own_signs.get(p, []): status.append("Own Sign")
        if si == mooltrikona.get(p, -1): status.append("Mooltrikona")
        result[p] = status if status else ["Normal"]
    return result

# ─── DASA ─────────────────────────────────────────────────────────────────────

DASA_LEVEL_NAMES = {1:"Mahadasha",2:"Antardasha",3:"Pratyantara",4:"Sookshma",5:"Prana"}
DASA_ORDER = ["Ketu","Venus","Sun","Moon","Mars","Rahu","Jupiter","Saturn","Mercury"]

def vimshottari_dasa_at_birth(moon_lon):
    n = nakshatra_from_lon(moon_lon)
    lord = NAKSHATRA_LORDS[n["index"]]
    traveled = n["longitude_in_nakshatra"] / NAK_DEG
    balance = (1.0 - traveled) * DASA_YEARS[lord]
    return lord, balance

def _recurse_dasha(events, order, parent_lord_idx, parent_start_jd,
                   parent_duration_years, current_level, max_level,
                   lords_above, detail_start_jd, detail_end_jd):
    parent_end_jd = parent_start_jd + parent_duration_years * 365.25
    sub_order = order[parent_lord_idx:] + order[:parent_lord_idx]
    ss = parent_start_jd
    for sl in sub_order:
        sub_years = DASA_YEARS[sl] * parent_duration_years / 120.0
        se = ss + sub_years * 365.25
        if se > parent_end_jd: se = parent_end_jd
        lords = lords_above + [sl]
        in_window = True
        if current_level >= 3 and detail_start_jd is not None:
            if se < detail_start_jd or ss > detail_end_jd: in_window = False
        if in_window:
            event = {"level":current_level,"lords":lords,
                     "start_jd":ss,"end_jd":se,
                     "start_date":_jd_to_date(ss),"end_date":_jd_to_date(se)}
            if current_level == 2: event["lord"]=lords[0]; event["sub_lord"]=lords[1]
            if current_level >= 4:
                event["start_datetime"]=_jd_to_datetime(ss)
                event["end_datetime"]=_jd_to_datetime(se)
            events.append(event)
        if current_level < max_level and in_window:
            _recurse_dasha(events, order, order.index(sl), ss, sub_years,
                          current_level+1, max_level, lords, detail_start_jd, detail_end_jd)
        ss = se
        if ss >= parent_end_jd: break

def vimshottari_timeline(birth_jd, moon_lon, levels=2, years=100,
                         detail_start_jd=None, detail_end_jd=None):
    if levels >= 3 and detail_start_jd is None:
        now_jd = swe.julday(2026, 2, 24, 12.0)
        try:
            import time as _t; _now = _t.gmtime()
            now_jd = swe.julday(_now.tm_year, _now.tm_mon, _now.tm_mday, 12.0)
        except Exception: pass
        detail_start_jd = now_jd - 3*365.25; detail_end_jd = now_jd + 3*365.25
    lord, balance = vimshottari_dasa_at_birth(moon_lon)
    order = DASA_ORDER; idx = order.index(lord)
    events = []; start = birth_jd
    for _ in range(years*2):
        yrs = balance if start==birth_jd else DASA_YEARS[lord]
        end = start + yrs*365.25
        events.append({"level":1,"lords":[lord],"lord":lord,
                       "start_jd":start,"end_jd":end,
                       "start_date":_jd_to_date(start),"end_date":_jd_to_date(end)})
        if levels>=2:
            _recurse_dasha(events, order, idx, start, yrs, 2, levels, [lord],
                          detail_start_jd, detail_end_jd)
        start=end; idx=(idx+1)%9; lord=order[idx]; balance=DASA_YEARS[lord]
        if start-birth_jd > years*365.25: break
    return events

def dasa_at_time(birth_jd, query_jd, moon_lon, levels=5):
    order = DASA_ORDER
    lord, balance = vimshottari_dasa_at_birth(moon_lon)
    idx = order.index(lord); cur=birth_jd; rem=balance*365.25
    while cur+rem < query_jd:
        cur+=rem; idx=(idx+1)%9; lord=order[idx]; rem=DASA_YEARS[lord]*365.25
    result = {"PD1":lord}
    period_start=cur; period_years=balance if cur==birth_jd else DASA_YEARS[lord]
    parent_idx=idx
    for lv in range(2, min(levels,5)+1):
        sub_order=order[parent_idx:]+order[:parent_idx]
        elapsed=(query_jd-period_start)/365.25; st=0.0
        found_lord=sub_order[0]; found_start=period_start
        found_years=DASA_YEARS[sub_order[0]]*period_years/120.0
        for sl in sub_order:
            sy=DASA_YEARS[sl]*period_years/120.0
            if st+sy>=elapsed:
                found_lord=sl; found_start=period_start+st*365.25; found_years=sy; break
            st+=sy
        result[f"PD{lv}"]=found_lord
        period_start=found_start; period_years=found_years; parent_idx=order.index(found_lord)
    return result

# ─── TAJAKA (SOLAR RETURN) ──────────────────────────────────────────────────

def find_solar_return(natal_sun_lon, year, lat, lon_geo):
    """Find exact JD when transiting Sun returns to natal sidereal longitude."""
    swe.set_sid_mode(AYANAMSA_ID)
    # Estimate: Sun near natal longitude around birth month each year
    jd_start = swe.julday(year, 1, 1, 0)
    jd_end = swe.julday(year+1, 1, 1, 0)
    # Coarse scan (1-day steps)
    best_jd = jd_start; best_diff = 999
    jd = jd_start
    while jd < jd_end:
        xx, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SIDEREAL)
        diff = abs((_norm(xx[0]) - natal_sun_lon + 180) % 360 - 180)
        if diff < best_diff:
            best_diff = diff; best_jd = jd
        jd += 1
    # Fine search: bisection around best_jd
    lo = best_jd - 1; hi = best_jd + 1
    for _ in range(60):
        mid = (lo+hi)/2
        xx, _ = swe.calc_ut(mid, swe.SUN, swe.FLG_SIDEREAL)
        d = (_norm(xx[0]) - natal_sun_lon + 180) % 360 - 180
        if d < 0: lo = mid
        else: hi = mid
    return (lo+hi)/2


def calc_tajaka(cfg, natal_sun_lon, year, P=None):
    """Compute Tajaka Varshaphal (annual solar return chart) for given year."""
    lat = float(cfg["latitude"]); lon_geo = float(cfg["longitude"])
    sr_jd = find_solar_return(natal_sun_lon, year, lat, lon_geo)
    positions, retrogrades = calc_positions(sr_jd)
    _, asc_sid, ayan = calc_houses(sr_jd, lat, lon_geo)
    chart = {
        "year": year,
        "solar_return_jd": sr_jd,
        "solar_return_datetime": _jd_to_datetime(sr_jd),
        "ascendant": {"longitude": asc_sid, "sign": _sign_name(asc_sid)},
        "planets": {},
        "houses": {},
    }
    for pname in PLANETS:
        chart["planets"][pname] = {
            "longitude": positions[pname],
            "sign": _sign_name(positions[pname]),
            "house": _house_from_lon(positions[pname], asc_sid),
            "retrograde": retrogrades.get(pname, False),
        }
    for i in range(12):
        hlon = _norm(asc_sid + i*30)
        chart["houses"][str(i+1)] = {"sign": _sign_name(hlon), "lord": SIGN_LORDS[_sign_idx(hlon)]}
    return chart

# ─── TITHI PRAVESHA ──────────────────────────────────────────────────────────

def find_tithi_pravesha(cfg, natal_sun_lon, birth_tithi_angle, year):
    """Find Tithi Pravesha moment: when Sun returns to natal position AND same tithi recurs."""
    lat = float(cfg["latitude"]); lon_geo = float(cfg["longitude"])
    sr_jd = find_solar_return(natal_sun_lon, year, lat, lon_geo)
    swe.set_sid_mode(AYANAMSA_ID)
    # Search backward from solar return for the same tithi
    # Birth tithi angle = (Moon - Sun) mod 360, quantized to 12° steps
    target_tithi_start = (birth_tithi_angle // 12) * 12
    # Search in a window of ±15 days around solar return
    best_jd = sr_jd; best_diff = 999
    for offset_hours in range(-360, 360):  # ±15 days in 1-hour steps
        jd = sr_jd + offset_hours / 24.0
        sun_xx, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SIDEREAL)
        moon_xx, _ = swe.calc_ut(jd, swe.MOON, swe.FLG_SIDEREAL)
        sun_d = _norm(sun_xx[0]) - natal_sun_lon
        tithi_angle = _norm(moon_xx[0] - sun_xx[0])
        tithi_diff = abs((tithi_angle - target_tithi_start + 180) % 360 - 180)
        sun_diff = abs((sun_d + 180) % 360 - 180)
        combined = tithi_diff + sun_diff * 2  # Weight sun position more
        if combined < best_diff:
            best_diff = combined; best_jd = jd
    # Fine-tune with smaller steps
    for offset_min in range(-60, 61):
        jd = best_jd + offset_min / 1440.0
        sun_xx, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SIDEREAL)
        moon_xx, _ = swe.calc_ut(jd, swe.MOON, swe.FLG_SIDEREAL)
        tithi_angle = _norm(moon_xx[0] - sun_xx[0])
        tithi_diff = abs((tithi_angle - target_tithi_start + 180) % 360 - 180)
        if tithi_diff < best_diff:
            best_diff = tithi_diff; best_jd = jd
    # Build chart at Tithi Pravesha moment
    positions, retrogrades = calc_positions(best_jd)
    _, asc_sid, _ = calc_houses(best_jd, lat, lon_geo)
    return {
        "year": year,
        "tithi_pravesha_jd": best_jd,
        "tithi_pravesha_datetime": _jd_to_datetime(best_jd),
        "birth_tithi_angle": birth_tithi_angle,
        "ascendant": {"longitude": asc_sid, "sign": _sign_name(asc_sid)},
        "planets": {p: {"longitude": positions[p], "sign": _sign_name(positions[p]),
                        "house": _house_from_lon(positions[p], asc_sid),
                        "retrograde": retrogrades.get(p, False)} for p in PLANETS},
    }

# ─── SYNASTRY ────────────────────────────────────────────────────────────────

def calc_synastry(pos1, retro1, asc1, pos2, retro2, asc2):
    """Compare two charts: overlay planets of person2 onto person1's houses and vice versa."""
    result = {"person1_planets_in_person2_houses": {}, "person2_planets_in_person1_houses": {},
              "conjunctions": [], "oppositions": []}
    for p in PLANETS:
        result["person1_planets_in_person2_houses"][p] = {
            "sign": _sign_name(pos1[p]), "house_in_p2": _house_from_lon(pos1[p], asc2)}
        result["person2_planets_in_person1_houses"][p] = {
            "sign": _sign_name(pos2[p]), "house_in_p1": _house_from_lon(pos2[p], asc1)}
    # Check conjunctions and oppositions (orb 10°)
    for p1 in PLANETS:
        for p2 in PLANETS:
            diff = abs((_norm(pos1[p1]) - _norm(pos2[p2]) + 180) % 360 - 180)
            if diff < 10:
                result["conjunctions"].append({"p1": p1, "p2": p2, "orb": round(diff, 2)})
            elif abs(diff - 180) < 10:
                result["oppositions"].append({"p1": p1, "p2": p2, "orb": round(abs(diff-180), 2)})
    return result

# ─── CLI & CONFIG ─────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(description="Universal Astrology Calculator v4")
    p.add_argument("--config", required=True)
    p.add_argument("--person2", help="Second person config for synastry")
    p.add_argument("--skip-western", action="store_true")
    p.add_argument("--skip-tajaka", action="store_true")
    p.add_argument("--dasha-levels", type=int, default=2, choices=[1,2,3,4,5],
                   help="Dasha depth: 1=Mahadasha, 2=+Antardasha (default), "
                        "3=+Pratyantara, 4=+Sookshma, 5=+Prana")
    p.add_argument("--dasha-from", type=str, default=None,
                   help="Start date for deep dasha (levels 3+), DD/MM/YYYY")
    p.add_argument("--dasha-to", type=str, default=None,
                   help="End date for deep dasha (levels 3+), DD/MM/YYYY")
    p.add_argument("--transit-from", type=str, default=None,
                   help="Start date for transits, DD/MM/YYYY (default: -5yr)")
    p.add_argument("--transit-to", type=str, default=None,
                   help="End date for transits, DD/MM/YYYY (default: +5yr)")
    return p.parse_args()

def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def setup_dirs(cfg):
    name = cfg["name"].lower().replace(" ","_")
    date = cfg["birth_date"].replace("/","")
    base = RESULTS_DIR / f"{name}_{date}"
    raw = base / "raw"; analysis = base / "analysis"
    raw_main = raw / "main"; raw_add = raw / "additional"
    raw_main.mkdir(parents=True, exist_ok=True)
    raw_add.mkdir(parents=True, exist_ok=True)
    analysis.mkdir(parents=True, exist_ok=True)
    return base, raw_main, raw_add, analysis

def save_json(path, data, P=None):
    with open(path,"w",encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    if P: P.saved(str(path))

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 1 — NATAL + ALL DIVISIONAL CHARTS + SPECIAL CALCS
# ═══════════════════════════════════════════════════════════════════════════════

def phase_natal(cfg, raw_main, raw_add, P):
    P.phase("Vedic Natal D1 + All Divisional Charts (D2–D60) + Special")
    lat = float(cfg["latitude"]); lon_geo = float(cfg["longitude"])
    jd = parse_time_to_utc(cfg, cfg["birth_date"], cfg["birth_time"])
    positions, retrogrades = calc_positions(jd)
    cusps, asc_sid, ayan = calc_houses(jd, lat, lon_geo)

    # ─── D1 Rashi Chart ──────────────────────────────────────────────────────
    natal = {"planets":{},"houses":{},"panchanga":{},"ashtakavarga":{},
             "house_longitudes":[],"all_planet_longitudes":[],"ayanamsa":ayan,
             "ayanamsa_type":"True Chitrapaksha (SE_SIDM_TRUE_CITRA)",
             "julian_day":jd}

    for pname in PLANETS:
        lp = positions[pname]
        sign = _sign_name(lp); house = _house_from_lon(lp, asc_sid)
        naks = nakshatra_from_lon(lp)
        natal["planets"][pname] = {
            "PlanetRasiSign":{"Name":sign},
            "HousePlanetOccupiesBasedOnLongitudes":f"House{house}",
            "NirayanaLongitude":lp,
            "DegreeInSign":round(_deg_in_sign(lp),4),
            "Nakshatra":naks["name"], "Pada":naks["pada"],
            "Retrograde": retrogrades[pname],
        }
        retro_str = " (R)" if retrogrades[pname] else ""
        P.item(f"{pname:8s}", f"{sign:13s} H{house:2d} {naks['name']}{retro_str}")

    for i in range(12):
        hlon = _norm(asc_sid + i*30)
        sign = _sign_name(hlon)
        natal["houses"][str(i+1)] = {"HouseSignName":sign,"SignLord":SIGN_LORDS[_sign_idx(hlon)]}

    sun_l = positions["Sun"]; moon_l = positions["Moon"]
    natal["panchanga"] = {
        "tithi": tithi_from_lon(sun_l, moon_l),
        "nakshatra": nakshatra_from_lon(moon_l),
        "yoga": yoga_from_lon(sun_l, moon_l),
        "karana": karana_from_lon(sun_l, moon_l),
        "day_of_week": day_of_week(jd),
        "is_day_birth": 6 <= int(cfg["birth_time"].split(":")[0]) < 18,
    }

    natal["ashtakavarga"] = {"sarvashtakavarga":"v4: not computed", **{p:{} for p in SEVEN}}
    natal["house_longitudes"] = [_norm(asc_sid + i*30) for i in range(12)]
    natal["all_planet_longitudes"] = [{"Planet":p,"Longitude":positions[p]} for p in PLANETS]

    # ─── Rasi Chakra (enhanced D1) ───────────────────────────────────────────
    rasi_chakra = {
        "ascendant": {"longitude":asc_sid, "sign":_sign_name(asc_sid), "degree":round(_deg_in_sign(asc_sid),4)},
        "dignities": calc_dignities(positions),
        "aspects": calc_rasi_aspects(positions),
        "chara_karakas": calc_atmakaraka(positions),
        "yogi_planets": calc_yogi_planets(sun_l, moon_l),
    }
    natal["rasi_chakra"] = rasi_chakra

    P.item("Atmakaraka", rasi_chakra["chara_karakas"].get("Atmakaraka",{}).get("planet","?"))
    yogi = rasi_chakra["yogi_planets"]
    P.item("Yogi/AvaYogi/SahaYogi", f"{yogi['yogi_planet']} / {yogi['avayogi_planet']} / {yogi['sahayogi_planet']}")

    save_json(raw_main / "natal_chart_vedic.json", natal, P)

    # ─── All Divisional Charts ───────────────────────────────────────────────
    for vkey, (desc, vfunc) in VARGA_FUNCS.items():
        chart = build_varga_chart(vkey, positions, retrogrades, asc_sid, vfunc)
        fname = f"{desc.split('—')[0].strip().lower().replace(' ','_')}_{vkey.lower()}.json"
        target = raw_main if vkey in MAIN_VARGAS else raw_add
        save_json(target / fname, chart, P)
        lagna_sign = chart["lagna_sign"]
        P.item(f"{vkey:4s} {desc.split('—')[0].strip()}", f"Lagna: {lagna_sign}")

    P.done(f"D1 + {len(VARGA_FUNCS)} vargas ({len(PLANETS)} planets each)")
    return natal, positions, retrogrades, asc_sid, jd

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 2 — DASA
# ═══════════════════════════════════════════════════════════════════════════════

def phase_dasa(cfg, raw_main, P, birth_jd, moon_lon,
               dasha_levels=2, dasha_from=None, dasha_to=None):
    level_name = DASA_LEVEL_NAMES.get(dasha_levels, f"Level {dasha_levels}")
    P.phase(f"Vimshottari Dasa — depth {dasha_levels} ({level_name})")
    detail_start_jd = None; detail_end_jd = None
    if dasha_from:
        detail_start_jd = parse_time_to_utc(cfg, dasha_from, "00:00")
    if dasha_to:
        detail_end_jd = parse_time_to_utc(cfg, dasha_to, "23:59")
    timeline = vimshottari_timeline(birth_jd, moon_lon, levels=dasha_levels, years=100,
                                    detail_start_jd=detail_start_jd, detail_end_jd=detail_end_jd)
    data = {
        "full_timeline": timeline,
        "levels": dasha_levels,
        "detail_range": {"start": dasha_from, "end": dasha_to} if dasha_levels >= 3 else None,
    }
    save_json(raw_main / "dasa_timeline.json", data, P)
    counts = {}
    for ev in timeline:
        lv = ev["level"]; counts[lv] = counts.get(lv, 0) + 1
    summary = ", ".join(f"L{k}:{v}" for k,v in sorted(counts.items()))
    P.done(summary)
    return data

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 3 — TRANSITS
# ═══════════════════════════════════════════════════════════════════════════════

def phase_transits(cfg, raw_main, P):
    P.phase("Vedic Transits — monthly 2020–2028")
    tz = cfg.get("current_timezone", cfg["timezone"])
    months = [(f"{y}-{m:02d}", f"15/{m:02d}/{y}") for y in range(2020,2029) for m in range(1,13)]
    transits = {}
    for i,(key,dstr) in enumerate(months):
        jd = parse_time_to_utc(cfg, dstr, "12:00", tz)
        pos, retro = calc_positions(jd)
        transits[key] = {p:{"sign":_sign_name(pos[p]),"longitude":pos[p],
                            "retrograde":retro[p]} for p in PLANETS}
        if (i+1)%6==0 or i==len(months)-1: P.progress(i+1, len(months), key)
    P.progress_end()
    save_json(raw_main / "transits_monthly.json", transits, P)
    P.done(f"{len(transits)} months")
    return transits

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 4 — TAJAKA (SOLAR RETURN) + TITHI PRAVESHA
# ═══════════════════════════════════════════════════════════════════════════════

def phase_tajaka(cfg, raw_add, P, natal_sun_lon, birth_tithi_angle):
    P.phase("Tajaka Varshaphal + Tithi Pravesha (±10 years)")
    import datetime as _dt
    current_year = _dt.datetime.now().year
    taj_from = current_year - 10
    taj_to = current_year + 10

    tajaka_years = {}
    for year in range(taj_from, taj_to + 1):
        try:
            tajaka_years[str(year)] = calc_tajaka(cfg, natal_sun_lon, year, P)
            P.item(f"Tajaka {year}", tajaka_years[str(year)]["solar_return_datetime"])
        except Exception as e:
            P.warn(f"Tajaka {year}", str(e))
    save_json(raw_add / "tajaka_varshaphal.json", tajaka_years, P)

    tithi_years = {}
    for year in range(taj_from, taj_to + 1):
        try:
            tithi_years[str(year)] = find_tithi_pravesha(cfg, natal_sun_lon, birth_tithi_angle, year)
            P.item(f"TP {year}", tithi_years[str(year)]["tithi_pravesha_datetime"])
        except Exception as e:
            P.warn(f"TP {year}", str(e))
    save_json(raw_add / "tithi_pravesha.json", tithi_years, P)

    P.done(f"{len(tajaka_years)} Tajaka + {len(tithi_years)} Tithi Pravesha")

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 5 — SYNASTRY (if person2 provided)
# ═══════════════════════════════════════════════════════════════════════════════

def phase_synastry(cfg1, cfg2, raw_main, P):
    P.phase(f"Synastry: {cfg1['name']} × {cfg2['name']}")
    jd1 = parse_time_to_utc(cfg1, cfg1["birth_date"], cfg1["birth_time"])
    jd2 = parse_time_to_utc(cfg2, cfg2["birth_date"], cfg2["birth_time"])
    pos1, retro1 = calc_positions(jd1)
    pos2, retro2 = calc_positions(jd2)
    lat1,lon1 = float(cfg1["latitude"]),float(cfg1["longitude"])
    lat2,lon2 = float(cfg2["latitude"]),float(cfg2["longitude"])
    _,asc1,_ = calc_houses(jd1, lat1, lon1)
    _,asc2,_ = calc_houses(jd2, lat2, lon2)
    result = calc_synastry(pos1, retro1, asc1, pos2, retro2, asc2)
    result["person1"] = cfg1["name"]; result["person2"] = cfg2["name"]
    save_json(raw_main / "synastry.json", result, P)
    P.item("Conjunctions", f"{len(result['conjunctions'])} found")
    P.item("Oppositions", f"{len(result['oppositions'])} found")
    P.done()

# ═══════════════════════════════════════════════════════════════════════════════
# PHASE 6 — WESTERN (Node.js)
# ═══════════════════════════════════════════════════════════════════════════════

def phase_western(cfg, raw_main, P):
    P.phase("Western Natal Chart — Placidus, aspects (Node.js)")
    dd,mm,yyyy = cfg["birth_date"].split("/")
    hh,mi = cfg["birth_time"].split(":")
    tdates = [{"year":y,"month":m,"day":15} for y in range(2020,2029) for m in range(12)]
    tmp = raw_main / "_tmp_tdates.json"
    with open(tmp,"w") as f: json.dump(tdates,f)
    try:
        r = subprocess.run(
            ["node",str(JS_CHART),yyyy,str(int(mm)-1),dd,hh,mi,
             str(cfg["latitude"]),str(cfg["longitude"]),str(tmp)],
            capture_output=True,text=True,timeout=120,cwd=str(PROJECT_DIR))
        if r.returncode!=0:
            P.warn("JS error",r.stderr[:200]if r.stderr else r.stdout[:200])
            data={"error":r.stderr or r.stdout}
        else:
            data=json.loads(r.stdout)
            P.item("Natal",f"ASC {data.get('natal',{}).get('ascendant',{}).get('sign','?')}")
    except Exception as e:
        P.warn("JS chart",str(e)); data={"error":str(e)}
    finally:
        tmp.unlink(missing_ok=True)
    save_json(raw_main / "natal_chart_western.json", data, P)
    P.done()
    return data

# ═══════════════════════════════════════════════════════════════════════════════
# LLM-OPTIMIZED MARKDOWN AGGREGATION
# ═══════════════════════════════════════════════════════════════════════════════

def _sa(sign):
    """Sign name — full form for LLM clarity."""
    return sign

def _pa(planet):
    """Planet name — full form for LLM clarity."""
    return planet

def _fmt_varga_md(chart):
    """Format a divisional chart as clear Markdown with explanatory headers."""
    lines = []
    lines.append(f"Ascendant: {chart['lagna_sign']} {round(chart['lagna_longitude'] % 30, 2)}°\n")
    lines.append("| Planet | Sign | House | Degree in Sign | Retrograde |")
    lines.append("|--------|------|-------|----------------|------------|")
    for pname, pd in chart["planets"].items():
        retro = "Yes" if pd.get("Retrograde") else "No"
        lines.append(f"| {pname} | {pd['Sign']} | {pd['House']} | {round(pd['DegreeInSign'], 2)}° | {retro} |")
    # Houses
    lines.append("\n**Houses:** " + ", ".join(
        f"H{i}: {chart['houses'][str(i)]['HouseSignName']} (lord: {chart['houses'][str(i)]['SignLord']})"
        for i in range(1, 13)
    ))
    return "\n".join(lines)


def _fmt_annual_chart_md(chart):
    """Format a Tajaka/TP chart as Markdown table with clear headers."""
    lines = []
    asc = chart.get("ascendant", {})
    lines.append(f"Ascendant: {asc.get('sign', '?')}")
    lines.append("| Planet | Sign | House | Retrograde |")
    lines.append("|--------|------|-------|------------|")
    for pname, pd in chart.get("planets", {}).items():
        retro = "Yes" if pd.get("retrograde") else "No"
        lines.append(f"| {pname} | {pd['sign']} | {pd['house']} | {retro} |")
    return "\n".join(lines)


def generate_llm_main(cfg, raw_main, raw_parent, P, extra=None):
    """Generate LLM-optimized Markdown aggregating all main/ JSON files."""
    extra = extra or {}
    md = []

    # ─── Header ───────────────────────────────────────────────────────────────
    md.append(f"# {cfg['name']} — Vedic Astrology (Main Charts)")
    md.append(f"Birth: {cfg['birth_date']} {cfg['birth_time']} UTC{cfg['timezone']}, {cfg['city']} ({cfg['latitude']}, {cfg['longitude']})")
    md.append("")
    md.append("> This file contains Vedic (Jyotish) sidereal astrology data.")
    md.append("> All planetary positions are **sidereal** (not tropical), calculated using the **True Chitrapaksha** ayanamsa (compatible with Jagannatha Hora).")
    md.append("> House numbers are counted from the Ascendant sign as the 1st house (Whole Sign house system).")

    # ─── Current Dasha ─────────────────────────────────────────────────────────
    current_dasa = extra.get("current_dasa")
    if current_dasa:
        if current_dasa.get("lords"):
            chain = " / ".join(current_dasa["lords"])
        else:
            # PD1/PD2/... format from CLI dasa_at_time
            chain_parts = [current_dasa[f"PD{i}"] for i in range(1, 6) if current_dasa.get(f"PD{i}")]
            chain = " / ".join(chain_parts) if chain_parts else None
        if chain:
            md.append(f"\n**Current Dasha:** {chain}")

    # ─── D1 Natal ─────────────────────────────────────────────────────────────
    natal_path = raw_main / "natal_chart_vedic.json"
    if natal_path.exists():
        n = json.loads(natal_path.read_text("utf-8"))
        rc = n.get("rasi_chakra", {})
        asc = rc.get("ascendant", {})
        md.append(f"\nAyanamsa: True Chitrapaksha | Julian Day: {n.get('julian_day','?')}")

        md.append(f"\n## D1 Rasi Chart (Natal Horoscope)")
        md.append("The D1 chart is the primary birth chart showing planetary positions at the moment of birth.\n")
        md.append(f"Ascendant: {asc.get('sign','?')} {asc.get('degree',0)}°\n")
        md.append("| Planet | Sign | House | Degree in Sign | Sidereal Longitude | Nakshatra | Pada | Retrograde |")
        md.append("|--------|------|-------|----------------|--------------------|-----------| -----|------------|")
        for pname, pd in n["planets"].items():
            sign = pd["PlanetRasiSign"]["Name"]
            h = pd["HousePlanetOccupiesBasedOnLongitudes"].replace("House", "")
            retro = "Yes" if pd.get("Retrograde") else "No"
            md.append(f"| {pname} | {sign} | {h} | {round(pd['DegreeInSign'], 2)}° | {round(pd['NirayanaLongitude'], 2)}° | {pd['Nakshatra']} | {pd['Pada']} | {retro} |")

        # Houses
        md.append("\n**Houses (sign = lord):**")
        for i in range(1, 13):
            h = n["houses"][str(i)]
            md.append(f"- House {i}: {h['HouseSignName']} (lord: {h['SignLord']})")

        # Panchanga
        p = n.get("panchanga", {})
        ti = p.get("tithi", {})
        na = p.get("nakshatra", {})
        day_birth = "Yes" if p.get("is_day_birth") else "No"
        md.append(f"\n### Panchanga (Vedic Calendar Elements)")
        md.append("Panchanga consists of five elements: Tithi (lunar day), Nakshatra (lunar mansion), Yoga (Sun-Moon angular relationship), Karana (half-tithi), and weekday.\n")
        md.append(f"- **Tithi:** {ti.get('name','?')} (#{ti.get('number','?')})")
        md.append(f"- **Nakshatra:** {na.get('name','?')}, Pada {na.get('pada','?')}")
        md.append(f"- **Yoga:** {p.get('yoga','?')}")
        md.append(f"- **Karana:** {p.get('karana','?')}")
        md.append(f"- **Day of week:** {p.get('day_of_week','?')}")
        md.append(f"- **Day birth (Sun above horizon):** {day_birth}")

        # Dignities
        digs = rc.get("dignities", {})
        if digs:
            md.append(f"\n### Planetary Dignities")
            md.append("Dignity shows the strength of a planet based on its sign placement: Exalted (strongest), Own Sign / Mooltrikona (strong), Normal (neutral), Debilitated (weakest).\n")
            for pl, statuses in digs.items():
                md.append(f"- **{pl}:** {', '.join(statuses)}")

        # Aspects
        asps = rc.get("aspects", {})
        if asps:
            md.append(f"\n### Graha Drishti (Planetary Aspects)")
            md.append("Vedic planetary aspects — each planet casts its influence on the listed signs.\n")
            for pl, signs in asps.items():
                md.append(f"- **{pl}** aspects: {', '.join(signs)}")

        # Chara Karakas
        ck = rc.get("chara_karakas", {})
        if ck:
            md.append(f"\n### Chara Karakas (Variable Significators)")
            md.append("Chara Karakas assign life-role significators based on planetary degrees in this specific birth chart.\n")
            karaka_desc = {
                "Atmakaraka": "soul, self (highest degree planet)",
                "Amatyakaraka": "mind, career",
                "Bhratrikaraka": "siblings, courage",
                "Matrikaraka": "mother, nurturing",
                "Putrakaraka": "children, creativity",
                "Gnatikaraka": "rivals, diseases",
                "Darakaraka": "spouse (lowest degree planet)",
            }
            for kname, kdata in ck.items():
                desc = karaka_desc.get(kname, "")
                desc_str = f" — {desc}" if desc else ""
                md.append(f"- **{kname}**{desc_str}: {kdata['planet']} ({kdata['degree_in_sign']}°)")

        # Yogi
        yp = rc.get("yogi_planets", {})
        if yp:
            md.append(f"\n### Yogi Planets")
            md.append("Yogi planets are derived from the Sun-Moon degree sum. The Yogi planet brings prosperity, the Avayogi obstructs, and the Sahayogi supports the Yogi.\n")
            md.append(f"- **Yogi:** {yp['yogi_planet']} (nakshatra: {yp['yogi_nakshatra']}, point: {yp['yogi_point_sign']} {yp['yogi_point']}°)")
            md.append(f"- **Avayogi:** {yp['avayogi_planet']} (nakshatra: {yp['avayogi_nakshatra']})")
            md.append(f"- **Sahayogi:** {yp['sahayogi_planet']}")

    # ─── Ashtakavarga ──────────────────────────────────────────────────────────
    av_data = extra.get("ashtakavarga")
    if av_data:
        positions = extra.get("positions", {})
        md.append("\n---")
        md.append("## Ashtakavarga (Planetary Strength by Sign)")
        md.append("The Ashtakavarga system assigns bindus (points, 0-8) to each sign for each planet. "
                  "SAV (Sarvashtakavarga) is the total across all planets — signs with SAV ≥ 30 are strong, "
                  "≤ 25 are weak. Planets transiting high-bindu signs give better results.\n")
        # SAV table with natal planets
        md.append("### SAV (Total Strength per Sign)")
        header = "| Sign | SAV |"
        sep = "|------|-----|"
        natal_cols = " Natal Planets |"
        natal_sep = "---------------|"
        header += natal_cols; sep += natal_sep
        md.append(header); md.append(sep)
        for i, sign in enumerate(SIGNS):
            planets_here = [p for p in PLANETS if _sign_idx(positions[p]) == i]
            planet_str = ", ".join(planets_here) if planets_here else "—"
            md.append(f"| {sign} | {av_data['sav'][i]} | {planet_str} |")
        md.append(f"\nSAV Total: {av_data['sav_total']} (invariant = 337)\n")

        # BAV highlights (extreme values only)
        md.append("### BAV Highlights (Notable Strengths/Weaknesses)")
        md.append("Only showing bindus ≤ 2 (weak) or ≥ 7 (strong) per planet per sign.\n")
        has_highlights = False
        for planet in ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]:
            bav = av_data["bav"].get(planet, [])
            extremes = []
            for i, b in enumerate(bav):
                if b <= 2:
                    extremes.append(f"{SIGNS[i]}: **{b}** (weak)")
                elif b >= 7:
                    extremes.append(f"{SIGNS[i]}: **{b}** (strong)")
            if extremes:
                has_highlights = True
                md.append(f"- **{planet}:** {'; '.join(extremes)}")
        if not has_highlights:
            md.append("No extreme BAV values (all between 3-6).")

    # ─── Yogas ────────────────────────────────────────────────────────────────
    yogas = extra.get("yogas", [])
    if yogas:
        md.append("\n---")
        md.append("## Yogas (Planetary Combinations)")
        md.append("Yogas are specific planetary configurations that indicate talents, fortunes, or challenges. "
                  "Strength: Strong > Moderate > Mild.\n")
        # Group by category
        cats = {}
        for y in yogas:
            cat = y.get("category", "Other")
            cats.setdefault(cat, []).append(y)
        for cat, ylist in cats.items():
            md.append(f"\n### {cat}")
            for y in ylist:
                strength = f" ({y['strength']})" if y.get("strength") else ""
                planets = ", ".join(y.get("planets", []))
                houses = ", ".join(str(h) for h in y.get("houses", []))
                loc = f" — planets: {planets}" if planets else ""
                if houses:
                    loc += f", houses: {houses}"
                md.append(f"- **{y['name']}**{strength}{loc}")
                if y.get("description"):
                    md.append(f"  {y['description']}")

    # ─── Doshas ───────────────────────────────────────────────────────────────
    doshas = extra.get("doshas", [])
    if doshas:
        md.append("\n---")
        md.append("## Doshas (Afflictions)")
        md.append("Doshas are problematic planetary combinations indicating challenges or karmic patterns.\n")
        for d in doshas:
            status = f"**{d['severity']}**" if d.get("present") else "Absent"
            md.append(f"- **{d['name']}:** {status}")
            if d.get("details"):
                md.append(f"  {d['details']}")

    # ─── Bhava Chalit ─────────────────────────────────────────────────────────
    bc = extra.get("bhava_chalit")
    if bc:
        md.append("\n---")
        md.append("## Bhava Chalit Chart")
        md.append("The Bhava Chalit chart uses the ascendant degree as the midpoint of the 1st house "
                  "(not the cusp). Planets near sign boundaries may shift houses compared to the Rasi chart. "
                  "Use this for event prediction and house-level analysis.\n")
        shifted = bc.get("shifted_planets", [])
        if shifted:
            md.append("| Planet | Rasi House | Rasi Sign | Bhava House | Bhava Sign |")
            md.append("|--------|------------|-----------|-------------|------------|")
            for sp in shifted:
                md.append(f"| {sp['planet']} | {sp['rasi_house']} | {sp['rasi_sign']} | {sp['bhava_house']} | {sp['bhava_sign']} |")
        else:
            md.append("No planets shift between Rasi and Bhava houses.")

    # ─── Divisional Charts (D2, D3, D9, D10) ─────────────────────────────────
    varga_order = ["D2", "D3", "D9", "D10"]
    first_varga = True
    for vkey in varga_order:
        desc = VARGA_FUNCS[vkey][0]
        fname = f"{desc.split('—')[0].strip().lower().replace(' ','_')}_{vkey.lower()}.json"
        fpath = raw_main / fname
        if fpath.exists():
            if first_varga:
                md.append("\n---")
                md.append("## Divisional Charts (Vargas)")
                md.append("Divisional charts subdivide each zodiac sign to reveal details about specific life areas. Planets may change signs in divisional charts compared to D1.\n")
                first_varga = False
            chart = json.loads(fpath.read_text("utf-8"))
            md.append(f"\n### {vkey} {desc}")
            md.append(_fmt_varga_md(chart))

    # ─── Vimshottari Dasa ─────────────────────────────────────────────────────
    dasa_path = raw_main / "dasa_timeline.json"
    if dasa_path.exists():
        dasa = json.loads(dasa_path.read_text("utf-8"))
        tl = dasa.get("full_timeline", [])
        levels = dasa.get("levels", 2)
        detail_range = dasa.get("detail_range")

        md.append(f"\n---")
        md.append(f"## Vimshottari Dasa (Planetary Period System)")
        md.append("The Vimshottari Dasa is the primary Vedic timing system. Life is divided into "
                  "major periods (Mahadasha, 6–20 years each) ruled by a planet, and progressively "
                  "finer sub-periods within each. The starting period is determined by the Moon's "
                  "Nakshatra at birth.\n")
        md.append(f"**Depth:** {levels} ({DASA_LEVEL_NAMES.get(levels, '?')})")
        if detail_range and detail_range.get("start"):
            md.append(f"**Detail range (levels 3+):** {detail_range['start']} to {detail_range['end']}")
        md.append("")

        # Mahadasha timeline
        md.append("### Mahadasha Timeline (Major Periods)")
        md.append("| Planet | Start Date | End Date |")
        md.append("|--------|------------|----------|")
        for ev in tl:
            if ev["level"] == 1:
                md.append(f"| {ev['lords'][0]} | {ev['start_date']} | {ev['end_date']} |")

        # Antardasha
        if levels >= 2:
            md.append("\n### Antardasha Detail (Sub-Periods)")
            md.append("Format: Mahadasha / Antardasha: start – end\n")
            cur_lord = None
            for ev in tl:
                if ev["level"] == 1:
                    cur_lord = ev["lords"][0]
                    md.append(f"\n**{cur_lord} Mahadasha ({ev['start_date']} – {ev['end_date']})**")
                elif ev["level"] == 2:
                    md.append(f"- {'/'.join(ev['lords'])}: {ev['start_date']} – {ev['end_date']}")

        # Deep dasha (levels 3+)
        if levels >= 3:
            deep_events = [ev for ev in tl if ev["level"] >= 3]
            if deep_events:
                max_deep = max(ev["level"] for ev in deep_events)
                min_deep = 3
                if min_deep == max_deep:
                    level_label = DASA_LEVEL_NAMES.get(min_deep, f"Level {min_deep}")
                else:
                    level_label = (f"{DASA_LEVEL_NAMES.get(min_deep, f'L{min_deep}')} through "
                                   f"{DASA_LEVEL_NAMES.get(max_deep, f'L{max_deep}')}")
                md.append(f"\n### Deep Dasha Detail ({level_label})")
                if detail_range and detail_range.get("start"):
                    md.append(f"Showing {level_label} for {detail_range['start']} to {detail_range['end']}.\n")
                else:
                    md.append(f"Showing {level_label} for default ±3 years from today.\n")
                md.append("Each line shows the full lord chain with start and end dates. "
                          "Indentation indicates nesting depth.\n")
                for ev in deep_events:
                    indent = "  " * (ev["level"] - 2)
                    lords_str = "/".join(ev["lords"])
                    if ev["level"] >= 4 and "start_datetime" in ev:
                        time_str = f"{ev['start_datetime']} – {ev['end_datetime']}"
                    else:
                        time_str = f"{ev['start_date']} – {ev['end_date']}"
                    md.append(f"{indent}- {lords_str}: {time_str}")

    # ─── Transits v2 ─────────────────────────────────────────────────────────
    transit_data = extra.get("transits")
    if transit_data:
        tr = transit_data.get("range", {})
        md.append(f"\n---")
        md.append(f"## Transits — Sign Ingresses ({tr.get('from', '?')} to {tr.get('to', '?')})")
        md.append("Sign ingresses for slow-moving planets (Jupiter, Saturn, Rahu, Ketu) with SAV bindus "
                  "and natal aspects. High SAV bindus (≥30) indicate favorable transits; low (≤25) indicate challenges.\n")

        ingresses = transit_data.get("slow_planet_ingresses", {})
        for planet in ["Jupiter", "Saturn", "Rahu", "Ketu"]:
            periods = ingresses.get(planet, [])
            if not periods:
                continue
            md.append(f"\n### {planet} Transits")
            md.append(f"| Sign | House | Entry | Exit | SAV | Natal Aspects |")
            md.append(f"|------|-------|-------|------|-----|---------------|")
            for p in periods:
                aspects = p.get("natal_aspects", [])
                asp_str = "; ".join(f"{a['aspect_type']} {a['natal_planet']}" for a in aspects) if aspects else "—"
                md.append(f"| {p['sign']} | {p['house']} | {p['entry_date']} | {p.get('exit_date', '—')} | {p.get('sav_bindus', '?')} | {asp_str} |")

        # Sade Sati
        sade_sati = transit_data.get("sade_sati", {})
        if sade_sati:
            md.append(f"\n### Sade Sati (Saturn's 7.5 Year Transit)")
            md.append("Sade Sati occurs when Saturn transits through the sign before, the same sign as, "
                      "and the sign after the natal Moon. It brings karmic lessons and transformation.\n")
            if sade_sati.get("active"):
                md.append(f"**Status:** Active — {sade_sati.get('current_phase', '?')} phase")
            else:
                md.append("**Status:** Not currently active")
            periods = sade_sati.get("periods", [])
            if periods:
                md.append("\n| Phase | Saturn Sign | Start | End |")
                md.append("|-------|-------------|-------|-----|")
                for sp in periods:
                    md.append(f"| {sp['phase']} | {sp['saturn_sign']} | {sp['start']} | {sp['end']} |")

    # ─── Write ────────────────────────────────────────────────────────────────
    out_path = raw_parent / "llm_main.md"
    out_path.write_text("\n".join(md), encoding="utf-8")
    P.saved(str(out_path))


def generate_llm_additional(cfg, raw_add, raw_parent, P):
    """Generate LLM-optimized Markdown aggregating all additional/ JSON files."""
    md = []
    md.append(f"# {cfg['name']} — Vedic Astrology (Additional Charts)")
    md.append(f"Birth: {cfg['birth_date']} {cfg['birth_time']} UTC{cfg['timezone']}, {cfg['city']} ({cfg['latitude']}, {cfg['longitude']})")
    md.append("")
    md.append("> This file contains additional divisional charts and annual prediction charts.")
    md.append("> All positions are sidereal (True Chitrapaksha ayanamsa). See the main charts file for D1 natal data.")

    # ─── Divisional Charts ────────────────────────────────────────────────────
    add_vargas = [k for k in VARGA_FUNCS if k not in MAIN_VARGAS]
    first_varga = True
    for vkey in add_vargas:
        desc = VARGA_FUNCS[vkey][0]
        fname = f"{desc.split('—')[0].strip().lower().replace(' ','_')}_{vkey.lower()}.json"
        fpath = raw_add / fname
        if fpath.exists():
            if first_varga:
                md.append("\n## Additional Divisional Charts (Vargas)")
                md.append("These charts subdivide zodiac signs further to reveal details about specific life areas. The \"D\" number indicates the subdivision factor (e.g. D12 divides each sign into 12 parts).\n")
                first_varga = False
            chart = json.loads(fpath.read_text("utf-8"))
            md.append(f"\n### {vkey} {desc}")
            md.append(_fmt_varga_md(chart))

    # ─── Tajaka ───────────────────────────────────────────────────────────────
    tajaka_path = raw_add / "tajaka_varshaphal.json"
    if tajaka_path.exists():
        tajaka = json.loads(tajaka_path.read_text("utf-8"))
        md.append(f"\n---")
        md.append(f"## Tajaka Varshaphal (Solar Return Annual Charts)")
        md.append("A Tajaka chart is cast for the exact moment when the Sun returns to its natal sidereal longitude each year (solar return). It is used for annual predictions — the planetary positions in each year's chart indicate the themes and events for that year.\n")
        for year in sorted(tajaka.keys()):
            ch = tajaka[year]
            dt = ch.get("solar_return_datetime", "?")
            md.append(f"\n### Year {year} — Solar return: {dt}")
            md.append(_fmt_annual_chart_md(ch))

    # ─── Tithi Pravesha ───────────────────────────────────────────────────────
    tp_path = raw_add / "tithi_pravesha.json"
    if tp_path.exists():
        tp = json.loads(tp_path.read_text("utf-8"))
        md.append(f"\n---")
        md.append(f"## Tithi Pravesha (Annual Tithi Return Charts)")
        md.append("Tithi Pravesha is a Vedic annual chart cast for the moment when the Sun-Moon angular relationship (tithi) returns to the same tithi as at birth. It is used as an alternative annual prediction method, especially in the tradition of Pt. Sanjay Rath.\n")
        for year in sorted(tp.keys()):
            ch = tp[year]
            dt = ch.get("tithi_pravesha_datetime", "?")
            md.append(f"\n### Year {year} — Tithi return: {dt}")
            md.append(_fmt_annual_chart_md(ch))

    # ─── Write ────────────────────────────────────────────────────────────────
    out_path = raw_parent / "llm_additional.md"
    out_path.write_text("\n".join(md), encoding="utf-8")
    P.saved(str(out_path))


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    args = parse_args()
    cfg = load_config(args.config)
    skip_w = cfg.get("skip_western") or args.skip_western
    skip_t = args.skip_tajaka
    has_p2 = args.person2 is not None

    total = 4 + (0 if skip_t else 1) + (1 if has_p2 else 0) + (0 if skip_w else 1)
    P = Progress(total)
    P.banner(cfg)
    base, raw_main, raw_add, analysis = setup_dirs(cfg)
    save_json(raw_main / "birth_data.json", cfg, P)

    # Phase 1: Natal + All Vargas + Special
    natal, positions, retrogrades, asc_sid, birth_jd = phase_natal(cfg, raw_main, raw_add, P)
    moon_lon = positions["Moon"]
    sun_lon = positions["Sun"]

    # Phase 2: Ashtakavarga, Yogas, Doshas, Bhava Chalit
    P.phase("Ashtakavarga + Yogas + Doshas + Bhava Chalit")
    ashtakavarga = calc_ashtakavarga(positions, asc_sid)
    P.item("Ashtakavarga", f"SAV total = {ashtakavarga['sav_total']}")
    yogas = detect_yogas(positions, asc_sid, retrogrades)
    P.item("Yogas", f"{len(yogas)} detected")
    doshas = detect_doshas(positions, asc_sid)
    P.item("Doshas", f"{len([d for d in doshas if d['present']])} present")
    bhava_chalit = calc_bhava_chalit(positions, asc_sid)
    P.item("Bhava Chalit", f"{len(bhava_chalit['shifted_planets'])} planets shifted")
    save_json(raw_main / "ashtakavarga.json", ashtakavarga, P)
    save_json(raw_main / "yogas.json", yogas, P)
    save_json(raw_main / "doshas.json", doshas, P)
    save_json(raw_main / "bhava_chalit.json", bhava_chalit, P)
    P.done()

    # Phase 3: Dasa
    phase_dasa(cfg, raw_main, P, birth_jd, moon_lon,
               dasha_levels=args.dasha_levels,
               dasha_from=args.dasha_from, dasha_to=args.dasha_to)

    # Phase 4: Transits v2
    P.phase("Transits — sign ingresses + Sade Sati")
    tz = cfg.get("current_timezone", cfg["timezone"])
    moon_sign_idx = _sign_idx(moon_lon)
    sav = ashtakavarga["sav"]
    import datetime as _dt
    _now = _dt.datetime.now(_dt.timezone.utc)
    now_jd = swe.julday(_now.year, _now.month, _now.day, _now.hour + _now.minute / 60.0)
    current_dasa = dasa_at_time(birth_jd, now_jd, moon_lon, levels=5)
    transits = calc_transits_v2(
        positions, asc_sid, tz, moon_sign_idx, sav,
        transit_from=args.transit_from, transit_to=args.transit_to,
    )
    save_json(raw_main / "transits_v2.json", transits, P)
    save_json(raw_main / "current_dasa.json", current_dasa, P)
    sade_sati = transits.get("sade_sati", {})
    ss_status = "Active" if sade_sati.get("active") else "Inactive"
    P.item("Sade Sati", ss_status)
    ingress_count = sum(len(v) for v in transits.get("slow_planet_ingresses", {}).values())
    P.item("Ingresses", f"{ingress_count} sign changes")
    P.done()

    # Phase 5: Tajaka + Tithi Pravesha
    if not skip_t:
        birth_tithi = _norm(moon_lon - sun_lon)
        phase_tajaka(cfg, raw_add, P, sun_lon, birth_tithi)

    # Phase 6: Synastry
    if has_p2:
        cfg2 = load_config(args.person2)
        phase_synastry(cfg, cfg2, raw_main, P)

    # Phase 7: Western
    if not skip_w:
        phase_western(cfg, raw_main, P)

    # LLM-optimized aggregated Markdown files
    raw_parent = raw_main.parent
    extra = {
        "current_dasa": current_dasa,
        "ashtakavarga": ashtakavarga,
        "yogas": yogas,
        "doshas": doshas,
        "bhava_chalit": bhava_chalit,
        "transits": transits,
        "positions": positions,
    }
    generate_llm_main(cfg, raw_main, raw_parent, P, extra)
    generate_llm_additional(cfg, raw_add, raw_parent, P)

    P.finish(str(base))
    return base, raw_main, raw_add, analysis

if __name__ == "__main__":
    main()
