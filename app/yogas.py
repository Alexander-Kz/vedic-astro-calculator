"""
Yoga Detection Module
=====================
Detects 30+ classical Vedic planetary combinations (yogas).
Each yoga returns name, category, involved planets/houses, description, and strength.
"""

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]
SIGN_LORDS = {
    0: "Mars", 1: "Venus", 2: "Mercury", 3: "Moon", 4: "Sun", 5: "Mercury",
    6: "Venus", 7: "Mars", 8: "Jupiter", 9: "Saturn", 10: "Saturn", 11: "Jupiter",
}
EXALTATION = {"Sun": 0, "Moon": 1, "Mars": 9, "Mercury": 5, "Jupiter": 3, "Venus": 11, "Saturn": 6}
DEBILITATION = {"Sun": 6, "Moon": 7, "Mars": 3, "Mercury": 11, "Jupiter": 9, "Venus": 5, "Saturn": 0}
OWN_SIGNS = {
    "Sun": [4], "Moon": [3], "Mars": [0, 7], "Mercury": [2, 5],
    "Jupiter": [8, 11], "Venus": [1, 6], "Saturn": [9, 10],
}
NATURAL_BENEFICS = {"Jupiter", "Venus", "Mercury", "Moon"}
NATURAL_MALEFICS = {"Sun", "Mars", "Saturn", "Rahu", "Ketu"}
SEVEN = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]

KENDRA_HOUSES = {1, 4, 7, 10}
TRIKONA_HOUSES = {1, 5, 9}
DUSTHANA_HOUSES = {6, 8, 12}
UPACHAYA_HOUSES = {3, 6, 10, 11}

# Vedic special aspects (in addition to 7th for all planets)
SPECIAL_ASPECTS = {"Mars": [4, 8], "Jupiter": [5, 9], "Saturn": [3, 10]}


# ─── HELPERS ────────────────────────────────────────────────────────────────

def _si(lon):
    """Sign index (0-11) from longitude."""
    return int(lon % 360 / 30) % 12


def _house(planet_lon, asc_lon):
    """House number (1-12) from planet and ascendant longitudes."""
    return (_si(planet_lon) - _si(asc_lon)) % 12 + 1


def _lord_of_house(house_num, asc_lon):
    """Lord planet of a house given ascendant longitude."""
    sign_idx = (_si(asc_lon) + house_num - 1) % 12
    return SIGN_LORDS[sign_idx]


def _house_of_lord(planet_name, positions, asc_lon):
    """Which house a planet occupies."""
    return _house(positions[planet_name], asc_lon)


def _conjunct(p1, p2, positions):
    """Two planets in the same sign."""
    return _si(positions[p1]) == _si(positions[p2])


def _distance_signs(from_lon, to_lon):
    """Count of signs from one position to another (1-12)."""
    return (_si(to_lon) - _si(from_lon)) % 12 + 1


def _aspects_sign(planet, positions):
    """Set of sign indices aspected by a planet (Vedic rashi drishti)."""
    p_si = _si(positions[planet])
    result = {(p_si + 6) % 12}  # 7th aspect (all planets)
    for offset in SPECIAL_ASPECTS.get(planet, []):
        result.add((p_si + offset - 1) % 12)
    return result


def _planet_aspects_planet(p1, p2, positions):
    """Does p1 aspect p2's sign?"""
    return _si(positions[p2]) in _aspects_sign(p1, positions)


def _mutual_aspect(p1, p2, positions):
    """Do two planets mutually aspect each other?"""
    return _planet_aspects_planet(p1, p2, positions) and _planet_aspects_planet(p2, p1, positions)


def _connected(p1, p2, positions):
    """Two planets connected by conjunction, mutual aspect, or one aspecting the other."""
    if _conjunct(p1, p2, positions):
        return "conjunction"
    if _mutual_aspect(p1, p2, positions):
        return "mutual aspect"
    if _planet_aspects_planet(p1, p2, positions):
        return f"{p1} aspects {p2}"
    if _planet_aspects_planet(p2, p1, positions):
        return f"{p2} aspects {p1}"
    return None


