"""
Vedic Astrology Calculation Engine
===================================
Pure calculation functions extracted from calculate_all_v4.py.
No file I/O, no CLI, no progress display — returns dicts only.
"""

import math
import swisseph as swe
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

def parse_time_to_utc(birth_date, birth_time, timezone):
    """Parse DD/MM/YYYY + HH:MM + timezone string to Julian Day UT."""
    dd, mm, yyyy = birth_date.split("/")
    hh, mi = birth_time.split(":")[:2]
    hour = int(hh) + int(mi) / 60.0
    sign = 1
    tz = timezone
    if tz.startswith("-"):
        sign = -1; tz = tz[1:]
    elif tz.startswith("+"):
        tz = tz[1:]
    parts = tz.split(":")
    tz_h = int(parts[0]) if parts else 0
    tz_m = int(parts[1]) if len(parts) > 1 else 0
    utc_hour = hour - sign * (tz_h + tz_m / 60.0)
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
            retrogrades[pname] = xx[3] < 0
    return positions, retrogrades


def calc_houses(jd_ut, lat, lon):
    """Tropical house cusps (Placidus) -> sidereal ASC."""
    swe.set_sid_mode(AYANAMSA_ID)
    cusps, ascmc = swe.houses(jd_ut, lat, lon, b'P')
    ayan = swe.get_ayanamsa_ut(jd_ut)
    asc_sid = _norm(float(cusps[0]) - ayan)
    return list(cusps), asc_sid, ayan


def nakshatra_from_lon(lon):
    lon = _norm(lon)
    idx = int(lon / NAK_DEG) % 27
    rem = lon % NAK_DEG
    pada = min(int(rem / (NAK_DEG / 4)) + 1, 4)
    return {"index": idx, "name": NAKSHATRA_NAMES[idx], "pada": pada, "longitude_in_nakshatra": rem}


def tithi_from_lon(sun_lon, moon_lon):
    diff = _norm(moon_lon - sun_lon)
    num = min(int(diff / 12.0) + 1, 30)
    return {"number": num, "name": TITHI_NAMES[num - 1]}


def yoga_from_lon(sun_lon, moon_lon):
    return YOGA_NAMES[int(_norm(sun_lon + moon_lon) / NAK_DEG) % 27]


def karana_from_lon(sun_lon, moon_lon):
    return KARANA_NAMES[int(_norm(moon_lon - sun_lon) / 6.0) % 30]


def day_of_week(jd):
    return ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"][int(jd + 0.5) % 7]


def _jd_to_date(jd):
    y, m, d, u = swe.revjul(jd)
    return f"{int(d):02d}/{int(m):02d}/{int(y)}"


def _jd_to_datetime(jd):
    y, m, d, u = swe.revjul(jd)
    hh = int(u); mm = int((u - hh) * 60); ss = int(((u - hh) * 60 - mm) * 60)
    return f"{int(d):02d}/{int(m):02d}/{int(y)} {hh:02d}:{mm:02d}:{ss:02d}"


# ─── DIVISIONAL CHARTS ───────────────────────────────────────────────────────

def _modality(si):
    return si % 3

def _element(si):
    return si % 4

def lon_to_d2(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    hora = 0 if dis < 15 else 1
    if si % 2 == 0:
        d2_sign = 4 if hora == 0 else 3
    else:
        d2_sign = 3 if hora == 0 else 4
    d2_deg = (dis % 15) * 2
    return d2_sign * 30.0 + d2_deg

def lon_to_d3(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis / 10), 2)
    offsets = [0, 4, 8]
    d3_sign = (si + offsets[part]) % 12
    d3_deg = (dis * 3) % 30
    return d3_sign * 30.0 + d3_deg

def lon_to_d4(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 4 / 30), 3)
    d4_sign = (si + part * 3) % 12
    d4_deg = (dis * 4) % 30
    return d4_sign * 30.0 + d4_deg

