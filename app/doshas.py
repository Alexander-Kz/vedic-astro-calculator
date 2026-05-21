"""
Dosha Detection Module
======================
Detects classical Vedic afflictions (doshas): Mangal Dosha, Kaal Sarpa Dosha,
Grahan Dosha, Pitru Dosha, and Guru Chandal Dosha.
"""

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]
SIGN_LORDS = {
    0: "Mars", 1: "Venus", 2: "Mercury", 3: "Moon", 4: "Sun", 5: "Mercury",
    6: "Venus", 7: "Mars", 8: "Jupiter", 9: "Saturn", 10: "Saturn", 11: "Jupiter",
}


def _si(lon):
    return int(lon % 360 / 30) % 12


def _house(planet_lon, ref_lon):
    return (_si(planet_lon) - _si(ref_lon)) % 12 + 1


def _check_mangal_dosha(positions, asc_sid):
    """
    Mangal (Kuja) Dosha: Mars in houses 1, 2, 4, 7, 8, or 12 from Lagna, Moon, or Venus.
    Severity depends on how many reference points are affected.
    """
    mars_lon = positions["Mars"]
    dosha_houses = {1, 2, 4, 7, 8, 12}
    # Cancellation signs: Mars in own sign (Aries/Scorpio) or exalted (Capricorn)
    mars_sign = _si(mars_lon)
    cancellation = mars_sign in {0, 7, 9}  # Aries, Scorpio, Capricorn

    refs = {
        "Lagna": asc_sid,
        "Moon": positions["Moon"],
        "Venus": positions["Venus"],
    }
    affected = {}
    for ref_name, ref_lon in refs.items():
        h = _house(mars_lon, ref_lon)
        if h in dosha_houses:
            affected[ref_name] = h

    if not affected:
        return [{
            "name": "Mangal Dosha",
            "present": False,
            "severity": "Absent",
            "details": "Mars is not in houses 1, 2, 4, 7, 8, or 12 from Lagna, Moon, or Venus. No Mangal Dosha.",
            "planets_involved": ["Mars"],
        }]

    if cancellation:
        severity = "Cancelled"
        note = f" However, Mars is in {SIGNS[mars_sign]} (own/exalted sign) — Dosha is largely cancelled."
    elif len(affected) >= 3:
        severity = "Full"
        note = ""
    elif len(affected) >= 2:
        severity = "Strong"
        note = ""
    else:
        severity = "Partial"
        note = ""

    details_parts = []
    for ref_name, h in affected.items():
        details_parts.append(f"house {h} from {ref_name}")

    return [{
        "name": "Mangal Dosha",
        "present": True,
        "severity": severity,
        "details": f"Mars in {', '.join(details_parts)}.{note} Affects marriage and partnerships — delays, conflicts, or need for matching with another Manglik.",
        "planets_involved": ["Mars"],
    }]


def _check_kaal_sarpa(positions, asc_sid):
    """
    Kaal Sarpa Dosha: All 7 planets (Sun-Saturn) hemmed between Rahu and Ketu.
    12 types named by Rahu's house.
    """
    rahu_lon = positions["Rahu"] % 360
    ketu_lon = positions["Ketu"] % 360

    # Rahu-Ketu arc: from Rahu going forward to Ketu (the shorter arc)
    # All planets must be within the Rahu→Ketu arc (going via the shorter path)
    # We check both directions and see which one contains all planets

    def _in_arc(planet_lon, start_lon, end_lon):
        """Check if planet is in the arc from start to end (going forward/counterclockwise)."""
        p = planet_lon % 360
        s = start_lon % 360
        e = end_lon % 360
        if s <= e:
            return s <= p <= e
        else:
            return p >= s or p <= e

    seven = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]

    # Check Rahu→Ketu arc
    all_in_rahu_ketu = all(_in_arc(positions[p], rahu_lon, ketu_lon) for p in seven)
    # Check Ketu→Rahu arc
    all_in_ketu_rahu = all(_in_arc(positions[p], ketu_lon, rahu_lon) for p in seven)

    if not all_in_rahu_ketu and not all_in_ketu_rahu:
        return [{
            "name": "Kaal Sarpa Dosha",
            "present": False,
            "severity": "Absent",
            "details": "Planets are not hemmed between Rahu and Ketu. No Kaal Sarpa Dosha.",
            "planets_involved": ["Rahu", "Ketu"],
        }]

    rahu_house = _house(rahu_lon, asc_sid)
    # 12 types of Kaal Sarpa based on Rahu's house
    kaal_sarpa_names = {
        1: "Anant", 2: "Kulik", 3: "Vasuki", 4: "Shankhpal",
        5: "Padma", 6: "Mahapadma", 7: "Takshak", 8: "Karkotak",
        9: "Shankhachud", 10: "Ghatak", 11: "Vishdhar", 12: "Sheshnag",
    }
    type_name = kaal_sarpa_names.get(rahu_house, "Unknown")

    # Partial if any planet is conjunct Rahu or Ketu
    partial = any(_si(positions[p]) in {_si(rahu_lon), _si(ketu_lon)} for p in seven)

    return [{
        "name": "Kaal Sarpa Dosha",
        "present": True,
        "severity": "Partial" if partial else "Full",
        "details": f"{type_name} Kaal Sarpa Yoga — Rahu in house {rahu_house}, Ketu in house {_house(ketu_lon, asc_sid)}. All planets hemmed between the nodes. {'Partial — planet(s) conjunct a node.' if partial else 'Full — all planets strictly between nodes.'} Karmic patterns, sudden ups and downs, delayed success in matters of Rahu's house.",
        "planets_involved": ["Rahu", "Ketu"],
    }]


