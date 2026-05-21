"""
Transit Calculation Module v2
=============================
Replaces the old monthly sign snapshots with:
- Sign ingress dates for slow planets (Jupiter, Saturn, Rahu, Ketu)
- SAV bindus for each transit sign
- Natal aspects from transit positions
- Sade Sati detection and periods
"""

import swisseph as swe

AYANAMSA_ID = 27  # swe.SIDM_TRUE_CITRA
SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]
# Slow planets for transit analysis
SLOW_PLANETS = {
    "Jupiter": swe.JUPITER,
    "Saturn": swe.SATURN,
    "Rahu": swe.TRUE_NODE,
}
# Special Vedic aspects (house offsets that each planet aspects, in addition to 7th)
SPECIAL_ASPECTS = {"Mars": [4, 8], "Jupiter": [5, 9], "Saturn": [3, 10]}

PLANETS_ALL = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]


def _norm(d):
    return d % 360.0


def _si(lon):
    return int(_norm(lon) / 30) % 12


def _jd_to_date(jd):
    y, m, d, u = swe.revjul(jd)
    return f"{int(d):02d}/{int(m):02d}/{int(y)}"


def _date_to_jd(date_str, timezone):
    """Convert DD/MM/YYYY + timezone to Julian Day UT."""
    dd, mm, yyyy = date_str.split("/")
    sign = 1
    tz = timezone
    if tz.startswith("-"):
        sign = -1
        tz = tz[1:]
    elif tz.startswith("+"):
        tz = tz[1:]
    parts = tz.split(":")
    tz_h = int(parts[0]) if parts else 0
    tz_m = int(parts[1]) if len(parts) > 1 else 0
    utc_hour = 12.0 - sign * (tz_h + tz_m / 60.0)
    return swe.julday(int(yyyy), int(mm), int(dd), utc_hour)


def _get_sid_lon(planet_id, jd):
    """Get sidereal longitude for a planet at a given Julian Day."""
    swe.set_sid_mode(AYANAMSA_ID)
    flags = swe.FLG_SIDEREAL | swe.FLG_SPEED | swe.FLG_MOSEPH
    xx, _ = swe.calc_ut(jd, planet_id, flags)
    return _norm(xx[0])


# ─── SIGN INGRESS DETECTION ────────────────────────────────────────────────

def _find_sign_ingresses(planet_id, jd_start, jd_end, is_node=False):
    """
    Find all dates when a planet changes zodiacal sign within [jd_start, jd_end].

    Uses coarse daily scan followed by bisection for precision.
    For Rahu/Ketu (nodes), signs progress in reverse order.

    Returns list of {"sign_idx", "sign_name", "entry_jd", "entry_date"}.
    """
    ingresses = []
    step = 1.0  # daily scan

    prev_jd = jd_start
    prev_sign = _si(_get_sid_lon(planet_id, prev_jd))

    jd = jd_start + step
    while jd <= jd_end:
        cur_sign = _si(_get_sid_lon(planet_id, jd))
        if cur_sign != prev_sign:
            # Bisect to find exact ingress moment
            lo, hi = prev_jd, jd
            for _ in range(30):  # ~1 second precision
                mid = (lo + hi) / 2.0
                mid_sign = _si(_get_sid_lon(planet_id, mid))
                if mid_sign == prev_sign:
                    lo = mid
                else:
                    hi = mid
            ingress_jd = (lo + hi) / 2.0
            ingresses.append({
                "sign_idx": cur_sign,
                "sign_name": SIGNS[cur_sign],
                "entry_jd": ingress_jd,
                "entry_date": _jd_to_date(ingress_jd),
            })
            prev_sign = cur_sign

        prev_jd = jd
        jd += step

    return ingresses