def lon_to_d7(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 7 / 30), 6)
    if si % 2 == 0:
        d7_sign = (si + part) % 12
    else:
        d7_sign = (si + 6 + part) % 12
    d7_deg = (dis * 7) % 30
    return d7_sign * 30.0 + d7_deg

def lon_to_d9(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 9 / 30), 8)
    starts = {0:0,4:0,8:0, 1:9,5:9,9:9, 2:6,6:6,10:6, 3:3,7:3,11:3}
    ns = (starts[si] + part) % 12
    nd = (dis * 9) % 30
    return ns * 30.0 + nd

def lon_to_d10(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 10 / 30), 9)
    if si % 2 == 0:
        ds = (si + part) % 12
    else:
        ds = (si + 8 + part) % 12
    dd = (dis * 10) % 30
    return ds * 30.0 + dd

def lon_to_d12(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 12 / 30), 11)
    ds = (si + part) % 12
    dd = (dis * 12) % 30
    return ds * 30.0 + dd

def lon_to_d16(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 16 / 30), 15)
    mod = _modality(si)
    start = [0, 4, 8][mod]
    ds = (start + part) % 12
    dd = (dis * 16) % 30
    return ds * 30.0 + dd

def lon_to_d20(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 20 / 30), 19)
    mod = _modality(si)
    start = [0, 8, 4][mod]
    ds = (start + part) % 12
    dd = (dis * 20) % 30
    return ds * 30.0 + dd

def lon_to_d24(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 24 / 30), 23)
    start = 4 if si % 2 == 0 else 3
    ds = (start + part) % 12
    dd = (dis * 24) % 30
    return ds * 30.0 + dd

def lon_to_d27(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 27 / 30), 26)
    elem = _element(si)
    start = [0, 3, 6, 9][elem]
    ds = (start + part) % 12
    dd = (dis * 27) % 30
    return ds * 30.0 + dd

def lon_to_d30(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    if si % 2 == 0:
        if dis < 5:    ds = 0
        elif dis < 10: ds = 10
        elif dis < 18: ds = 8
        elif dis < 25: ds = 2
        else:          ds = 6
    else:
        if dis < 5:    ds = 1
        elif dis < 12: ds = 5
        elif dis < 20: ds = 11
        elif dis < 25: ds = 9
        else:          ds = 7
    dd = (dis * 30 / 30) % 30
    return ds * 30.0 + dd

def lon_to_d40(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 40 / 30), 39)
    start = 0 if si % 2 == 0 else 6
    ds = (start + part) % 12
    dd = (dis * 40) % 30
    return ds * 30.0 + dd

def lon_to_d45(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 45 / 30), 44)
    mod = _modality(si)
    start = [0, 4, 8][mod]
    ds = (start + part) % 12
    dd = (dis * 45) % 30
    return ds * 30.0 + dd

def lon_to_d60(lon):
    lon = _norm(lon); si = _sign_idx(lon); dis = _deg_in_sign(lon)
    part = min(int(dis * 60 / 30), 59)
    ds = (si + part) % 12
    dd = (dis * 60) % 30
    return ds * 30.0 + dd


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
MAIN_VARGAS = {"D2", "D3", "D9", "D10"}


def build_varga_chart(varga_key, positions, retrogrades, asc_sid, varga_func):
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
        hlon = _norm(lagna + i * 30)
        chart["houses"][str(i + 1)] = {
            "HouseSignName": _sign_name(hlon),
            "SignLord": SIGN_LORDS[_sign_idx(hlon)],
        }
    return chart


# ─── SPECIAL CALCULATIONS ────────────────────────────────────────────────────