def _is_in_kendra(planet, positions, ref_lon):
    """Is planet in kendra (1,4,7,10) from reference longitude?"""
    return _distance_signs(ref_lon, positions[planet]) in KENDRA_HOUSES


def _planets_in_house_from(house_offset, ref_lon, positions, exclude=None):
    """Find planets at given house offset (1-12) from reference longitude."""
    exclude = exclude or set()
    target_sign = (_si(ref_lon) + house_offset - 1) % 12
    return [p for p in positions if p not in exclude and _si(positions[p]) == target_sign]


# ─── YOGA DETECTORS ────────────────────────────────────────────────────────

def _check_pancha_mahapurusha(positions, asc_sid):
    """Mars/Mercury/Jupiter/Venus/Saturn in own or exalted sign AND in kendra from Lagna."""
    yogas = []
    names = {"Mars": "Ruchaka", "Mercury": "Bhadra", "Jupiter": "Hamsa",
             "Venus": "Malavya", "Saturn": "Sasa"}
    descs = {
        "Mars": "Courageous, commanding, leader qualities, physical strength",
        "Mercury": "Intellectual brilliance, eloquence, business acumen",
        "Jupiter": "Wisdom, spirituality, righteousness, good fortune",
        "Venus": "Artistic talent, luxury, beauty, romantic happiness",
        "Saturn": "Power, authority, discipline, political success",
    }
    for planet, yoga_name in names.items():
        si = _si(positions[planet])
        h = _house(positions[planet], asc_sid)
        in_own = si in OWN_SIGNS.get(planet, [])
        in_exalted = si == EXALTATION.get(planet)
        in_kendra = h in KENDRA_HOUSES
        if (in_own or in_exalted) and in_kendra:
            dignity = "exalted" if in_exalted else "own sign"
            yogas.append({
                "name": f"{yoga_name} Yoga",
                "category": "Pancha Mahapurusha",
                "planets": [planet],
                "houses": [h],
                "description": f"{planet} in {dignity} ({SIGNS[si]}) in house {h}. {descs[planet]}",
                "strength": "Strong" if in_exalted else "Moderate",
            })
    return yogas


def _check_gajakesari(positions, asc_sid):
    """Jupiter in kendra (1,4,7,10) from Moon."""
    dist = _distance_signs(positions["Moon"], positions["Jupiter"])
    if dist in KENDRA_HOUSES:
        h = _house(positions["Jupiter"], asc_sid)
        return [{
            "name": "Gajakesari Yoga",
            "category": "Wealth & Fame",
            "planets": ["Jupiter", "Moon"],
            "houses": [h],
            "description": f"Jupiter in {dist}th sign from Moon (house {h}). Fame, wisdom, wealth, and lasting reputation",
            "strength": "Strong",
        }]
    return []


def _check_budhaditya(positions, asc_sid):
    """Sun and Mercury in the same sign."""
    if _conjunct("Sun", "Mercury", positions):
        h = _house(positions["Sun"], asc_sid)
        si = _si(positions["Sun"])
        return [{
            "name": "Budhaditya Yoga",
            "category": "Intelligence",
            "planets": ["Sun", "Mercury"],
            "houses": [h],
            "description": f"Sun and Mercury conjunct in {SIGNS[si]} (house {h}). Intelligence, communication skills, analytical ability",
            "strength": "Strong" if h in KENDRA_HOUSES or h in TRIKONA_HOUSES else "Moderate",
        }]
    return []


