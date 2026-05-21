"""
Bhava Chalit Chart Module
=========================
Computes the equal-house Bhava Chalit chart where the ascendant degree
is the midpoint of the 1st house (not the cusp). Planets may shift
between Rasi and Bhava houses near cusp boundaries.
"""

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]
PLANETS = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]


def _norm(d):
    return d % 360.0


def _si(lon):
    return int(_norm(lon) / 30) % 12


def calc_bhava_chalit(positions, asc_sid):
    """
    Calculate the Bhava Chalit chart and identify planets that shift houses.

    In the Bhava Chalit system:
    - Ascendant degree = midpoint of house 1
    - Each house spans exactly 30 degrees
    - Cusp of house 1 = ASC - 15 degrees
    - Cusp of house N = ASC + (N-1)*30 - 15 degrees

    Args:
        positions: dict mapping planet name -> sidereal longitude
        asc_sid: sidereal ascendant longitude

    Returns:
        dict with:
        - "cusps": list of 12 cusp longitudes (start of each bhava)
        - "midpoints": list of 12 midpoint longitudes (center of each bhava)
        - "shifted_planets": list of dicts with planet, rasi_house, bhava_house, rasi_sign, bhava_sign
        - "all_planets": dict of planet -> bhava_house (for all planets)
    """
    asc = _norm(asc_sid)

    # Cusps: start of each bhava
    cusps = [_norm(asc + i * 30 - 15) for i in range(12)]
    # Midpoints: center of each bhava (= ASC + i*30)
    midpoints = [_norm(asc + i * 30) for i in range(12)]

    def _bhava_house(planet_lon):
        """Determine which bhava (1-12) a planet falls in."""
        p = _norm(planet_lon)
        for i in range(12):
            cusp_start = cusps[i]
            cusp_end = cusps[(i + 1) % 12]
            if cusp_start < cusp_end:
                if cusp_start <= p < cusp_end:
                    return i + 1
            else:  # wraps around 360/0
                if p >= cusp_start or p < cusp_end:
                    return i + 1
        return 1  # fallback

    def _rasi_house(planet_lon):
        """House from sign-based rasi chart."""
        return (_si(planet_lon) - _si(asc)) % 12 + 1

    shifted = []
    all_planets = {}

    for planet in PLANETS:
        plon = positions[planet]
        rh = _rasi_house(plon)
        bh = _bhava_house(plon)
        all_planets[planet] = bh

        if rh != bh:
            shifted.append({
                "planet": planet,
                "rasi_house": rh,
                "bhava_house": bh,
                "rasi_sign": SIGNS[(_si(asc) + rh - 1) % 12],
                "bhava_sign": SIGNS[(_si(asc) + bh - 1) % 12],
            })

    return {
        "cusps": [round(c, 4) for c in cusps],
        "midpoints": [round(m, 4) for m in midpoints],
        "shifted_planets": shifted,
        "all_planets": all_planets,
    }