def calc_atmakaraka(positions):
    karakas = []
    for p in SEVEN:
        dis = _deg_in_sign(positions[p])
        karakas.append((dis, p))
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
    yogi_point = _norm(sun_lon + moon_lon + 93 + 20 / 60.0)
    yogi_nak = int(yogi_point / NAK_DEG) % 27
    yogi_planet = NAKSHATRA_LORDS[yogi_nak]
    avayogi_nak = (yogi_nak + 5) % 27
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
    special = {"Mars": [4, 8], "Jupiter": [5, 9], "Saturn": [3, 10]}
    aspects = {}
    for p in PLANETS:
        p_si = _sign_idx(positions[p])
        aspected = [(p_si + 6) % 12]
        for extra in special.get(p, []):
            aspected.append((p_si + extra - 1) % 12)
        aspects[p] = [SIGNS[s] for s in aspected]
    return aspects


def calc_dignities(positions):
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

DASA_LEVEL_NAMES = {1: "Mahadasha", 2: "Antardasha", 3: "Pratyantara", 4: "Sookshma", 5: "Prana"}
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
    """Recursively generate dasha sub-periods at current_level and deeper."""
    parent_end_jd = parent_start_jd + parent_duration_years * 365.25
    sub_order = order[parent_lord_idx:] + order[:parent_lord_idx]
    ss = parent_start_jd

    for sl in sub_order:
        sub_years = DASA_YEARS[sl] * parent_duration_years / 120.0
        se = ss + sub_years * 365.25
        if se > parent_end_jd:
            se = parent_end_jd

        lords = lords_above + [sl]

        # For levels >= 3: only emit/recurse if overlapping detail window
        in_window = True
        if current_level >= 3 and detail_start_jd is not None:
            if se < detail_start_jd or ss > detail_end_jd:
                in_window = False

        if in_window:
            event = {
                "level": current_level,
                "lords": lords,
                "start_jd": ss, "end_jd": se,
                "start_date": _jd_to_date(ss),
                "end_date": _jd_to_date(se),
            }
            # Backward-compat keys for levels 1-2
            if current_level == 2:
                event["lord"] = lords[0]
                event["sub_lord"] = lords[1]
            # Datetime for levels 4-5 (periods can be hours-long)
            if current_level >= 4:
                event["start_datetime"] = _jd_to_datetime(ss)
                event["end_datetime"] = _jd_to_datetime(se)
            events.append(event)

        # Recurse deeper if needed
        if current_level < max_level and in_window:
            sl_idx = order.index(sl)
            _recurse_dasha(events, order, sl_idx, ss, sub_years,
                           current_level + 1, max_level, lords,
                           detail_start_jd, detail_end_jd)

        ss = se
        if ss >= parent_end_jd:
            break


def vimshottari_timeline(birth_jd, moon_lon, levels=2, years=100,
                         detail_start_jd=None, detail_end_jd=None):
    """
    Generate Vimshottari Dasha timeline up to `levels` depth.

    Levels 1-2 always cover the full `years` span.
    Levels 3+ are filtered to [detail_start_jd, detail_end_jd].
    If detail range is None and levels >= 3, defaults to +/- 3 years from today.
    """
    # Default detail window for deep levels
    if levels >= 3 and detail_start_jd is None:
        now_jd = swe.julday(2026, 2, 24, 12.0)  # approximate "now"
        try:
            import time as _t
            _now = _t.gmtime()
            now_jd = swe.julday(_now.tm_year, _now.tm_mon, _now.tm_mday, 12.0)
        except Exception:
            pass
        detail_start_jd = now_jd - 3 * 365.25
        detail_end_jd = now_jd + 3 * 365.25

    lord, balance = vimshottari_dasa_at_birth(moon_lon)
    order = DASA_ORDER
    idx = order.index(lord)
    events = []
    start = birth_jd

    for _ in range(years * 2):
        yrs = balance if start == birth_jd else DASA_YEARS[lord]
        end = start + yrs * 365.25

        events.append({
            "level": 1, "lords": [lord], "lord": lord,
            "start_jd": start, "end_jd": end,
            "start_date": _jd_to_date(start), "end_date": _jd_to_date(end),
        })

        if levels >= 2:
            _recurse_dasha(events, order, idx, start, yrs,
                           2, levels, [lord],
                           detail_start_jd, detail_end_jd)

        start = end
        idx = (idx + 1) % 9
        lord = order[idx]
        balance = DASA_YEARS[lord]
        if start - birth_jd > years * 365.25:
            break

    return events