def _check_chandra_yogas(positions, asc_sid):
    """Sunapha, Anapha, Durudhara, Kemadruma — planets relative to Moon."""
    yogas = []
    exclude = {"Sun", "Moon", "Rahu", "Ketu"}
    moon_lon = positions["Moon"]
    in_2nd = _planets_in_house_from(2, moon_lon, positions, exclude)
    in_12th = _planets_in_house_from(12, moon_lon, positions, exclude)

    if in_2nd and in_12th:
        yogas.append({
            "name": "Durudhara Yoga",
            "category": "Prosperity",
            "planets": in_2nd + in_12th + ["Moon"],
            "houses": [_house(moon_lon, asc_sid)],
            "description": f"Planets in 2nd ({', '.join(in_2nd)}) and 12th ({', '.join(in_12th)}) from Moon. Wealth, generosity, enjoyments",
            "strength": "Strong",
        })
    elif in_2nd:
        yogas.append({
            "name": "Sunapha Yoga",
            "category": "Prosperity",
            "planets": in_2nd + ["Moon"],
            "houses": [_house(moon_lon, asc_sid)],
            "description": f"{', '.join(in_2nd)} in 2nd from Moon. Self-made wealth, intelligence, good reputation",
            "strength": "Moderate",
        })
    elif in_12th:
        yogas.append({
            "name": "Anapha Yoga",
            "category": "Prosperity",
            "planets": in_12th + ["Moon"],
            "houses": [_house(moon_lon, asc_sid)],
            "description": f"{', '.join(in_12th)} in 12th from Moon. Good health, virtuous character, comfortable life",
            "strength": "Moderate",
        })

    if not in_2nd and not in_12th:
        # Also check kendra from Moon for full Kemadruma
        has_kendra = False
        for p in SEVEN:
            if p == "Moon":
                continue
            if _is_in_kendra(p, positions, moon_lon):
                has_kendra = True
                break
        if not has_kendra:
            yogas.append({
                "name": "Kemadruma Yoga",
                "category": "Hardship",
                "planets": ["Moon"],
                "houses": [_house(moon_lon, asc_sid)],
                "description": "No planets in 2nd or 12th from Moon and no planets in kendra from Moon. Poverty, struggles, loneliness (cancelled if Moon is in kendra or aspected by benefics)",
                "strength": "Strong",
            })

    return yogas


def _check_solar_yogas(positions, asc_sid):
    """Vesi, Vasi, Ubhayachari — planets relative to Sun."""
    yogas = []
    exclude = {"Sun", "Moon", "Rahu", "Ketu"}
    sun_lon = positions["Sun"]
    in_2nd = _planets_in_house_from(2, sun_lon, positions, exclude)
    in_12th = _planets_in_house_from(12, sun_lon, positions, exclude)

    if in_2nd and in_12th:
        yogas.append({
            "name": "Ubhayachari Yoga",
            "category": "Status",
            "planets": in_2nd + in_12th + ["Sun"],
            "houses": [_house(sun_lon, asc_sid)],
            "description": f"Planets in 2nd ({', '.join(in_2nd)}) and 12th ({', '.join(in_12th)}) from Sun. Royal bearing, eloquence, balanced personality",
            "strength": "Strong",
        })
    elif in_2nd:
        yogas.append({
            "name": "Vesi Yoga",
            "category": "Status",
            "planets": in_2nd + ["Sun"],
            "houses": [_house(sun_lon, asc_sid)],
            "description": f"{', '.join(in_2nd)} in 2nd from Sun. Truthful, lazy or industrious depending on planet",
            "strength": "Moderate",
        })
    elif in_12th:
        yogas.append({
            "name": "Vasi Yoga",
            "category": "Status",
            "planets": in_12th + ["Sun"],
            "houses": [_house(sun_lon, asc_sid)],
            "description": f"{', '.join(in_12th)} in 12th from Sun. Charitable, skilled, good memory",
            "strength": "Moderate",
        })
    return yogas