def _build_sign_periods(planet_name, planet_id, jd_start, jd_end, asc_sid,
                         natal_positions, sav, is_node=False):
    """
    Build sign-period entries for a slow planet: entry/exit dates, house, SAV bindus, natal aspects.
    """
    ingresses = _find_sign_ingresses(planet_id, jd_start, jd_end, is_node)

    # Initial sign at jd_start
    start_sign = _si(_get_sid_lon(planet_id, jd_start))
    asc_sign = _si(asc_sid)

    periods = []

    # First period: from jd_start to first ingress
    if ingresses:
        first_entry_jd = ingresses[0]["entry_jd"]
    else:
        first_entry_jd = jd_end

    house = (start_sign - asc_sign) % 12 + 1
    sav_bindus = sav[start_sign] if sav else None
    natal_asp = _transit_natal_aspects(start_sign, natal_positions, planet_name)

    periods.append({
        "sign": SIGNS[start_sign],
        "entry_date": _jd_to_date(jd_start),
        "exit_date": _jd_to_date(first_entry_jd),
        "house": house,
        "sav_bindus": sav_bindus,
        "natal_aspects": natal_asp,
    })

    # Subsequent periods
    for i, ing in enumerate(ingresses):
        if i + 1 < len(ingresses):
            exit_jd = ingresses[i + 1]["entry_jd"]
        else:
            exit_jd = jd_end

        sign_idx = ing["sign_idx"]
        house = (sign_idx - asc_sign) % 12 + 1
        sav_bindus = sav[sign_idx] if sav else None
        natal_asp = _transit_natal_aspects(sign_idx, natal_positions, planet_name)

        periods.append({
            "sign": ing["sign_name"],
            "entry_date": ing["entry_date"],
            "exit_date": _jd_to_date(exit_jd),
            "house": house,
            "sav_bindus": sav_bindus,
            "natal_aspects": natal_asp,
        })

    return periods


def _transit_natal_aspects(transit_sign_idx, natal_positions, transit_planet):
    """
    Compute Vedic rashi drishti from a transit sign to natal planet positions.
    Returns list of {"natal_planet", "aspect_type"}.
    """
    aspects = []
    # All planets aspect 7th sign
    aspected_signs = {(transit_sign_idx + 6) % 12: "7th aspect"}
    # Special aspects
    for offset in SPECIAL_ASPECTS.get(transit_planet, []):
        aspected_signs[(transit_sign_idx + offset - 1) % 12] = f"{offset}th aspect"

    # Also note conjunction (same sign)
    for planet in PLANETS_ALL:
        if planet == transit_planet:
            continue
        p_sign = _si(natal_positions[planet])
        if p_sign == transit_sign_idx:
            aspects.append({"natal_planet": planet, "aspect_type": "conjunction"})
        elif p_sign in aspected_signs:
            aspects.append({"natal_planet": planet, "aspect_type": aspected_signs[p_sign]})

    return aspects


# ─── SADE SATI ──────────────────────────────────────────────────────────────

def _calc_sade_sati(moon_sign_idx, jd_start, jd_end):
    """
    Calculate Sade Sati periods (Saturn transiting Moon sign ± 1).

    Sade Sati has 3 phases:
    - Rising (12th from Moon): Saturn enters sign before Moon sign
    - Peak (Moon sign): Saturn transits Moon's sign
    - Setting (2nd from Moon): Saturn enters sign after Moon sign

    Returns dict with active status and period list.
    """
    sade_sati_signs = {
        (moon_sign_idx - 1) % 12: "Rising (12th from Moon)",
        moon_sign_idx: "Peak (Moon's sign)",
        (moon_sign_idx + 1) % 12: "Setting (2nd from Moon)",
    }

    ingresses = _find_sign_ingresses(swe.SATURN, jd_start, jd_end)

    # Build Saturn sign timeline
    start_sign = _si(_get_sid_lon(swe.SATURN, jd_start))
    timeline = [{"sign_idx": start_sign, "from_jd": jd_start}]
    for ing in ingresses:
        timeline[-1]["to_jd"] = ing["entry_jd"]
        timeline.append({"sign_idx": ing["sign_idx"], "from_jd": ing["entry_jd"]})
    timeline[-1]["to_jd"] = jd_end

    periods = []
    for entry in timeline:
        si = entry["sign_idx"]
        if si in sade_sati_signs:
            periods.append({
                "start": _jd_to_date(entry["from_jd"]),
                "end": _jd_to_date(entry["to_jd"]),
                "phase": sade_sati_signs[si],
                "saturn_sign": SIGNS[si],
            })

    # Merge consecutive periods of the same phase (Saturn retrograde can re-enter a sign)
    merged = []
    for p in periods:
        if merged and merged[-1]["phase"] == p["phase"] and merged[-1]["saturn_sign"] == p["saturn_sign"]:
            merged[-1]["end"] = p["end"]
        else:
            merged.append(dict(p))

    # Check if currently active
    now_jd = swe.julday(2026, 2, 24, 12.0)
    try:
        import time as _t
        _now = _t.gmtime()
        now_jd = swe.julday(_now.tm_year, _now.tm_mon, _now.tm_mday, 12.0)
    except Exception:
        pass

    current_saturn_sign = _si(_get_sid_lon(swe.SATURN, now_jd))
    active = current_saturn_sign in sade_sati_signs
    current_phase = sade_sati_signs.get(current_saturn_sign, None) if active else None

    return {
        "active": active,
        "current_phase": current_phase,
        "moon_sign": SIGNS[moon_sign_idx],
        "sade_sati_signs": [SIGNS[s] for s in sorted(sade_sati_signs.keys())],
        "periods": merged,
    }