def dasa_at_time(birth_jd, query_jd, moon_lon, levels=5):
    """Find which dasha period is active at query_jd, up to `levels` deep."""
    order = DASA_ORDER
    lord, balance = vimshottari_dasa_at_birth(moon_lon)
    idx = order.index(lord)

    # Level 1: find Mahadasha
    cur = birth_jd
    rem = balance * 365.25
    while cur + rem < query_jd:
        cur += rem
        idx = (idx + 1) % 9
        lord = order[idx]
        rem = DASA_YEARS[lord] * 365.25

    result = {"PD1": lord}
    period_start = cur
    period_years = balance if cur == birth_jd else DASA_YEARS[lord]
    parent_idx = idx

    # Levels 2-5: iteratively subdivide
    for lv in range(2, min(levels, 5) + 1):
        sub_order = order[parent_idx:] + order[:parent_idx]
        elapsed = (query_jd - period_start) / 365.25
        st = 0.0
        found_lord = sub_order[0]
        found_start = period_start
        found_years = DASA_YEARS[sub_order[0]] * period_years / 120.0
        for sl in sub_order:
            sy = DASA_YEARS[sl] * period_years / 120.0
            if st + sy >= elapsed:
                found_lord = sl
                found_start = period_start + st * 365.25
                found_years = sy
                break
            st += sy
        result[f"PD{lv}"] = found_lord
        period_start = found_start
        period_years = found_years
        parent_idx = order.index(found_lord)

    return result


# ─── TAJAKA (SOLAR RETURN) ──────────────────────────────────────────────────

def find_solar_return(natal_sun_lon, year, lat, lon_geo):
    swe.set_sid_mode(AYANAMSA_ID)
    jd_start = swe.julday(year, 1, 1, 0)
    jd_end = swe.julday(year + 1, 1, 1, 0)
    best_jd = jd_start; best_diff = 999
    jd = jd_start
    while jd < jd_end:
        xx, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SIDEREAL)
        diff = abs((_norm(xx[0]) - natal_sun_lon + 180) % 360 - 180)
        if diff < best_diff:
            best_diff = diff; best_jd = jd
        jd += 1
    lo = best_jd - 1; hi = best_jd + 1
    for _ in range(60):
        mid = (lo + hi) / 2
        xx, _ = swe.calc_ut(mid, swe.SUN, swe.FLG_SIDEREAL)
        d = (_norm(xx[0]) - natal_sun_lon + 180) % 360 - 180
        if d < 0: lo = mid
        else: hi = mid
    return (lo + hi) / 2


def calc_tajaka(natal_sun_lon, year, lat, lon_geo):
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
        hlon = _norm(asc_sid + i * 30)
        chart["houses"][str(i + 1)] = {"sign": _sign_name(hlon), "lord": SIGN_LORDS[_sign_idx(hlon)]}
    return chart


# ─── TITHI PRAVESHA ──────────────────────────────────────────────────────────

def find_tithi_pravesha(natal_sun_lon, birth_tithi_angle, year, lat, lon_geo):
    sr_jd = find_solar_return(natal_sun_lon, year, lat, lon_geo)
    swe.set_sid_mode(AYANAMSA_ID)
    target_tithi_start = (birth_tithi_angle // 12) * 12
    best_jd = sr_jd; best_diff = 999
    for offset_hours in range(-360, 360):
        jd = sr_jd + offset_hours / 24.0
        sun_xx, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SIDEREAL)
        moon_xx, _ = swe.calc_ut(jd, swe.MOON, swe.FLG_SIDEREAL)
        sun_d = _norm(sun_xx[0]) - natal_sun_lon
        tithi_angle = _norm(moon_xx[0] - sun_xx[0])
        tithi_diff = abs((tithi_angle - target_tithi_start + 180) % 360 - 180)
        sun_diff = abs((sun_d + 180) % 360 - 180)
        combined = tithi_diff + sun_diff * 2
        if combined < best_diff:
            best_diff = combined; best_jd = jd
    for offset_min in range(-60, 61):
        jd = best_jd + offset_min / 1440.0
        sun_xx, _ = swe.calc_ut(jd, swe.SUN, swe.FLG_SIDEREAL)
        moon_xx, _ = swe.calc_ut(jd, swe.MOON, swe.FLG_SIDEREAL)
        tithi_angle = _norm(moon_xx[0] - sun_xx[0])
        tithi_diff = abs((tithi_angle - target_tithi_start + 180) % 360 - 180)
        if tithi_diff < best_diff:
            best_diff = tithi_diff; best_jd = jd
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