def _check_raja_yogas(positions, asc_sid):
    """Kendra lord + Trikona lord connection = Raja Yoga."""
    yogas = []
    kendra_lords = {}
    trikona_lords = {}
    for h in KENDRA_HOUSES:
        lord = _lord_of_house(h, asc_sid)
        kendra_lords.setdefault(lord, []).append(h)
    for h in TRIKONA_HOUSES:
        lord = _lord_of_house(h, asc_sid)
        trikona_lords.setdefault(lord, []).append(h)

    seen = set()
    for kl, k_houses in kendra_lords.items():
        for tl, t_houses in trikona_lords.items():
            if kl == tl:
                # Same planet lords both kendra and trikona = Yoga Karaka
                pair = tuple(sorted([kl]))
                if pair in seen:
                    continue
                seen.add(pair)
                yogas.append({
                    "name": "Raja Yoga (Yoga Karaka)",
                    "category": "Raja Yoga",
                    "planets": [kl],
                    "houses": sorted(k_houses + t_houses),
                    "description": f"{kl} lords both kendra ({', '.join(str(h) for h in k_houses)}) and trikona ({', '.join(str(h) for h in t_houses)}). Natural Yoga Karaka, great authority and success",
                    "strength": "Strong",
                })
            else:
                conn = _connected(kl, tl, positions)
                if conn:
                    pair = tuple(sorted([kl, tl]))
                    if pair in seen:
                        continue
                    seen.add(pair)
                    yogas.append({
                        "name": "Raja Yoga",
                        "category": "Raja Yoga",
                        "planets": sorted([kl, tl]),
                        "houses": sorted(k_houses + t_houses),
                        "description": f"{kl} (lord of {', '.join(str(h) for h in k_houses)}) and {tl} (lord of {', '.join(str(h) for h in t_houses)}) connected by {conn}. Power, authority, recognition",
                        "strength": "Strong" if "conjunction" in conn else "Moderate",
                    })
    return yogas


def _check_dhana_yogas(positions, asc_sid):
    """Wealth yogas — lords of 2, 5, 9, 11 connected."""
    yogas = []
    wealth_houses = [2, 5, 9, 11]
    lords = {h: _lord_of_house(h, asc_sid) for h in wealth_houses}

    seen = set()
    for h1 in wealth_houses:
        for h2 in wealth_houses:
            if h1 >= h2:
                continue
            l1, l2 = lords[h1], lords[h2]
            if l1 == l2:
                continue
            conn = _connected(l1, l2, positions)
            if conn:
                pair = tuple(sorted([l1, l2]))
                if pair in seen:
                    continue
                seen.add(pair)
                yogas.append({
                    "name": "Dhana Yoga",
                    "category": "Wealth",
                    "planets": sorted([l1, l2]),
                    "houses": [h1, h2],
                    "description": f"Lord of {h1} ({l1}) and lord of {h2} ({l2}) connected by {conn}. Financial prosperity and material abundance",
                    "strength": "Strong" if {h1, h2} & {5, 9} else "Moderate",
                })
    return yogas


def _check_parivarthana(positions, asc_sid):
    """Sign exchange (Parivarthana) between two house lords."""
    yogas = []
    house_lords = {h: _lord_of_house(h, asc_sid) for h in range(1, 13)}
    lord_houses = {}
    for h, lord in house_lords.items():
        lord_houses.setdefault(lord, []).append(h)

    seen = set()
    for h1 in range(1, 13):
        l1 = house_lords[h1]
        h1_of_l1 = _house(positions[l1], asc_sid)
        if h1_of_l1 == h1:
            continue
        l2 = house_lords[h1_of_l1]
        h_of_l2 = _house(positions[l2], asc_sid)
        if h_of_l2 == h1 and l1 != l2:
            pair = tuple(sorted([h1, h1_of_l1]))
            if pair in seen:
                continue
            seen.add(pair)
            # Classify the exchange
            both = {h1, h1_of_l1}
            if both & DUSTHANA_HOUSES and not (both <= DUSTHANA_HOUSES):
                category = "Dainya (Challenging Exchange)"
                desc = "Exchange involving a dusthana house — mixed results, struggles with eventual growth"
                strength = "Weak"
            elif both <= DUSTHANA_HOUSES:
                category = "Khala (Dusthana Exchange)"
                desc = "Exchange between dusthana lords — can reduce malefic effects"
                strength = "Moderate"
            else:
                category = "Maha (Auspicious Exchange)"
                desc = "Auspicious exchange — mutual strengthening of both houses"
                strength = "Strong"
            yogas.append({
                "name": f"Parivarthana Yoga ({category})",
                "category": "Parivarthana",
                "planets": sorted([l1, l2]),
                "houses": sorted(both),
                "description": f"{l1} (lord of {h1}) in house {h1_of_l1} exchanges with {l2} (lord of {h1_of_l1}) in house {h1}. {desc}",
                "strength": strength,
            })
    return yogas