# ─── MAIN ENTRY POINT ──────────────────────────────────────────────────────

def calc_transits_v2(positions_natal, asc_sid, timezone, moon_sign_idx, sav=None,
                     transit_from=None, transit_to=None):
    """
    Calculate reformed transit data: sign ingresses for slow planets,
    Sade Sati periods, SAV bindus per transit sign, and natal aspects.

    Args:
        positions_natal: dict mapping planet name -> natal sidereal longitude
        asc_sid: natal sidereal ascendant longitude
        timezone: timezone string (e.g., "+03:00")
        moon_sign_idx: natal Moon sign index (0-11)
        sav: list of 12 SAV bindu values (optional, from ashtakavarga)
        transit_from: start date string "DD/MM/YYYY" (default: 5 years ago)
        transit_to: end date string "DD/MM/YYYY" (default: 5 years from now)

    Returns:
        dict with range, slow_planet_ingresses, and sade_sati
    """
    # Default range: ±5 years from today
    now_jd = swe.julday(2026, 2, 24, 12.0)
    try:
        import time as _t
        _now = _t.gmtime()
        now_jd = swe.julday(_now.tm_year, _now.tm_mon, _now.tm_mday, 12.0)
    except Exception:
        pass

    if transit_from:
        jd_start = _date_to_jd(transit_from, timezone)
    else:
        jd_start = now_jd - 5 * 365.25

    if transit_to:
        jd_end = _date_to_jd(transit_to, timezone)
    else:
        jd_end = now_jd + 5 * 365.25

    # Slow planet ingresses
    slow_planet_data = {}

    for planet_name, planet_id in SLOW_PLANETS.items():
        is_node = planet_name == "Rahu"
        periods = _build_sign_periods(
            planet_name, planet_id, jd_start, jd_end, asc_sid,
            positions_natal, sav, is_node,
        )
        slow_planet_data[planet_name] = periods

        # Ketu is always opposite Rahu
        if planet_name == "Rahu":
            ketu_periods = []
            for p in periods:
                ketu_sign_idx = (SIGNS.index(p["sign"]) + 6) % 12
                ketu_house = (ketu_sign_idx - _si(asc_sid)) % 12 + 1
                ketu_asp = _transit_natal_aspects(ketu_sign_idx, positions_natal, "Ketu")
                ketu_periods.append({
                    "sign": SIGNS[ketu_sign_idx],
                    "entry_date": p["entry_date"],
                    "exit_date": p["exit_date"],
                    "house": ketu_house,
                    "sav_bindus": sav[ketu_sign_idx] if sav else None,
                    "natal_aspects": ketu_asp,
                })
            slow_planet_data["Ketu"] = ketu_periods

    # Sade Sati
    sade_sati = _calc_sade_sati(moon_sign_idx, jd_start, jd_end)

    return {
        "range": {
            "from": _jd_to_date(jd_start),
            "to": _jd_to_date(jd_end),
        },
        "slow_planet_ingresses": slow_planet_data,
        "sade_sati": sade_sati,
    }