# ─── ORCHESTRATOR ─────────────────────────────────────────────────────────────

def calculate_all(name, birth_date, birth_time, timezone, lat, lon, city,
                  progress_callback=None,
                  dasha_levels=2, dasha_detail_start=None, dasha_detail_end=None,
                  transit_from=None, transit_to=None,
                  tajaka_from_year=None, tajaka_to_year=None):
    """
    Run all Vedic astrology calculations and return a single result dict.

    progress_callback(phase_name, phase_num, total_phases) is called before each phase.
    """
    total_phases = 6
    result = {
        "birth_data": {
            "name": name, "birth_date": birth_date, "birth_time": birth_time,
            "timezone": timezone, "latitude": lat, "longitude": lon, "city": city,
        },
    }

    def _cb(phase_name, num):
        if progress_callback:
            progress_callback(phase_name, num, total_phases)

    # Phase 1: Natal + All Divisional Charts
    _cb("Calculating natal chart and divisional charts...", 1)
    jd = parse_time_to_utc(birth_date, birth_time, timezone)
    positions, retrogrades = calc_positions(jd)
    cusps, asc_sid, ayan = calc_houses(jd, lat, lon)

    # D1 Rashi
    natal = {
        "planets": {}, "houses": {}, "panchanga": {},
        "ayanamsa": ayan,
        "ayanamsa_type": "True Chitrapaksha (SE_SIDM_TRUE_CITRA)",
        "julian_day": jd,
    }
    for pname in PLANETS:
        lp = positions[pname]
        naks = nakshatra_from_lon(lp)
        natal["planets"][pname] = {
            "PlanetRasiSign": {"Name": _sign_name(lp)},
            "HousePlanetOccupiesBasedOnLongitudes": f"House{_house_from_lon(lp, asc_sid)}",
            "NirayanaLongitude": lp,
            "DegreeInSign": round(_deg_in_sign(lp), 4),
            "Nakshatra": naks["name"], "Pada": naks["pada"],
            "Retrograde": retrogrades[pname],
        }
    for i in range(12):
        hlon = _norm(asc_sid + i * 30)
        natal["houses"][str(i + 1)] = {"HouseSignName": _sign_name(hlon), "SignLord": SIGN_LORDS[_sign_idx(hlon)]}

    sun_l = positions["Sun"]; moon_l = positions["Moon"]
    natal["panchanga"] = {
        "tithi": tithi_from_lon(sun_l, moon_l),
        "nakshatra": nakshatra_from_lon(moon_l),
        "yoga": yoga_from_lon(sun_l, moon_l),
        "karana": karana_from_lon(sun_l, moon_l),
        "day_of_week": day_of_week(jd),
        "is_day_birth": 6 <= int(birth_time.split(":")[0]) < 18,
    }

    rasi_chakra = {
        "ascendant": {"longitude": asc_sid, "sign": _sign_name(asc_sid), "degree": round(_deg_in_sign(asc_sid), 4)},
        "dignities": calc_dignities(positions),
        "aspects": calc_rasi_aspects(positions),
        "chara_karakas": calc_atmakaraka(positions),
        "yogi_planets": calc_yogi_planets(sun_l, moon_l),
    }
    natal["rasi_chakra"] = rasi_chakra
    result["natal"] = natal

    # All divisional charts
    main_vargas = {}
    additional_vargas = {}
    for vkey, (desc, vfunc) in VARGA_FUNCS.items():
        chart = build_varga_chart(vkey, positions, retrogrades, asc_sid, vfunc)
        if vkey in MAIN_VARGAS:
            main_vargas[vkey] = chart
        else:
            additional_vargas[vkey] = chart
    result["main_vargas"] = main_vargas
    result["additional_vargas"] = additional_vargas

    # Phase 2: Ashtakavarga, Yogas, Doshas, Bhava Chalit
    _cb("Calculating Ashtakavarga, Yogas, Doshas, Bhava Chalit...", 2)
    result["ashtakavarga"] = calc_ashtakavarga(positions, asc_sid)
    result["yogas"] = detect_yogas(positions, asc_sid, retrogrades)
    result["doshas"] = detect_doshas(positions, asc_sid)
    result["bhava_chalit"] = calc_bhava_chalit(positions, asc_sid)

    # Phase 3: Dasa
    level_name = DASA_LEVEL_NAMES.get(dasha_levels, f"Level {dasha_levels}")
    _cb(f"Calculating Vimshottari Dasa ({level_name})...", 3)

    detail_start_jd = None
    detail_end_jd = None
    if dasha_detail_start:
        detail_start_jd = parse_time_to_utc(dasha_detail_start, "00:00", timezone)
    if dasha_detail_end:
        detail_end_jd = parse_time_to_utc(dasha_detail_end, "23:59", timezone)

    timeline = vimshottari_timeline(jd, moon_l, levels=dasha_levels, years=100,
                                    detail_start_jd=detail_start_jd,
                                    detail_end_jd=detail_end_jd)
    result["dasa"] = {
        "full_timeline": timeline,
        "levels": dasha_levels,
        "detail_range": {
            "start": dasha_detail_start,
            "end": dasha_detail_end,
        } if dasha_levels >= 3 else None,
    }

    # Current dasha (for header context)
    now_jd = swe.julday(2026, 2, 24, 12.0)
    try:
        import time as _t
        _now = _t.gmtime()
        now_jd = swe.julday(_now.tm_year, _now.tm_mon, _now.tm_mday, 12.0)
    except Exception:
        pass
    result["current_dasa"] = dasa_at_time(jd, now_jd, moon_l, levels=5)

    # Phase 4: Transits v2
    _cb("Calculating transits, Sade Sati...", 4)
    moon_sign_idx = _sign_idx(moon_l)
    sav = result["ashtakavarga"]["sav"]
    result["transits"] = calc_transits_v2(
        positions, asc_sid, timezone, moon_sign_idx, sav,
        transit_from=transit_from, transit_to=transit_to,
    )

    # Phase 5: Tajaka + Tithi Pravesha (±10 years from current year, or custom)
    _cb("Calculating Tajaka and Tithi Pravesha annual charts...", 5)
    import datetime as _dt
    current_year = _dt.datetime.now().year
    taj_from = tajaka_from_year if tajaka_from_year is not None else (current_year - 10)
    taj_to = tajaka_to_year if tajaka_to_year is not None else (current_year + 10)

    tajaka_years = {}
    for year in range(taj_from, taj_to + 1):
        try:
            tajaka_years[str(year)] = calc_tajaka(sun_l, year, lat, lon)
        except Exception:
            pass
    result["tajaka"] = tajaka_years

    birth_tithi_angle = _norm(moon_l - sun_l)
    tithi_years = {}
    for year in range(taj_from, taj_to + 1):
        try:
            tithi_years[str(year)] = find_tithi_pravesha(sun_l, birth_tithi_angle, year, lat, lon)
        except Exception:
            pass
    result["tithi_pravesha"] = tithi_years

    # Phase 6: Done
    _cb("Generating markdown files...", 6)

    return result