def _check_viparita_raja(positions, asc_sid):
    """Lords of 6, 8, 12 placed in other dusthana houses."""
    yogas = []
    dust = [6, 8, 12]
    for h in dust:
        lord = _lord_of_house(h, asc_sid)
        lord_h = _house(positions[lord], asc_sid)
        other_dust = [d for d in dust if d != h]
        if lord_h in other_dust:
            yogas.append({
                "name": "Viparita Raja Yoga",
                "category": "Raja Yoga",
                "planets": [lord],
                "houses": [h, lord_h],
                "description": f"Lord of {h}th ({lord}) placed in {lord_h}th house. Success through adversity, unexpected gains from difficulties",
                "strength": "Moderate",
            })
    return yogas


def _check_neecha_bhanga(positions, asc_sid):
    """Cancellation of debilitation (Neecha Bhanga Raja Yoga)."""
    yogas = []
    for planet in SEVEN:
        si = _si(positions[planet])
        if si != DEBILITATION.get(planet, -1):
            continue
        # Planet is debilitated — check cancellation conditions
        cancellation_reasons = []

        # 1. Lord of debilitation sign in kendra from Lagna or Moon
        deb_lord = SIGN_LORDS[si]
        if _house(positions[deb_lord], asc_sid) in KENDRA_HOUSES:
            cancellation_reasons.append(f"Lord of debilitation sign ({deb_lord}) in kendra from Lagna")
        if _distance_signs(positions["Moon"], positions[deb_lord]) in KENDRA_HOUSES:
            cancellation_reasons.append(f"Lord of debilitation sign ({deb_lord}) in kendra from Moon")

        # 2. Lord of exaltation sign of the debilitated planet in kendra from Lagna or Moon
        exalt_sign = EXALTATION[planet]
        exalt_lord = SIGN_LORDS[exalt_sign]
        if _house(positions[exalt_lord], asc_sid) in KENDRA_HOUSES:
            cancellation_reasons.append(f"Lord of exaltation sign ({exalt_lord}) in kendra from Lagna")

        # 3. Planet that is exalted in the debilitation sign is in kendra from Lagna
        for other_planet, ex_sign in EXALTATION.items():
            if ex_sign == si and other_planet != planet:
                if _house(positions[other_planet], asc_sid) in KENDRA_HOUSES:
                    cancellation_reasons.append(f"{other_planet} (exalted in {SIGNS[si]}) in kendra from Lagna")

        # 4. Debilitated planet is retrograde
        # (retrograde info not available here — would need retrogrades dict)

        if cancellation_reasons:
            yogas.append({
                "name": "Neecha Bhanga Raja Yoga",
                "category": "Raja Yoga",
                "planets": [planet],
                "houses": [_house(positions[planet], asc_sid)],
                "description": f"Debilitation of {planet} in {SIGNS[si]} cancelled: {'; '.join(cancellation_reasons)}. Rise through overcoming initial challenges",
                "strength": "Strong" if len(cancellation_reasons) >= 2 else "Moderate",
            })
    return yogas


def _check_amala_yoga(positions, asc_sid):
    """Natural benefic in 10th from Lagna or Moon."""
    yogas = []
    for ref_name, ref_lon in [("Lagna", asc_sid), ("Moon", positions["Moon"])]:
        benefics_in_10 = _planets_in_house_from(10, ref_lon, positions, {"Rahu", "Ketu"})
        benefics_in_10 = [p for p in benefics_in_10 if p in NATURAL_BENEFICS]
        if benefics_in_10:
            yogas.append({
                "name": f"Amala Yoga (from {ref_name})",
                "category": "Character",
                "planets": benefics_in_10,
                "houses": [10 if ref_name == "Lagna" else _house(positions[benefics_in_10[0]], asc_sid)],
                "description": f"{', '.join(benefics_in_10)} in 10th from {ref_name}. Spotless character, fame through good deeds, lasting reputation",
                "strength": "Strong",
            })
    return yogas