def _check_grahan_dosha(positions, asc_sid):
    """Grahan (Eclipse) Dosha: Sun or Moon conjunct Rahu or Ketu (same sign)."""
    doshas = []
    luminaries = {"Sun": "soul, authority, father",
                  "Moon": "mind, emotions, mother"}
    nodes = {"Rahu": "obsession, material desire",
             "Ketu": "detachment, spirituality"}

    for lum, lum_sig in luminaries.items():
        for node, node_sig in nodes.items():
            if _si(positions[lum]) == _si(positions[node]):
                h = _house(positions[lum], asc_sid)
                doshas.append({
                    "name": f"Grahan Dosha ({lum}-{node})",
                    "present": True,
                    "severity": "Strong",
                    "details": f"{lum} conjunct {node} in {SIGNS[_si(positions[lum])]} (house {h}). {lum} ({lum_sig}) afflicted by {node} ({node_sig}). Challenges in areas governed by {lum}.",
                    "planets_involved": [lum, node],
                })
    return doshas


def _check_pitru_dosha(positions, asc_sid):
    """
    Pitru Dosha: Sun afflicted by Rahu/Ketu/Saturn, or 9th lord afflicted.
    Indicates ancestral karma affecting the native.
    """
    doshas = []
    sun_si = _si(positions["Sun"])

    # Sun conjunct Rahu, Ketu, or Saturn
    for malefic in ["Rahu", "Ketu", "Saturn"]:
        if _si(positions[malefic]) == sun_si:
            h = _house(positions["Sun"], asc_sid)
            doshas.append({
                "name": "Pitru Dosha",
                "present": True,
                "severity": "Strong" if malefic in ("Rahu", "Ketu") else "Moderate",
                "details": f"Sun conjunct {malefic} in {SIGNS[sun_si]} (house {h}). Ancestral karma — difficulties with father/authority, need for remedial measures.",
                "planets_involved": ["Sun", malefic],
            })

    # 9th lord afflicted by Rahu/Ketu
    lord9_sign = (_si(asc_sid) + 8) % 12
    lord9 = SIGN_LORDS[lord9_sign]
    lord9_si = _si(positions[lord9])
    for node in ["Rahu", "Ketu"]:
        if _si(positions[node]) == lord9_si and lord9 != "Sun":  # avoid duplicate
            doshas.append({
                "name": "Pitru Dosha",
                "present": True,
                "severity": "Moderate",
                "details": f"9th lord ({lord9}) conjunct {node} in {SIGNS[lord9_si]}. Fortune and dharma affected by past-life karma.",
                "planets_involved": [lord9, node],
            })

    return doshas


def _check_guru_chandal(positions, asc_sid):
    """Guru Chandal Dosha: Jupiter conjunct Rahu or Ketu."""
    doshas = []
    for node in ["Rahu", "Ketu"]:
        if _si(positions["Jupiter"]) == _si(positions[node]):
            h = _house(positions["Jupiter"], asc_sid)
            doshas.append({
                "name": "Guru Chandal Dosha",
                "present": True,
                "severity": "Moderate",
                "details": f"Jupiter conjunct {node} in {SIGNS[_si(positions['Jupiter'])]} (house {h}). Wisdom and judgment affected — unconventional beliefs, challenges with teachers/mentors, potential for innovative but controversial thinking.",
                "planets_involved": ["Jupiter", node],
            })
    return doshas


def detect_doshas(positions, asc_sid):
    """
    Detect classical Vedic doshas in a natal chart.

    Args:
        positions: dict mapping planet name -> sidereal longitude
        asc_sid: sidereal ascendant longitude

    Returns:
        list of dosha dicts, each with: name, present, severity, details, planets_involved
    """
    doshas = []
    doshas.extend(_check_mangal_dosha(positions, asc_sid))
    doshas.extend(_check_kaal_sarpa(positions, asc_sid))
    doshas.extend(_check_grahan_dosha(positions, asc_sid))
    doshas.extend(_check_pitru_dosha(positions, asc_sid))
    doshas.extend(_check_guru_chandal(positions, asc_sid))
    return doshas