def _check_adhi_yoga(positions, asc_sid):
    """Natural benefics in 6th, 7th, 8th from Moon."""
    moon_lon = positions["Moon"]
    benefics_678 = []
    for offset in [6, 7, 8]:
        ps = _planets_in_house_from(offset, moon_lon, positions, {"Sun", "Rahu", "Ketu"})
        ps = [p for p in ps if p in NATURAL_BENEFICS]
        benefics_678.extend(ps)

    if len(benefics_678) >= 2:
        return [{
            "name": "Adhi Yoga",
            "category": "Prosperity",
            "planets": benefics_678 + ["Moon"],
            "houses": [_house(positions[p], asc_sid) for p in benefics_678],
            "description": f"Benefics ({', '.join(benefics_678)}) in 6th/7th/8th from Moon. Leadership, authority, polite, destroys enemies",
            "strength": "Strong" if len(benefics_678) >= 3 else "Moderate",
        }]
    return []


def _check_chandra_mangal(positions, asc_sid):
    """Moon-Mars conjunction."""
    if _conjunct("Moon", "Mars", positions):
        h = _house(positions["Moon"], asc_sid)
        return [{
            "name": "Chandra-Mangal Yoga",
            "category": "Wealth",
            "planets": ["Moon", "Mars"],
            "houses": [h],
            "description": f"Moon and Mars conjunct in house {h}. Earning through cleverness, self-made wealth, business acumen",
            "strength": "Moderate",
        }]
    return []


def _check_saraswati(positions, asc_sid):
    """Jupiter, Venus, Mercury in kendra/trikona/2nd house."""
    good_houses = KENDRA_HOUSES | TRIKONA_HOUSES | {2}
    all_in = True
    planets_info = []
    for p in ["Jupiter", "Venus", "Mercury"]:
        h = _house(positions[p], asc_sid)
        if h not in good_houses:
            all_in = False
            break
        planets_info.append(f"{p} in house {h}")
    if all_in:
        return [{
            "name": "Saraswati Yoga",
            "category": "Education & Wisdom",
            "planets": ["Jupiter", "Venus", "Mercury"],
            "houses": [_house(positions[p], asc_sid) for p in ["Jupiter", "Venus", "Mercury"]],
            "description": f"Jupiter, Venus, Mercury all in kendra/trikona/2nd house ({'; '.join(planets_info)}). Learning, arts, eloquence, poetic talent",
            "strength": "Strong",
        }]
    return []


def _check_lakshmi(positions, asc_sid):
    """Lord of 9th strong (own/exalted) and in kendra."""
    lord9 = _lord_of_house(9, asc_sid)
    si = _si(positions[lord9])
    h = _house(positions[lord9], asc_sid)
    in_own = si in OWN_SIGNS.get(lord9, [])
    in_exalted = si == EXALTATION.get(lord9)
    if (in_own or in_exalted) and h in KENDRA_HOUSES:
        dignity = "exalted" if in_exalted else "own sign"
        return [{
            "name": "Lakshmi Yoga",
            "category": "Wealth",
            "planets": [lord9],
            "houses": [9, h],
            "description": f"Lord of 9th ({lord9}) in {dignity} in kendra (house {h}). Great wealth, virtue, fame, government favor",
            "strength": "Strong",
        }]
    return []


def _check_guru_chandal(positions, asc_sid):
    """Jupiter conjunct Rahu or Ketu."""
    yogas = []
    for node in ["Rahu", "Ketu"]:
        if _conjunct("Jupiter", node, positions):
            h = _house(positions["Jupiter"], asc_sid)
            yogas.append({
                "name": "Guru Chandal Yoga",
                "category": "Challenging",
                "planets": ["Jupiter", node],
                "houses": [h],
                "description": f"Jupiter conjunct {node} in house {h}. Unconventional wisdom, challenges with tradition and teachers, potential for innovative thinking if well-placed",
                "strength": "Moderate",
            })
    return yogas


def _check_shubha_kartari(positions, asc_sid):
    """Natural benefics on both sides (2nd and 12th) of the ascendant."""
    benefics_2nd = _planets_in_house_from(2, asc_sid, positions, {"Rahu", "Ketu"})
    benefics_2nd = [p for p in benefics_2nd if p in NATURAL_BENEFICS]
    benefics_12th = _planets_in_house_from(12, asc_sid, positions, {"Rahu", "Ketu"})
    benefics_12th = [p for p in benefics_12th if p in NATURAL_BENEFICS]

    if benefics_2nd and benefics_12th:
        return [{
            "name": "Shubha Kartari Yoga",
            "category": "Protection",
            "planets": benefics_2nd + benefics_12th,
            "houses": [2, 12],
            "description": f"Benefics hemming the ascendant — {', '.join(benefics_2nd)} in 2nd, {', '.join(benefics_12th)} in 12th. Protection, good health, auspicious life circumstances",
            "strength": "Strong",
        }]
    return []


def _check_papa_kartari(positions, asc_sid):
    """Natural malefics on both sides (2nd and 12th) of the ascendant."""
    malefics_2nd = _planets_in_house_from(2, asc_sid, positions, set())
    malefics_2nd = [p for p in malefics_2nd if p in NATURAL_MALEFICS]
    malefics_12th = _planets_in_house_from(12, asc_sid, positions, set())
    malefics_12th = [p for p in malefics_12th if p in NATURAL_MALEFICS]

    if malefics_2nd and malefics_12th:
        return [{
            "name": "Papa Kartari Yoga",
            "category": "Challenging",
            "planets": malefics_2nd + malefics_12th,
            "houses": [2, 12],
            "description": f"Malefics hemming the ascendant — {', '.join(malefics_2nd)} in 2nd, {', '.join(malefics_12th)} in 12th. Obstacles, health challenges, restricted growth",
            "strength": "Moderate",
        }]
    return []


# ─── MAIN ENTRY POINT ──────────────────────────────────────────────────────

def detect_yogas(positions, asc_sid, retrogrades=None):
    """
    Detect classical Vedic yogas in a natal chart.

    Args:
        positions: dict mapping planet name -> sidereal longitude
        asc_sid: sidereal ascendant longitude
        retrogrades: dict mapping planet name -> bool (optional, for future use)

    Returns:
        list of yoga dicts, each with: name, category, planets, houses, description, strength
    """
    yogas = []
    yogas.extend(_check_pancha_mahapurusha(positions, asc_sid))
    yogas.extend(_check_gajakesari(positions, asc_sid))
    yogas.extend(_check_budhaditya(positions, asc_sid))
    yogas.extend(_check_raja_yogas(positions, asc_sid))
    yogas.extend(_check_dhana_yogas(positions, asc_sid))
    yogas.extend(_check_viparita_raja(positions, asc_sid))
    yogas.extend(_check_neecha_bhanga(positions, asc_sid))
    yogas.extend(_check_parivarthana(positions, asc_sid))
    yogas.extend(_check_chandra_yogas(positions, asc_sid))
    yogas.extend(_check_solar_yogas(positions, asc_sid))
    yogas.extend(_check_amala_yoga(positions, asc_sid))
    yogas.extend(_check_adhi_yoga(positions, asc_sid))
    yogas.extend(_check_chandra_mangal(positions, asc_sid))
    yogas.extend(_check_saraswati(positions, asc_sid))
    yogas.extend(_check_lakshmi(positions, asc_sid))
    yogas.extend(_check_guru_chandal(positions, asc_sid))
    yogas.extend(_check_shubha_kartari(positions, asc_sid))
    yogas.extend(_check_papa_kartari(positions, asc_sid))

    # Add retrograde-based Neecha Bhanga check if retrogrades provided
    if retrogrades:
        for planet in SEVEN:
            si = _si(positions[planet])
            if si == DEBILITATION.get(planet, -1) and retrogrades.get(planet, False):
                # Check if not already detected
                already = any(y["name"] == "Neecha Bhanga Raja Yoga" and planet in y["planets"] for y in yogas)
                if not already:
                    yogas.append({
                        "name": "Neecha Bhanga Raja Yoga",
                        "category": "Raja Yoga",
                        "planets": [planet],
                        "houses": [_house(positions[planet], asc_sid)],
                        "description": f"Debilitated {planet} in {SIGNS[si]} is retrograde — cancellation of debilitation. Rise through persistence and unconventional path",
                        "strength": "Moderate",
                    })

    return yogas
